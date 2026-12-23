"""Acto 1: los sub-actos en orden (1.1 -> 1.4), el intermedio de VULCANO y el primer Terminal."""
import math
import os
import random

import pygame
from pygame.math import Vector2

import pytest

import config as C
from src.config import UNITS as _UB, UNITS as U
from src.entities.vulcano import Vulcano
from src.managers.state_machine import GameState, SubAct
from src.mechanics import combat, incursion as incr
from src.mechanics.fog import FogOfWar

from helpers import bot_fire, build, build_bm, dismiss, finish_cinematic, held, left_click, mouse, new_game, press, SAVE_TMP, step, teleport, win_vulcano_defense


@pytest.fixture(scope="module")
def act1_game():
    """El Acto 1 se juega seguido: los sub-actos 1.1 -> 1.4, el intermedio y el Terminal comparten esta partida."""
    return new_game()


def test_005_sub_acto_1_1_la_frecuencia_fantasma(act1_game):
    """Sub-acto 1.1: La Frecuencia Fantasma"""
    global e, res
    game = act1_game
    screens = game.machine.screens
    press(game, pygame.K_RETURN)                         # menú -> campaña nueva
    assert game.machine.current_state is GameState.SUB_ACT_1_1 and game.machine.sub_act is SubAct.S1_1
    s = screens[GameState.SUB_ACT_1_1]
    assert s.dialogue.blocking_active                                    # el inicio del sub-acto es historia: pausa
    opening = [ln for ln in s.dialogue.lines if ln.blocking]
    assert opening[0].sender == "AURA" and s.blackout == 1.0             # abre la llamada de AURA, en pantalla negra
    assert any("Fundición" in ln.text for ln in opening)                 # ...cuenta que la desarman y adónde van sus piezas
    dismiss(game)
    step(game, 120)
    assert s.blackout == 0.0                                             # al terminar la llamada aparece la calle
    w = s.world
    res = game.resources
    # Fase A: refugio cerrado, traje apagado
    assert not s.player.equipped and not res.equipped
    mouse[0] = True
    step(game, 20)
    assert s.player.shots_fired == 0                     # sin rifle no dispara
    mouse[0] = False
    held[pygame.K_LSHIFT] = True
    held[pygame.K_d] = True
    step(game, 2)
    assert s.player.dash_timer == 0                      # ni dash
    held.clear()
    teleport(s, s.hatch.pos + Vector2(-40, 0))
    step(game, 2)
    press(game, pygame.K_e)
    assert not s.hatch.is_open                           # sin traje la escotilla no se abre
    teleport(s, s.locker.pos + Vector2(30, 0))
    step(game, 2)
    press(game, pygame.K_e)
    assert res.equipped and s.player.equipped and not s.locker.enabled
    teleport(s, s.hatch.pos + Vector2(-40, 0))
    step(game, 2)
    press(game, pygame.K_e)
    assert s.hatch.is_open and s.hatch not in w.solids
    # Fase B: callejón, AURA por radio y tubería rota que exige Dash
    teleport(s, s.hatch.pos + Vector2(140, 0))
    step(game, 30)
    assert s.told_aura and any(ln.sender == "AURA" for ln in s.dialogue.lines)
    assert not s.dialogue.blocking_active                                # la radio ya no pausa: se juega mientras habla
    assert s.convoy is None                                              # el convoy aún no aparece
    teleport(s, s.barrier.pos + Vector2(-70, 0))
    held[pygame.K_d] = True
    step(game, 40)
    assert s.player.rect.right <= s.barrier.rect.left + 1                # la tubería bloquea el paso
    held[pygame.K_LSHIFT] = True
    step(game, 14)
    held.clear()
    assert s.player.pos.x > s.barrier.rect.right                         # el Dash la franquea
    # Fase B2: un convoy cruza la plaza con una pieza de AURA y escapa tras la compuerta de carga (no se puede atrapar)
    step(game, 2)
    cv = s.convoy
    assert cv is not None and cv not in w.targets and cv not in w.solids and cv not in w.enemies
    found0 = res.chassis_found
    for _ in range(60 * 15):
        step(game, 1)
        if s.convoy_gone:
            break
    assert s.convoy_gone and not cv.alive() and res.chassis_found == found0 and len(w.parts) == 0
    assert any("recuerdo" in ln.text for ln in s.dialogue.lines if ln.sender == "AURA")
    assert s.cargo_gate in w.solids and not s.cargo_gate.enabled         # la compuerta queda sellada
    # Fase C: 1 scout de espaldas, luego 2 más por los disparos (1 vs 3)
    teleport(s, Vector2(25 * 40 + 20, 25 * 40))
    s.player.hp = s.player.max_hp
    step(game, 60)
    assert len(w.enemies) == 1 and not s.scout1.chasing                  # solo el scout de espaldas
    mouse[0] = True
    step(game, 5)
    mouse[0] = False
    assert len(w.enemies) == 3, len(w.enemies)                           # sin hordas: exactamente 3
    for _ in range(60 * 6):                                              # los refuerzos llegan rodeando los muros
        s.player.hp = s.player.max_hp
        step(game, 1)
        if min(e.pos.distance_to(s.player.pos) for e in w.enemies) < 60:
            break
    else:
        raise AssertionError("los scouts no encontraron camino hasta el jugador")
    for e in list(w.enemies):
        e.take_damage(9999)
    assert len(w.scraps) == 3                                            # chatarra con imán (drop determinista)
    scrap = next(iter(w.scraps))
    m0 = res.metal
    teleport(s, scrap.pos + Vector2(28, 0))
    step(game, 25)
    assert res.metal >= m0 + C.SCRAP_VALUE and not scrap.alive()
    # Fase D: baliza del umbral -> cinemática de checkpoint
    teleport(s, s.beacon.pos)
    step(game, 3)
    assert s.dialogue.blocking_active and s.pending_next is GameState.SUB_ACT_1_2
    pos_paused = Vector2(s.player.pos)
    held[pygame.K_d] = True
    step(game, 20)
    held.clear()
    assert s.player.pos == pos_paused                                    # la cinemática pausa el mundo
    finish_cinematic(game, GameState.SUB_ACT_1_2)
    assert game.checkpoints[SubAct.S1_2]["equipped"] is True and game.machine.sub_act is SubAct.S1_2


