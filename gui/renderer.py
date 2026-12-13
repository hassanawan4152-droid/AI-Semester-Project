import pygame

import config
from gui.widgets import draw_text

C = config.COLORS


# Draws boards and nothing else, it never changes the game state.
class Renderer:
    # Works out the tile size and the top-left corner so the level is centred inside the given rectangle.
    @staticmethod
    def layout(rect, level):
        tile = max(8, min(config.MAX_TILE, (rect.width - 36) // level.cols, (rect.height - 36) // level.rows))
        width, height = tile * level.cols, tile * level.rows
        origin = (rect.x + (rect.width - width) // 2, rect.y + (rect.height - height) // 2)
        return tile, origin

    # Draws one wall tile as two rows of bricks with a light top edge.
    def _wall(self, surface, rect):
        pygame.draw.rect(surface, C["wall_dark"], rect)
        block = rect.inflate(-2, -2)
        pygame.draw.rect(surface, C["wall"], block, border_radius=max(2, rect.width // 10))
        pygame.draw.line(surface, C["wall_light"], (block.x + 3, block.y + 1), (block.right - 4, block.y + 1), 2)
        mortar = max(1, rect.width // 24)
        pygame.draw.line(surface, C["wall_dark"], (block.x, rect.centery), (block.right - 1, rect.centery), mortar)
        pygame.draw.line(surface, C["wall_dark"], (rect.centerx, block.y), (rect.centerx, rect.centery), mortar)
        quarter = rect.x + rect.width // 4
        pygame.draw.line(surface, C["wall_dark"], (quarter, rect.centery), (quarter, block.bottom - 1), mortar)

    # Draws a goal marker as a ring with a dot.
    def _goal(self, surface, rect):
        pygame.draw.circle(surface, C["goal"], rect.center, max(3, rect.width // 4), max(2, rect.width // 18))
        pygame.draw.circle(surface, C["goal"], rect.center, max(2, rect.width // 11))

    # Draws a wooden crate, green with a tick when it already sits on a goal.
    def _box(self, surface, rect, done):
        main = C["box_done"] if done else C["box"]
        dark = C["box_done_dark"] if done else C["box_dark"]
        light = (148, 232, 184) if done else C["box_light"]
        radius = max(2, rect.width // 10)
        outer = rect.inflate(-max(2, rect.width // 8), -max(2, rect.width // 8))
        pygame.draw.rect(surface, (20, 24, 36), outer.move(0, max(2, rect.width // 18)), border_radius=radius)
        pygame.draw.rect(surface, dark, outer, border_radius=radius)
        frame = outer.inflate(-4, -4)
        pygame.draw.rect(surface, main, frame, border_radius=radius)
        face = frame.inflate(-frame.width // 4, -frame.height // 4)
        width = max(2, rect.width // 14)
        pygame.draw.rect(surface, dark, face, max(1, width // 2))
        if done:
            points = [(face.x + face.width * 0.2, face.centery), (face.x + face.width * 0.43, face.y + face.height * 0.72),
                      (face.x + face.width * 0.82, face.y + face.height * 0.28)]
            pygame.draw.lines(surface, (255, 255, 255), False, points, width + 1)
        else:
            pygame.draw.line(surface, dark, face.bottomleft, face.topright, width)
        pygame.draw.line(surface, light, (frame.x + radius, frame.y + 1), (frame.right - radius, frame.y + 1), 2)

    # Draws the worker: round face, yellow hard hat and eyes that look in the last move direction.
    def _player(self, surface, rect, facing):
        cx, cy = rect.center
        radius = max(3, int(rect.width * 0.34))
        pygame.draw.circle(surface, (20, 24, 36), (cx, cy + max(2, radius // 6)), radius)
        pygame.draw.circle(surface, C["player"], (cx, cy), radius)
        pygame.draw.circle(surface, C["goal"], (cx, cy - radius // 5), int(radius * 0.82),
                           draw_top_left=True, draw_top_right=True)
        brim = pygame.Rect(0, 0, int(radius * 2.05), max(2, radius // 5))
        brim.center = (cx, cy - radius // 5)
        pygame.draw.rect(surface, C["goal"], brim, border_radius=brim.height // 2)
        dr, dc = config.DIRECTIONS.get(facing, (1, 0))
        eye = max(2, radius // 5)
        for side in (-1, 1):
            ex = cx + side * radius // 3 + dc * radius // 5
            ey = cy + radius // 4 + dr * radius // 6
            pygame.draw.circle(surface, (255, 255, 255), (ex, ey), eye + 1)
            pygame.draw.circle(surface, (20, 24, 40), (ex + dc, ey + dr), max(1, eye - 1))

    # Draws a full board: floor, walls, goals, boxes, player and optional dead-square overlay.
    def draw_board(self, surface, rect, level, state, dead_squares=None, facing="D"):
        tile, (ox, oy) = self.layout(rect, level)
        dead_layer = None
        if dead_squares:
            dead_layer = pygame.Surface((tile, tile), pygame.SRCALPHA)
            dead_layer.fill((*C["dead"], 110))
        for r in range(level.rows):
            for c in range(level.cols):
                pos = (r, c)
                tile_rect = pygame.Rect(ox + c * tile, oy + r * tile, tile, tile)
                if pos in level.walls:
                    self._wall(surface, tile_rect)
                elif pos in level.floor:
                    pygame.draw.rect(surface, C["floor_a"] if (r + c) % 2 == 0 else C["floor_b"], tile_rect)
                    if dead_layer is not None and pos in dead_squares:
                        surface.blit(dead_layer, tile_rect.topleft)
                    if pos in level.goals:
                        self._goal(surface, tile_rect)
        for pos in state.boxes:
            tile_rect = pygame.Rect(ox + pos[1] * tile, oy + pos[0] * tile, tile, tile)
            self._box(surface, tile_rect, pos in level.goals)
        player_rect = pygame.Rect(ox + state.player[1] * tile, oy + state.player[0] * tile, tile, tile)
        self._player(surface, player_rect, facing)

    # Tiny flat drawing of a level for the menu cards.
    def draw_preview(self, surface, rect, level):
        tile = max(2, min(rect.width // level.cols, rect.height // level.rows))
        ox = rect.centerx - tile * level.cols // 2
        oy = rect.centery - tile * level.rows // 2

        def cell(pos):
            return pygame.Rect(ox + pos[1] * tile, oy + pos[0] * tile, tile, tile)

        for pos in level.floor:
            pygame.draw.rect(surface, C["floor_a"], cell(pos))
        for pos in level.walls:
            pygame.draw.rect(surface, C["wall"], cell(pos))
        for pos in level.goals:
            pygame.draw.circle(surface, C["goal"], cell(pos).center, max(1, tile // 3))
        for pos in level.boxes:
            pygame.draw.rect(surface, C["box_done" if pos in level.goals else "box"], cell(pos).inflate(-1, -1))
        pygame.draw.circle(surface, C["player"], cell(level.player).center, max(2, tile // 2))

    # Message strip at the bottom of the board area, the board itself stays visible.
    def draw_banner(self, surface, rect, title, subtitle=""):
        strip = pygame.Rect(0, 0, min(rect.width - 40, 640), 92)
        strip.midbottom = (rect.centerx, rect.bottom - 18)
        shade = pygame.Surface(strip.size, pygame.SRCALPHA)
        pygame.draw.rect(shade, (14, 16, 26, 225), shade.get_rect(), border_radius=14)
        surface.blit(shade, strip.topleft)
        pygame.draw.rect(surface, C["good"], strip, 2, border_radius=14)
        draw_text(surface, title, (strip.centerx, strip.y + 30), 30, C["good"], "center", bold=True)
        if subtitle:
            draw_text(surface, subtitle, (strip.centerx, strip.y + 66), 16, C["text"], "center")
