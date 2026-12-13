import threading
import time
from typing import List, Optional

import pygame

import config
import deadlock as deadlock_module
from gui import window_controls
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
        pygame.display.set_caption(config.WINDOW_TITLE)
        # Never open a window that is bigger than the screen, so the title bar stays reachable.
        desk_w, desk_h = pygame.display.get_desktop_sizes()[0]
        start_size = (max(config.MIN_SIZE[0], min(config.WINDOW_SIZE[0], desk_w - 40)),
                      max(config.MIN_SIZE[1], min(config.WINDOW_SIZE[1], desk_h - 90)))
        self.screen = pygame.display.set_mode(start_size, pygame.RESIZABLE)
        window_controls.set_minimum_size(config.MIN_SIZE)
        self.maximized = False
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

        self.build_header()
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
        top = config.HEADER_HEIGHT
        return pygame.Rect(w - config.PANEL_WIDTH, top, config.PANEL_WIDTH, h - top)

    def board_rect(self):
        w, h = self.size()
        top = config.HEADER_HEIGHT
        return pygame.Rect(16, top + 16, w - config.PANEL_WIDTH - 32, h - top - 100)

    # Window buttons (minimize, maximize, close) and the back button in the top bar.
    def build_header(self):
        w, _ = self.size()
        height = config.HEADER_HEIGHT
        self.minimize_rect = pygame.Rect(w - 156, 0, 52, height)
        self.maximize_rect = pygame.Rect(w - 104, 0, 52, height)
        self.close_rect = pygame.Rect(w - 52, 0, 52, height)
        self.back_button = Button((w - 280, 10, 108, 32), "All levels", self.show_menu)

    def show_menu(self):
        self.cancel_search()
        self.playing = False
        self.mode = "menu"

    def toggle_maximize(self):
        maximize = not window_controls.is_maximized(self.maximized)
        window_controls.set_maximized(maximize)
        self.maximized = maximize

    def relayout(self):
        self.screen = pygame.display.get_surface()
        self.build_header()
        self.build_menu()
        self.build_panel()

    # Creates one card per level, grouped in three columns by tier.
    def build_menu(self):
        w, h = self.size()
        gap, spacing = 20, 8
        column_w = min(350, (w - 48 - 2 * gap) // 3)
        x0 = (w - 3 * column_w - 2 * gap) // 2
        top = config.HEADER_HEIGHT + 126
        grouped = [[(i, lv) for i, lv in enumerate(self.levels) if lv.tier == tier] for tier in config.TIERS]
        rows = max([len(group) for group in grouped] + [1])
        card_h = max(40, min(100, (h - 36 - top - spacing * (rows - 1)) // rows))
        self.menu_columns = [(x0 + col * (column_w + gap), column_w) for col in range(3)]
        self.menu_buttons = []
        for (x, width), group in zip(self.menu_columns, grouped):
            for row, (index, level) in enumerate(group):
                rect = (x, top + row * (card_h + spacing), width, card_h)
                button = Button(rect, f"Level {index + 1}", lambda i=index: self.start_level(i))
                button.level_index = index
                self.menu_buttons.append(button)

    # Creates the selectors and buttons of the side panel and the buttons under the board.
    def build_panel(self):
        panel = self.panel_rect()
        x, y, width = panel.x + 18, panel.y, panel.width - 36
        old_algorithm = self.algorithm_selector.index if self.algorithm_selector else 0
        old_heuristic = self.heuristic_selector.index if self.heuristic_selector else 0
        old_speed = self.speed_selector.index if self.speed_selector else 2
        old_deadlock = self.deadlock_button.on if self.deadlock_button else True
        old_dead = self.dead_button.on if self.dead_button else False

        self.algorithm_selector = Selector((x, y + 82, width, 30), "Algorithm", config.ALGORITHM_NAMES,
                                           old_algorithm, self.on_algorithm_changed)
        self.heuristic_selector = Selector((x, y + 118, width, 30), "Heuristic", config.HEURISTIC_NAMES,
                                           old_heuristic)
        half = (width - 8) // 2
        self.deadlock_button = Button((x, y + 156, half, 32), "Deadlock: ON" if old_deadlock else "Deadlock: OFF",
                                      self.on_deadlock_toggle, toggle=True, on=old_deadlock)
        self.dead_button = Button((x + half + 8, y + 156, half, 32), "Dead squares", self.on_dead_toggle,
                                  toggle=True, on=old_dead)
        self.solve_button = Button((x, y + 196, width, 40), "Solve with AI", self.on_solve_pressed, primary=True)
        gap = 6
        bw = (width - gap * 4) // 5
        labels = ["|<", "<", "Play", ">", ">|"]
        actions = [self.to_start, self.step_back, self.toggle_play, self.step_forward, self.to_end]
        self.playback_buttons = [Button((x + i * (bw + gap), y + 246, bw, 34), label, action)
                                 for i, (label, action) in enumerate(zip(labels, actions))]
        self.play_button = self.playback_buttons[2]
        self.speed_selector = Selector((x, y + 288, width, 28), "Speed", SPEED_LABELS, old_speed)

        board = self.board_rect()
        tools = [("Undo", self.undo), ("Restart", self.restart), ("Previous level", lambda: self.change_level(-1)),
                 ("Next level", lambda: self.change_level(1))]
        left = board.centerx - (4 * 128 + 3 * 10) // 2
        self.board_buttons = [Button((left + i * 138, board.bottom + 12, 128, 36), label, action)
                              for i, (label, action) in enumerate(tools)]
        self.on_algorithm_changed()

    def restart(self):
        self.cancel_search()
        self.reset_board()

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
        elif event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED,
                            pygame.WINDOWMAXIMIZED, pygame.WINDOWRESTORED):
            if event.type == pygame.WINDOWMAXIMIZED:
                self.maximized = True
            elif event.type == pygame.WINDOWRESTORED:
                self.maximized = False
            self.relayout()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_maximize()
        elif self.handle_header_event(event):
            return
        elif self.mode == "menu":
            self.handle_menu_event(event)
        else:
            self.handle_play_event(event)

    def handle_header_event(self, event) -> bool:
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return False
        if self.minimize_rect.collidepoint(event.pos):
            window_controls.minimize()
        elif self.maximize_rect.collidepoint(event.pos):
            self.toggle_maximize()
        elif self.close_rect.collidepoint(event.pos):
            self.running = False
        elif self.mode == "play" and self.back_button.handle_event(event):
            pass
        else:
            return False
        return True

    def handle_menu_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.running = False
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
                self.restart()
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
                   self.solve_button, self.speed_selector] + self.playback_buttons + self.board_buttons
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
        self.draw_header()
        pygame.display.flip()

    def draw_header(self):
        w, _ = self.size()
        height = config.HEADER_HEIGHT
        mouse = pygame.mouse.get_pos()
        pygame.draw.rect(self.screen, C["header"], (0, 0, w, height))
        pygame.draw.line(self.screen, C["panel_line"], (0, height - 1), (w, height - 1))
        self.renderer._box(self.screen, pygame.Rect(12, 9, 34, 34), False)
        draw_text(self.screen, config.WINDOW_TITLE, (54, height // 2), 20, C["text"], "midleft", bold=True)
        if self.mode == "play":
            self.back_button.draw(self.screen, mouse)
        for rect in (self.minimize_rect, self.maximize_rect, self.close_rect):
            if rect.collidepoint(mouse):
                pygame.draw.rect(self.screen, C["close_hover" if rect == self.close_rect else "button_hover"], rect)
        ink = C["text"]
        x, y = self.minimize_rect.center
        pygame.draw.line(self.screen, ink, (x - 7, y), (x + 7, y), 2)
        x, y = self.maximize_rect.center
        if window_controls.is_maximized(self.maximized):
            pygame.draw.lines(self.screen, ink, False, [(x - 3, y - 4), (x - 3, y - 7), (x + 7, y - 7),
                                                        (x + 7, y + 3), (x + 4, y + 3)], 2)
            pygame.draw.rect(self.screen, ink, (x - 7, y - 3, 11, 11), 2, border_radius=2)
        else:
            pygame.draw.rect(self.screen, ink, (x - 7, y - 7, 14, 14), 2, border_radius=2)
        x, y = self.close_rect.center
        pygame.draw.line(self.screen, ink, (x - 6, y - 6), (x + 6, y + 6), 2)
        pygame.draw.line(self.screen, ink, (x - 6, y + 6), (x + 6, y - 6), 2)

    def draw_menu(self):
        w, h = self.size()
        top = config.HEADER_HEIGHT
        mouse = pygame.mouse.get_pos()
        draw_text(self.screen, "Choose a warehouse", (w // 2, top + 34), 32, C["text"], "center", bold=True)
        draw_text(self.screen, "Push the crates yourself or let a search algorithm solve it",
                  (w // 2, top + 68), 16, C["text_dim"], "center")
        tier_colors = {"easy": C["good"], "medium": C["warn"], "hard": C["bad"]}
        for (x, width), tier in zip(self.menu_columns, config.TIERS):
            draw_text(self.screen, tier.capitalize(), (x, top + 102), 18, tier_colors[tier], "midleft", bold=True)
            pygame.draw.rect(self.screen, tier_colors[tier], (x, top + 117, width, 3), border_radius=2)
        for button in self.menu_buttons:
            self.draw_card(button, mouse)
        draw_text(self.screen, "Click a level to start.  F11 maximizes, Esc quits.", (w // 2, h - 18), 14,
                  C["text_dim"], "center")
        if self.load_errors or not self.levels:
            text = f"{len(self.load_errors)} level file(s) could not be loaded" if self.load_errors \
                else f"No level files found in {config.LEVELS_DIR}"
            draw_text(self.screen, text, (w // 2, h - 42), 15, C["bad"], "center")

    def draw_card(self, button, mouse):
        level = self.levels[button.level_index]
        rect = button.rect
        hover = rect.collidepoint(mouse)
        pygame.draw.rect(self.screen, C["button_hover" if hover else "panel"], rect, border_radius=12)
        pygame.draw.rect(self.screen, C["accent" if hover else "panel_line"], rect, 2 if hover else 1,
                         border_radius=12)
        thumb = pygame.Rect(rect.x + 8, rect.y + 6, min(110, rect.width // 3), rect.height - 12)
        self.renderer.draw_preview(self.screen, thumb, level)
        x = thumb.right + 14
        draw_text(self.screen, button.label, (x, rect.centery - 11), 18, C["text"], "midleft", bold=True)
        boxes = level.num_boxes
        draw_text(self.screen, f"{boxes} box{'es' if boxes != 1 else ''}, {level.rows}x{level.cols}",
                  (x, rect.centery + 13), 14, C["text_dim"], "midleft")

    def draw_play(self):
        board = self.board_rect()
        state, facing = self.displayed_state()
        dead = self.dead_cache.get(self.level.name) if self.dead_button.on else None
        pygame.draw.rect(self.screen, C["header"], board, border_radius=16)
        self.renderer.draw_board(self.screen, board, self.level, state, dead, facing)
        if self.is_complete() and not self.searching:
            if self.view_mode == "ai" and self.record is not None:
                self.renderer.draw_banner(self.screen, board, "Solution finished",
                                          f"{self.record.algorithm}: {self.record.solution_moves} moves, "
                                          f"{self.record.solution_pushes} pushes")
            else:
                self.renderer.draw_banner(self.screen, board, "Level complete!",
                                          f"{self.moves} moves, {self.pushes} pushes. Press N for the next level.")
        mouse = pygame.mouse.get_pos()
        self.board_buttons[0].enabled = self.view_mode == "manual" and bool(self.history)
        for button in self.board_buttons:
            button.draw(self.screen, mouse)
        draw_text(self.screen, "Arrows/WASD move, U undo, R restart, N/P level, Space play, Enter solve, H dead squares",
                  (board.centerx, board.bottom + 66), 12, C["text_dim"], "center")
        self.draw_panel()

    def draw_panel(self):
        panel = self.panel_rect()
        mouse = pygame.mouse.get_pos()
        pygame.draw.rect(self.screen, C["panel"], panel)
        pygame.draw.line(self.screen, C["panel_line"], panel.topleft, panel.bottomleft, 2)
        x, y = panel.x + 18, panel.y
        draw_text(self.screen, f"Level {self.level_index + 1}", (x, y + 8), 24, bold=True)
        draw_text(self.screen, f"{self.level.tier.capitalize()}, {self.level.num_boxes} box(es), "
                  f"{self.level.rows}x{self.level.cols}", (panel.right - 18, y + 26), 14, C["text_dim"], "midright")
        if self.view_mode == "manual":
            draw_text(self.screen, f"Moves {self.moves}     Pushes {self.pushes}", (x, y + 48), 17, C["accent"],
                      bold=True)
        else:
            draw_text(self.screen, f"Replay step {self.step_index} / {max(len(self.timeline) - 1, 0)}", (x, y + 48),
                      17, C["accent"], bold=True)

        self.solve_button.label = "Cancel search" if self.searching else "Solve with AI"
        self.play_button.label = "Pause" if self.playing else "Play"
        for button in self.playback_buttons:
            button.enabled = self.has_timeline()
        self.speed_selector.enabled = self.has_timeline()
        for widget in [self.algorithm_selector, self.heuristic_selector, self.deadlock_button, self.dead_button,
                       self.solve_button, self.speed_selector] + self.playback_buttons:
            widget.draw(self.screen, mouse)

        bar = pygame.Rect(x, y + 323, panel.width - 36, 6)
        pygame.draw.rect(self.screen, C["button_off"], bar, border_radius=3)
        if self.has_timeline() and len(self.timeline) > 1:
            fill = bar.copy()
            fill.width = int(bar.width * self.step_index / (len(self.timeline) - 1))
            pygame.draw.rect(self.screen, C["accent"], fill, border_radius=3)

        pygame.draw.rect(self.screen, C["bg"], (x - 6, y + 338, panel.width - 24, 180), border_radius=12)
        self.draw_stats(x + 6, y + 346)
        if self.message:
            self.draw_wrapped(self.message, x, y + 524, panel.width - 36, 18, self.message_color)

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
        draw_text(self.screen, "Last search", (x, y - 2), 15, C["text"], bold=True)
        y += 20
        for label, value, color in lines:
            draw_text(self.screen, label, (x, y), 14, C["text_dim"])
            draw_text(self.screen, value, (x + 130, y), 14, color)
            y += 18

    # Draws text that is wrapped to a maximum pixel width.
    def draw_wrapped(self, text, x, y, width, line_height, color):
        from gui.widgets import get_font

        words, line = text.split(), ""
        font = get_font(14)
        for word in words:
            trial = f"{line} {word}".strip()
            if font.size(trial)[0] > width and line:
                draw_text(self.screen, line, (x, y), 14, color)
                y += line_height
                line = word
            else:
                line = trial
        if line:
            draw_text(self.screen, line, (x, y), 14, color)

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