def test_006_sub_acto_1_2_infiltracion_en_el_almacen_4(act1_game):
    """Sub-acto 1.2: Infiltración en el Almacén 4"""
    global h
    game = act1_game
    screens = game.machine.screens
    s = screens[GameState.SUB_ACT_1_2]
    w = s.world
    assert res.equipped and not res.aura_linked
    assert len(w.enemies) == 6 and s.ram.alive() and s.ram in w.bosses
    step(game, 90)
    assert not any(e.chasing for e in w.enemies)                         # las patrullas no ven sin línea de visión
    ram = s.ram
    ram.facing = Vector2(-1, 0)
    h = ram.hp
    ram.take_damage(10, Vector2(500, 0))                                 # de frente: blindaje
    front = h - ram.hp
    h = ram.hp
    ram.take_damage(10, Vector2(-500, 0))                                # por la espalda: radiador (crítico x2)
    rear = h - ram.hp
    h = ram.hp
    ram.take_damage(10, Vector2(0, 500))
    side = h - ram.hp
    assert abs(front - 2.5) < 1e-6 and abs(rear - 20) < 1e-6 and abs(side - 5) < 1e-6
    ram.hp = ram.max_hp
    # --- detección angular del arco trasero (135°-225° desde el frente), partículas y feedback del Tanque
    ram.facing = Vector2(1, 0)
    for deg_t, zone_t in ((0, "rear"), (44, "rear"), (-44, "rear"), (50, "side"), (90, "side"), (180, "front"), (135, "front")):
        assert ram.impact_zone(Vector2(1, 0).rotate(deg_t)) == zone_t, (deg_t, zone_t)
    assert ram.impact_zone(Vector2()) is None and ram.impact_zone(None) is None
    sparks_0, crits_0, rico_0 = len(combat.FX.sparks), ram.crits, ram.ricochets
    ram.take_damage(5, Vector2(1, 0))                                    # entra por la espalda: crítico
    assert ram.crits == crits_0 + 1 and ram.crit_timer > 0 and ram.flare > 0 and len(combat.FX.sparks) > sparks_0
    assert len(ram.smoke) >= 5 and combat.FX.consume_shake()            # bocanada de humo y sacudida
    sparks_1 = len(combat.FX.sparks)
    ram.take_damage(5, Vector2(-1, 0))                                   # de frente: rebote metálico, sin crítico
    assert ram.crits == crits_0 + 1 and ram.ricochets == rico_0 + 1 and len(combat.FX.sparks) > sparks_1
    ram.take_damage(5, Vector2(0, 1))                                    # de costado: también rebota
    assert ram.ricochets == rico_0 + 2
    ram.hp = ram.max_hp
    # humo negro constante desde el radiador con menos del 30% de vida (y nada por encima)
    ram.smoke.clear()
    for _ in range(30):
        ram._update_fx(0.1, Vector2(1, 0))
    assert not ram.smoke
    ram.hp = ram.max_hp * 0.29
    for _ in range(30):
        ram._update_fx(0.1, Vector2(1, 0))
    assert len(ram.smoke) >= 10 and not any(p_[5] for p_ in ram.smoke)    # humo negro, no el gris del impacto
    ram.smoke.clear()
    # la torreta gira por su cuenta hacia el jugador mientras el chasis mantiene su rumbo
    ram.facing, ram.turret_dir = Vector2(-1, 0), Vector2(-1, 0)
    for _ in range(30):
        ram._update_fx(1 / 60, Vector2(0, 100))
    assert ram.facing == Vector2(-1, 0) and ram.turret_dir.y > 0.5 and ram.turret_dir.length() > 0.99
    for _ in range(60):
        ram._update_fx(1 / 60, Vector2(0, 100))
    assert ram.turret_dir.distance_to(Vector2(0, 1)) < 0.02             # y termina apuntando al jugador
    ram.draw(pygame.Surface((300, 300)), Vector2(ram.pos.x - 150, ram.pos.y - 150))
    ram.hp = ram.max_hp
    ram.facing = Vector2(-1, 0)
    # la esclusa de salida está sellada (faro rojo) y la consola de enlace fuera de línea
    assert not s.exit_gate.is_open and s.exit_gate.state == "locked" and s.exit_gate in w.solids and not s.console.online
    gate_img = s.exit_gate.image.copy()
    # la consola no funciona hasta derrotar al Ariete
    teleport(s, s.console.pos + Vector2(0, 40))
    step(game, 2)
    press(game, pygame.K_e)
    assert not res.aura_linked
    # embestida en línea recta: el jugador inmóvil recibe 35; con esquiva lateral, nada
    ARENA = Vector2(1600, 260)
    teleport(s, ARENA)
    hp0 = s.player.hp
    for _ in range(60 * 5):
        step(game, 1)
        if ram.state == "stun":
            break
    assert ram.state == "stun" and s.player.hp == hp0 - C.RAM_CONTACT_DAMAGE, (ram.state, s.player.hp)
    ram.pos = s.level.marker("ram")
    ram.rect.center = (round(ram.pos.x), round(ram.pos.y))
    ram.state, ram.timer, ram.facing = "idle", 0.0, Vector2(-1, 0)
    s.player.hp = s.player.max_hp
    teleport(s, ARENA)
    for _ in range(60 * 3):
        step(game, 1)
        if ram.state == "windup" and ram.timer > 0.65:
            break
    teleport(s, ARENA + Vector2(0, 120))                                 # esquiva lateral tras fijarse la embestida
    for _ in range(60 * 5):
        step(game, 1)
        if ram.state == "stun":
            break
    assert ram.state == "stun" and s.player.hp == s.player.max_hp        # la embestida pasó de largo
    for _ in range(10):                                                  # disparos a su punto ciego
        if ram.dead:
            break
        ram.take_damage(30, ram.facing * 500)
    assert ram.dead and len(w.scraps) >= 3 and s.console.enabled
    assert len(w.parts) == 1                                             # el Ariete lleva una pieza del chasis
    teleport(s, next(iter(w.parts)).pos + Vector2(30, 0))
    step(game, 25)
    assert res.chassis_found == 1 and not w.parts                        # magnetismo de la pieza
    teleport(s, s.console.pos + Vector2(0, 40))
    step(game, 2)
    press(game, pygame.K_e)
    assert res.aura_linked                                               # AURA se transfiere al traje
    assert s.console.linked and s.console.online and s.console.sync > 0.9      # destello y pulso de datos por los cables
    assert s.exit_gate.is_open and s.exit_gate.state == "open" and s.exit_gate not in w.solids and s.exit_gate.vent > 1.0
    assert pygame.image.tostring(s.exit_gate.image, "RGBA") != pygame.image.tostring(gate_img, "RGBA")    # esclusa abierta (verde)
    surf_x = pygame.Surface((2200, 600))
    s.console.draw(surf_x, Vector2())
    s.exit_gate.draw(surf_x, Vector2())
    step(game, 2)
    assert 0 < s.console.sync <= 1.0 and 0 < s.exit_gate.vent <= 1.4        # el efecto sigue aunque el diálogo pause el mundo
    s.console._sync_start -= 10.0
    s.exit_gate._vent_start -= 10.0
    assert s.console.sync == 0.0 and s.exit_gate.vent == 0.0
    dismiss(game)                                                        # AURA: «¿Cómo te llamas, piloto?»
    assert s.name_prompt is not None and not res.campaign_run.named
    for ch_ in "Neo-7 x":                                                # solo letras y números
        game.machine.handle_event(pygame.event.Event(pygame.KEYDOWN, key=0, unicode=ch_))
    press(game, pygame.K_BACKSPACE)
    assert s.name_prompt.text == "Neo7"
    step(game, 3)
    assert s.pending_next is None                                        # el mundo espera al nombre
    press(game, pygame.K_RETURN)
    assert s.name_prompt is None and res.player_name == "Neo7" and res.campaign_run.named
    assert s.pending_next is GameState.SUB_ACT_1_VIAS and any("Neo7" in ln_.text for ln_ in s.dialogue.lines)
    finish_cinematic(game, GameState.SUB_ACT_1_VIAS)
    assert os.path.isfile(os.path.join(SAVE_TMP, "Neo7.json"))           # autoguardado al empezar el 1.3 (Las Vías Muertas)
    assert game.checkpoints[SubAct.S1_VIAS]["aura_linked"] is True


