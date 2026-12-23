"""Interfaz: HUD, tooltips, diálogos, audio, arte procedural y legibilidad."""
import json as _json11
import logging
import os
import pathlib
import random
import tempfile
import time as _time14
import wave as _wave14

import pygame
from pygame.math import Vector2

import config as C
from src.config import UNITS as _U16, UNITS as U
from src.core import audio_manager as _am14, sfx as _sfx
from src.core.asset_manager import ASSET_FOLDERS, AssetManager, assets as shared_assets, fit_size, IMAGES_ROOT, PORTRAIT_FILES
from src.core.audio_manager import audio as _audio14
from src.entities import pickup_art as pa
from src.entities.alloy_item import AlloyItem
from src.entities.ammo import AmmoBox
from src.entities.boss import LightRam
from src.entities.building import Building, create_building as _create_b
from src.entities.chassis import ChassisPart
from src.entities.core_item import CoreItem
from src.entities.drones import AttackDrone as _AttackDrone
from src.entities.enemy import Enemy
from src.entities.factory import drone_stats as _drone_stats, drone_stats as _ds16
from src.entities.interactable import Hatch, Locker as _Locker, Terminal
from src.entities.obstacle import DashBarrier as _DB
from src.entities.player import Player
from src.entities.power import PowerPylon
from src.entities.scavenger import ScavengerDrone
from src.entities.scrap import ScrapItem
from src.entities.vulcano import Vulcano
from src.managers.resource_manager import ResourceManager
from src.managers.state_machine import GameState
from src.map import levels
from src.map.game_map import Camera, GameMap
from src.mechanics import combat, vulcan_advisor as VA
from src.mechanics.wave import Wave
from src.ui import combat_feedback as cf, dialogue_box, entity_art, fade as _fade20, structure_art as sart, terrain_art as terrain
from src.ui.dialogue_box import DialogueBox, DialogueBox as _DB14
from src.ui.hints import HintManager
from src.ui.hud import HUD
from src.ui.tooltips import building_card, DELAY_MS, drone_card as _dc16, enemy_card as _ec16, node_card, pickup_card, pickup_under, TooltipManager

from helpers import build, dismiss, held, Keys, mouse, mpos, new_act2, press, right_click, SAVE_TMP, step, teleport


def test_003_consola_de_dialogos():
    """Consola de diálogos"""
    box = DialogueBox()
    box.say("AURA", "hola piloto", 2.0)
    box.update(0.05)
    assert not box.blocking_active and 0 < box.lines[0].shown < len("hola piloto")   # teletipo
    box.update(1.0)
    assert box.lines[0].revealed
    box.update(3.0)
    assert not box.lines                                 # caduca sin pausar nada
    box.say("VULCANO", "cinemática", 1.0, blocking=True)
    box.say("SISTEMA", "segunda", 1.0, blocking=True)
    box.update(5.0)
    assert box.blocking_active and box.current_blocking.sender == "VULCANO"       # no caduca
    box.advance()
    assert box.current_blocking.sender == "SISTEMA"      # se muestran de una en una
    box.update(5.0)
    box.advance()
    box.advance()
    assert not box.blocking_active


def test_027_mentor_vulcano_hitos_reactivos_triada_economia_balista(game):
    """Mentor VULCANO: hitos reactivos (Tríada, Economía, Balista, Mejoras), subsidio, ESC y autoguardado"""
    screens = game.machine.screens
    VA.ENABLED = True
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r11 = game.resources
    r11.vulcano_online = r11.equipped = r11.aura_linked = True
    r11.campaign_run.player_name, r11.campaign_run.named = "Morfeo", True
    r11.metal = 5                                                                     # casi sin chatarra
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm11 = screens[GameState.BASE_MANAGEMENT]
    adv11 = bm11.advisor
    assert adv11.key == "triad" and adv11.phase == "intro" and adv11.modal and "Morfeo" in adv11.lines[0]
    game.machine.draw(game.screen)
    press(game, pygame.K_SPACE)                                                       # la explicación es modal: no despliega
    assert game.machine.current_state is GameState.BASE_MANAGEMENT
    for _ in range(len(adv11.lines)):
        press(game, pygame.K_RETURN)
    assert adv11.phase == "step" and adv11.step == ("build", "pylon") and bm11.build_choice == "pylon"
    assert bm11.build_guard("foco") and bm11.build_guard("wall") and bm11._cost("pylon") == 0      # solo el pilón, gratis
    far11 = bm11._ghost_rect("pylon", bm11.CC_POS + Vector2(-140, 0))
    assert "zona marcada" in bm11.build_guard("pylon", far11)                       # fuera de la zona: no
    for btype_, off_ in (("pylon", (-40, 0)), ("wall", (90, 0)), ("tower", (10, 50))):
        assert adv11.step == ("build", btype_) and bm11._cost(btype_) == 0
        bm11.build_choice = btype_
        bm11._try_build(adv11.zone[0] + Vector2(off_))
        for _ in range(60 * 20):
            bm11.update(1 / 60)
            if adv11.step != ("build", btype_):
                break
    assert adv11.phase == "trial" and r11.metal == 5                                  # subsidio: nada en rojo
    seen11 = 0
    for _ in range(60 * 40):
        bm11.update(1 / 60)
        seen11 = max(seen11, len(bm11.world.enemies))
        assert all(b_.hp >= 1 for b_ in bm11.world.structures)
        if adv11.phase != "trial":
            break
    game.machine.draw(game.screen)
    assert seen11 >= 1 and adv11.phase == "outro" and not bm11.world.enemies          # 3 Scouts derrotados
    assert all(b_.hp == b_.max_hp and b_.hp_floor == 0 for b_ in bm11.world.structures)   # VULCANO lo deja como nuevo
    press(game, pygame.K_RETURN)
    assert "triad" in r11.campaign_run.tutorial_done and adv11.key is None
    save11 = _json11.load(open(os.path.join(SAVE_TMP, "Morfeo.json"), encoding="utf-8"))
    assert "triad" in save11["campaign_run"]["tutorial_done"]              # autoguardado con el hito
    # Mejoras In-Situ: tras la incursión inicial, la torreta marcada se especializa gratis aunque la ruta no esté desbloqueada
    r11.initial_done = True
    assert adv11.start_next() == "upgrade"
    for _ in range(len(adv11.lines)):
        press(game, pygame.K_RETURN)
    assert adv11.target is not None and not r11.route_unlocked("tower", "A")
    bm11.open_menu(adv11.target)
    i11 = [o_["action"][0] for o_ in bm11.menu.options].index("route")
    assert bm11.menu.options[i11]["scrap"] == 0 and bm11.menu_choose(i11) and adv11.target.route == "A" and r11.metal == 5
    bm11.menu = None
    for _ in range(60 * 40):
        bm11.update(1 / 60)
        if adv11.phase == "outro":
            break
    assert adv11.phase == "outro" and not r11.route_unlocked("tower", "A")          # la tecnología sigue por desbloquear
    press(game, pygame.K_RETURN)
    assert r11.campaign_run.tutorial_done == {"triad", "upgrade"}
    # Economía y Balista se activan solos al desbloquear su estructura (sin pasar por la explicación: ESC la salta)
    r11.incursion_level = 3
    assert adv11.start_next() == "economy"
    press(game, pygame.K_ESCAPE)                                                      # salta: juego libre, hito registrado
    assert adv11.key is None and "economy" in r11.campaign_run.tutorial_done and bm11.build_guard("foco") is None
    r11.campaign_run.completed_maps.add("map_1_infiltration")
    assert adv11.start_next() == "heavy"
    adv11.abort()                                                                     # salir a mitad: no se marca
    assert "heavy" not in r11.campaign_run.tutorial_done and adv11.start_next() == "heavy"
    press(game, pygame.K_ESCAPE)
    assert adv11.start_next() is None
    # un hito a medias no rompe el despliegue
    game.new_campaign()
    r11 = game.resources
    r11.vulcano_online = True
    game.machine.transition(GameState.MENU)
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm11 = screens[GameState.BASE_MANAGEMENT]
    assert bm11.advisor.key == "triad"
    bm11.deploy()
    assert game.machine.current_state is GameState.ACT_2_BASE and "triad" not in r11.campaign_run.tutorial_done
    VA.ENABLED = False
    game.machine.transition(GameState.MENU)


def test_030_audio_audiomanager_hibrido_archivo_sintesis_canales_modo(game):
    """Audio: AudioManager híbrido (archivo / síntesis), canales, modo silencioso y eventos enlazados"""
    screens = game.machine.screens
    # en pruebas (vídeo dummy) el gestor queda en silencio: no suena ni falla, pero registra lo pedido
    assert _audio14.enabled is False and _audio14.play("rifle") is False and _audio14.played("rifle")
    assert _audio14.play("no_existe") is False
    assert all(len(_audio14.synth(n_)) > 100 for n_ in _am14.SOUNDS)                    # todo efecto tiene respaldo sintetizado
    # con un mixer de verdad (driver de audio dummy de SDL): canales reservados, archivo si existe y síntesis si no
    real_driver14 = pygame.display.get_driver
    pygame.display.get_driver = lambda: "windows"
    sfx_dir14 = _am14.SFX_DIR
    try:
        tmp14 = tempfile.mkdtemp(prefix="rr_sfx_")
        _am14.SFX_DIR = tmp14
        w14 = _wave14.open(os.path.join(tmp14, "rifle.wav"), "wb")
        w14.setnchannels(1); w14.setsampwidth(2); w14.setframerate(22050)
        w14.writeframes(_am14.tone(0.05, ((500, 1.0),), 30).tobytes()); w14.close()
        am14 = _am14.AudioManager()
        if am14.enabled:                                                             # (si el equipo no tiene mixer, se omite)
            assert am14.play("rifle") and am14.sources["rifle"] == "file"           # archivo real
            assert am14.play("dash") and am14.sources["dash"] == "synth"            # respaldo sintetizado
            am14._last["rifle"] = _time14.monotonic()                                # recién sonado (sin depender del reloj)
            assert not am14.play("rifle")                                            # separación mínima: no se amontona
            assert am14.play_music("menu") and am14.music_source == "synth" and am14.music_track == "menu"
            am14.set_music_volume(0.2); am14.set_sfx_volume(3)
            assert am14.sfx_volume == 1.0 and am14.music_volume == 0.2
            am14.stop_music(fade_ms=0)
            assert am14.music_track is None and pygame.mixer.get_num_channels() >= 16
    finally:
        _am14.SFX_DIR = sfx_dir14
        pygame.display.get_driver = real_driver14
    os.environ["RR_AUDIO"] = "off"
    assert _am14.AudioManager().enabled is False                                     # RR_AUDIO=off: modo silencioso
    del os.environ["RR_AUDIO"]
    # --- eventos de la fase 1
    t14 = _time14.monotonic()
    game.machine.transition(GameState.MENU)
    assert _audio14.music_track == "menu"                                            # música del menú
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_3)
    s14 = screens[GameState.SUB_ACT_1_3]
    dismiss(game)
    assert _audio14.music_track is None                                              # al salir del menú se apaga
    p14 = s14.player
    p14.projectile_groups = (pygame.sprite.Group(),)
    p14.shoot()
    assert _audio14.played("rifle", t14)                                             # disparo del rifle
    keys14 = Keys()
    keys14[pygame.K_LSHIFT] = True
    p14._update_dash(1 / 60, keys14, Vector2(1, 0))
    assert _audio14.played("dash", t14)                                              # Dash
    p14.dash_timer, p14.is_invulnerable = 0.0, False                                 # fin del Dash: ya recibe golpes
    p14.take_damage(10)
    assert _audio14.played("hit", t14) and not _audio14.played("block_break", t14)  # impacto, sin perder bloque
    p14.take_damage(40)
    assert _audio14.played("block_break", t14)                                       # se vació un bloque
    game.resources.medkits = 1
    press(game, pygame.K_h)
    assert _audio14.played("medkit", t14) and game.resources.medkits == 0          # [H] botiquín
    press(game, pygame.K_SPACE)
    assert s14.paused and _audio14.played("build_mode", t14)                         # [ESPACIO] Modo Construcción
    press(game, pygame.K_SPACE)
    assert _audio14.played("build_mode_off", t14)
    t15 = _time14.monotonic()
    s14.build_choice = "pylon"
    s14._try_build(s14.core.pos + Vector2(80, 80))
    s14.build_choice = None
    assert _audio14.played("place", t15) and _audio14.played("pylon_link", t15)     # colocar y enganchar el pilón a la red
    game.machine.transition(GameState.MENU)
    t16 = _time14.monotonic()
    db14 = _DB14()
    db14.say("AURA", "Hola piloto, aquí AURA.", blocking=True)
    db14.say("VULCANO", "Reporte de VULCANO listo.")
    for _ in range(30):
        db14.update(1 / 60)
    assert _audio14.played("text_aura", t16) and _audio14.played("text_vulcano", t16)   # teletipo de los diálogos


