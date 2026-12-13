import sys

import pygame


# Minimize, maximize and restore for the pygame window.
def _sdl_window():
    if hasattr(pygame, "Window"):  # pygame-ce
        return pygame.Window.from_display_module()
    from pygame._sdl2.video import Window  # classic pygame

    return Window.from_display_module()


def _windows_handle():
    return pygame.display.get_wm_info().get("window") if sys.platform == "win32" else None


def set_minimum_size(size):
    try:
        _sdl_window().minimum_size = size
    except Exception:
        pass  # older pygame versions cannot limit the size, the window still works


def minimize():
    pygame.display.iconify()


def is_maximized(fallback=False) -> bool:
    handle = _windows_handle()
    if handle:
        import ctypes

        return bool(ctypes.windll.user32.IsZoomed(handle))
    return fallback


def set_maximized(maximize: bool):
    handle = _windows_handle()
    if handle:
        import ctypes

        ctypes.windll.user32.ShowWindow(handle, 3 if maximize else 9)  # SW_MAXIMIZE / SW_RESTORE
    else:
        window = _sdl_window()
        window.maximize() if maximize else window.restore()
