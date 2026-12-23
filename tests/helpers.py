"""Ayudas de las pruebas sin ventana: teclado y ratón simulados, pasos de la partida y atajos para montar escenas.

`conftest.py` prepara el entorno (SDL sin ventana ni sonido, perfiles en una carpeta temporal) antes de importar este
módulo; también lo importa `smoke_test.py` mientras quedan secciones por migrar."""
import os
import random

import pygame
from pygame.math import Vector2

import config as C
from main import Game
from src.config import UNITS as U
from src.managers.state_machine import GameState, SubAct
from src.map.levels import Level
from src.mechanics import first_tips as FT
from src.mechanics import vulcan_advisor as VA
import src.scenes.level_base as level_base_mod
from src.scenes.level_base import LevelScene

VA.ENABLED = False                                   # la Base Central sin tutorial salvo en su bloque de pruebas
FT.ENABLED = False                                   # sin avisos de primera vez salvo en sus propias pruebas
level_base_mod.roll_drop = lambda kind, rng=random: 25      # drops deterministas en las pruebas de campaña


class Keys(dict):
    def __getitem__(self, k):
        return self.get(k, False)


held = Keys()
mouse = [False, False, False]
mpos = [640, 300]
pygame.key.get_pressed = lambda: held
pygame.mouse.get_pressed = lambda *a, **k: tuple(mouse)
pygame.mouse.get_pos = lambda: tuple(mpos)


def press(game, key):
    game.machine.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))


def right_click(game, world_pos):
    cam = game.machine.active.camera
    pos = Vector2(world_pos) - cam.offset
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(int(pos.x), int(pos.y))))


def step(game, n, dt=1 / 60):
    for _ in range(n):
        game.machine.update(dt)
        game.machine.draw(game.screen)


def left_click(game, world_pos):
    cam = game.machine.active.camera
    pos = Vector2(world_pos) - cam.offset
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(int(pos.x), int(pos.y))))


def teleport(scene, pos):
    scene.player.pos = Vector2(pos)
    scene.player.rect.center = (round(scene.player.pos.x), round(scene.player.pos.y))


def dismiss(game, limit=60):
    """Cierra los diálogos narrativos bloqueantes de la escena activa pulsando ESPACIO."""
    box = getattr(game.machine.active, "dialogue", None)
    for _ in range(limit):
        if box is None or not box.blocking_active:
            return
        press(game, pygame.K_SPACE)
        step(game, 1)
    raise AssertionError("diálogo bloqueante sin cerrar")


def finish_cinematic(game, expected):
    """Avanza las líneas bloqueantes de un checkpoint (E) hasta llegar al siguiente estado."""
    for _ in range(80):
        press(game, pygame.K_e)
        step(game, 30)
        if game.machine.current_state is expected:
            dismiss(game)                      # la escena nueva abre con su propia secuencia narrativa
            return
    raise AssertionError(f"la cinemática no llegó a {expected}: {game.machine.current_state}")


def win_vulcano_defense(game, s):
    """1.4: inicia la soldadura en la consola de la compuerta y la deja a punto de terminar (VULCANO sobrevive)."""
    from src.config import UNITS as U_
    teleport(s, s.exit_console.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    dismiss(game)
    assert s.defense is not None
    s.defense["groups"] = []
    s.defense["t"] = U_.VULCANO_DEFENSE["cinematic"] + U_.VULCANO_DEFENSE["duration"] - 0.01
    step(game, 3)


def new_act2(game, metal=2000, threat=1, vulcano=False, cores=40, before=None, tech=True):
    game.new_campaign()
    game.resources.unlock_all_structures()       # el catálogo completo (el desbloqueo progresivo tiene sus propias pruebas)
    if tech:                               # las especializaciones de torreta se desbloquean en el Terminal: aquí, todas
        game.resources.unlock_all_tech()
    if before is not None:                 # ajustes de la campaña nueva antes de entrar (árbol, chasis...)
        before(game.resources)
    game.resources.cores = cores
    game.resources.initial_done = True
    game.resources.threat_level = threat
    game.resources.metal = metal
    game.resources.vulcano_online = vulcano
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.ACT_2_SETUP)
    a2 = game.machine.screens[GameState.ACT_2_SETUP]
    dismiss(game)                  # intro narrativa del Acto 2
    a2.wave.timer = 99999          # la preparacion no acaba sola
    game.resources.metal = metal   # cifra exacta para las pruebas (sin el bono de despliegue: tiene su propia prueba)
    return a2


class _OpArena(LevelScene):
    """Campo abierto de pruebas con el Operador a pie, del tamaño del mapa clásico del Acto 2 (que ahora es de mando, sin
    Operador): aquí se prueban las mecánicas del piloto (munición, golpe, apuntado, recompensas en el traje...)."""
    SUB_ACT = SubAct.S2_X
    INFINITE_AMMO = False
    LEVEL = None

    def make_level(self):
        lv_ = Level(56, 31, "urban")
        lv_.carve(1, 1, 54, 29)
        lv_.mark("start", 10, 20)                            # (420, 820): donde aparecía el Operador del Acto 2
        lv_.finish(seed=7)
        return lv_

    def setup(self):
        self.res.equipped = True
        self.player.equipped = True
        self.CC_POS = Vector2(C.ACT2_CC_POS)

    def _register(self, b):
        """Coloca una estructura en el campo (sólida para el Operador, los enemigos y las balas)."""
        for grp_ in (self.world.structures, self.world.solids, self.all_sprites, self.blockers):
            grp_.add(b)
        return b

    def _drop_scrap(self, pos, value=C.SCRAP_VALUE):
        return self.drop_scrap(pos, value)


