"""Caché de superficies transparentes (SRCALPHA) de tamaño fijo que antes se creaban en cada fotograma.

Solo presentación: lo que se ve es idéntico. Quien pide una superficie de la caché no debe dibujar sobre ella; como mucho
le cambia `set_alpha` justo antes de pegarla. La caché está acotada: si crece mucho (textos o tamaños muy variados), se
vacía y se vuelve a llenar."""
import pygame

MAX_ITEMS = 256
_cache = {}


def cached(key, build):
    """La superficie guardada con `key` o, la primera vez, la que devuelve `build()`."""
    surf = _cache.get(key)
    if surf is None:
        if len(_cache) >= MAX_ITEMS:
            _cache.clear()
        surf = _cache[key] = build()
    return surf


def filled(size, rgba):
    """Superficie SRCALPHA de `size` rellena de un color con transparencia (sombras y fondos de panel)."""
    size, rgba = (int(size[0]), int(size[1])), tuple(rgba)

    def build():
        surf = pygame.Surface(size, pygame.SRCALPHA)
        surf.fill(rgba)
        return surf
    return cached(("filled", size, rgba), build)


def clear():
    _cache.clear()