def test_033_tooltips_de_unidades_drones_aliados_y_hostiles_reticula_y(game):
    """Tooltips de unidades: drones aliados y hostiles, retícula y desglose de la escuadra"""
    a16 = new_act2(game, metal=3000)
    assert a16.fleet_breakdown() == ""                                                # sin Fábrica no hay escuadra
    assert build(a16, "pylon", (540, 620)) and build(a16, "fabrica", (640, 720))
    a16.factory.build_left = 0
    for k_ in ("attack", "attack", "bomber", "recon"):
        a16.world.drones.add(a16.factory._spawn_drone(k_))
    assert a16.fleet_breakdown() == "Asalto: 2 · Bombardero: 1 · Recon: 1 · Soldado: 0"
    step(game, 2)
    d16 = next(d_ for d_ in a16.world.drones if d_.kind == "attack")
    r16 = next(d_ for d_ in a16.world.drones if d_.kind == "recon")
    assert d16.display_name == "Dron de Asalto Mk.I" and d16.activity == "Patrullando"
    assert _ds16("attack", {_U16.DRONE_TYPES["attack"]["upgrade_name"]})["mk"] == 2                 # con la mejora: Mk.II
    # tarjeta del dron: nombre y clase, mini-barra de HP con su valor y estado operativo
    d16.hp = d16.max_hp - 40
    c16 = _dc16(d16)
    assert c16["title"] == "DRON DE ASALTO MK.I" and c16["color"] == C.CYAN
    assert c16["rows"][0][0] == "bar" and c16["rows"][0][3] == f"HP: {int(d16.max_hp) - 40}/{int(d16.max_hp)}"
    assert ("text", "Estado: Patrullando", C.WHITE) in c16["rows"]
    r16.carried_scrap = 10
    step(game, 1)
    assert r16.activity == "Regresando con 10 de chatarra" and "aéreo" in _dc16(r16)["rows"][2][1]
    # hover: la tarjeta sale al instante (sin el retardo de 0,5 s) con la retícula bajo la unidad
    spot16 = a16.camera.to_world((520, 300))
    d16.pos = Vector2(spot16)
    d16.rect.center = (round(d16.pos.x), round(d16.pos.y))
    mpos[0], mpos[1] = 520, 300
    key16, card16 = a16.hover_card((520, 300))
    assert key16 == ("unit", id(d16)) and card16["title"].startswith("DRON DE ASALTO")
    game.machine.draw(game.screen)
    assert a16.hovered_unit is d16
    # enemigo a la vista: identificación en naranja/rojo con su vida restante y lo que hace
    e16 = Enemy("soldier", spot16 + Vector2(160, 0), a16.CC_POS, a16.world.enemies)
    e16.world = a16.world
    a16.world.enemies.add(e16)
    a16.world.targets.add(e16)
    e16.hp = e16.max_hp - 30
    assert a16.fog.is_revealed(e16.pos)
    k16, ce16 = a16.hover_card(tuple(a16.camera.to_screen(e16.pos)))
    assert k16 == ("unit", id(e16)) and ce16["title"] == "SOLDADO RENEGADO" and ce16["color"] == C.ORANGE
    assert ce16["rows"][0][2] == C.RED and ce16["rows"][0][3] == f"HP: {int(e16.max_hp) - 30}/{int(e16.max_hp)}"
    mpos[0], mpos[1] = [round(v_) for v_ in a16.camera.to_screen(e16.pos)]
    game.machine.draw(game.screen)
    assert a16.hovered_unit is e16
    # bajo la niebla no se identifica nada
    far16 = Vector2(a16.map_w - 60, 60)
    assert not a16.fog.is_revealed(far16)
    e16.pos = Vector2(far16)
    e16.rect.center = (round(far16.x), round(far16.y))
    assert a16.unit_under_cursor(far16) is None
    sc16 = ScavengerDrone(spot16 + Vector2(0, 120))
    cs16 = _ec16(sc16)
    assert cs16["title"] == "DRON CARROÑERO" and cs16["rows"][0][3].startswith("HP: ")
    # atacando: el estado del dron lo refleja
    e16.pos = Vector2(a16.factory.pos) + Vector2(120, 0)
    e16.rect.center = (round(e16.pos.x), round(e16.pos.y))
    step(game, 2)
    assert d16.activity == "Atacando objetivo"
    mpos[0], mpos[1] = 640, 300
    game.machine.transition(GameState.MENU)