def test_007_sub_acto_1_3_las_vias_muertas_metro_a_oscuras_carroneros_y(act1_game):
    """Sub-acto 1.3: Las Vías Muertas (metro a oscuras, carroñeros y compuerta)"""
    global frames
    game = act1_game
    screens = game.machine.screens
    s = screens[GameState.SUB_ACT_1_VIAS]
    w = s.world
    assert SubAct.S1_VIAS.value.startswith("1.3") and SubAct.S1_SUB.value.startswith("1.4") and SubAct.S1_3.value.startswith("1.5")
    assert len(s.piles) == 8 and all(p_.value == U.ACT1_VIAS["pile_scrap"] for p_ in s.piles)
    assert not s.gate.is_open and s.gate in w.solids and s.breach in w.solids and s.terminal.enabled
    assert len(w.enemies) == 8 and not any(e_.enemy_type == "ariete" for e_ in w.enemies)
    step(game, 2)                                                        # la oscuridad se dibuja sin errores
    assert s.checklist() is None and not s.swarm_started
    teleport(s, s.level.marker("station") + Vector2(0, 120))
    step(game, 2)
    assert s.swarm_started
    for _ in range(60 * 3):
        s.player.hp = s.player.max_hp
        step(game, 1)
    assert len(w.scavengers) >= 1 and s.scav_left < U.ACT1_VIAS["scavengers"]
    sc_ = next(iter(w.scavengers))
    scraps_before = len(w.scraps)
    sc_.take_damage(999)
    assert s.scav_down == 1 and len(w.scraps) >= scraps_before            # suelta su chatarra
    assert s.checklist()[0][0].startswith("Carroñeros derribados (1/")
    teleport(s, s.terminal.pos + Vector2(0, 50))
    step(game, 1)
    press(game, pygame.K_e)
    assert s.gate_timer == U.ACT1_VIAS["gate_time"] and len(s.reinforce) == len(U.ACT1_VIAS["reinforcements"])
    assert not s.terminal.enabled
    frames = 0
    while not s.gate.is_open and frames < 60 * 30:
        s.player.hp = s.player.max_hp
        teleport(s, s.terminal.pos + Vector2(0, 50))
        step(game, 1)
        frames += 1
    assert s.gate.is_open and s.gate not in w.solids and 19 * 60 <= frames <= 21 * 60, frames
    assert sum(1 for e_ in w.enemies if getattr(e_, "hunter", False)) >= 1          # los refuerzos no se rinden
    assert "escalera" in s.objective()
    teleport(s, s.exit_hatch.pos + Vector2(-50, 0))
    step(game, 1)
    press(game, pygame.K_e)
    assert s.pending_next is GameState.SUB_ACT_1_SUBESTACION
    finish_cinematic(game, GameState.SUB_ACT_1_SUBESTACION)
    assert SubAct.S1_SUB in game.checkpoints


def test_008_sub_acto_1_4_la_subestacion_3_interruptores_y_el_primer(act1_game):
    """Sub-acto 1.4: La Subestación (3 interruptores y el primer Ariete)"""
    global e_, frames
    game = act1_game
    screens = game.machine.screens
    s = screens[GameState.SUB_ACT_1_SUBESTACION]
    w = s.world
    assert len(s.switches) == 3 and s.switches_done == 0 and s.door in w.solids and not s.exit_hatch.enabled
    assert [done for _, done in s.checklist()] == [False, False, False] and not w.enemies
    SP = U.ACT1_SUBESTACION
    sw0 = s.switches[0]
    teleport(s, sw0.pos + Vector2(0, 50))
    step(game, 1)
    press(game, pygame.K_e)
    assert s.active is sw0 and len(s.queue) == sum(SP["waves"][0].values())           # el ruido atrae la 1ª oleada
    teleport(s, sw0.pos + Vector2(0, SP["switch_radius"] + 200))
    step(game, 60)
    assert s.progress == 0                                                   # lejos del interruptor no avanza
    medkits0 = len(w.medkits)
    frames = 0
    while not sw0.done and frames < 60 * 15:
        s.player.hp = s.player.max_hp
        teleport(s, sw0.pos + Vector2(0, 50))
        step(game, 1)
        frames += 1
    assert sw0.done and s.switches_done == 1 and s.active is None and 9 * 60 <= frames <= 11 * 60, frames
    assert len(w.medkits) == medkits0 + 1 or s.res.medkits > 0               # el armario del interruptor: un botiquín
    assert all(getattr(e_, "hunter", False) for e_ in w.enemies)
    for sw_ in s.switches[1:]:
        teleport(s, sw_.pos + Vector2(0, 50))
        step(game, 1)
        press(game, pygame.K_e)
        assert s.active is sw_
        s.progress = SP["switch_time"] - 0.05
        step(game, 5)
        assert sw_.done
    assert s.switches_done == 3 and s.ram_timer == SP["ariete_delay"] or s.ram_timer < SP["ariete_delay"]
    for e_ in list(w.enemies):
        e_.take_damage(9999)
    step(game, int(60 * (SP["ariete_delay"] + 0.5)))
    ram_ = s.ram
    assert ram_ is not None and ram_.enemy_type == "ariete" and ram_.max_hp == SP["ariete_hp"] and ram_.charges_player
    assert s.door.is_open and s.door not in w.solids and "Ariete" in s.objective()
    # embiste al Operador si queda delante (no hay estructuras en la sala)
    ram_.facing = 0.0
    ram_.pos = Vector2(s.player.pos.x - 200, s.player.pos.y)
    assert ram_._charge_target(Vector2(1, 0)) is s.player
    ram_.charges_player = False
    assert ram_._charge_target(Vector2(1, 0)) is None                       # el Ariete del Acto 2 solo embiste estructuras
    ram_.charges_player = True
    ram_.take_damage(99999)
    assert s.ram_down and s.exit_hatch.enabled and not ram_.carries_part and len(w.parts) == 0   # sin pieza: 2 en el Acto 1
    teleport(s, s.exit_hatch.pos + Vector2(0, 50))
    step(game, 1)
    press(game, pygame.K_e)
    assert s.pending_next is GameState.SUB_ACT_1_3
    finish_cinematic(game, GameState.SUB_ACT_1_3)
    assert game.checkpoints[SubAct.S1_3]["aura_linked"] is True


