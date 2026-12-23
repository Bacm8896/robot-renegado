"""Fuente monoespaciada del juego, en un solo sitio.

`mono(tamaño)` carga la primera fuente instalada de la lista (Consolas en Windows; en Linux y macOS, DejaVu Sans Mono,
Liberation Mono, Courier New o la monoespaciada del sistema) y la guarda: cada tamaño se carga una sola vez. Si no hay
ninguna, pygame usa su fuente por defecto: el juego nunca se queda sin texto."""
import pygame

MONO_FONTS = "consolas,dejavusansmono,liberationmono,couriernew,monospace"
_cache = {}


def mono(size, bold=True):
    """Fuente monoespaciada de `size` píxeles (negrita por defecto, como en todo el juego)."""
    if not pygame.font.get_init():                  # tras pygame.quit() las fuentes guardadas ya no sirven
        pygame.font.init()
        _cache.clear()
    key = (int(size), bool(bold))
    font = _cache.get(key)
    if font is None:
        font = _cache[key] = pygame.font.SysFont(MONO_FONTS, int(size), bold=bool(bold))
    return font
