import pygame

import config

C = config.COLORS


# Cache of system fonts by (size, bold).
_FONTS = {}


def get_font(size: int, bold: bool = False) -> pygame.font.Font:
    if (size, bold) not in _FONTS:
        _FONTS[(size, bold)] = pygame.font.SysFont("segoeui,dejavusans,arial", size, bold=bold)
    return _FONTS[(size, bold)]


# Draws text and returns its rectangle, anchor is any pygame Rect attribute such as "topleft" or "center".
def draw_text(surface, text, pos, size=24, color=None, anchor="topleft", bold=False):
    image = get_font(size, bold).render(str(text), True, color or C["text"])
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


# Clickable button that can also act as a toggle.
class Button:
    def __init__(self, rect, label, callback, toggle=False, on=False, primary=False):
        self.primary = primary
        self.rect = pygame.Rect(rect)
        self.label = label
        self.callback = callback
        self.toggle = toggle
        self.on = on
        self.enabled = True

    def draw(self, surface, mouse_pos):
        hover = self.rect.collidepoint(mouse_pos)
        color = C["text"]
        if not self.enabled:
            fill, color = C["button_off"], C["text_dim"]
        elif self.primary:
            fill, color = C["primary_hover" if hover else "primary"], C["ink"]
        elif self.toggle and self.on:
            fill = C["button_on"]
        else:
            fill = C["button_hover" if hover else "button"]
        pygame.draw.rect(surface, fill, self.rect, border_radius=9)
        draw_text(surface, self.label, self.rect.center, 15, color, "center", bold=True)

    def handle_event(self, event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.enabled:
            if self.rect.collidepoint(event.pos):
                if self.toggle:
                    self.on = not self.on
                self.callback()
                return True
        return False


# Row with a label, a "<" button, the current value and a ">" button.
class Selector:
    def __init__(self, rect, title, options, index=0, on_change=None):
        self.rect = pygame.Rect(rect)
        self.title = title
        self.options = list(options)
        self.index = index
        self.on_change = on_change
        self.enabled = True

    @property
    def value(self):
        return self.options[self.index]

    def _left(self):
        return pygame.Rect(self.rect.right - 190, self.rect.y, 30, self.rect.height)

    def _right(self):
        return pygame.Rect(self.rect.right - 30, self.rect.y, 30, self.rect.height)

    def step(self, delta):
        if not self.enabled:
            return
        self.index = (self.index + delta) % len(self.options)
        if self.on_change:
            self.on_change()

    def draw(self, surface, mouse_pos):
        color = C["text"] if self.enabled else C["text_dim"]
        draw_text(surface, self.title, (self.rect.x, self.rect.centery), 15, C["text_dim"], "midleft")
        for rect, sign in ((self._left(), "<"), (self._right(), ">")):
            fill = C["button_hover"] if rect.collidepoint(mouse_pos) and self.enabled else C["button"]
            if not self.enabled:
                fill = C["button_off"]
            pygame.draw.rect(surface, fill, rect, border_radius=6)
            draw_text(surface, sign, rect.center, 17, color, "center")
        middle = pygame.Rect(self._left().right, self.rect.y, self._right().left - self._left().right, self.rect.height)
        draw_text(surface, self.value, middle.center, 15, color, "center", bold=True)

    def handle_event(self, event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.enabled:
            if self._left().collidepoint(event.pos):
                self.step(-1)
                return True
            if self._right().collidepoint(event.pos):
                self.step(1)
                return True
        return False