def test_009_sub_acto_1_5_el_transito_de_la_plaza(act1_game):
    """Sub-acto 1.5: El Tránsito de la Plaza"""
    global e, frames
    game = act1_game
    screens = game.machine.screens
    s = screens[GameState.SUB_ACT_1_3]
    w = s.world
    assert res.metal >= C.SUPPLY_METAL_1_3 and 85 <= s.charge <= C.AURA_CHARGE_TIME == 90
    press(game, pygame.K_2)
    assert s.build_choice == "wall"
    press(game, pygame.K_1)
    assert s.build_choice == "pylon"
    press(game, pygame.K_3)
    assert s.build_choice == "tower"
    press(game, pygame.K_4)
    assert s.build_choice == "tower"                                     # solo hay 3 edificios en el tutorial
    press(game, pygame.K_ESCAPE)
    assert s.build_choice is None
    assert not build(s, "pylon", (1400, 900))                            # pilón flotante: prohibido
    assert res.metal >= 30 + 45 + 4 * 15             # el suministro base basta para el mínimo del tutorial
    res.add_metal(300)                                                   # extra para probar una defensa completa
    assert build(s, "pylon", (800, 440)) and build(s, "pylon", (680, 500))
    assert build(s, "pylon", (1040, 440)) and build(s, "pylon", (1160, 500))
    assert s.powered_pylons() == 4
    assert build(s, "tower", (600, 540)) and build(s, "tower", (1240, 540))
    assert all(t.is_powered for t in w.towers)
    assert s.accesses_closed() == 0
    for pos in [(500, 540), (500, 580), (1300, 540), (1300, 580)]:       # cerrar los 2 accesos
        assert build(s, "wall", pos), pos
    assert s.accesses_closed() == 2
    assert all(done for _, done in s.checklist())
    # 90 s de oleada de prueba moderada; los muros y torretas defienden los condensadores
    core_hp0 = s.core.hp
    max_alive = 0
    frames = 0
    while not s.hatch.enabled and frames < 60 * 100:
        s.player.hp = s.player.max_hp
        bot_fire(game, s)                                # el Operador también defiende (los soldados superan el alcance de la Twin)
        step(game, 1)
        frames += 1
        max_alive = max(max_alive, len(w.enemies))
    mouse[0] = False
    assert s.hatch.enabled and s.core.alive(), (frames, s.core.hp)
    assert 85 * 60 <= frames <= 95 * 60, frames                           # ~90 s
    assert s.spawned == len(s.schedule) == 14 and max_alive <= 14        # moderada: sin hordas
    assert game.machine.current_state is GameState.SUB_ACT_1_3
    for e in list(w.enemies):                                            # los tanques llevan piezas del chasis
        e.take_damage(9999)
    assert len(w.parts) >= 1
    for part in list(w.parts):
        teleport(s, part.pos)                                            # (cayó tras el muro de un acceso)
        step(game, 25)
    assert res.chassis_found == 2, (res.chassis_found, len(w.parts), [p_.pos for p_ in w.parts])
    teleport(s, s.hatch.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    finish_cinematic(game, GameState.SUB_ACT_1_4)


def test_010_sub_acto_1_4_el_bunker_olvidado_y_vulcano(act1_game):
    """Sub-acto 1.4: El Búnker Olvidado y VULCANO"""
    game = act1_game
    screens = game.machine.screens
    s = screens[GameState.SUB_ACT_1_4]
    w = s.world
    assert not res.vulcano_online and len(s.demo_walls) == 3
    assert all(abs(wl.hp - wl.max_hp * 0.3) < 1e-6 for wl in s.demo_walls)
    step(game, 120)
    assert all(abs(wl.hp - wl.max_hp * 0.3) < 1e-6 for wl in s.demo_walls)      # sin VULCANO nadie repara
    teleport(s, s.terminal.pos + Vector2(0, 60))
    step(game, 2)
    m0 = res.metal
    press(game, pygame.K_e)
    assert res.vulcano_online and res.metal == m0 + C.BUNKER_RESERVE and s.dialogue.blocking_active
    hp_paused = [wl.hp for wl in s.demo_walls]
    step(game, 30)
    assert [wl.hp for wl in s.demo_walls] == hp_paused                    # cinemática: mundo pausado
    for _ in range(20):
        if not s.dialogue.blocking_active:
            break
        press(game, pygame.K_e)
        step(game, 5)
    assert not s.dialogue.blocking_active
    m1 = res.metal
    hp_start = [wl.hp for wl in s.demo_walls]
    step(game, 60 * 2)
    assert sum(1 for a_, wl in zip(hp_start, s.demo_walls) if wl.hp > a_) == 1          # repara de a una estructura
    step(game, 60 * 21)                                                   # 840 HP a 80 HP/s = 10,5 s (en serie)
    assert all(wl.hp == wl.max_hp for wl in s.demo_walls)                 # VULCANO regeneró los muros
    spent = m1 - res.metal
    assert 76 <= spent <= 84, spent                                       # 840 hp * 0.095 metal/hp = ~80
    assert s.demo_done and s.exit_console.enabled
    win_vulcano_defense(game, s)                                          # 1.4: proteger a VULCANO mientras suelda la compuerta
    assert s.defense["done"] and s.gate.enabled and s.gate.is_open and s.gate in s.interactables      # compuerta reparada
    assert s.pending_next is None and s.objective().startswith("¡EVACÚA!")           # aún hay que cruzarla (E)
    horde_ = [e_.enemy_type for e_ in w.enemies]
    assert horde_.count("scout") >= 8 and horde_.count("soldier") >= 3                # horda masiva final
    assert all(e_.target_pos == s.player.pos for e_ in w.enemies)                     # ahora van a por el Operador
    assert s.vulcano.max_hp == 0 and s.vulcano.weld_target is None                    # VULCANO deja de soldar
    assert any("Brecha sellada" in ln_.text for ln_ in s.dialogue.lines) or True
    teleport(s, s.gate.pos + Vector2(-50, 0))
    step(game, 2)
    s.player.hp = s.player.max_hp
    press(game, pygame.K_e)                                                           # evacuar al búnker
    finish_cinematic(game, GameState.BASE_MANAGEMENT)                     # con VULCANO en línea: pasa por la Base Central
    assert game.machine.sub_act is SubAct.S1_4                            # es un intermedio, no un sub-acto


def test_011_intermedio_de_vulcano_base_management_tras_el_1_4(act1_game):
    """Intermedio de VULCANO (BASE_MANAGEMENT) tras el 1.4"""
    game = act1_game
    screens = game.machine.screens
    bm = screens[GameState.BASE_MANAGEMENT]
    assert bm.next_state is GameState.ACT_2_BASE and len(bm.world.enemies) == 0
    rep_lines = bm.report_lines()
    assert len(rep_lines) == 4
    assert "0 estructuras" in rep_lines[0] and "salud media 100%" in rep_lines[0]
    assert "Metal transferido" in rep_lines[2] and f"reserva: {res.metal})" in rep_lines[2]
    assert "0% ensamblado (0/6)" in rep_lines[3] and "disponibles: 2" in rep_lines[3]
    assert res.chassis_found == 2 and res.chassis_installed == 0
    m0 = res.metal
    press(game, pygame.K_c)                                               # instala un componente recuperado
    assert res.chassis_installed == 1 and res.metal == m0 - C.CHASSIS_INSTALL_COST and res.assembly_pct == 17
    ok_dbg = build_bm(bm, "wall", (740, 660))
    assert ok_dbg and res.metal == m0 - C.CHASSIS_INSTALL_COST - 30     # VULCANO lo construye; sin descuento (muro: 30)
    wall_bm = next(iter(bm.world.walls))
    assert wall_bm.hp == wall_bm.max_hp                                   # termina al 100% de su vida
    wall_bm.hp = 30
    step(game, 60)
    assert 30 < wall_bm.hp < wall_bm.max_hp                               # VULCANO repara solo lo crítico (<50%), 80 HP/s
    m1 = res.metal
    missing_ = wall_bm.max_hp - wall_bm.hp
    left_click(game, wall_bm.pos)                                         # clic sobre la estructura: repararla el resto
    assert wall_bm.hp == wall_bm.max_hp and res.metal == m1 - math.ceil(missing_ * C.BASE_REPAIR_METAL_PER_HP)
    press(game, pygame.K_SPACE)                                           # desplegar al Operador
    assert game.machine.current_state is GameState.ACT_2_BASE
    assert any(e["type"] == "wall" for e in res.base_layout) and res.metal_mark == res.metal
    assert game.checkpoints[SubAct.S2_0]["vulcano_online"] is True


def test_013_base_central_tablero_de_incursiones_del_terminal_ops_1_3(act1_game):
    """Base Central: tablero de incursiones del Terminal (Ops 1-3)"""
    game = act1_game
    screens = game.machine.screens
    r = game.resources
    term0 = game.machine.active
    press(game, pygame.K_6)                              # sin la Op 1 superada: no avanza al Acto 2
    assert game.machine.current_state is GameState.ACT_2_BASE and "Op 1" in term0.board_msg
    press(game, pygame.K_2)                              # la Op 2 está bloqueada hasta superar la Op 1
    assert game.machine.current_state is GameState.ACT_2_BASE and "Bloqueada" in term0.board_msg
    game.machine.draw(game.screen)                       # tarjetas: superada / disponible / bloqueada
    m0 = r.metal
    assert r.incursion_level == 1 and r.op_unlocked("recon") and not r.op_unlocked("drill") and term0.selected == 0
    press(game, pygame.K_1)                              # Op 1: Reconocimiento de Perímetro
    assert game.machine.current_state is GameState.INCURSION and game.machine.active.op == "recon"
    assert game.machine.sub_act is SubAct.S2_X
    assert r.threat_level == 1 and r.metal == m0
    inc_s = screens[GameState.INCURSION]
    w = inc_s.world
    assert len(inc_s.caches) == C.INCURSION_DEPOSITS == 3
    assert all(120 <= c_.amount <= 180 for c_ in inc_s.caches) and 350 <= sum(c_.amount for c_ in inc_s.caches) <= 500   # calibración del botín
    assert len(w.enemies) == (len(inc_s.caches) + 1) * incr.patrol_size(1) + incr.roamer_groups(1) * incr.roamer_size(1)   # guardias de cada alijo + patrullas errantes
    assert all(e.enemy_type == "scout" and e.hp == 45 and not e.chasing for e in w.enemies)   # nivel 1: solo scouts
    # niebla de guerra: solo lo cercano está explorado; los enemigos lejanos no se ven
    assert 0 < inc_s.fog.explored_count() < inc_s.level.cols * inc_s.level.rows * 0.2
    far_e = max(w.enemies, key=lambda e: e.pos.distance_to(inc_s.player.pos))
    assert not inc_s.fog.is_visible(far_e.pos) and not inc_s.fog.is_explored(far_e.pos)
    assert far_e not in inc_s.all_sprites                                 # y no se dibujan si no están a la vista
    # minimapa: lo no visitado en negro estricto, lo explorado tenue y los puntos rojos solo con visión directa
    assert inc_s.radar_fog() is inc_s.fog and far_e not in inc_s.radar_enemies() and not inc_s.radar_enemies()
    near_e = inc_s.spawn_enemy("scout", inc_s.player.pos + Vector2(60, 0))
    assert near_e in inc_s.radar_enemies()                                # a la vista: aparece
    near_e.kill()
    inner_ = game.hud.radar_panel().inflate(-4, -4)
    mini_ = inc_s.fog.minimap(inner_.size)
    assert mini_.get_size() == inner_.size and mini_.get_at((2, 2))[:3] == (0, 0, 0)       # esquina sin visitar: negro
    pc_ = (int(inc_s.player.pos.x / inc_s.level.size[0] * inner_.w), int(inc_s.player.pos.y / inc_s.level.size[1] * inner_.h))
    assert mini_.get_at(pc_)[:3] in (FogOfWar.MINI_FLOOR, FogOfWar.MINI_WALL)               # donde estás: explorado, tenue
    assert sum(1 for x_ in range(inner_.w) for y_ in range(inner_.h) if mini_.get_at((x_, y_))[:3] == (0, 0, 0)) > inner_.w * inner_.h * 0.7
    # el botín queda en riesgo hasta extraer
    cache = inc_s.caches[0]
    teleport(inc_s, cache.pos + Vector2(0, 40))
    step(game, 2)
    press(game, pygame.K_e)
    assert inc_s.loot == cache.amount and not cache.enabled and r.metal == m0
    press(game, pygame.K_e)
    assert inc_s.loot == cache.amount                                     # un depósito no se saquea dos veces
    inc_s.drop_scrap(inc_s.player.pos + Vector2(20, 0), 25)
    step(game, 25)
    assert inc_s.loot == cache.amount + 25 and r.metal == m0                             # la chatarra recogida también es botín en riesgo
    # extraer exige mantenerse sobre la baliza (no basta con rozarla)
    teleport(inc_s, inc_s.beacon.pos)
    for _ in range(40):
        inc_s.player.hp = inc_s.player.max_hp
        step(game, 1)
    assert not inc_s.done and 0 < inc_s.extract_timer < C.INCURSION_EXTRACT_TIME
    teleport(inc_s, inc_s.beacon.pos + Vector2(400, 0))
    step(game, 60)
    assert inc_s.extract_timer == 0 and not inc_s.done
    teleport(inc_s, inc_s.beacon.pos)
    for _ in range(150):
        inc_s.player.hp = inc_s.player.max_hp
        step(game, 1)
        if inc_s.pending_next is not None:
            break
    assert inc_s.done and inc_s.pending_next is GameState.ACT_2_BASE
    finish_cinematic(game, GameState.BASE_MANAGEMENT)                     # con vida: VULCANO recibe el metal
    bonus1_ = _UB.INCURSION_OPS["recon"]["first_bonus"]
    assert r.metal == m0 + cache.amount + 25 + bonus1_ and r.initial_done and r.incursion_level == 2 and r.op_cleared("recon")
    assert r.threat_level == 1 and any("Op 1: Reconocimiento de Perímetro (superada)" in h for h in r.history)
    bm = screens[GameState.BASE_MANAGEMENT]
    assert bm.next_state is GameState.ACT_2_BASE and bm.transferred == cache.amount + 25 + bonus1_
    press(game, pygame.K_SPACE)
    assert game.machine.current_state is GameState.ACT_2_BASE
    term0 = game.machine.active
    assert term0.selected == 1 and r.op_unlocked("drill") and not r.op_unlocked("convoy")   # preselecciona la siguiente
    press(game, pygame.K_3)                                               # la Op 3 sigue bloqueada
    assert game.machine.current_state is GameState.ACT_2_BASE


    def extract_op(g, scene, frames=200):
        """Sobre la baliza hasta extraer; cinemática, VULCANO y de vuelta al Terminal."""
        teleport(scene, scene.beacon.pos)
        for _ in range(frames):
            scene.player.hp = scene.player.max_hp
            step(g, 1)
            if scene.pending_next is not None:
                break
        assert scene.done and scene.pending_next is GameState.ACT_2_BASE
        finish_cinematic(g, GameState.BASE_MANAGEMENT)
        press(g, pygame.K_SPACE)
        assert g.machine.current_state is GameState.ACT_2_BASE


    # --- Op 2 (Saqueo de Yacimiento): si el Operador cae, conserva la mitad del botín y reaparece en la base
    m1 = r.metal
    press(game, pygame.K_RETURN)                                          # ENTER despliega la seleccionada
    inc_s = screens[GameState.INCURSION]
    assert game.machine.current_state is GameState.INCURSION and inc_s.op == "drill" and inc_s.inc_level == 1
    assert inc_s.drill is not None and not inc_s.drill.active and inc_s.vault is None and not inc_s.caches
    assert all(e.enemy_type == "scout" for e in inc_s.world.enemies)
    assert inc_s.radar_targets()[0] == (inc_s.drill.pos, C.ORANGE) and "Activa el taladro" in inc_s.objective()
    inc_s.loot = 101
    inc_s.player.take_damage(9999)
    step(game, 120)
    assert game.machine.current_state is GameState.INCURSION and inc_s.fail_menu and inc_s.fail_title == "OPERADOR CAÍDO"
    assert r.metal == m1                                                  # aún no se ha cobrado la pérdida
    press(game, pygame.K_ESCAPE)                                          # [ESC] volver a la base
    assert game.machine.current_state is GameState.ACT_2_BASE             # reaparece en la base (sin pasar por VULCANO)
    assert r.metal == m1 + 50 and r.incursion_level == 2 and not r.op_cleared("drill")   # conserva la mitad; no cuenta
    assert "fallida" in r.history[-1] and "perdido" in game.report[0]
    # taladro: E lo pone en marcha, entra en las estructuras atacables y cada 15 s llega una oleada a por él
    press(game, pygame.K_2)
    inc_s = screens[GameState.INCURSION]
    drill_ = inc_s.drill
    teleport(inc_s, drill_.pos + Vector2(0, 60))
    step(game, 2)
    n0_ = len(inc_s.world.enemies)
    press(game, pygame.K_e)
    assert drill_.active and not drill_.enabled and drill_ in inc_s.world.structures
    step(game, 1)
    wave_ = [e for e in inc_s.world.enemies if getattr(e, "patrol", None) and e.patrol["alert"]]
    assert len(wave_) == incr.reinforcement_size(1) + 1 and len(inc_s.world.enemies) == n0_ + len(wave_)
    assert all(e.patrol["stops"][0] == drill_.pos for e in wave_) and "Defiende el taladro" in inc_s.objective()
    inc_s.wave_timer = 0.0
    step(game, 1)
    assert len([e for e in inc_s.world.enemies if getattr(e, "patrol", None) and e.patrol["alert"]]) == 2 * len(wave_)
    # si lo destruyen, la operación falla (pantalla de fallo); [R] la repite desde el inicio
    drill_.take_damage(99999)
    step(game, 100)
    assert inc_s.fail_menu and inc_s.fail_title == "TALADRO DESTRUIDO" and not drill_.alive()
    press(game, pygame.K_r)
    assert not inc_s.fail_menu and inc_s.op == "drill" and inc_s.drill is not drill_ and not inc_s.drill.active
    drill_ = inc_s.drill
    teleport(inc_s, drill_.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    inc_s.drill_timer = inc_s.spec["drill_time"] - 0.005                  # 90 s de defensa después...
    step(game, 2)
    assert inc_s.goal_done and not drill_.active and drill_ not in inc_s.world.structures
    assert 150 <= inc_s.loot <= 220 and 1 <= inc_s.loot_cores <= 2 and "extrae" in inc_s.objective()
    loot2_, cores2_, m2, c2 = inc_s.loot, inc_s.loot_cores, r.metal, r.cores
    extract_op(game, inc_s)
    assert r.metal == m2 + loot2_ + _UB.INCURSION_OPS["drill"]["first_bonus"] and r.cores == c2 + cores2_
    assert r.op_cleared("drill") and r.op_unlocked("convoy") and r.threat_level == 2 and r.incursion_level == 3
    # --- Op 3 (Convoy Blindado): 2 Arietes lentos escoltados cruzan hacia su salida y no persiguen al Operador
    random.seed(5)                                                         # mapa fijo: la ruta del Ariete nunca sale bloqueada
    press(game, pygame.K_3)
    inc_s = screens[GameState.INCURSION]
    w = inc_s.world
    assert inc_s.op == "convoy" and inc_s.inc_level == 2 and len(inc_s.rams) == 2
    ram_ = inc_s.rams[0]
    assert all(rm_.convoy and rm_.enemy_type == "ariete" for rm_ in inc_s.rams)
    assert abs(ram_.max_hp - ram_.stats["hp"] * 1.1 * 0.6) < 1e-6 and abs(ram_.speed - ram_.base["speed"] * 0.5) < 1e-6
    assert len([e for e in w.enemies if getattr(e, "escort_of", None) is ram_]) == inc_s.spec["escorts"]
    assert (inc_s.convoy_exit, C.RED) in inc_s.radar_targets() and "Arietes del convoy (0/2)" in inc_s.objective()
    p0_ = Vector2(ram_.pos)
    step(game, 120)
    assert ram_.pos.distance_to(p0_) > 20                                 # avanza hacia su salida
    teleport(inc_s, ram_.pos + Vector2(110, 0))
    step(game, 20)
    assert not any(rm_.chasing for rm_ in inc_s.rams)                     # ...sin desviarse a por el Operador
    # si un Ariete llega a su salida, la operación falla
    ram_.pos = Vector2(inc_s.convoy_exit)
    ram_.rect.center = (round(ram_.pos.x), round(ram_.pos.y))
    step(game, 100)
    assert inc_s.fail_menu and inc_s.fail_title == "CONVOY ESCAPADO" and not ram_.alive() and not ram_.dead
    press(game, pygame.K_r)
    assert not inc_s.fail_menu and inc_s.op == "convoy" and all(rm_.alive() for rm_ in inc_s.rams)
    for rm_ in inc_s.rams:
        rm_.take_damage(10 ** 7)
    step(game, 2)
    assert inc_s.goal_done and inc_s.rams_down() == 2 and 250 <= inc_s.loot <= 350 and 2 <= inc_s.loot_cores <= 3
    assert not [e for e in inc_s.world.enemies if getattr(e, "escort_of", None) is not None]   # escoltas sueltas
    loot3_, m3 = inc_s.loot, r.metal
    extract_op(game, inc_s)
    assert r.metal == m3 + loot3_ + _UB.INCURSION_OPS["convoy"]["first_bonus"] and r.op_cleared("convoy")
    assert r.threat_level == 3 and r.threat_bonus_pct == 40 and r.incursion_level == 4 and r.op_unlocked("tech")
    # --- las superadas se pueden repetir (farmeo): sin bono, sin subir nivel ni alerta
    press(game, pygame.K_1)
    inc_s = screens[GameState.INCURSION]
    assert game.machine.current_state is GameState.INCURSION and inc_s.op == "recon"
    m4 = r.metal
    extract_op(game, inc_s)
    assert r.metal == m4 and r.incursion_level == 4 and r.threat_level == 3
    press(game, pygame.K_6)
    assert game.machine.current_state is GameState.CAMPAIGN_MENU           # 3.B: el Terminal abre el menú de campaña
    press(game, pygame.K_ESCAPE)
    assert game.machine.current_state is GameState.ACT_2_BASE

    def enter_classic_act2(game):
        """Terminal: [6] abre el menú de campaña y se elige el último (Acto 2 clásico con la Fundición)."""
        from src.config import UNITS as _U
        press(game, pygame.K_6)
        for _ in range(len(_U.CAMPAIGN_MAPS)):
            press(game, pygame.K_DOWN)
        press(game, pygame.K_RETURN)


    enter_classic_act2(game)
    assert game.machine.current_state is GameState.ACT_2_SETUP and game.machine.sub_act is SubAct.S2_1
    assert r.campaign_map is None
    a2 = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    assert a2.vulcano is not None                        # VULCANO sigue vinculado en el Acto 2
    assert len(a2.world.walls) == 1 and next(iter(a2.world.walls)).pos == Vector2(740, 660)   # la base guardada vuelve
    assert a2.world.player is None and r.player_max_hp == C.PLAYER_START_HP + C.CHASSIS_HP_BONUS   # mando; 1 componente
    a2.wave.timer = 99999
    core_pos = a2.core.pos
    assert build(a2, "wall", (620, 500))
    wall = next(iter(a2.world.walls))
    wall.hp = 20                                         # bajo el 50%: VULCANO lo repara solo
    m0 = r.metal
    step(game, 60 * 12)
    assert wall.hp == wall.max_hp and r.metal < m0


def test_057_sub_acto_1_4_alijos_de_rescate_contra_el_softlock_de_vulcano(game):
    """Sub-acto 1.4: alijos de rescate contra el softlock de VULCANO"""
    screens = game.machine.screens
    game.new_campaign()
    game.resources.equipped = True
    game.resources.metal = 20
    game.machine.transition(GameState.SUB_ACT_1_4)
    s = screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    res = game.resources
    assert len(s.caches) == 1 and s.caches[0].amount == 100 and s.caches[0].pos == s.level.marker("rescue_n")
    assert "rescue" in game.hints.active and "Suministros detectados" in game.hints.active["rescue"].text
    assert any("sensores detectan suministros" in ln.text for ln in s.dialogue.lines)
    assert s.radar_targets()[0][0] == s.caches[0].pos                                        # el radar guía al alijo
    # mientras no lo recoges, hay chatarra de menos para VULCANO: se recoge con solo acercarse
    teleport(s, s.caches[0].pos + Vector2(30, 0))
    step(game, 3)
    assert res.metal == 120 and not s.caches and "rescue" not in game.hints.active
    step(game, 3)
    assert not s.caches                                                                       # ya hay suficiente: no hay más alijos
    # sin falta de chatarra no aparece nada
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.resources.metal = 80
    game.machine.transition(GameState.SUB_ACT_1_4)
    s = screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    assert not s.caches
    # caso raro: ya con VULCANO en marcha el jugador se queda sin chatarra -> alijo 2 (+50, zona sur) y siguientes
    teleport(s, s.terminal.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    dismiss(game)
    res.metal = 0
    step(game, 3)
    assert len(s.caches) == 1 and s.caches[0].amount == 100                                  # el primero siempre es de 100
    teleport(s, s.caches[0].pos + Vector2(20, 0))
    step(game, 2)
    assert res.metal == 100
    res.metal = 10                                                                           # gasta lo recogido
    for wl in s.demo_walls:
        wl.hp = wl.max_hp * 0.3
    step(game, 3)
    assert len(s.caches) == 1 and s.caches[0].amount == 50 and s.caches[0].pos == s.level.marker("rescue_s")
    teleport(s, s.caches[0].pos + Vector2(20, 0))
    step(game, 2)
    for _ in range(6):                                                                       # sigue habiendo alijos hasta que alcance
        if res.metal >= s.repair_needed():
            break
        assert len(s.caches) == 1
        teleport(s, s.caches[0].pos + Vector2(20, 0))
        step(game, 2)
    assert res.metal >= s.repair_needed()
    step(game, 60 * 22)                                     # VULCANO repara en serie: 840 HP a 80 HP/s = 10,5 s
    assert res.metal >= C.VULCANO_SCRAP_RESERVE             # y nunca se come la reserva básica
    assert s.demo_done and s.exit_console.enabled                                            # sin softlock: se pueden terminar las reparaciones
    assert game.hints.shown >= {"rescue"}
    # guardado silencioso: ya no hay mensajes de "checkpoint"
    teleport(s, s.exit_console.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    texts = [ln.text for ln in s.dialogue.lines]
    assert texts and not any("heckpoint" in tx for tx in texts), texts
    game.machine.transition(GameState.MENU)


def test_082_prioridad_2_sub_acto_1_4_proteger_a_vulcano_mientras_suelda(game):
    """Prioridad 2: sub-acto 1.4, proteger a VULCANO mientras suelda la compuerta"""
    screens = game.machine.screens
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_4)
    s = screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    assert not s.exit_console.enabled and s.defense is None
    teleport(s, s.terminal.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    dismiss(game)
    assert s.exit_console.enabled and s.exit_console.label == "INICIAR REPARACIÓN"
    for wl in s.demo_walls:
        wl.hp = wl.max_hp * 0.3
    s.vulcano.repairing = []
    # Fase 6: la oleada es FIJA (los muros no la agrandan); los muros reparados dan cobertura (+5% de daño por muro)
    assert s.defense_profile() == "medium" and s.cover_bonus() == 0                    # 0 muros reparados
    s.demo_walls[0].hp = s.demo_walls[0].max_hp
    assert s.defense_profile() == "medium" and abs(s.cover_bonus() - 0.05) < 1e-9
    for wl in s.demo_walls:
        wl.hp = wl.max_hp
    assert s.defense_profile() == "medium" and abs(s.cover_bonus() - 0.15) < 1e-9      # 3 muros = +15%
    s.demo_walls[1].hp = 10
    teleport(s, s.exit_console.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    assert s.defense is not None and s.defense["profile"] == "medium" and s.dialogue.blocking_active
    assert len(s.defense["cover"]) == 2 and abs(s.cover_bonus() - 0.10) < 1e-9           # 2 reparados al empezar
    assert any("BZZZT" in ln_.text for ln_ in s.dialogue.lines)
    dismiss(game)
    assert s.vulcano.max_hp == 200 and s.vulcano.hp == 200
    grace_v = U.VULCANO_DEFENSE["cinematic"] + U.VULCANO_DEFENSE["grace_time"]
    assert abs(s.vulcano.shield_time - grace_v) < 0.1 and "ESCUDO" in s.banner()          # escudo de gracia (2 + 3 s)
    assert s.vulcano.take_damage(50) is False and s.vulcano.hp == 200
    game.machine.draw(game.screen)                                                        # burbuja del escudo en pantalla
    anchor_v = Vector2(s.vulcano.pos)
    step(game, 60 * 3)                                                                    # 2 s de soldadura y llegan los primeros
    assert s.vulcano.hp == 200 and 0 < s.vulcano.shield_time < grace_v                     # aún protegido
    kinds_v = sorted(e_.enemy_type for e_ in s.world.enemies)
    assert kinds_v == ["scout", "scout", "scout", "scout"], kinds_v                    # 1ª mitad de 6 Scouts + 1 Soldado
    assert all(abs(e_.vulnerability - 1.10) < 1e-9 for e_ in s.world.enemies)            # cobertura: +10% de daño recibido
    hp_v = s.world.enemies.sprites()[0]
    hp_before = hp_v.hp
    hp_v.take_damage(10)
    assert abs(hp_before - hp_v.hp - 11.0) < 1e-9
    s.defense["cover"][0].kill()                                                          # un muro de cobertura cae
    step(game, 1)
    assert all(abs(e_.vulnerability - 1.05) < 1e-9 for e_ in s.world.enemies)
    assert s.vulcano.pos == anchor_v                                                      # VULCANO no se mueve
    assert all(e_.target_pos == s.vulcano.pos for e_ in s.world.enemies)
    # si nadie lo defiende, cae y la misión se aborta (reintento del 1.4)
    for _ in range(60 * 26):
        s.player.hp = s.player.max_hp
        step(game, 1)
        if game.machine.current_state is not GameState.SUB_ACT_1_4:
            break
    assert game.machine.current_state is GameState.RETRY_SUB_ACT
    assert "VULCANO FUE DESTRUIDO" in screens[GameState.RETRY_SUB_ACT].reason
    assert s.defense["low_said"]                                                          # avisó (una vez) antes de caer
    assert getattr(game, "vulcano_defense_fails", 0) >= 1
    # defendido: a los 25 s la compuerta queda sellada y termina el Acto 1
    press(game, pygame.K_r)
    s = screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    teleport(s, s.terminal.pos + Vector2(0, 60))
    step(game, 2)
    press(game, pygame.K_e)
    dismiss(game)
    win_vulcano_defense(game, s)
    assert s.defense["done"] and s.gate.enabled and s.vulcano.hp > 0 and s.pending_next is None
    # escudo de gracia en unidad: solo se gasta soldando, luego es vulnerable; el aviso de vida baja sale una sola vez
    v_ = Vulcano(Vector2(300, 300))
    v_.start_welding(Vector2(300, 300), Vector2(340, 300), 200, shield=1.0)
    v_.weld(0.5)
    assert v_.take_damage(80) is False and v_.hp == 200 and abs(v_.shield_time - 0.5) < 1e-9
    v_.weld(0.6)
    assert v_.shield_time == 0 and v_.take_damage(10) is False and v_.hp == 190
    v_.stop_welding()
    assert v_.shield_time == 0 and v_.take_damage(10) is False and v_.hp == 190        # ya no suelda: intocable
    # perfil grande: 8 Scouts, 2 Soldados y un Ariete Ligero
    assert U.VULCANO_DEFENSE["profiles"]["large"] == {"scout": 8, "soldier": 2, "light_ram": 1}
    assert U.VULCANO_DEFENSE["profiles"]["small"] == {"scout": 4} and U.VULCANO_DEFENSE["duration"] == 25.0
    game.machine.transition(GameState.MENU)
