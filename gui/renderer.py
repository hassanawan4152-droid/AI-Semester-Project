import pygame

import config
from gui.widgets import draw_text

C = config.COLORS


# Draws boards and nothing else, it never changes the game state.
class Renderer:
    # Works out the tile size and the top-left corner so the level is centred inside the given rectangle.
    @staticmethod
    def layout(rect, level):
        tile = max(8, min(config.MAX_TILE, (rect.width - 40) // level.cols, (rect.height - 40) // level.rows))
        width, height = tile * level.cols, tile * level.rows
        origin = (rect.x + (rect.width - width) // 2, rect.y + (rect.height - height) // 2)
        return tile, origin

    # Draws one wall tile with a light top edge and a dark bottom edge.
    def _wall(self, surface, rect):
        pygame.draw.rect(surface, C["wall"], rect)
        edge = max(2, rect.width // 10)
        pygame.draw.rect(surface, C["wall_light"], (rect.x, rect.y, rect.width, edge))
        pygame.draw.rect(surface, C["wall_dark"], (rect.x, rect.bottom - edge, rect.width, edge))
        pygame.draw.rect(surface, C["wall_dark"], rect, 1)

    # Draws a goal marker as a small diamond.
    def _goal(self, surface, rect):
        cx, cy = rect.center
        size = rect.width // 5
        pygame.draw.polygon(surface, C["goal"], [(cx, cy - size), (cx + size, cy), (cx, cy + size), (cx - size, cy)])

    # Draws a box, green when it already sits on a goal.
    def _box(self, surface, rect, done):
        main = C["box_done"] if done else C["box"]
        dark = C["box_done_dark"] if done else C["box_dark"]
        light = (140, 225, 170) if done else C["box_light"]
        inner = rect.inflate(-rect.width // 6, -rect.height // 6)
        pygame.draw.rect(surface, dark, inner, border_radius=4)
        face = inner.inflate(-inner.width // 8, -inner.height // 8)
        pygame.draw.rect(surface, main, face, border_radius=3)
        width = max(2, rect.width // 14)
        pygame.draw.line(surface, dark, face.topleft, face.bottomright, width)
        pygame.draw.line(surface, dark, face.topright, face.bottomleft, width)
        pygame.draw.rect(surface, light, face, max(1, width // 2), border_radius=3)

    # Draws the player as a circle with two eyes that look in the last move direction.
    def _player(self, surface, rect, facing):
        cx, cy = rect.center
        radius = int(rect.width * 0.33)
        pygame.draw.circle(surface, C["player_dark"], (cx, cy + 2), radius)
        pygame.draw.circle(surface, C["player"], (cx, cy), radius)
        dr, dc = config.DIRECTIONS.get(facing, (1, 0))
        eye = max(2, radius // 4)
        for side in (-1, 1):
            ex = cx + dc * radius // 3 + (side * radius // 3 if dc == 0 else 0)
            ey = cy + dr * radius // 3 + (side * radius // 3 if dr == 0 else 0)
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

    # Small version of a level for the menu preview.
    def draw_preview(self, surface, rect, level):
        from problem import State

        pygame.draw.rect(surface, C["panel"], rect, border_radius=10)
        self.draw_board(surface, rect, level, State(level.player, level.boxes))

    # Message strip at the bottom of the board area, the board itself stays visible.
    def draw_banner(self, surface, rect, title, subtitle=""):
        strip = pygame.Rect(0, 0, min(rect.width - 40, 640), 92)
        strip.midbottom = (rect.centerx, rect.bottom - 18)
        shade = pygame.Surface(strip.size, pygame.SRCALPHA)
        pygame.draw.rect(shade, (14, 16, 26, 225), shade.get_rect(), border_radius=14)
        surface.blit(shade, strip.topleft)
        pygame.draw.rect(surface, C["good"], strip, 2, border_radius=14)
        draw_text(surface, title, (strip.centerx, strip.y + 30), 44, C["good"], "center")
        if subtitle:
            draw_text(surface, subtitle, (strip.centerx, strip.y + 66), 24, C["text"], "center")
