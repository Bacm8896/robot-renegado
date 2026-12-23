"""Modo Comandante (Acto 2, Base Central y Guerra de Asedio): el Operador no existe en el mapa.

Estas dos piezas ocupan su lugar para el código compartido (construcción, combate, Búnker) que pregunta por él. `Voice`
ocupa el del compañero IA: sus frases salen por el diálogo de la escena."""
import pygame
from pygame.math import Vector2


class NoOperator:
    """El Operador no se pilota en las escenas de mando: el mixin de construcción solo necesita saber que no hay nadie en el
    mapa (sin sprite, sin colisión). No es la clase Operator."""
    build_mode = False

    def __init__(self):
        self.pos = Vector2(-10 ** 6, -10 ** 6)             # propios de cada escena (nunca compartidos entre instancias)
        self.rect = pygame.Rect(-10 ** 6, -10 ** 6, 0, 0)

    def alive(self):
        return True

    def queue_melee(self):
        pass


class Absent:
    """Lo que ven las funciones de combate en lugar del Operador: nadie (ni vivo, ni tocable)."""
    pos = Vector2(-10 ** 6, -10 ** 6)
    vision_bonus = 0

    def alive(self):
        return False


class Voice:
    """Sin compañero IA en el mapa: las frases de la escena (órdenes a los drones, carroñeros...) salen por su diálogo con
    `sender` como remitente por defecto (VULCANO en la Base Central, AURA en el Asedio). `mode` es el modo del aliado que
    consulta el bucle del Acto 2 ("guard" en el Asedio)."""

    def __init__(self, scene, sender, mode=None):
        self.scene = scene
        self.sender = sender
        self.mode = mode

    def say(self, text, ttl=3.0, sender=None, **kwargs):
        self.scene.dialogue.say(self.sender if sender is None else sender, text, ttl)

    def update(self, dt, world):
        pass