def test_037_base_central_el_reporte_las_ayudas_y_el_mentor_se_desvanecen(game):
    """Base Central: el reporte, las ayudas y el Mentor se desvanecen"""
    screens = game.machine.screens
    game.new_campaign()
    r20 = game.resources
    r20.vulcano_online = r20.equipped = r20.aura_linked = True
    mpos[0], mpos[1] = 900, 400                                                               # lejos del reporte
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm20 = screens[GameState.BASE_MANAGEMENT]
    assert bm20.report_fade.alpha == 255 and bm20.help_fade.alpha == 255
    step(game, 60 * 7 - 6)
    assert bm20.report_fade.alpha == 255 and bm20.help_fade.alpha == 255                     # 7 s legibles
    step(game, 51)                                                                            # ~0,75 s del fade de 1,5 s
    assert 60 < bm20.report_fade.alpha < 200 and 60 < bm20.help_fade.alpha < 200
    step(game, 60)
    assert bm20.report_fade.alpha == 0 and bm20.help_fade.alpha == 0                          # desaparecen del todo
    press(game, pygame.K_h)                                                                   # [H] los recupera
    assert bm20.report_fade.alpha == 255 and bm20.help_fade.alpha == 255
    step(game, 60 * 9)
    assert bm20.report_fade.alpha == 0
    rr20 = game.hud.base_report_rect(bm20.report_lines())
    mpos[0], mpos[1] = rr20.center                                                            # ratón sobre el reporte: vuelve
    step(game, 60 * 10)
    assert bm20.report_fade.alpha == 255 and bm20.help_fade.alpha == 0
    mpos[0], mpos[1] = 640, 300
    # el HUD dibuja el reporte y las ayudas según su opacidad (opaco / medio / nada)
    px20 = []
    for a_ in (255, 128, 0):
        s_ = pygame.Surface((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
        s_.fill((90, 90, 90))
        game.hud.draw_base(s_, bm20.report_lines(), None, bm20.build_menu, bm20._cost, r20, [], bm20.dialogue, a_, a_)
        px20.append((tuple(s_.get_at((rr20.x + 3, rr20.y + 3)))[:3], s_.get_at((rr20.x, rr20.y))[:3]))
    assert px20[2][0] == (90, 90, 90) and px20[0][0] != px20[1][0] != px20[2][0]               # el fondo del panel se aclara
    assert px20[0][1] == C.ORANGE and px20[2][1] == (90, 90, 90)                                # el borde naranja desaparece
    plain20 = pygame.Surface((40, 20))                                                        # sin alpha por píxel: no falla
    plain20.fill(C.ORANGE)
    dst20 = pygame.Surface((40, 20))
    _fade20.blit_faded(dst20, plain20, (0, 0), 100)
    assert plain20.get_alpha() is None and 0 < dst20.get_at((5, 5))[0] < C.ORANGE[0]       # el original no cambia
    # --- Mentor VULCANO: al saltar la explicación se desvanece en vez de cortarse
    VA.ENABLED = True
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r20 = game.resources
    r20.vulcano_online = r20.equipped = r20.aura_linked = True
    r20.campaign_run.player_name, r20.campaign_run.named = "Morfeo", True
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    adv20 = screens[GameState.BASE_MANAGEMENT].advisor
    assert adv20.modal
    step(game, 2)
    press(game, pygame.K_ESCAPE)                                                              # [ESC] salta el tutorial
    assert not adv20.active
    step(game, 1)
    assert adv20.ghost is not None and adv20.ghost[2].alpha == 255
    step(game, 45)
    assert 0 < adv20.ghost[2].alpha < 255                                                     # se está desvaneciendo
    step(game, 60)
    assert adv20.ghost is None                                                                # 1,5 s después: fuera
    # [ENTER] hasta cerrar la explicación: el cuadro grande se desvanece bajo el del objetivo
    adv20.start("triad")
    assert adv20.modal
    step(game, 1)
    for _ in range(len(adv20.lines)):
        press(game, pygame.K_RETURN)
    assert adv20.phase == "step"
    step(game, 1)
    assert adv20.ghost is not None and adv20.ghost[0].get_height() == 132
    VA.ENABLED = False
    game.machine.transition(GameState.MENU)


def test_051_pausa_tactica_espacio_dt_0_con_el_hud_visible(game):
    """Pausa táctica (ESPACIO): dt = 0 con el HUD visible"""
    screens = game.machine.screens
    a2 = new_act2(game, metal=1000)
    w = a2.world
    a2.wave.timer = 50.0
    en = Enemy("scout", (900, 600), a2.CC_POS, w.enemies)
    en.always_active = True
    w.enemies.add(en); w.all_sprites.add(en); w.targets.add(en)
    step(game, 30)
    press(game, pygame.K_SPACE)
    assert a2.paused
    snap = (a2.wave.timer, Vector2(en.pos), len(w.bullets))
    held[pygame.K_d] = True
    mouse[0] = False
    step(game, 120)
    assert (a2.wave.timer, Vector2(en.pos), len(w.bullets)) == snap                           # todo congelado
    a2.build_choice = "wall"                                              # ...pero se puede construir en pausa
    n0 = len(w.structures)
    mouse[0] = True
    cell = Vector2(620, 500) - a2.camera.offset
    mpos[0], mpos[1] = int(cell.x), int(cell.y)
    step(game, 3)
    mouse[0] = False
    a2.build_choice = None
    assert len(w.structures) == n0 + 1 and a2.wave.timer == snap[0]
    held.clear()
    frame_p = pygame.Surface((1280, 720))
    a2.draw(frame_p)                                                      # el HUD sigue dibujándose
    press(game, pygame.K_SPACE)
    assert not a2.paused
    step(game, 30)
    assert a2.wave.timer < snap[0] and en.pos != snap[1]
    # la pausa también rige en el Acto 1; avanzar un diálogo con ESPACIO no la activa
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    press(game, pygame.K_SPACE)                                           # avanza el diálogo narrativo
    assert not s.paused
    dismiss(game)
    assert not s.paused
    pos_a = Vector2(s.player.pos)
    press(game, pygame.K_SPACE)
    assert s.paused
    held[pygame.K_d] = True
    step(game, 60)
    assert s.player.pos == pos_a
    held.clear()
    press(game, pygame.K_SPACE)
    held[pygame.K_d] = True
    step(game, 20)
    held.clear()
    assert not s.paused and s.player.pos.x > pos_a.x


def test_052_hints_contextuales_una_sola_vez_sin_bloquear(game):
    """Hints contextuales: una sola vez, sin bloquear"""
    screens = game.machine.screens
    hm = HintManager()
    assert hm.show("x", "texto", "wasd") and not hm.show("x", "texto", "wasd")      # una sola vez
    hm.update(9.9)
    assert "x" in hm.active
    hm.update(0.2)
    assert "x" not in hm.active and not hm.show("x", "texto", "wasd")               # caduca a los 10 s y no vuelve
    hm.show("y", "otro", "e")
    hm.done("y")
    assert "y" not in hm.active
    game.machine.transition(GameState.MENU)
    press(game, pygame.K_RETURN)
    s = screens[GameState.SUB_ACT_1_1]
    dismiss(game)
    step(game, 3)
    assert "wasd" in game.hints.active and not s.dialogue.blocking_active           # no bloquea el juego
    held[pygame.K_d] = True
    step(game, 3)
    held.clear()
    assert "wasd" not in game.hints.active                                          # desaparece tras mover
    assert "shoot" not in game.hints.shown                                          # sin rifle aún no se enseña a disparar
    teleport(s, s.locker.pos + Vector2(30, 0))
    step(game, 2)
    press(game, pygame.K_e)
    step(game, 2)
    assert "shoot" in game.hints.active
    mouse[0] = True
    step(game, 3)
    mouse[0] = False
    assert "shoot" not in game.hints.active
    frame_h = pygame.Surface((1280, 720))
    game.hints.show("dibujo", "prueba de dibujo", "r_click", blink=True)
    for icon in ("wasd", "click_left", "click_right", "e", "space", "r_click"):
        game.hints.show("i_" + icon, icon, icon)
    s.draw(frame_h)                                                                 # todos los íconos se dibujan
    game.hints.clear_active()
    # Acto 2: construir, menú derecho, pausa, reparar, recoger y Aegis
    a2 = new_act2(game, metal=1000)
    w = a2.world
    assert "build" in game.hints.active and "pause" in game.hints.active
    assert build(a2, "wall", (620, 500))
    a2.on_built(next(iter(w.walls)))                                                # build() usa _try_build, que ya lo llama
    assert "build" not in game.hints.active and "right_menu" in game.hints.active
    wall = next(iter(w.walls))
    right_click(game, wall.pos)
    assert "right_menu" not in game.hints.active
    a2.close_menu()
    assert build(a2, "tower", (700, 700))
    assert "turret_upgrade" in game.hints.active
    wall.hp = wall.max_hp * 0.5
    step(game, 40)
    assert "repair" in game.hints.active                                            # primer muro dañado
    held[pygame.K_r] = True
    step(game, 2)
    held.clear()
    assert "repair" not in game.hints.active
    # modo Comandante: lo que cae no se recoge a mano; la base lo recoge sola tras AUTO_COLLECT_DELAY s (si no lo roban)
    sc_h = a2._drop_scrap(a2.CC_POS + Vector2(90, 0), 30)
    m0 = game.resources.metal
    step(game, 2)
    assert sc_h.alive() and "scrap" not in game.hints.active                       # (ya no hay aviso de «E para recoger»)
    step(game, int(60 * C.AUTO_COLLECT_DELAY))
    assert not sc_h.alive() and game.resources.metal >= m0 + 30
    assert build(a2, "fabrica", (640, 720))
    a2.factory.build_left = 0
    game.hints.update(11)
    assert not game.hints.active
    # solo una vez: reiniciar el sub-acto no repite los hints ya vistos
    assert "build" in game.hints.shown


def test_059_controles_unificados_clic_izq_construye_clic_der_menu_de_la(game):
    """Controles unificados: clic izq. construye; clic der. menú de la estructura u orden a los drones"""
    screens = game.machine.screens
    a2 = new_act2(game, metal=1000)
    w = a2.world
    cam_off = Vector2(a2.camera.offset)
    cell_px = Vector2(740, 500) - cam_off
    mpos[0], mpos[1] = int(cell_px.x), int(cell_px.y)
    a2.build_choice = "wall"
    mouse[0] = True
    step(game, 10)
    mouse[0] = False
    assert len(w.walls) == 1 and len(w.bullets) == 0                              # con un edificio elegido, el clic construye
    wall = next(iter(w.walls))
    a2.build_choice = None
    mouse[0] = True
    step(game, 8)
    mouse[0] = False
    assert len(w.bullets) == 0 and len(w.walls) == 1                              # modo Comandante: sin rifle que dispare
    right_click(game, wall.pos)
    assert a2.menu is not None
    a2.close_menu()
    a2.build_choice = "tower"
    right_click(game, wall.pos)                                                   # clic der. sobre una estructura: deselecciona y abre su menú
    assert a2.build_choice is None and a2.menu is not None
    a2.close_menu()
    # Base Central: también se construye con clic izquierdo, y los botones no construyen debajo
    game.new_campaign()
    game.resources.vulcano_online = True
    game.resources.metal = 500
    game.machine.transition(GameState.SUB_ACT_1_4)
    game.advance(GameState.ACT_2_BASE)
    bm = screens[GameState.BASE_MANAGEMENT]
    bm.dialogue.advance()
    bm.build_choice = "wall"
    btn = bm.buttons["deploy"].center
    mpos[0], mpos[1] = btn
    mouse[0] = True
    step(game, 5)
    assert len(bm.world.walls) == 0                                               # sobre un botón no construye
    cell_px = Vector2(740, 660) - bm.camera.offset
    mpos[0], mpos[1] = int(cell_px.x), int(cell_px.y)
    step(game, 5)
    mouse[0] = False
    assert len(bm.sites) == 1 and len(bm.world.walls) == 0 and game.resources.metal == 500   # el clic coloca la obra: aún no se cobra
    for _ in range(1200):                                                         # VULCANO acude, construye y cobra
        step(game, 1)
        if not bm.sites:
            break
    assert len(bm.world.walls) == 1 and game.resources.metal == 500 - 30          # sin descuento
    wall_b = next(iter(bm.world.walls))
    right_click(game, wall_b.pos)
    assert bm.menu is not None and "Desmantelar" in bm.menu.options[1]["label"] and bm.menu.options[0]["label"].startswith("Nivel 2")
    press(game, pygame.K_2)
    assert not wall_b.alive() and game.resources.metal == 500 - 30 + 21           # vende al 70%
    game.machine.transition(GameState.MENU)


def test_065_tooltips_0_5_s_clic_en_el_panel_de_construccion_iconos_y(game):
    """Tooltips (0,5 s), clic en el panel de construcción, iconos y HUD de recursos"""
    clock_ = [0]
    real_ticks = pygame.time.get_ticks
    pygame.time.get_ticks = lambda: clock_[0]
    tm = TooltipManager()
    assert DELAY_MS == 500
    assert not tm.hover("a")
    clock_[0] = 499
    assert not tm.hover("a")
    clock_[0] = 500
    assert tm.hover("a")                                                                  # a los 0,5 s aparece
    assert not tm.hover("b")                                                              # otro objetivo: vuelve a empezar
    clock_[0] = 1000
    assert tm.hover("b")
    tm.clear()
    assert not tm.hover("b")                                                              # al salir del objeto desaparece
    rm2 = ResourceManager()
    rm2.metal, rm2.cores = 100, 0
    card = building_card("balista", 100, rm2, 50)
    assert card["title"] == "BALISTA" and card["rows"][0] == ("cost", 100, 0, 12, (True, True, True))   # solo chatarra
    texts = [r[1] for r in card["rows"] if r[0] == "text"]
    assert "HP: 450 | Daño: 160 | Cadencia: 1.8s" in texts and "Rango: 320px" in texts
    assert "FUNCIÓN: Proyectil perforante, especialista pesado" in texts and "EFECTIVA vs: Tanques y Arietes flanqueados" in texts
    assert "[Click Izq] Construir" in texts
    tcard = building_card("tower", 45, rm2, 50)
    assert tcard["rows"][0] == ("cost", 45, 0, 5, (True, True, True)) and "EFECTIVA vs: Scouts y enjambres (Minigun: perfora armadura; Lanzallamas: la ignora)" in [r[1] for r in tcard["rows"] if r[0] == "text"]
    assert "RUTAS: Clic Der para especializar (Minigun / Lanzallamas)" in [r[1] for r in tcard["rows"] if r[0] == "text"]
    assert "RUTAS: Clic Der para especializar (Perforante / Tesla)" in texts
    pcard = building_card("foco", 50, rm2, 50)
    assert pcard["title"] == "FOCO VIGÍA" and pcard["rows"][0] == ("cost", 50, 0, 3, (True, True, True))   # 50⚙ + 3⚡, sin núcleos
    assert not any(r[1].startswith("RUTAS") for r in pcard["rows"] if r[0] == "text")
    assert any("Carroñeros" in r[1] for r in pcard["rows"] if r[0] == "text")
    wcard = building_card("wall", 15, rm2, 50)
    assert wcard["rows"][0] == ("cost", 15, 0, 0, (True, True, True))
    ncard = node_card("calibre_perforante", rm2)
    ntexts = [r[1] for r in ncard["rows"] if r[0] == "text"]
    assert ncard["rows"][0] == ("cost", 0, 3, 0, (True, False, True)) and "Requiere: Gatillo Automático (bloqueado)" in ntexts and "BLOQUEADO" in ntexts
    rm2.op_nodes.add("gatillo_automatico")
    assert "[Click Izq] Comprar" in [r[1] for r in node_card("calibre_perforante", rm2)["rows"] if r[0] == "text"]
    xtexts = [r[1] for r in node_card("calibre_perforante", rm2)["rows"] if r[0] == "text"]
    assert "Requiere: Gatillo Automático (comprado)" in xtexts and not any("Excluyente" in t_ for t_ in xtexts)
    # en la escena: hover sobre un botón de construcción y sobre una estructura; clic en el botón elige el edificio
    a2 = new_act2(game, metal=2000, cores=5)
    w = a2.world
    for d_ in list(w.drones):
        d_.kill()
    assert build(a2, "tower", (500, 700))
    slots = dict((bt, rc) for rc, bt in game.hud.build_slots(a2.build_menu, a2.panel_shift))
    mouse_pos = slots["balista"].center
    mpos[0], mpos[1] = mouse_pos
    found = a2.hover_card(mouse_pos)
    assert found[0] == ("build", "balista") and found[1]["title"] == "BALISTA" and found[1]["rows"][0][1:4] == (50, 0, 12)   # ⚙50 en preparación (solo chatarra)
    game.tooltips.clear()
    clock_[0] = 2000
    game.machine.draw(game.screen)                                                        # primer fotograma: aún no aparece
    px_before = game.screen.get_at((mouse_pos[0] + 40, mouse_pos[1] - 120))
    clock_[0] = 2600
    game.machine.draw(game.screen)                                                        # 0,6 s después: la tarjeta se dibuja
    assert game.screen.get_at((mouse_pos[0] + 40, mouse_pos[1] - 120)) != px_before or game.tooltips.key == ("build", "balista")
    tw_screen = a2.camera.to_screen(next(iter(w.towers)).pos)
    mpos[0], mpos[1] = int(tw_screen.x), int(tw_screen.y)
    found = a2.hover_card((int(tw_screen.x), int(tw_screen.y)))
    assert found[0][0] == "struct" and found[1]["title"] == "TWIN-AUTOCANNON"
    srows = [r[1] for r in found[1]["rows"]]
    assert "Energía consumida: 5" in srows and "Estado: ACTIVA" in srows and "Rango: 200px" in srows
    clock_[0] = 3300
    game.machine.draw(game.screen)
    game.machine.draw(game.screen)
    a2.open_menu(next(iter(w.towers)))
    assert a2.hover_card((int(tw_screen.x), int(tw_screen.y))) is None                   # con un menú abierto no hay tooltip
    a2.close_menu()
    mpos[0], mpos[1] = 640, 300
    game.tooltips.clear()
    # clic izquierdo en el panel: elige el edificio (y vuelve a pulsar: lo suelta); sobre el panel nunca se construye debajo
    n_s = len(w.structures)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=slots["tower"].center))
    assert a2.build_choice == "tower"
    mpos[0], mpos[1] = slots["wall"].center
    mouse[0] = True
    step(game, 8)
    mouse[0] = False
    assert len(w.structures) == n_s                                                       # el clic sobre el panel no construye
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=slots["tower"].center))
    assert a2.build_choice is None
    pygame.time.get_ticks = real_ticks
    # iconos procedurales y HUD de recursos
    for kind in ("scrap", "cores", "energy", "warning", "heart"):
        surf_i = pygame.Surface((30, 30))
        surf_i.fill((0, 0, 0))
        game.hud.icon(surf_i, kind, (15, 15), 8)
        assert any(surf_i.get_at((x_, y_))[:3] != (0, 0, 0) for x_ in range(30) for y_ in range(30)), kind
    panel = pygame.Surface((400, 60))
    panel.fill((0, 0, 0))
    res = game.resources
    res.metal, res.cores, res.energy, res.energy_cap = 150, 3, 35, 60
    game.hud.resources_row(panel, (10, 10), res)
    assert any(panel.get_at((x_, 20))[:3] != (0, 0, 0) for x_ in range(10, 200))
    a2.energy_warning = 3.0
    game.machine.draw(game.screen)                                                        # aviso central de energía insuficiente
    a2.wave.phase, a2.wave.wave, a2.wave.wave_time = "wave", 2, 0.0
    a2.wave.current = Wave(2, 1, a2.CC_POS)                                              # oleada en curso (sin apariciones aún)
    a2.wave.spawned, a2.wave.spawn_timer = 0, 10 ** 9
    t_before = a2.wave.wave_time
    a2.wave.timer = 99999
    step(game, 60)
    assert a2.wave.wave_time > t_before + 0.9                                             # la cuenta atrás de la oleada avanza
    game.machine.draw(game.screen)