def new_op_arena(game, metal=3000, fresh=True, before=None):
    """Entra en el campo de pruebas del Operador (sin enemigos). `fresh`: campaña nueva; `before(res)`: ajustes previos."""
    if fresh:
        game.machine.transition(GameState.MENU)
        game.new_campaign()
        game.resources.initial_done = True
    if before is not None:
        before(game.resources)
    game.resources.metal = metal
    arena_ = _OpArena(game)
    keep_ = game.machine.screens[GameState.INCURSION]
    game.machine.screens[GameState.INCURSION] = arena_
    game.machine.transition(GameState.INCURSION)
    game.machine.screens[GameState.INCURSION] = keep_
    dismiss(game)
    return arena_


def bot_fire(game, scene, reach=560):
    """Operador automático: apunta al enemigo más cercano a su alcance y mantiene el gatillo (para pruebas de campaña)."""
    p = scene.player
    near = [e for e in scene.world.enemies if e.pos.distance_to(p.pos) < reach]
    if near:
        e = min(near, key=lambda e: e.pos.distance_to(p.pos))
        s = Vector2(e.pos) - scene.camera.offset
        mpos[0], mpos[1] = int(s.x), int(s.y)
        mouse[0] = not mouse[0]                      # semiautomático: un disparo por clic, el bot "clica" cada fotograma
    else:
        mouse[0] = False


def build(a2, btype, pos):
    a2.build_choice = btype
    before = len(a2.world.structures)
    a2._try_build(Vector2(pos))
    a2.build_choice = None
    return len(a2.world.structures) > before


def build_bm(scene, btype, pos, frames=2400):
    """Base Central (modo Comandante): ordena la obra y deja trabajar a VULCANO hasta que termina. True si se completó."""
    scene.build_choice = btype
    before = len(scene.sites)
    scene._try_build(Vector2(pos))
    scene.build_choice = None
    if len(scene.sites) == before:
        return False
    site = scene.sites[-1]
    for _ in range(frames):
        scene.game.machine.update(1 / 60)
        if site not in scene.sites:
            return True
    return False


def disarm(base):
    """Pruebas: retira en silencio (sin contraataques) el generador y las centinelas de la guarnición de una base."""
    from src.entities.foundry import HostileStructure
    for b_ in [base.generator] + list(base.sentinels):
        if b_ is not None and b_.alive():
            HostileStructure.kill(b_)
    assert not base.has_active_defenses()


def raze(base):
    """Destruye una base enemiga en las pruebas: primero su guarnición blindada y después el núcleo, ya sin escudo."""
    disarm(base)
    return base.core.take_damage(99999)


def clear_stages(game, a2, upto=None):
    """Cumple las etapas de un mapa de campaña (oleadas contadas, bases arrasadas y Fundición demolida) hasta la etapa
    `upto` (por defecto, todas: victoria). Toma el primer premio a elegir que se ofrezca."""
    for _ in range(12):
        if a2.victory or (upto is not None and a2.stage_index >= upto):
            return
        st = a2.stage
        a2.stage_waves = st.get("waves", 0)
        for b_ in a2.bases_left():
            raze(b_)
        if st.get("foundry") and a2.foundry_core is not None and a2.foundry_core.alive():
            for t_ in list(a2.foundry_core.perimeter):
                t_.take_damage(9999)
            a2.foundry_core.take_damage(99999)
        if a2.boon_offer is not None:
            a2.take_boon(0)
        step(game, 1)


SAVE_TMP = os.environ["RR_SAVE_DIR"]                 # carpeta temporal de los perfiles (la crea conftest.py)
CM = U.CAMPAIGN_MAPS


def new_game():
    """Una partida nueva sin ventana, ya en el menú principal (como al empezar las pruebas)."""
    g = Game()
    step(g, 3)
    return g


def campaign_menu(game, unlock=0, **res_changes):
    """Terminal -> menú de campaña en una campaña nueva. `unlock` = cuántos mapas se dan por ganados (desbloqueo lineal)."""
    game.new_campaign()
    game.campaign_run.completed_maps.update(list(CM)[:unlock])
    game.resources.initial_done = True
    for k_, v_ in res_changes.items():
        setattr(game.resources, k_, v_)
    game.machine.transition(GameState.ACT_2_BASE)
    press(game, pygame.K_6)
    return game.machine.screens[GameState.CAMPAIGN_MENU]


def campaign_act2(game, idx, metal=3000):
    campaign_menu(game, unlock=idx, metal=metal)                  # los mapas anteriores, ganados: este queda abierto
    for _ in range(idx):
        press(game, pygame.K_DOWN)
    press(game, pygame.K_RETURN)
    a_ = game.machine.screens[GameState.ACT_2_SETUP]
    dismiss(game)
    a_.wave.timer = 99999
    return a_
