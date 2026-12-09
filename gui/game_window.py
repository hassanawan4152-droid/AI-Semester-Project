import threading
import time
from typing import List, Optional

import pygame

import config
import deadlock as deadlock_module
from gui.renderer import Renderer
from gui.widgets import Button, Selector, draw_text
from level_loader import Level, LevelError, list_levels, load_level
from metrics import RunRecord, run_search
from problem import SokobanProblem, State

C = config.COLORS
SPEED_LABELS = ["1/s", "2/s", "5/s", "10/s", "20/s", "40/s"]
SPEED_VALUES = [1, 2, 5, 10, 20, 40]
KEY_MOVES = {
    pygame.K_UP: "U", pygame.K_w: "U",
    pygame.K_DOWN: "D", pygame.K_s: "D",
    pygame.K_LEFT: "L", pygame.K_a: "L",
    pygame.K_RIGHT: "R", pygame.K_d: "R",
}


# The pygame application: level menu, manual play, running a search and replaying its solution.
class GameWindow:
    def __init__(self, start_level: Optional[str] = None):
        pygame.init()
        pygame.display.set_caption("Sokoban AI Solver")
        self.screen = pygame.display.set_mode(config.WINDOW_SIZE, pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.renderer = Renderer()
        self.running = True
        self.mode = "menu"

        self.levels: List[Level] = []
        self.load_errors: List[str] = []
        for info in list_levels():
            try:
                self.levels.append(load_level(info.path))
            except LevelError as error:
                self.load_errors.append(str(error))

        self.level_index = 0
        self.level: Optional[Level] = None
        self.problem: Optional[SokobanProblem] = None
        self.state: Optional[State] = None
        self.history: List[tuple] = []
        self.facing = "D"
        self.moves = 0
        self.pushes = 0

        self.view_mode = "manual"
        self.record: Optional[RunRecord] = None
        self.timeline: List[State] = []
        self.timeline_actions = ""
        self.step_index = 0
        self.playing = False
        self.last_step_time = 0
        self.message = ""
        self.message_color = C["text_dim"]

        self.searching = False
        self.search_thread: Optional[threading.Thread] = None
        self.search_record: Optional[RunRecord] = None
        self.cancel_event = threading.Event()
        self.search_started = 0.0

        self.dead_cache = {}
        self.hover_level = None
        self.menu_buttons: List[Button] = []
        self.algorithm_selector: Optional[Selector] = None
        self.heuristic_selector: Optional[Selector] = None
        self.speed_selector: Optional[Selector] = None
        self.panel_widgets: list = []
        self.deadlock_button: Optional[Button] = None
        self.dead_button: Optional[Button] = None
        self.solve_button: Optional[Button] = None
        self.playback_buttons: List[Button] = []
        self.play_button: Optional[Button] = None

        self.build_menu()
        self.build_panel()
        if start_level:
            for index, level in enumerate(self.levels):
                if level.name == start_level:
                    self.start_level(index)

    # ---------- layout ----------

    def size(self):
        return self.screen.get_size()

    def panel_rect(self):
        w, h = self.size()
        return pygame.Rect(w - config.PANEL_WIDTH, 0, config.PANEL_WIDTH, h)

    def board_rect(self):
        w, h = self.size()
        return pygame.Rect(0, 0, w - config.PANEL_WIDTH, h)

    # Creates one button per level, grouped in three columns by tier.
    def build_menu(self):
        w, h = self.size()
        column_w, gap, button_h, step = 310, 30, 42, 52
        total = 3 * column_w + 2 * gap
        x0 = (w - total) // 2
        self.menu_buttons = []
        number = 0
        for col, tier in enumerate(config.TIERS):
            tier_levels = [(i, lv) for i, lv in enumerate(self.levels) if lv.tier == tier]
            for row, (index, level) in enumerate(tier_levels):
                number = index + 1
                boxes = level.num_boxes
                label = f"{number}.  {boxes} box{'es' if boxes != 1 else ''}  ({level.rows}x{level.cols})"
                rect = (x0 + col * (column_w + gap), 150 + row * step, column_w, button_h)
                button = Button(rect, label, lambda i=index: self.start_level(i))
                button.level_index = index
                self.menu_buttons.append(button)

    # Creates the selectors and buttons of the side panel.
    def build_panel(self):
        panel = self.panel_rect()
        x, width = panel.x + 18, panel.width - 36
        old_algorithm = self.algorithm_selector.index if self.algorithm_selector else 0
        old_heuristic = self.heuristic_selector.index if self.heuristic_selector else 0
        old_speed = self.speed_selector.index if self.speed_selector else 2
        old_deadlock = self.deadlock_button.on if self.deadlock_button else True
        old_dead = self.dead_button.on if self.dead_button else False

        self.algorithm_selector = Selector((x, 112, width, 32), "Algorithm", config.ALGORITHM_NAMES, old_algorithm,
                                           self.on_algorithm_changed)
        self.heuristic_selector = Selector((x, 150, width, 32), "Heuristic", config.HEURISTIC_NAMES, old_heuristic)
        half = (width - 8) // 2
        self.deadlock_button = Button((x, 190, half, 34), "Deadlock: ON" if old_deadlock else "Deadlock: OFF",
                                      self.on_deadlock_toggle, toggle=True, on=old_deadlock)
        self.dead_button = Button((x + half + 8, 190, half, 34), "Dead squares", self.on_dead_toggle,
                                  toggle=True, on=old_dead)
        self.solve_button = Button((x, 234, width, 42), "Solve with AI", self.on_solve_pressed)
        count = 5
        gap = 6
        bw = (width - gap * (count - 1)) // count
        labels = ["|<", "<", "Play", ">", ">|"]
        actions = [self.to_start, self.step_back, self.toggle_play, self.step_forward, self.to_end]
        self.playback_buttons = []
        for i, (label, action) in enumerate(zip(labels, actions)):
            self.playback_buttons.append(Button((x + i * (bw + gap), 512, bw, 36), label, action))
        self.play_button = self.playback_buttons[2]
        self.speed_selector = Selector((x, 556, width, 30), "Speed", SPEED_LABELS, old_speed)
        self.on_algorithm_changed()

    # ---------- level handling ----------

    def start_level(self, index: int):
        if not (0 <= index < len(self.levels)):
            return
        self.cancel_search()
        self.level_index = index
        self.level = self.levels[index]
        self.problem = SokobanProblem(self.level)
        self.record = None
        self.timeline = []
        self.timeline_actions = ""
        self.message = ""
        self.mode = "play"
        self.reset_board()
        if self.dead_button.on:
            self.ensure_dead_squares()

    # Puts the board back to the start and returns to manual view.
    def reset_board(self):
        self.state = self.problem.initial_state
        self.history = []
        self.facing = "D"
        self.moves = 0
        self.pushes = 0
        self.view_mode = "manual"
        self.playing = False
        self.step_index = 0

    def change_level(self, delta: int):
        if self.mode == "play":
            self.start_level((self.level_index + delta) % len(self.levels))

    # ---------- manual play ----------

    def try_move(self, action: str):
        if self.searching or self.mode != "play":
            return
        if self.view_mode == "ai":
            self.set_message("Press R to leave the replay and play manually.", C["warn"])
            return
        if action not in self.problem.get_actions(self.state):
            return
        pushed = self.problem.is_push(self.state, action)
        self.history.append((self.state, self.facing, self.moves, self.pushes))
        self.state = self.problem.result(self.state, action)
        self.facing = action
        self.moves += 1
        self.pushes += 1 if pushed else 0
        self.message = ""

    def undo(self):
        if self.view_mode == "manual" and self.history:
            self.state, self.facing, self.moves, self.pushes = self.history.pop()

    # ---------- AI search ----------

    def current_algorithm(self) -> str:
        return self.algorithm_selector.value

    def uses_heuristic(self) -> bool:
        return self.current_algorithm() in config.INFORMED

    def on_algorithm_changed(self):
        if self.heuristic_selector:
            self.heuristic_selector.enabled = self.uses_heuristic()

    def on_deadlock_toggle(self):
        self.deadlock_button.label = "Deadlock: ON" if self.deadlock_button.on else "Deadlock: OFF"

    def on_dead_toggle(self):
        if self.dead_button.on:
            self.ensure_dead_squares()

    # Computes the dead squares for the current level once, shows a message if that part is not written yet.
    def ensure_dead_squares(self):
        if self.problem is None or self.level.name in self.dead_cache:
            return
        try:
            self.dead_cache[self.level.name] = frozenset(deadlock_module.compute_dead_squares(self.problem))
        except NotImplementedError:
            self.dead_button.on = False
            self.set_message("Dead-square detection is not implemented yet.", C["warn"])
        except Exception as error:
            self.dead_button.on = False
            self.set_message(f"Dead squares failed: {error}", C["bad"])

    def on_solve_pressed(self):
        if self.searching:
            self.cancel_search()
        else:
            self.start_search()

    def start_search(self):
        if self.mode != "play" or self.searching:
            return
        self.reset_board()
        self.record = None
        self.timeline = []
        self.cancel_event = threading.Event()
        self.search_record = None
        self.searching = True
        self.search_started = time.time()
        self.set_message("Searching...", C["accent"])
        heuristic = self.heuristic_selector.value if self.uses_heuristic() else config.NO_HEURISTIC
        self.search_thread = threading.Thread(
            target=self.search_worker,
            args=(self.level.name, self.current_algorithm(), heuristic, self.deadlock_button.on, self.cancel_event),
            daemon=True,
        )
        self.search_thread.start()

    # Runs in a background thread so the window stays responsive.
    def search_worker(self, level_name, algorithm, heuristic, use_deadlock, cancel_event):
        try:
            record = run_search(level_name, algorithm, heuristic, use_deadlock, cancel_event=cancel_event)
        except Exception as error:
            record = RunRecord(level=level_name, algorithm=algorithm, status=config.STATUS_ERROR, note=repr(error))
        self.search_record = record

    def cancel_search(self):
        if self.searching:
            self.cancel_event.set()

    # Called every frame, picks up the finished search and prepares the replay.
    def poll_search(self):
        if not self.searching or self.search_thread is None or self.search_thread.is_alive():
            return
        self.searching = False
        record = self.search_record
        self.record = record
        if record is None:
            self.set_message("The search ended without a result.", C["bad"])
        elif record.solved:
            self.timeline = self.problem.replay(record.actions)
            self.timeline_actions = record.actions
            self.view_mode = "ai"
            self.step_index = 0
            self.playing = True
            self.last_step_time = pygame.time.get_ticks()
            self.set_message(f"Solved by {record.algorithm}, replaying the solution.", C["good"])
        elif record.status == config.STATUS_NOT_IMPLEMENTED:
            self.set_message(record.note or "This part is not implemented yet.", C["warn"])
        elif record.status == config.STATUS_CANCELLED:
            self.set_message("Search cancelled.", C["warn"])
        else:
            self.set_message(f"No solution: {record.status}. {record.note}".strip(), C["bad"])

    # ---------- replay controls ----------

    def has_timeline(self) -> bool:
        return bool(self.timeline)

    def enter_ai_view(self):
        if self.has_timeline():
            self.view_mode = "ai"

    def to_start(self):
        if self.has_timeline():
            self.enter_ai_view()
            self.step_index = 0
            self.playing = False

    def to_end(self):
        if self.has_timeline():
            self.enter_ai_view()
            self.step_index = len(self.timeline) - 1
            self.playing = False

    def step_forward(self):
        if self.has_timeline():
            self.enter_ai_view()
            self.step_index = min(self.step_index + 1, len(self.timeline) - 1)
            self.playing = False

    def step_back(self):
        if self.has_timeline():
            self.enter_ai_view()
            self.step_index = max(self.step_index - 1, 0)
            self.playing = False

    def toggle_play(self):
        if not self.has_timeline():
            return
        self.enter_ai_view()
        if self.step_index >= len(self.timeline) - 1:
            self.step_index = 0
        self.playing = not self.playing
        self.last_step_time = pygame.time.get_ticks()

    def set_message(self, text, color=None):
        self.message = text
        self.message_color = color or C["text_dim"]

    # State and facing direction that should be drawn right now.
    def displayed_state(self):
        if self.view_mode == "ai" and self.timeline:
            facing = self.timeline_actions[self.step_index - 1] if self.step_index > 0 else "D"
            return self.timeline[self.step_index], facing
        return self.state, self.facing

    def is_complete(self) -> bool:
        state, _ = self.displayed_state()
        if self.view_mode == "ai":
            return bool(self.timeline) and self.step_index == len(self.timeline) - 1 and self.problem.is_goal(state)
        return self.problem.is_goal(state)

    # ---------- events and updates ----------

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            w, h = max(event.w, 940), max(event.h, 700)
            self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
            self.build_menu()
            self.build_panel()
        elif self.mode == "menu":
            self.handle_menu_event(event)
        else:
            self.handle_play_event(event)

    def handle_menu_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.running = False
        elif event.type == pygame.MOUSEMOTION:
            self.hover_level = None
            for button in self.menu_buttons:
                if button.rect.collidepoint(event.pos):
                    self.hover_level = button.level_index
        else:
            for button in self.menu_buttons:
                if button.handle_event(event):
                    return

    def handle_play_event(self, event):
        if event.type == pygame.KEYDOWN:
            key = event.key
            if key in KEY_MOVES:
                self.try_move(KEY_MOVES[key])
            elif key == pygame.K_r:
                self.cancel_search()
                self.reset_board()
            elif key in (pygame.K_u, pygame.K_BACKSPACE):
                self.undo()
            elif key == pygame.K_n:
                self.change_level(1)
            elif key == pygame.K_p:
                self.change_level(-1)
            elif key == pygame.K_SPACE:
                self.toggle_play()
            elif key == pygame.K_RETURN:
                self.on_solve_pressed()
            elif key == pygame.K_h:
                self.dead_button.on = not self.dead_button.on
                self.on_dead_toggle()
            elif key == pygame.K_PERIOD:
                self.step_forward()
            elif key == pygame.K_COMMA:
                self.step_back()
            elif key == pygame.K_ESCAPE:
                if self.searching:
                    self.cancel_search()
                else:
                    self.mode = "menu"
            return
        widgets = [self.algorithm_selector, self.heuristic_selector, self.deadlock_button, self.dead_button,
                   self.solve_button, self.speed_selector] + self.playback_buttons
        for widget in widgets:
            if widget.handle_event(event):
                return

    def update(self):
        self.poll_search()
        if self.mode == "play" and self.playing and self.has_timeline():
            interval = 1000.0 / SPEED_VALUES[self.speed_selector.index]
            now = pygame.time.get_ticks()
            if now - self.last_step_time >= interval:
                self.last_step_time = now
                if self.step_index < len(self.timeline) - 1:
                    self.step_index += 1
                if self.step_index >= len(self.timeline) - 1:
                    self.playing = False

    # ---------- drawing ----------

    def draw(self):
        self.screen.fill(C["bg"])
        if self.mode == "menu":
            self.draw_menu()
        else:
            self.draw_play()
        pygame.display.flip()

    def draw_menu(self):
        w, h = self.size()
        mouse = pygame.mouse.get_pos()
        draw_text(self.screen, "Sokoban AI Solver", (w // 2, 56), 64, C["text"], "center")
        draw_text(self.screen, "Pick a level to play it yourself or let a search algorithm solve it",
                  (w // 2, 100), 26, C["text_dim"], "center")
        column_w, gap = 310, 30
        x0 = (w - (3 * column_w + 2 * gap)) // 2
        tier_colors = {"easy": C["good"], "medium": C["warn"], "hard": C["bad"]}
        for col, tier in enumerate(config.TIERS):
            draw_text(self.screen, tier.upper(), (x0 + col * (column_w + gap) + column_w // 2, 130), 30,
                      tier_colors[tier], "center")
        for button in self.menu_buttons:
            button.draw(self.screen, mouse)
        preview_h = max(120, h - 470)
        preview = pygame.Rect(0, 0, 420, preview_h)
        preview.midtop = (w // 2, 430)
        if self.hover_level is not None:
            self.renderer.draw_preview(self.screen, preview, self.levels[self.hover_level])
        else:
            pygame.draw.rect(self.screen, C["panel"], preview, border_radius=10)
            draw_text(self.screen, "Hover over a level to preview it", preview.center, 24, C["text_dim"], "center")
        draw_text(self.screen, "Click a level to start   |   Esc to quit", (w // 2, h - 22), 22, C["text_dim"], "center")
        if self.load_errors:
            draw_text(self.screen, f"{len(self.load_errors)} level file(s) could not be loaded", (20, h - 22), 20, C["bad"])

    def draw_play(self):
        board = self.board_rect()
        state, facing = self.displayed_state()
        dead = self.dead_cache.get(self.level.name) if self.dead_button.on else None
        self.renderer.draw_board(self.screen, board, self.level, state, dead, facing)
        if self.is_complete() and not self.searching:
            if self.view_mode == "ai" and self.record is not None:
                self.renderer.draw_banner(self.screen, board, "Solution finished",
                                          f"{self.record.algorithm}: {self.record.solution_moves} moves, "
                                          f"{self.record.solution_pushes} pushes")
            else:
                self.renderer.draw_banner(self.screen, board, "Level complete!",
                                          f"{self.moves} moves, {self.pushes} pushes  -  press N for the next level")
        self.draw_panel()

    def draw_panel(self):
        panel = self.panel_rect()
        mouse = pygame.mouse.get_pos()
        pygame.draw.rect(self.screen, C["panel"], panel)
        pygame.draw.line(self.screen, C["panel_line"], panel.topleft, panel.bottomleft, 2)
        x = panel.x + 18
        draw_text(self.screen, f"Level {self.level_index + 1}  -  {self.level.tier.capitalize()}", (x, 16), 36)
        draw_text(self.screen, f"{self.level.num_boxes} box(es)  |  {self.level.rows}x{self.level.cols} grid",
                  (x, 52), 22, C["text_dim"])
        if self.view_mode == "manual":
            draw_text(self.screen, f"Moves {self.moves}    Pushes {self.pushes}", (x, 80), 24)
        else:
            draw_text(self.screen, f"Replay step {self.step_index} / {max(len(self.timeline) - 1, 0)}", (x, 80), 24,
                      C["accent"])

        self.solve_button.label = "Cancel search" if self.searching else "Solve with AI"
        for widget in (self.algorithm_selector, self.heuristic_selector, self.deadlock_button, self.dead_button,
                       self.solve_button):
            widget.draw(self.screen, mouse)

        self.draw_stats(x, 288)

        self.play_button.label = "Pause" if self.playing else "Play"
        for button in self.playback_buttons:
            button.enabled = self.has_timeline()
            button.draw(self.screen, mouse)
        self.speed_selector.enabled = self.has_timeline()
        self.speed_selector.draw(self.screen, mouse)
        bar = pygame.Rect(x, 598, panel.width - 36, 8)
        pygame.draw.rect(self.screen, C["button_off"], bar, border_radius=4)
        if self.has_timeline() and len(self.timeline) > 1:
            fill = bar.copy()
            fill.width = int(bar.width * self.step_index / (len(self.timeline) - 1))
            pygame.draw.rect(self.screen, C["accent"], fill, border_radius=4)

        if self.message:
            self.draw_wrapped(self.message, x, 616, panel.width - 36, 20, self.message_color)
        hints = ["Arrows/WASD move  R reset  U undo  N/P level",
                 "Space play  ,/. step  Enter solve  H dead  Esc menu"]
        y = panel.bottom - 24 - 20 * (len(hints) - 1)
        for line in hints:
            draw_text(self.screen, line, (x, y), 18, C["text_dim"])
            y += 20

    # Lines of statistics for the last search.
    def draw_stats(self, x, y):
        if self.searching:
            lines = [("Status", f"searching... {time.time() - self.search_started:.1f}s", C["accent"])]
        elif self.record is None:
            lines = [("Status", "no search run yet", C["text_dim"])]
        else:
            r = self.record
            color = C["good"] if r.solved else C["bad"]
            lines = [("Status", r.status, color)]
            if r.nodes_expanded is not None:
                lines.append(("Nodes expanded", f"{r.nodes_expanded:,}", C["text"]))
            if r.nodes_generated:
                lines.append(("Nodes generated", f"{r.nodes_generated:,}", C["text"]))
            if r.max_frontier:
                lines.append(("Max frontier", f"{r.max_frontier:,}", C["text"]))
            if r.runtime_s is not None:
                lines.append(("Runtime", f"{r.runtime_s:.3f} s", C["text"]))
            if r.memory_peak_kb is not None:
                lines.append(("Peak memory", f"{r.memory_peak_kb / 1024:.2f} MB", C["text"]))
            if r.solved:
                lines.append(("Solution", f"{r.solution_moves} moves, {r.solution_pushes} pushes", C["text"]))
                lines.append(("Path cost", f"{r.solution_cost}", C["text"]))
        draw_text(self.screen, "Last search", (x, y - 4), 24, C["accent"])
        y += 22
        for label, value, color in lines:
            draw_text(self.screen, label, (x, y), 22, C["text_dim"])
            draw_text(self.screen, value, (x + 150, y), 22, color)
            y += 22

    # Draws text that is wrapped to a maximum pixel width.
    def draw_wrapped(self, text, x, y, width, line_height, color):
        from gui.widgets import get_font

        words, line = text.split(), ""
        font = get_font(20)
        for word in words:
            trial = f"{line} {word}".strip()
            if font.size(trial)[0] > width and line:
                draw_text(self.screen, line, (x, y), 20, color)
                y += line_height
                line = word
            else:
                line = trial
        if line:
            draw_text(self.screen, line, (x, y), 20, color)

    # ---------- main loop ----------

    def run(self):
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)
            self.update()
            self.draw()
            self.clock.tick(config.FPS)
        self.cancel_search()
        pygame.quit()