def test_068_dialogos_narrativos_pausados_con_retrato(game):
    """Diálogos narrativos pausados con retrato"""
    screens = game.machine.screens
    box = DialogueBox()
    box.say("AURA", "uno dos tres cuatro", blocking=True)
    box.say("VULCANO", "segunda línea", blocking=True)
    box.update(0.05)
    first = box.current_blocking
    assert not first.revealed
    box.advance()                                                        # 1ª pulsación: muestra el texto completo
    assert first.revealed and box.current_blocking is first
    box.advance()                                                        # 2ª: siguiente línea
    assert box.current_blocking.sender == "VULCANO"
    box.advance()
    box.advance()
    assert not box.blocking_active                                       # la última línea cierra la capa
    hud_t = HUD()
    for sender in ("AURA", "VULCANO", "SISTEMA", "OPERADOR", "DESCONOCIDO"):   # retrato distinto por emisor
        bx = DialogueBox()
        bx.say(sender, "Mensaje de prueba de la capa de diálogo.", blocking=True)
        bx.update(1.0)
        frame = pygame.Surface((1280, 720))
        frame.fill((30, 30, 40))
        bx.draw(frame, hud_t)
        assert frame.get_at((250, 600)) != (30, 30, 40)                   # el recuadro y el retrato se pintan
    bx_small = DialogueBox()
    bx_small.say("AURA", "¡Recarga!", 1.5)                               # las alertas breves no pausan
    assert not bx_small.blocking_active

    # Escena: el mundo se congela por completo mientras hay diálogo narrativo
    game.machine.transition(GameState.MENU)                               # salir antes: la misma pantalla activa no se reinicia
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    assert s.dialogue.blocking_active and not s.retried
    step(game, 3)
    line = s.dialogue.current_blocking
    assert not line.revealed
    press(game, pygame.K_RETURN)                                         # ENTER: completa el teletipo
    assert line.revealed and s.dialogue.current_blocking is line
    press(game, pygame.K_RETURN)                                         # ENTER: siguiente línea
    assert s.dialogue.current_blocking is not line
    teleport(s, s.ram.pos + Vector2(-220, 0))                            # a tiro de la embestida del Ariete
    ram_state = (s.ram.state, round(s.ram.timer, 4))
    pos0 = Vector2(s.player.pos)
    held[pygame.K_d] = True
    mouse[0] = True
    step(game, 120)                                                      # 2 s con el diálogo abierto
    assert (s.ram.state, round(s.ram.timer, 4)) == ram_state             # enemigos y timers congelados
    assert s.player.pos == pos0 and s.player.shots_fired == 0           # ni se mueve ni dispara
    assert all(not e.chasing for e in s.world.enemies) and len(s.world.bullets) == 0
    mouse[0] = False
    held.clear()
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(10, 10)))
    press(game, pygame.K_w)
    assert s.dialogue.blocking_active                                    # clic derecho y otras teclas no avanzan
    cur = s.dialogue.current_blocking
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(10, 10)))   # clic izq.: avanza
    assert not s.dialogue.blocking_active                                # la secuencia terminó: el juego se reanuda
    held[pygame.K_d] = True
    step(game, 10)
    held.clear()
    assert s.player.pos.x > pos0.x                                       # se reanudó de inmediato
    s.notify("¡Recarga!", 2)                                             # una alerta breve no pausa
    x1 = s.player.pos.x
    held[pygame.K_d] = True
    step(game, 10)
    held.clear()
    assert s.player.pos.x > x1

    # Entradas accidentales: avanzar con ESPACIO/clic mantenidos no dispara Dash ni tiro
    game.machine.transition(GameState.MENU)                               # salir antes: la misma pantalla activa no se reinicia
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    held[pygame.K_SPACE] = True
    for _ in range(10):
        if not s.dialogue.blocking_active:
            break
        press(game, pygame.K_SPACE)
        step(game, 1)
    assert not s.dialogue.blocking_active
    step(game, 10)                                                       # la tecla sigue pulsada
    assert s.player.dash_timer == 0 and s.player.dash_cooldown_timer == 0
    held.clear()
    step(game, 2)
    held[pygame.K_LSHIFT] = True
    step(game, 1)
    assert s.player.dash_timer > 0                                       # el Dash (SHIFT) funciona tras cerrar el diálogo
    held.clear()
    step(game, 2)
    game.machine.transition(GameState.MENU)                               # salir antes: la misma pantalla activa no se reinicia
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    mouse[0] = True
    for _ in range(10):
        if not s.dialogue.blocking_active:
            break
        game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(400, 300)))
        step(game, 1)
    assert not s.dialogue.blocking_active
    step(game, 10)                                                       # el clic sigue pulsado
    assert s.player.shots_fired == 0
    mouse[0] = False
    step(game, 2)
    mouse[0] = True
    step(game, 5)
    assert s.player.shots_fired > 0                                      # soltado y vuelto a pulsar: dispara
    mouse[0] = False

    # Acto 2: la intro narrativa congela el asedio (timers, enemigos) hasta avanzarla
    game.new_campaign()
    game.resources.initial_done = True
    game.resources.vulcano_online = True
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.ACT_2_SETUP)
    a2 = screens[GameState.ACT_2_SETUP]
    assert a2.dialogue.blocking_active                                   # la intro del Acto 2 es historia: pausa
    timer0 = a2.wave.timer
    step(game, 120)
    assert a2.wave.timer == timer0 and len(a2.world.enemies) == 0        # congelado
    dismiss(game)
    step(game, 60)
    assert a2.wave.timer < timer0                                        # al cerrar la historia, el tiempo corre de inmediato


def test_069_gestor_de_assets_cache_escalado_y_respaldo_procedural():
    """Gestor de assets: caché, escalado y respaldo procedural"""
    for folder in ASSET_FOLDERS:                                          # estructura del repositorio
        assert (IMAGES_ROOT / folder).is_dir(), folder
    assert shared_assets.root == IMAGES_ROOT
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "portraits").mkdir()
    png = pygame.Surface((100, 50), pygame.SRCALPHA)
    png.fill((255, 0, 255, 255))
    pygame.image.save(png, str(tmp / "portraits" / "aura.png"))
    (tmp / "portraits" / "corrupto.png").write_bytes(b"esto no es un png")
    records = []


    class _Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())


    capture = _Capture()
    asset_log = logging.getLogger("robot_renegado.assets")
    asset_log.addHandler(capture)
    mgr = AssetManager(tmp)
    a = mgr.load("portraits/aura.png")
    assert a is not None and a.get_size() == (100, 50) and mgr.has("portraits/aura.png")
    assert mgr.load("portraits/aura.png") is a and mgr.load("portraits\\aura.png") is a      # caché: se carga una sola vez
    assert a.get_flags() & pygame.SRCALPHA                                # convert_alpha
    # archivo ausente: nunca falla, avisa una sola vez y usa el respaldo
    assert mgr.load("portraits/nope.png") is None
    mgr.load("portraits/nope.png")
    mgr.get("portraits/nope.png")
    assert sum("nope.png" in m for m in records) == 1
    sentinel = pygame.Surface((4, 4))
    assert mgr.get("portraits/nope.png", fallback=sentinel) is sentinel
    assert mgr.get("portraits/nope.png", fallback=lambda: sentinel) is sentinel
    assert mgr.get("portraits/nope.png") is None and not mgr.has("portraits/nope.png")
    # archivo corrupto: tampoco revienta
    assert mgr.load("portraits/corrupto.png") is None and any("corrupto.png" in m for m in records)
    # escalado manteniendo las proporciones, con caché
    assert fit_size((100, 50), (168, 168)) == (168, 84) and fit_size((50, 100), (168, 168)) == (84, 168)
    fitted = mgr.fitted("portraits/aura.png", (168, 168))
    assert fitted.get_size() == (168, 84) and mgr.fitted("portraits/aura.png", (168, 168)) is fitted
    assert mgr.scaled("portraits/aura.png", (10, 10)).get_size() == (10, 10)
    assert mgr.fitted("portraits/nope.png", (10, 10)) is None
    assert mgr.scaled("portraits/nope.png", (10, 10), fallback=sentinel) is sentinel
    # retratos: mapa de emisores y recarga tras añadir un archivo
    assert set(PORTRAIT_FILES) >= {"AURA", "VULCANO", "OPERADOR", "SISTEMA"}
    assert PORTRAIT_FILES["SISTEMA"] == PORTRAIT_FILES["OPERADOR"] == "portraits/operator.png"
    assert mgr.portrait("AURA", (64, 64)) is not None
    assert mgr.portrait("VULCANO", (64, 64)) is None and mgr.portrait("DESCONOCIDO", (64, 64)) is None
    pygame.image.save(png, str(tmp / "portraits" / "vulcano.png"))
    assert mgr.portrait("VULCANO", (64, 64)) is None                      # sigue en caché como ausente...
    mgr.clear()
    assert mgr.portrait("VULCANO", (64, 64)) is not None                  # ...hasta recargar
    # sin modo de video activo no hay convert_alpha, pero tampoco error
    orig_surface = pygame.display.get_surface
    pygame.display.get_surface = lambda: None
    try:
        assert AssetManager(tmp).load("portraits/aura.png") is not None
    finally:
        pygame.display.get_surface = orig_surface
    # integración con el códec: usa el PNG si existe y el dibujo procedural si falta
    rect = pygame.Rect(40, 40, 168, 168)
    with_png = pygame.Surface((300, 300))
    dialogue_box.draw_portrait(with_png, rect, "AURA", 0.0, mgr)
    assert with_png.get_at((124, 125))[:3] == (255, 0, 255)               # el centro es el PNG
    without = pygame.Surface((300, 300))
    dialogue_box.draw_portrait(without, rect, "AURA", 0.0, AssetManager(tmp / "vacio"))
    assert without.get_at((124, 125))[:3] != (255, 0, 255)                # respaldo procedural
    for sender in ("AURA", "VULCANO", "SISTEMA", "OPERADOR", "DESCONOCIDO"):
        dialogue_box.draw_portrait(pygame.Surface((300, 300)), rect, sender, 0.0, AssetManager(tmp / "vacio"))   # nunca crashea
    box_png = DialogueBox()
    box_png.assets = mgr
    box_png.say("AURA", "Retrato desde PNG", blocking=True)
    box_png.update(1.0)
    frame = pygame.Surface((1280, 720))
    frame.fill((30, 30, 40))
    box_png.draw(frame, HUD())
    assert frame.get_at((202, 585))[:3] == (255, 0, 255)                  # dentro del recuadro del códec
    asset_log.removeHandler(capture)


