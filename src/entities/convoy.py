"""Convoy de renegados del 1.1: un transporte blindado que cruza la calle con una pieza de AURA en la caja y escapa.

Es una escena guionizada: no es un enemigo (no está en `targets` ni en `solids`), las balas lo atraviesan y no se puede
atrapar, así el número de piezas del chasis no cambia. Sigue sus puntos de paso y, al llegar al último, se desvanece."""
import math

import pygame
from pygame.math import Vector2

from src.entities import GameSprite
from src.entities import pickup_art as art

BODY = (62, 66, 74)
TRIM = (34, 36, 42)
RUST = (120, 70, 40)
LAMP = (255, 60, 60)


def _hauler_art(w=64, h=40, part_index=1):
    """Transporte visto desde arriba mirando a la derecha: orugas, cabina, faro rojo y la pieza brillando en la caja."""
    img = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(img, TRIM, (2, 0, w - 4, 8), border_radius=3)                 # orugas
    pygame.draw.rect(img, TRIM, (2, h - 8, w - 4, 8), border_radius=3)
    for x in range(4, w - 4, 6):
        pygame.draw.line(img, (70, 72, 80), (x, 1), (x, 6))
        pygame.draw.line(img, (70, 72, 80), (x, h - 7), (x, h - 2))
    pygame.draw.rect(img, BODY, (4, 6, w - 8, h - 12), border_radius=4)          # chasis
    pygame.draw.rect(img, RUST, (8, 9, 6, 4))
    cab = pygame.Rect(w - 22, 9, 16, h - 18)
    pygame.draw.rect(img, (86, 92, 104), cab, border_radius=3)                     # cabina
    pygame.draw.rect(img, (20, 24, 30), cab.inflate(-6, -8), border_radius=2)
    pygame.draw.circle(img, LAMP, (w - 5, h // 2), 3)                               # faro de los renegados
    bed = pygame.Rect(8, 10, w - 34, h - 20)
    pygame.draw.rect(img, (28, 30, 36), bed, border_radius=2)                        # caja de carga
    part = art.part_frame(part_index)
    part = pygame.transform.smoothscale(part, (min(bed.w, bed.h) + 6,) * 2)
    img.blit(part, part.get_rect(center=bed.center))
    pygame.draw.rect(img, (255, 200, 60), bed, 1, border_radius=2)                   # la pieza se ve brillar en la caja
    return img


class PartConvoy(GameSprite):
    """Recorre `waypoints` a `speed` px/s. `on_escape()` se llama una vez al desvanecerse en el último punto."""
    layer = 1
    casts_shadow = True
    FADE = 0.7

    def __init__(self, waypoints, speed=190.0, part_index=1, on_escape=None):
        super().__init__()
        self.path = [Vector2(p) for p in waypoints]
        self.pos = Vector2(self.path[0])
        self.leg = 1
        self.speed = speed
        self.on_escape = on_escape
        self.fade = None                     # None mientras avanza; segundos de desvanecimiento al llegar
        self.escaped = False
        self.t = 0.0
        self._base = _hauler_art(part_index=part_index)
        self.heading = 0.0
        self.image = self._base
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._face(self.path[1] - self.path[0] if len(self.path) > 1 else Vector2(1, 0))

    def _face(self, direction):
        if direction.length_squared() == 0:
            return
        angle = -math.degrees(math.atan2(direction.y, direction.x))
        if abs(angle - self.heading) > 0.5:
            self.heading = angle
            self.image = pygame.transform.rotate(self._base, angle)

    @property
    def done(self):
        return self.escaped

    def update(self, dt):
        self.t += dt
        if self.fade is not None:
            self.fade += dt
            alpha = max(0, round(255 * (1.0 - self.fade / self.FADE)))
            self.image = pygame.transform.rotate(self._base, self.heading)
            self.image.set_alpha(alpha)
            if alpha <= 0 and not self.escaped:
                self.escaped = True
                if self.on_escape:
                    self.on_escape()
                self.kill()
            return
        step = self.speed * dt
        while step > 0 and self.leg < len(self.path):
            target = self.path[self.leg]
            to = target - self.pos
            dist = to.length()
            if dist <= step:
                self.pos = Vector2(target)
                step -= dist
                self.leg += 1
                if self.leg < len(self.path):
                    self._face(self.path[self.leg] - self.pos)
            else:
                self.pos += to.normalize() * step
                step = 0
        if self.leg >= len(self.path):
            self.fade = 0.0
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