def test_076_pase_visual_suelo_en_placas_bloques_industriales_sombras_de():
    """Pase visual: suelo en placas, bloques industriales, sombras de contacto y game juice"""
    empty = pygame.sprite.Group()
    tile_a, tile_b = terrain.floor_tile((18, 21, 31), 0), terrain.floor_tile((18, 21, 31), 0)
    assert tile_a is tile_b and tile_a.get_size() == (40, 40)                       # cacheada
    assert any(terrain.floor_tile((18, 21, 31), v).get_at((20, 20)) != tile_a.get_at((20, 20)) or v == 0 for v in range(4))
    bgf = pygame.Surface((400, 400))
    terrain.paint_floor(bgf, (18, 21, 31), random.Random(3))
    assert len({bgf.get_at((x_, y_))[:3] for x_ in range(0, 400, 7) for y_ in range(0, 400, 7)}) > 8      # no es un color plano
    assert bgf.get_at((1, 1))[0] > bgf.get_at((2, 20))[0]                               # bisel claro arriba-izquierda
    gm = GameMap.arena(2200, 1200, cc_pos=(420, 600))
    hz = {tuple(gm.background.get_at((x_, 600 - 135))[:3]) for x_ in range(300, 540, 3)}
    assert any(c_[0] > 150 and c_[2] < 90 for c_ in hz) and any(c_[0] < 40 for c_ in hz)       # franjas amarillas y negras junto al Núcleo
    # --- 1.1 en ruinas: baldosas agrietadas y manchadas, cascotes y sombra proyectada de 16 px al pie de los muros
    lv11 = levels.build_level_1_1()
    tiles11 = {pygame.image.tostring(lv11.background.subsurface((c_ * 40, r_ * 40, 40, 40)), "RGB")
               for r_ in (24, 25) for c_ in range(11, 17)}
    assert len(tiles11) >= 6                                                                    # las baldosas del callejón no son todas iguales
    assert len({pygame.image.tostring(terrain.floor_tile((14, 16, 26), v_), "RGB") for v_ in range(7)}) == 7   # 7 variantes de baldosa
    def avg_row(bgs, y_, x0_, x1_):
        return sum(sum(bgs.get_at((x_, y_))[:3]) for x_ in range(x0_, x1_, 2)) / ((x1_ - x0_) // 2)
    under_wall, mid_floor = avg_row(lv11.background, 24 * 40 + 1, 500, 640), avg_row(lv11.background, 24 * 40 + 30, 500, 640)
    assert under_wall < mid_floor * 0.75, (under_wall, mid_floor)                              # sombra bajo el muro norte
    assert lv11.markers["locker"][0] == Vector2(120, 920) and len(lv11.solids) > 0
    # --- 1.2 usa el mismo sistema (suelo roto/manchado, sombra de 16 px) y añade la antecámara de la esclusa de salida
    lv12 = levels.build_level_1_2()
    assert avg_row(lv12.background, 25 * 40 + 1, 400, 520) < avg_row(lv12.background, 25 * 40 + 30, 400, 520) * 0.75
    assert len({pygame.image.tostring(lv12.background.subsurface((c_ * 40, 25 * 40, 40, 40)), "RGB") for c_ in range(9, 14)}) >= 4
    assert lv12.markers["exit_gate"][0] == Vector2(1920, 460) and not lv12.wall[12][47] and lv12.wall[14][47]
    assert lv12.is_reachable(lv12.marker("start"), lv12.marker("console")) and lv12.is_reachable(lv12.marker("start"), lv12.marker("exit_gate"))
    assert len(_sfx._build("crit")) > 1000 and len(_sfx._build("ricochet")) > 500 and _sfx.play("crit") is False   # sin audio (dummy): silencio
    blk = pygame.Surface((200, 120))
    blk.fill((10, 10, 10))
    terrain.paint_block(blk, pygame.Rect(20, 20, 160, 80), levels.STYLES["urban"], random.Random(5))
    assert sum(blk.get_at((60, 22))[:3]) > sum(blk.get_at((60, 40))[:3]) - 40 and blk.get_at((100, 98))[:3] != (10, 10, 10)
    shadow_floor = pygame.Surface((300, 300))
    shadow_floor.fill((90, 90, 90))
    cam_s = Camera(300, 300)
    class _Dummy(pygame.sprite.Sprite):
        casts_shadow = True
        layer = 1

        def __init__(self):
            super().__init__()
            self.rect = pygame.Rect(130, 130, 40, 40)

        def draw(self, surface, offset=None):
            pass


    foe_s = _Dummy()
    cam_s.offset = Vector2(0, 0)
    cam_s.draw_group(shadow_floor, pygame.sprite.Group(foe_s))
    below = shadow_floor.get_at((foe_s.rect.centerx + 1, foe_s.rect.bottom + 1))[:3]
    assert below[0] < 90                                                                  # sombra translúcida bajo el sprite
    assert shadow_floor.get_at((20, 20))[:3] == (90, 90, 90)
    for cls_ in (Enemy, Player, Building):
        assert cls_.casts_shadow is True
    assert levels and Building("wall", (0, 0)).casts_shadow and _AttackDrone((0, 0), _drone_stats("attack")).shadow_lift > 0
    # bobbing y retroceso del Operador: solo visuales (la colisión no se mueve)
    pl_j = Player((300, 300), 2000, 1200)
    pl_j.equipped = True
    held[pygame.K_d] = True
    for _ in range(30):
        pl_j.update(1 / 60, held, (900, 300), empty)
    held.clear()
    assert pl_j.bob_amp > 0.5 and pl_j.rect.center == (round(pl_j.pos.x), round(pl_j.pos.y))
    ys_ = set()
    for k_ in range(40):
        pl_j.bob_t = k_ * 0.2
        probe_j = pygame.Surface((200, 200))
        pl_j.draw(probe_j, Vector2(pl_j.pos) - Vector2(100, 100))
        ys_.add(tuple(probe_j.get_at((x_, y_))[:3] for x_, y_ in ((100, 96), (100, 104))))
    assert len(ys_) > 1                                                                   # el sprite sube y baja
    pl_j.shoot()
    assert pl_j.recoil == 1.0
    pl_j.update(0.05, held, (900, 300), empty)
    assert 0 < pl_j.recoil < 1
    pl_j.update(0.1, held, (900, 300), empty)
    assert pl_j.recoil == 0.0
    # retroceso del cañón de la torreta (solo dibujo)
    tw_j = Building("tower", (200, 200))
    tw_j.is_powered = True
    foes_j, buls_j = pygame.sprite.Group(), pygame.sprite.Group()
    en_j = Enemy("scout", (330, 200), (10, 10), foes_j)
    en_j.speed = 0
    foes_j.add(en_j)
    tw_j.fire_timer = 0
    tw_j.update(1 / 60, foes_j, buls_j)
    assert tw_j.recoil_t == 1.0 and len(buls_j) == 1
    tw_j.update(0.05, foes_j, buls_j)
    assert 0 < tw_j.recoil_t < 1
    tw_j.update(0.2, foes_j, buls_j)
    assert tw_j.recoil_t == 0.0 or tw_j.recoil_t == 1.0                                    # (volvió a disparar o ya reposa)
    tw_j.draw_dynamic(pygame.Surface((100, 100)), pygame.Rect(30, 30, 40, 40), Vector2())
    # hit-flash de 1 fotograma en muros y enemigos
    wl_j = Building("wall", (100, 100))
    wl_j.take_damage(10)
    assert wl_j.flash_frames == 1
    probe_w = pygame.Surface((200, 200))
    wl_j.draw(probe_w, Vector2())
    assert wl_j.flash_frames == 0 and probe_w.get_at((100, 100))[:3] == (255, 255, 255)
    assert wl_j._white_image() is wl_j._white_image()                                     # silueta cacheada
    wl_j.draw(probe_w, Vector2())
    assert probe_w.get_at((100, 100))[:3] != (255, 255, 255)
    # chispas metálicas y escombros de muro roto
    combat.FX.clear()
    combat.FX.spark((100, 100))
    combat.FX.draw(probe_w, Vector2())
    brk = Building("wall", (150, 150))
    brk_group = pygame.sprite.Group(brk)                                                   # vivo = pertenece a un grupo
    brk.take_damage(99999)
    for _ in range(60):
        brk.update(1 / 60, empty, empty)
    assert not brk.alive() and len(combat.FX.debris_bits) >= 5 and len(combat.FX.sparks) > 0
    combat.FX.draw(probe_w, Vector2())
    combat.FX.update(0.3)
    assert combat.FX.debris_bits
    combat.FX.update(0.5)
    assert not combat.FX.debris_bits                                                     # los escombros se desvanecen
    sold = Building("wall", (150, 150))
    sold.dismantle()
    assert not combat.FX.debris_bits                                                     # vender no genera escombros
    for _ in range(300):
        combat.FX.debris((0, 0))
    assert len(combat.FX.debris_bits) <= combat.FX.MAX_DEBRIS
    combat.FX.clear()
    assert not combat.FX.debris_bits and not combat.FX.sparks


def test_077_rediseno_de_sprites_ariete_blindado_compuertas_de_bunker(game):
    """Rediseño de sprites: Ariete blindado, compuertas de búnker, muros 2.5D, fantasma 3D y fondo sin confeti"""
    ar_img = entity_art.render_ariete(96)
    assert ar_img.get_size() == (96, 96) and entity_art.render_ariete(96) is not ar_img          # copia de una versión cacheada
    rear = ar_img.get_at((21, 48))                                                               # reactor trasero: cian brillante
    assert rear[2] > 200 and rear[1] > 150 and rear[0] < 120 and rear[3] == 255
    assert any(ar_img.get_at((x_, 48))[3] == 255 and ar_img.get_at((x_, 48))[0] > 100 for x_ in range(70, 96))   # escudo frontal de acero
    assert ar_img.get_at((50, 10))[3] == 255 and ar_img.get_at((50, 85))[3] == 255                # orugas a ambos lados
    assert ar_img.get_at((0, 0))[3] == 0                                                         # no es una caja que llene el lienzo
    lr = LightRam((300, 300))
    assert lr.base_image.get_size() == lr.core_glow.get_size() == lr.turret_image.get_size() == (54, 54)
    core_px, glow_px = lr.base_image.get_at((10, 27)), lr.core_glow.get_at((10, 27))
    assert core_px[0] > 60 and core_px[2] < 40 and core_px[3] == 255                 # núcleo del radiador: ámbar apagado en el chasis
    assert glow_px[0] > 200 and glow_px[1] > 140 and glow_px[2] < 200 and glow_px[3] > 200    # y ámbar brillante en su resplandor
    assert lr.turret_image.get_at((50, 27))[3] == 255 and lr.turret_image.get_at((0, 0))[3] == 0     # torreta con cañón, sin caja
    lr.draw(pygame.Surface((400, 400)), Vector2())
    # compuertas estancas: faro rojo cerrada, verde desbloqueada (sigue sólida) y verde abierta; placas cepilladas en las hojas
    hc = Hatch((200, 200), (60, 100))
    solids_h = pygame.sprite.Group(hc)
    assert hc.state == "locked" and hc.image.get_at((33, 3))[0] > 200 and hc.image.get_at((33, 3))[1] < 90
    rows_h = {hc.image.get_at((30, y_))[:3] for y_ in range(20, 80)}
    assert len(rows_h) >= 2                                                                      # estrías (claro/oscuro alternos)
    hc.unlock("Cruzar")
    assert hc.state == "unlocked" and hc.image.get_at((33, 3))[1] > 200 and hc.image.get_at((33, 3))[0] < 90 and hc in solids_h
    hc.open(solids_h)
    assert hc.state == "open" and hc.image.get_at((33, 3))[1] > 200 and hc not in solids_h
    surf_h = pygame.Surface((300, 300))
    hc.draw(surf_h, Vector2())
    for st_h in ("locked", "unlocked", "open"):                                                   # horizontal: misma puerta girada
        for size_h in ((60, 100), (100, 60), (16, 80)):
            assert Hatch((0, 0), size_h).image.get_size() == size_h
            assert entity_art.render_hatch(size_h, st_h).get_size() == size_h
    assert entity_art.render_hatch((100, 60), "locked").get_at((3, 30))[0] > 200               # horizontal: el faro queda a la izquierda
    # --- Estación del Exotraje: cabina en stand-by -> E -> vapor y chispas -> cápsula abierta con cables sueltos
    lk_v = _Locker((300, 300), (56, 72), "Abrir alijo")
    assert lk_v.rect.size == (56, 72) and lk_v.image.get_size() == (56, 72) and lk_v.enabled and not lk_v.used
    img_before = lk_v.image.copy()
    lk_v.draw(surf_h, Vector2())
    lk_v.use()
    assert not lk_v.enabled and lk_v.used and lk_v.burst > 1.0 and lk_v.rect.size == (56, 72)
    assert pygame.image.tostring(lk_v.image, "RGBA") != pygame.image.tostring(img_before, "RGBA")   # sprite distinto: cápsula abierta
    lk_v.draw(surf_h, Vector2())                                                                   # dibuja la ráfaga
    lk_v.update(0.5)
    assert 0.7 < lk_v.burst < 0.9
    lk_v.draw(surf_h, Vector2())
    lk_v.update(2.0)
    assert lk_v.burst == 0.0
    lk_v.draw(surf_h, Vector2())
    # --- brecha del Dash: caja de colisión intacta; el dibujo (foso) es más ancho que la caja
    db_v = _DB(pygame.Rect(680, 960, 40, 80))
    assert db_v.rect == pygame.Rect(680, 960, 40, 80) and db_v.dash_passable and db_v.image.get_size() == (40 + 2 * _DB.PAD, 80)
    assert len(db_v.tips) >= 3
    mid_px = db_v.image.get_at((_DB.PAD + 20, 40))
    assert mid_px[3] == 255 and sum(mid_px[:3]) < 30                                              # el fondo del foso es casi negro
    assert db_v.image.get_at((0, 40))[3] == 0                                                    # fuera del foso no hay nada
    db_v.draw(surf_h, Vector2())
    # muro colocado: borde superior iluminado y cara frontal en sombra
    wimg = sart.render_wall((40, 40))
    assert sum(wimg.get_at((20, 1))[:3]) > sum(wimg.get_at((20, 12))[:3]) + 150
    assert sum(wimg.get_at((20, 37))[:3]) < sum(wimg.get_at((20, 22))[:3]) + 80
    # fantasma de colocación: silueta 3D translúcida para todas las estructuras construibles
    for bt_ in ("wall", "tower", "balista", "pylon", "extractor", "foco"):
        gi_ = sart.ghost_image(bt_, (40, 40), (60, 255, 120))
        assert gi_ is not None and gi_.get_size() == (40, 44), bt_
        alphas = {gi_.get_at((x_, y_))[3] for x_ in range(0, 40, 3) for y_ in range(0, 44, 3)}
        assert 0 < max(alphas) <= 255 and any(0 < a_ < 255 for a_ in alphas), bt_
    assert sart.ghost_image("wall", (40, 40), (60, 255, 120)) is sart.ghost_image("wall", (40, 40), (60, 255, 120))
    a2 = new_act2(game, metal=500, cores=5)
    a2.build_choice = "wall"
    sp_g = a2.camera.to_screen(Vector2(500, 700))
    mpos[0], mpos[1] = int(sp_g.x), int(sp_g.y)
    a2.draw(frame_g := pygame.Surface((1280, 720)))
    mpos[0], mpos[1] = 640, 300
    a2.build_choice = None
    # fondo del Acto 1: bloques sólidos monocromos (sin patrón multicolor tipo confeti)
    for builder in (levels.build_level_1_1, levels.build_level_1_2, levels.build_level_1_3, levels.build_level_1_4):
        lv = builder()
        colorful = 0
        for rect_o in [o.rect for o in lv.solids][:12]:
            for x_ in range(rect_o.left + 3, rect_o.right - 3, 5):
                for y_ in range(rect_o.top + 4, rect_o.bottom - 4, 5):
                    px_ = lv.background.get_at((x_, y_))[:3]
                    if max(px_) - min(px_) > 40:
                        colorful += 1
        assert colorful == 0, (builder.__name__, colorful)
    assert "windows" not in terrain._style_details.__doc__ and "ventanas de colores" in terrain._style_details.__doc__


def test_078_rediseno_visual_de_estructuras_vulcano_terminal_y():
    """Rediseño visual de estructuras, Vulcano, terminal y compuertas: mismas hitboxes, arte nuevo y animaciones"""
    empty = pygame.sprite.Group()
    real_ticks_v = pygame.time.get_ticks
    EXPECTED = {"wall": (40, 40), "tower": (40, 40), "balista": (40, 40), "pylon": (40, 40),
                "extractor": (40, 40), "foco": (40, 40), "core": (64, 64)}
    assert {k_: Building.SIZES[k_] for k_ in EXPECTED} == EXPECTED                          # tamaños de colisión intactos
    for kind_v in ("tower", "balista"):
        for route_v in (None, "A", "B"):
            b_v = Building(kind_v, (100, 100))
            if route_v:
                b_v.choose_route(route_v)
            assert b_v.rect.size == (40, 40) and b_v.image.get_size() == (40, 40)
            assert b_v.visual_kind == {(None, "tower"): "tower", ("A", "tower"): "minigun", ("B", "tower"): "flame",
                                       (None, "balista"): "balista", ("A", "balista"): "railgun",
                                       ("B", "balista"): "tesla"}[(route_v, kind_v)]
    w_v = Building("wall", (100, 100))
    for lvl_v in (2, 3):
        w_v.apply_wall_level(lvl_v)
        assert w_v.rect.size == (40, 40) and w_v.image.get_size() == (40, 40)
    for obj_v in (PowerPylon((0, 0)), Building("foco", (0, 0)),
                  Building("core", (0, 0)), Vulcano((50, 50))):
        assert obj_v.image.get_size() == obj_v.rect.size
    assert Vulcano((50, 50)).rect.size == (30, 30)
    assert Terminal((0, 0), (46, 52), "T").rect.size == (46, 52) and Terminal((0, 0), (46, 52), "T").image.get_size() == (46, 52)
    for st_v, size_v in (("locked", (60, 100)), ("unlocked", (60, 100)), ("open", (80, 40))):
        assert entity_art.render_hatch(size_v, st_v).get_size() == size_v
    # cada especialización se ve distinta
    def head_pixels(kind_h, spin=0.0, flash=0.0, tt=0.0, pal_h="light"):
        s_h = pygame.Surface((80, 80))
        s_h.fill((30, 30, 30))
        sart.draw_turret_head(s_h, (40, 40), 0, pal_h, True, tt, kind_h, spin, flash)
        return pygame.image.tostring(s_h, "RGB")
    shots_h = {k_: head_pixels(k_, pal_h=pal_) for k_, pal_ in (("tower", "light"), ("minigun", "light"), ("flame", "flame"),
                                                                   ("balista", "heavy"), ("railgun", "rail"), ("tesla", "tesla"))}
    assert len(set(shots_h.values())) == 6
    bases_h = {pal_: pygame.image.tostring(sart.render_tower_base((40, 40), pal_), "RGBA") for pal_ in
               ("light", "flame", "heavy", "rail", "tesla")}
    assert len(set(bases_h.values())) == 5
    assert head_pixels("minigun", spin=0.0, pal_h="light") != head_pixels("minigun", spin=1.0, pal_h="light")      # el tambor gira
    assert head_pixels("tesla", tt=0.0, pal_h="tesla") != head_pixels("tesla", tt=1.3, pal_h="tesla")                 # anillos rotan
    assert head_pixels("railgun", flash=0.0, pal_h="rail") != head_pixels("railgun", flash=0.2, pal_h="rail")        # destello azul
    blue_v = pygame.Surface((80, 80))
    sart.draw_turret_head(blue_v, (40, 40), 0, "rail", True, 0, "railgun", 0.0, 0.2)
    assert any(blue_v.get_at((x_, 40))[2] > 200 and blue_v.get_at((x_, 40))[0] < 120 for x_ in range(44, 64))
    # la torreta real anima el tambor: gira lento en reposo y rápido al disparar
    mg_v = Building("tower", (200, 200))
    mg_v.is_powered = True
    mg_v.choose_route("A")
    s0_v = mg_v.spin
    mg_v.update(1.0, empty, empty)
    idle_v = mg_v.spin - s0_v
    foe_v = Enemy("scout", (330, 200), (10, 10), pygame.sprite.Group())
    foe_v.speed = 0
    fg_v = pygame.sprite.Group(foe_v)
    mg_v.fire_timer = 0
    mg_v.update(1 / 60, fg_v, pygame.sprite.Group())
    assert mg_v.fire_flash > 0
    s1_v = mg_v.spin
    mg_v.update(0.1, fg_v, pygame.sprite.Group())
    assert (mg_v.spin - s1_v) / 0.1 > idle_v * 5
    # muros: base -> reforzado -> electrificado evolucionan; el electrificado chisporrotea (aura + puntos cian)
    imgs_w = [pygame.image.tostring(sart.render_wall((40, 40), pal_, lv_), "RGBA") for lv_, pal_ in ((1, "ally"), (2, "wall2"), (3, "wall3"))]
    assert len(set(imgs_w)) == 3
    aura_v = pygame.Surface((100, 100))
    aura_v.fill((10, 10, 10))
    sart.draw_wall_sparks(aura_v, pygame.Rect(30, 30, 40, 40), 0.0, 3)
    assert aura_v.get_at((50, 50))[1] > 20 and aura_v.get_at((50, 50))[2] > 20
    # pilón, generador, extractor de plasma y foco: antena parpadeante, turbinas, destello de núcleo, antena parabólica
    pygame.time.get_ticks = lambda: 100
    pyl_v = PowerPylon((0, 0))
    pyl_v.is_powered = True
    surf_p = pygame.Surface((60, 60))
    surf_p.fill((20, 20, 20))
    pyl_v.draw_dynamic(surf_p, pygame.Rect(10, 10, 40, 40), Vector2())
    assert surf_p.get_at((30, 14))[2] > 100                                                      # antena cian con la punta encendida
    g_img = []
    for tt_ in (0.0, 0.07):
        surf_g = pygame.Surface((60, 60))
        surf_g.fill((20, 20, 20))
        sart.draw_generator_turbines(surf_g, (30, 30), tt_, 0.0)
        g_img.append(pygame.image.tostring(surf_g, "RGB"))
    assert g_img[0] != g_img[1]                                                                  # las turbinas giran
    assert not hasattr(PowerPylon((0, 0)), "core_flash") and not hasattr(sart, "draw_plasma_crystal")        # sin restos del plasma
    foco_v = [pygame.image.tostring(pygame.Surface((60, 60)), "RGB")]
    for tt_ in (0.0, 1.0):
        s_f = pygame.Surface((60, 60))
        s_f.fill((20, 20, 20))
        sart.draw_foco_sweep(s_f, (30, 30), tt_, True)
        foco_v.append(pygame.image.tostring(s_f, "RGB"))
    assert foco_v[1] != foco_v[2]                                                                # la antena parabólica gira
    # Vulcano: octógono con núcleo naranja; al reparar, haz cian con chispas
    vv = Vulcano((200, 200))
    vv._draw()
    assert vv.image.get_at((15, 15))[0] > 200 and vv.image.get_at((15, 15))[2] < 220
    class _Tgt:
        pos = Vector2(260, 200)
    vv.repairing = [_Tgt()]
    vv.t = 0.0
    vv._draw()
    beam_s = pygame.Surface((400, 300))
    beam_s.fill((0, 0, 0))
    vv.rect.center = (200, 150)
    vv.draw_overlay(beam_s, vv.rect, Vector2(0, 50))
    assert any(beam_s.get_at((x_, y_))[2] > 150 and beam_s.get_at((x_, y_))[0] < 100 for x_ in range(215, 260) for y_ in range(120, 210))
    # terminal: brillo verde al interactuar y se apaga solo
    term_v = Terminal((300, 300), (46, 52), "Consola")
    calm_t = pygame.Surface((90, 90))
    term_v.draw(calm_t, Vector2(300 - 45, 300 - 45))
    term_v.interact(None)
    assert term_v.glow == 1.0
    lit_t = pygame.Surface((90, 90))
    term_v.draw(lit_t, Vector2(300 - 45, 300 - 45))
    assert pygame.image.tostring(calm_t, "RGB") != pygame.image.tostring(lit_t, "RGB")
    term_v.update(1.0)
    assert term_v.glow == 0.0
    # compuerta: el faro de estado proyecta un resplandor (rojo bloqueada) sobre el cabezal; horizontal: a la izquierda
    hatch_v = Hatch((200, 200), (60, 100))
    seam_v = pygame.Surface((100, 140))
    seam_v.fill((0, 0, 0))
    hatch_v.t = 0.1
    hatch_v.draw_overlay(seam_v, pygame.Rect(20, 20, 60, 100), Vector2())
    glow_px = [seam_v.get_at((x_, y_)) for x_ in range(40, 61) for y_ in range(14, 30)]
    assert any(c_[0] > 20 and c_[1] < c_[0] for c_ in glow_px)                                   # resplandor rojo sobre el faro
    assert seam_v.get_at((50, 90))[:3] == (0, 0, 0)                                              # y nada en el resto de la puerta
    side_v = pygame.Surface((140, 100))
    side_v.fill((0, 0, 0))
    entity_art.draw_hatch_glow(side_v, pygame.Rect(20, 20, 100, 60), "locked", 0.1)
    assert any(side_v.get_at((x_, y_))[0] > 20 for x_ in range(12, 30) for y_ in range(40, 60))
    # búnker: cables cian/amarillos hacia el Centro, rejillas y triángulos de alerta alrededor del marco
    gm_v = GameMap.arena(2200, 1200, cc_pos=(420, 600))
    px_set = {gm_v.background.get_at((x_, y_))[:3] for x_ in range(150, 700, 2) for y_ in range(300, 900, 2)}
    assert (0, 190, 170) in px_set and (212, 178, 24) in px_set and (120, 128, 144) in px_set
    assert gm_v.background.get_size() == (2200, 1200)


def test_079_lore_oficial_a_u_r_a_y_v_u_l_c_a_n_o_en_la_terminal_la_base(game):
    """Lore oficial: A.U.R.A. y V.U.L.C.A.N.O. en la Terminal, la Base Central y los diálogos del Acto 1"""
    screens = game.machine.screens
    assert U.LORE["AURA"] == {"acronym": "A.U.R.A.", "full": "Arquitectura Unificada de Reconocimiento y Análisis"}
    assert U.LORE["VULCANO"] == {"acronym": "V.U.L.C.A.N.O.",
                                 "full": "Vector de Unión, Logística y Construcción de Activos Nucleares y Operativos"}
    assert U.lore_title("AURA") == "A.U.R.A. // Arquitectura Unificada de Reconocimiento y Análisis"
    assert U.lore_intro("VULCANO").startswith("V.U.L.C.A.N.O. (Vector de Unión")
    hud_l = game.hud
    # los textos caben en sus cajas (sin desbordar el HUD)
    assert hud_l.fonts["s"].size(U.lore_title("AURA"))[0] + 62 < 1280 - 20                      # subtítulo de la Terminal
    assert hud_l.fonts["s"].size(U.lore_title("VULCANO"))[0] < 1280 - 40                        # bajo el título de la Base Central
    panel_w = 1180 - 310 - 28                                                                   # ancho útil del recuadro de diálogo
    for sender_l, line_l in (("AURA", f"{U.lore_intro('AURA')}... piloto... si me oyes... estoy atrapada en el Almacén 4..."),
                             ("VULCANO", f"{U.lore_intro('VULCANO')}: sistemas de mantenimiento reactivados tras décadas de silencio.")):
        rows_l = DialogueBox._wrap(line_l, hud_l.fonts["m"], panel_w)
        assert len(rows_l) <= 5 and all(hud_l.fonts["m"].size(r_)[0] <= panel_w for r_ in rows_l), (sender_l, rows_l)
    # Terminal Táctico: el subtítulo de AURA se dibuja y no pisa la fila de recursos
    game.new_campaign()
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.draw(game.screen)
    sub_rect = pygame.Rect(62, 64, hud_l.fonts["s"].size(U.lore_title("AURA"))[0], 16)
    assert any(game.screen.get_at((x_, y_))[:3] != (4, 10, 12) and game.screen.get_at((x_, y_))[1] > 100
               for x_ in range(sub_rect.left, sub_rect.right, 2) for y_ in range(sub_rect.top, sub_rect.bottom))
    # Base Central: la denominación de VULCANO aparece centrada bajo el título y sobre el reporte
    game.new_campaign()
    game.resources.vulcano_online = True
    game.resources.metal = 100
    game.machine.transition(GameState.SUB_ACT_1_4)
    game.advance(GameState.ACT_2_BASE)
    bm_l = screens[GameState.BASE_MANAGEMENT]
    bm_l.dialogue.clear()
    game.machine.draw(game.screen)
    nw = hud_l.fonts["s"].size(U.lore_title("VULCANO"))[0]
    band = [game.screen.get_at((x_, y_))[:3] for x_ in range(640 - nw // 2, 640 + nw // 2, 2) for y_ in range(38, 52)]
    assert any(c_[0] > 120 and c_[2] < 100 for c_ in band)
    # Acto 1: la primera intervención de AURA (1.1) y de VULCANO (1.4) lleva la sigla con su desglose
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_1)
    s11 = screens[GameState.SUB_ACT_1_1]
    dismiss(game)
    s11.told_aura = False
    teleport(s11, s11.hatch.pos + Vector2(120, 0))
    s11.hatch.is_open = True
    step(game, 2)
    first_aura = next(ln_ for ln_ in s11.dialogue.lines if ln_.sender == "AURA")
    assert first_aura.text.startswith("A.U.R.A. (Arquitectura Unificada de Reconocimiento y Análisis)")
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_4)
    s14 = screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    s14._reactivate(s14, s14.terminal) if hasattr(s14, "terminal") else None
    vul_lines = [ln_ for ln_ in s14.dialogue.lines if ln_.sender == "VULCANO"]
    if vul_lines:
        assert vul_lines[0].text.startswith("V.U.L.C.A.N.O. (Vector de Unión, Logística y Construcción de Activos Nucleares y Operativos)")
    game.machine.transition(GameState.MENU)


def test_095_controles_clic_izquierdo_dispara_clic_derecho_golpea(game):
    """Controles: clic izquierdo dispara; clic derecho golpea (Operador); en el nivel de drones el ratón es de los drones"""
    screens = game.machine.screens
    empty = pygame.sprite.Group()
    keys_o = Keys()
    # --- Operador suelto: clic derecho = golpe con munición; respeta 0,4 s y la cadencia del rifle
    pr_ = Player((400, 300), 800, 600)
    pr_.equipped, pr_.infinite_ammo = True, False
    prg_ = pygame.sprite.Group(pr_)
    foes_r = pygame.sprite.Group()
    pr_.melee_targets = (foes_r,)
    tgt_r = Enemy("scout", Vector2(470, 300), Vector2(470, 300), foes_r)
    foes_r.add(tgt_r)
    keys_o.clear()
    assert pr_.mag_rounds > 0 and not pr_.out_of_ammo
    pr_.queue_melee()
    pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 1 and pr_.shots_fired == 0 and tgt_r.hp == tgt_r.max_hp - C.PLAYER_MELEE_DAMAGE
    ammo_r = pr_.ammo
    pr_.queue_melee()                                                                  # otro clic al instante: enfriamiento
    pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 1
    for _ in range(round(C.PLAYER_MELEE_COOLDOWN * 60)):                               # el clic queda 0,25 s en espera...
        pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 1                                                       # ...y caduca: sin golpes en ráfaga
    pr_.queue_melee()
    pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 2 and pr_.ammo == ammo_r                                # golpe sin gastar balas
    pr_.shoot_timer = 0.0                                                              # acaba de disparar
    pr_.melee_timer = 0.0
    pr_.queue_melee()
    pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 2                                                       # espera la cadencia del rifle (0,15 s)
    for _ in range(round(C.PLAYER_SHOOT_RATE * 60)):
        pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 3                                                       # el clic pendiente golpea al terminar
    pr_.equipped = False
    pr_.melee_timer = 0.0
    pr_.queue_melee()
    pr_.update(1 / 60, keys_o, (600, 300), empty)
    assert pr_.melee_swings == 3                                                       # sin exoesqueleto no golpea
    # --- Acto 1 (escena de nivel): clic derecho golpea; en la pausa táctica no
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s12 = screens[GameState.SUB_ACT_1_2]
    dismiss(game)
    sw0 = s12.player.melee_swings
    right_click(game, s12.player.pos + Vector2(80, 0))
    step(game, 2)
    assert s12.player.melee_swings == sw0 + 1 and s12.player.shots_fired == 0
    press(game, pygame.K_SPACE)                                                        # pausa táctica
    assert s12.paused
    s12.player.melee_timer = 0.0
    right_click(game, s12.player.pos + Vector2(80, 0))
    press(game, pygame.K_SPACE)
    step(game, 2)
    assert s12.player.melee_swings == sw0 + 1                                          # el clic de la pausa no golpea al volver
    # --- Acto 2 (mando): clic derecho sobre una estructura abre su menú; en el suelo, orden de ataque a los drones
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000)
    w = a2.world
    assert build(a2, "pylon", (540, 620)) and build(a2, "tower", (580, 700))
    tw_r = next(iter(w.towers))
    right_click(game, tw_r.pos)
    step(game, 1)
    assert a2.menu is not None and a2.menu.building is tw_r and a2.order_marker is None
    a2.close_menu()
    right_click(game, a2.CC_POS + Vector2(500, -90))                                   # en el suelo: Attack-Move (marca roja)
    step(game, 1)
    assert a2.order_marker is not None and a2.menu is None
    press(game, pygame.K_v)                                                            # la tecla V no hace nada
    game.machine.transition(GameState.MENU)


def test_100_legibilidad_en_combate_barras_con_estela_banner_de_oleada(game):
    """Legibilidad en combate: barras con estela, banner de oleada, viñeta de daño y avisos"""

    _clock = [500.0]
    _real_now = cf._now
    cf._now = lambda: _clock[0]                                  # reloj controlado
    fb_surf = pygame.Surface((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))

    class _Ent:                                                  # entidad mínima para la barra
        pass

    e_ = _Ent()
    bar_rect = pygame.Rect(100, 100, 44, 5)
    cf.health_bar(fb_surf, e_, bar_rect, 1.0, hostile=True)
    assert e_._bar_ghost[0] == 1.0
    _clock[0] += 0.016
    cf.health_bar(fb_surf, e_, bar_rect, 0.5, hostile=True)
    assert 0.5 < e_._bar_ghost[0] < 1.0                           # el daño deja estela blanca que baja poco a poco
    assert tuple(fb_surf.get_at((bar_rect.x + 30, bar_rect.y + 2)))[:3] == (244, 244, 232)
    for _ in range(60):
        _clock[0] += 0.05
        cf.health_bar(fb_surf, e_, bar_rect, 0.5, hostile=True)
    assert e_._bar_ghost[0] == 0.5                                # la estela se agota
    _clock[0] += 0.016
    cf.health_bar(fb_surf, e_, bar_rect, 0.9)
    assert e_._bar_ghost[0] == 0.9                                # curar no deja rastro
    assert cf.bar_color(0.8) == (70, 235, 120) and cf.bar_color(0.4) == (255, 184, 48) and cf.bar_color(0.1, now=0.0) == (255, 70, 56)
    assert cf.bar_color(0.1, hostile=True) == (232, 72, 60)
    cf.health_bar(fb_surf, e_, pygame.Rect(0, 0, 10, 3), 0.0)    # vida 0 y barras estrechas: sin errores

    # barras reales: enemigo y estructura dañados se dibujan sin alterar su vida
    tower_fb = _create_b("tower", Vector2(300, 300))
    tower_fb.hp = tower_fb.max_hp * 0.3
    hp0 = tower_fb.hp
    tower_fb.draw_overlay(fb_surf, tower_fb.rect, Vector2())
    assert tower_fb.hp == hp0 and hasattr(tower_fb, "_bar_ghost")

    # banner de oleada: aparece al cambiar de fase y se apaga a los 2,6 s
    class _W:
        phase, wave, total_waves, endless, remaining, timer = "wave", 3, 5, False, 12, 0
    hud_fb = HUD()
    w_ = _W()
    fb_surf.fill((0, 0, 0))
    hud_fb.wave_banner.draw(fb_surf, hud_fb, w_)
    assert hud_fb.wave_banner._style[0] == "OLEADA 3 / 5"
    _clock[0] += 0.5
    hud_fb.wave_banner.draw(fb_surf, hud_fb, w_)
    assert fb_surf.get_at((C.WINDOW_WIDTH // 2, round(C.WINDOW_HEIGHT * 0.30) - 48 + 2))[:3] != (0, 0, 0)   # franja visible
    w_.wave = 5
    hud_fb.wave_banner.draw(fb_surf, hud_fb, w_)
    assert hud_fb.wave_banner._style[0] == "¡OLEADA FINAL!"
    w_.phase = "break"
    hud_fb.wave_banner.draw(fb_surf, hud_fb, w_)
    assert hud_fb.wave_banner._style[0] == "OLEADA 5 SUPERADA"
    _clock[0] += cf.WaveBanner.SHOW + 0.1
    fb_surf.fill((0, 0, 0))
    hud_fb.wave_banner.draw(fb_surf, hud_fb, w_)
    assert fb_surf.get_at((C.WINDOW_WIDTH // 2, 200))[:3] == (0, 0, 0)       # ya no se dibuja

    # viñeta: destella al perder vida, se apaga y late con vida baja
    class _P:
        hp, max_hp = 100.0, 100.0
    p_ = _P()
    vig = cf.DamageVignette()
    assert vig.strength(p_.hp, p_.max_hp, _clock[0]) == 0.0
    p_.hp = 80.0
    _clock[0] += 0.016
    first = vig.strength(p_.hp, p_.max_hp, _clock[0])
    assert 0.3 < first <= 0.85
    for _ in range(12):                                                      # 0,6 s en pasos de dibujo
        _clock[0] += 0.05
        last = vig.strength(p_.hp, p_.max_hp, _clock[0])
    assert last == 0.0                                                       # el destello se apaga
    p_.hp = 20.0
    _clock[0] += 0.016
    vig.strength(p_.hp, p_.max_hp, _clock[0])
    _clock[0] += 1.0
    assert vig.strength(p_.hp, p_.max_hp, _clock[0]) > 0.1                   # vida baja: pulso continuo
    for _ in range(12):                                                      # que se apague el destello de la última caída
        _clock[0] += 0.05
        vig.strength(p_.hp, p_.max_hp, _clock[0])
    p_.hp = 100.0
    _clock[0] += 0.016
    assert vig.strength(p_.hp, p_.max_hp, _clock[0]) == 0.0                  # curarse no destella y apaga el pulso
    vig.draw(fb_surf, _P())                                                  # dibujo real sin errores

    # avisos: se agrupan, se limitan a 3 y caducan
    al = cf.AlertToasts()
    for _ in range(3):
        al.push("Muro perdido", C.RED, key=("lost", "wall"))
    assert len(al.items) == 1 and al.items[0][4] == 3
    for k_ in range(5):
        al.push(f"Aviso {k_}", C.RED)
    assert len(al.items) == cf.AlertToasts.MAX
    al.draw(fb_surf, hud_fb)
    _clock[0] += cf.AlertToasts.TTL + 0.1
    al.draw(fb_surf, hud_fb)
    assert not al.items

    # integración: una estructura que cae avisa y suelta una onda roja; el HUD del Acto 2 dibuja todo sin errores
    cf.ALERTS.clear()
    a2_fb = new_act2(game, metal=500)
    tw = _create_b("tower", a2_fb.CC_POS + Vector2(120, 0))
    a2_fb._register(tw)
    blasts0 = len(combat.FX.blasts)
    tw.take_damage(99999)
    assert any(it[0] == ("lost", "tower") for it in cf.ALERTS.items) and len(combat.FX.blasts) > blasts0
    core_hp0 = a2_fb.core.hp
    step(game, 2)
    a2_fb.core.hp -= 50
    step(game, 2)
    assert any(it[0] == "core" for it in cf.ALERTS.items)                    # el Centro de Control bajo ataque
    a2_fb.core.hp = core_hp0
    cf.ALERTS.clear()
    cf._now = _real_now
    game.machine.transition(GameState.MENU)


def test_101_recogibles_tooltips_al_pasar_el_raton_piezas_de_aura_con(game):
    """Recogibles: tooltips al pasar el ratón, piezas de AURA con forma de cuerpo y feedback de daño"""

    a2_pk = new_act2(game, metal=500)
    pk_res = game.resources
    pk_items = [ScrapItem((2000, 1000), 25), CoreItem((2100, 1000), 2), AmmoBox((2200, 1000)), AlloyItem((2300, 1000), 1),
                ChassisPart((2400, 1000), 3)]
    titles = [pickup_card(it, pk_res)["title"] for it in pk_items]
    assert titles == ["CHATARRA", "NÚCLEO DE PLASMA", "CAJA DE MUNICIÓN", "ALEACIÓN MILITAR",
                      "COMPONENTE DE AURA · BRAZO DERECHO"], titles
    assert all(len(pickup_card(it, pk_res)["rows"]) >= 4 for it in pk_items)
    assert pickup_card(pk_items[0], pk_res)["rows"][0][1] == "+25 de metal"
    assert pickup_card(pk_items[4], pk_res)["rows"][1][1] == f"Recuperadas: {pk_res.chassis_found}/{C.CHASSIS_TOTAL_PARTS}"
    assert pickup_card(object(), pk_res) is None
    assert pickup_under([pygame.sprite.Group(*pk_items)], Vector2(2102, 1004)) is pk_items[1]          # el más cercano al ratón
    assert pickup_under([pygame.sprite.Group(*pk_items)], Vector2(2150, 1200)) is None                  # lejos de todo

    # las 6 piezas del chasis son distintas (cabeza, torso, 2 brazos, 2 piernas) y conservan caja y magnetismo
    imgs = {pygame.image.tostring(ChassisPart((0, 0), i).image, "RGBA") for i in range(6)}
    assert len(imgs) == 6 and [ChassisPart((0, 0), i).part_name for i in (0, 1, 4)] == ["Cabeza", "Torso", "Pierna izquierda"]
    cp = ChassisPart((500, 500), 0)
    assert cp.rect.size == (pa.PART_SIZE, pa.PART_SIZE) and cp.rect.center == (500, 500)
    pa._rng.seed(7)                                                         # estela determinista en la prueba
    tgt_pk = type("T", (), {"pos": Vector2(540, 500), "alive": lambda self: True})()
    for _ in range(5):
        cp.update(0.01, tgt_pk)
    assert cp.pos.x > 500 and cp.rect.center == (round(cp.pos.x), round(cp.pos.y)) and cp._trail      # imán + estela
    sc_pk = ScrapItem((600, 600))
    assert pygame.image.tostring(sc_pk.image, "RGBA") == pygame.image.tostring(pa.scrap_frame(sc_pk.variant), "RGBA")

    # hover real en el Acto 2: el tooltip aparece a los 0,5 s y muestra la tarjeta del material
    pk_scrap = ScrapItem(a2_pk.CC_POS + Vector2(200, 230), 33)
    a2_pk.world.scraps.add(pk_scrap)
    a2_pk.all_sprites.add(pk_scrap)
    step(game, 2)
    screen_pos = a2_pk.camera.to_screen(pk_scrap.pos)
    found = a2_pk.hover_card((int(screen_pos.x), int(screen_pos.y)))
    assert found is not None and found[0][0] == "pickup" and found[1]["title"] == "CHATARRA"
    _get_pos0 = pygame.mouse.get_pos
    pygame.mouse.get_pos = lambda: (int(screen_pos.x), int(screen_pos.y))
    game.tooltips.clear()
    step(game, 2)
    game.tooltips.since -= 600                                              # han pasado los 0,5 s de hover
    step(game, 1)
    assert game.tooltips.key == ("pickup", id(pk_scrap))
    pygame.mouse.get_pos = lambda: (5, 5)
    step(game, 1)
    assert a2_pk.hover_card((5, 5)) is None
    pygame.mouse.get_pos = _get_pos0

    # daño al Operador: cifra roja flotante, chispas, destello rojo del sprite y viñeta
    combat.FX.clear()
    pl_fb = Player(a2_pk.CC_POS + Vector2(0, 230), a2_pk.map_w, a2_pk.map_h)        # el Operador (en sus escenas)
    pl_fb.since_hit = 99.0
    hp_before = pl_fb.hp
    pl_fb.take_damage(12)
    assert pl_fb.hp < hp_before
    assert combat.FX.floaters and combat.FX.floaters[-1][2].startswith("-") and combat.FX.sparks
    img_plain = pygame.Surface((10, 10), pygame.SRCALPHA)
    img_plain.fill((10, 10, 10, 255))
    assert pl_fb._tint(img_plain).get_at((0, 0))[0] > 100                    # destello rojo tras el golpe
    pl_fb.since_hit = 5.0
    assert pl_fb._tint(img_plain) is img_plain                                 # y se apaga solo
    surf_fb = pygame.Surface((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
    combat.FX.draw(surf_fb, Vector2())                                         # dibuja la cifra sin errores
    t0_fl = len(combat.FX.floaters)
    combat.FX.update(1.0)
    assert len(combat.FX.floaters) < t0_fl                                     # la cifra caduca
    for _ in range(30):                                                        # mordidas continuas: cifras agrupadas, no una por fotograma
        pl_fb.take_damage(0.5, continuous_dt=1 / 60)
    assert 1 <= len(combat.FX.floaters) <= 4
    combat.FX.clear()
    game.machine.transition(GameState.MENU)


def test_108_terminal_tactico_el_reporte_no_pisa_otros_textos_ni_botones(game):
    """Terminal Táctico con reporte de misión, historial largo y mensaje de compra: nada se pisa y todo cabe en 1280x720"""
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r = game.resources
    r.history += ["Op 4 Infiltración en Complejo Tecnológico (superada): +240 de botín · +3 núcleos y +120 de bonus."] * 3
    game.report = ["Op 4 Infiltración en Complejo Tecnológico (superada): +999 de botín · +9 núcleos · +9 aleación y "
                   "+999 de bonus.", "Reembolso del árbol anterior: +12 núcleos de plasma por mejoras retiradas.",
                   "tercera línea que no se dibuja"]
    game.machine.transition(GameState.ACT_2_BASE)
    term = game.machine.active
    term.upgrade_msg = "Falta aleación militar (9) para desbloquear una especialización de nombre muy largo."
    game.machine.draw(game.screen)
    texts = term.text_rects
    assert len(texts["report"]) == 2 and len(texts["history"]) == 4
    screen = pygame.Rect(0, 0, C.WINDOW_WIDTH, C.WINDOW_HEIGHT)
    buttons = (list(term.op_rects.values()) + [term.proceed_rect] + list(term.node_rects.values())
               + list(term.drone_rects.values()) + list(term.tech_rects.values()))
    others = texts["upgrade_msg"] + texts["tech_header"]
    for rect in texts["report"] + texts["history"] + others:
        assert screen.contains(rect), rect
    for rect in texts["report"] + texts["history"]:
        assert rect.right <= 620, rect                                   # en la columna izquierda
        assert rect.collidelist(buttons) == -1 and rect.collidelist(others) == -1, rect
    rows = texts["history"] + texts["report"]                            # renglones apilados sin solaparse
    assert all(a.bottom <= b.top for a, b in zip(rows, rows[1:]))
    game.machine.transition(GameState.MENU)
