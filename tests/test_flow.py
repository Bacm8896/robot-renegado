"""Flujo entre estados: Acto 2 partido, modo Comandante, reintento y la partida completa."""
import random
import time as _time15

import pygame
from pygame.math import Vector2

import config as C
from src.core.audio_manager import audio as _audio15
from src.entities.building import BUILD_MENU, Building
from src.entities.chassis import ChassisPart as _CP
from src.entities.enemy import Enemy
from src.entities.player import Player as _Player
from src.entities.power import reaches as _reaches15
from src.managers.resource_manager import ResourceManager
from src.managers.state_machine import GameState, SubAct
from src.mechanics.modifiers import Modifiers
from src.mechanics.wave import Wave
import src.scenes.base_management as _bmmod
from src.scenes.base_management import SIEGE_DENIED as _DENIED15

from helpers import (build, build_bm, dismiss, held, left_click, mouse, mpos, new_act2, new_game, press, raze, right_click,
                     step)


def test_017_acto_2_partido_2_1_asedio_base_central_2_2_asalto(game):
    """Acto 2 partido: 2.1 asedio -> Base Central -> 2.2 asalto"""
    screens = game.machine.screens
    a2 = new_act2(game, metal=800, vulcano=True)
    w = a2.world
    assert build(a2, "wall", (620, 500)) and build(a2, "pylon", (520, 600)) and build(a2, "tower", (700, 700))
    wall2 = next(iter(w.walls))
    wall2.hp = 40
    tower2 = next(iter(w.towers))
    tower2.hp = 45
    # simula que se contuvo la oleada 5: al limpiarla arranca el asalto y VULCANO toma la base
    a2.wave.phase = "wave"
    a2.wave.wave = a2.wave.total_waves
    a2.wave.current = Wave(5, 1, a2.CC_POS)
    a2.wave.spawned = len(a2.wave.current.schedule)
    step(game, 3)
    assert game.machine.current_state is GameState.BASE_MANAGEMENT and game.machine.sub_act is SubAct.S2_1
    bm = screens[GameState.BASE_MANAGEMENT]
    assert bm.next_state is GameState.ACT_2_ASSAULT and len(bm.world.enemies) == 0
    assert len(bm.world.walls) == 1 and len(bm.world.towers) == 1 and len(bm.world.pylons) == 1     # la base viaja completa
    assert any(b.hp < b.max_hp for b in bm.world.structures)               # ...con el daño del asedio
    assert len(bm.damaged()) >= 1
    game.resources.metal = 300
    press(game, pygame.K_f)
    assert not bm.damaged()                                                # se reparó todo lo que quedaba dañado
    hp_walls = [round(b.hp) for b in bm.world.walls]
    press(game, pygame.K_SPACE)
    assert game.machine.current_state is GameState.ACT_2_ASSAULT and game.machine.sub_act is SubAct.S2_2
    a2 = screens[GameState.ACT_2_ASSAULT]
    dismiss(game)
    w = a2.world
    assert a2.assault and a2.wave.phase == "assault" and len(w.enemies) == 0
    assert len(w.walls) == 1 and len(w.towers) == 1 and len(w.pylons) == 1
    assert [round(b.hp) for b in w.walls] == hp_walls
    assert a2.foundry_core.shielded and a2.foundry_core.alive()            # la Fundición se reinicia para el asalto
    assert game.checkpoints[SubAct.S2_2]["base_layout"]                    # checkpoint con la base desplegada
    # reintento del 2.2: vuelve al inicio del asalto con el presupuesto de rescate
    a2.core.take_damage(99999)
    step(game, 100)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT and game.machine.sub_act is SubAct.S2_2
    press(game, pygame.K_r)
    assert game.machine.current_state is GameState.ACT_2_ASSAULT and game.resources.metal == C.RESCUE_METAL
    a2 = screens[GameState.ACT_2_ASSAULT]
    assert len(a2.world.walls) == 1 and a2.core.hp > 0                     # base del checkpoint, núcleo en pie
    # victoria real: destruir el perímetro y el núcleo de la Fundición... y las bases enemigas (que vienen de 2.1)
    assert len(a2.enemy_bases) == 1 and not a2.enemy_bases[0].destroyed
    for t_ in list(a2.foundry_core.perimeter):
        t_.take_damage(9999)
    a2.foundry_core.take_damage(99999)
    for b_ in a2.enemy_bases:
        raze(b_)
    step(game, 60 * 4)
    assert game.machine.current_state is GameState.VICTORY


def test_018_sin_vulcano_en_linea_no_hay_intermedio_y_nunca_hay(game):
    """Sin VULCANO en línea no hay intermedio; y nunca hay alternancia en pleno combate"""
    game.new_campaign()
    game.advance(GameState.SUB_ACT_1_2)
    assert game.machine.current_state is GameState.SUB_ACT_1_2             # sin VULCANO: transición directa
    a2 = new_act2(game, vulcano=True)
    a2.wave.timer = 0.2
    step(game, 30)
    assert game.machine.current_state is GameState.ACT_2_PLAY
    for key in (pygame.K_TAB, pygame.K_v, pygame.K_b, pygame.K_h, pygame.K_m, pygame.K_x, pygame.K_c, pygame.K_f,
                pygame.K_SPACE, pygame.K_RETURN, pygame.K_F2, pygame.K_F3):
        press(game, key)
        step(game, 2)
        assert game.machine.current_state is GameState.ACT_2_PLAY, key      # ninguna tecla cede el control a VULCANO
    a2.paused = False                                    # ESPACIO alterna la pausa táctica
    # los Arietes de la Fundición ya no llevan piezas del chasis (llegan con las bases): sueltan chatarra y núcleos
    ariete = Enemy("ariete", (900, 600), a2.CC_POS, a2.world.enemies)
    ariete.on_death = a2._on_enemy_death                 # como hace el gestor de oleadas al crearlos
    a2.world.enemies.add(ariete)
    before, scraps_b = len(a2.world.parts), len(a2.world.scraps)
    ariete.take_damage(99999)
    assert len(a2.world.parts) == before and len(a2.world.scraps) > scraps_b
    _cp = _CP(Vector2(900, 600), 0)
    a2.world.parts.add(_cp)
    f0 = game.resources.chassis_found
    step(game, int(60 * C.AUTO_COLLECT_DELAY) + 10)                      # modo Comandante: la base recoge la pieza sola
    assert game.resources.chassis_found == f0 + 1 and not a2.world.parts


def test_031_modo_comandante_en_el_acto_2_bloqueo_del_asedio_bunker(game):
    """Modo Comandante en el Acto 2, bloqueo del asedio (Búnker + Fábrica) y red eléctrica estable"""
    screens = game.machine.screens
    # --- Acto 2 sin Operador: ni avatar ni HUD del piloto; cámara RTS libre; lo caído llega solo a la base
    a15 = new_act2(game, metal=2000)
    assert a15.world.player is None and a15.player not in a15.all_sprites and not hasattr(a15.player, "hp")
    assert a15.FREE_CAMERA and a15.drone_status() == ""                              # sin Fábrica no se exige flota
    game.machine.draw(game.screen)                                                    # HUD de mando (sin vida, balas ni Dash)
    off15 = Vector2(a15.camera.offset)
    held[pygame.K_d] = True
    step(game, 20)
    held.clear()
    assert a15.camera.offset.x > off15.x                                              # WASD mueve la cámara sin pausa
    m15 = game.resources.metal
    sc15 = a15._drop_scrap(a15.CC_POS + Vector2(150, 0), 25)
    step(game, int(60 * (C.AUTO_COLLECT_DELAY - 1)))
    assert sc15.alive()                                                               # los carroñeros aún pueden robarla
    step(game, 90)
    assert not sc15.alive() and game.resources.metal >= m15 + 25
    for _ in range(50):                                                               # el Acto 2 ya no suelta munición ni botiquines
        a15._on_enemy_death(Enemy("tank", (900, 600), a15.CC_POS, a15.world.enemies))
    assert len(a15.world.ammo_boxes) == 0 and len(a15.world.medkits) == 0
    press(game, pygame.K_h)                                                           # [H] no hace nada (no hay piloto)
    # --- la Fábrica es el ejército del Comandante: disponible al entrar al Acto 2 (tecla 7) y obedece el Attack-Move
    assert game.resources.structure_unlocked("fabrica") and [b_ for k_, b_ in BUILD_MENU if k_ == pygame.K_7] == ["fabrica"]
    assert build(a15, "pylon", (540, 620)) and build(a15, "fabrica", (640, 720))
    a15.factory.build_left = 0
    dr15 = a15.factory._spawn_drone("attack")
    a15.world.drones.add(dr15)
    assert a15.issue_attack_move(a15.CC_POS + Vector2(600, 0)) >= 1 and a15.order_marker is not None
    game.machine.transition(GameState.MENU)
    rU15 = ResourceManager()
    assert not rU15.structure_unlocked("fabrica") and rU15.structure_requirement("fabrica") == "Completa la incursión inicial"
    rU15.incursion_level = 2
    assert rU15.structure_unlocked("fabrica") and not rU15.factory_blueprints          # construirla sí; los planos del asedio: Op 4
    # --- consola del Búnker: sin Búnker o sin planos de la Fábrica, acceso denegado (aviso y tono de error)
    game.new_campaign()
    r15 = game.resources
    r15.vulcano_online = True
    r15.bunker_built, r15.factory_blueprints = True, False                            # Búnker sí, planos no
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm15 = screens[GameState.BASE_MANAGEMENT]
    t15 = _time15.monotonic()
    assert bm15.bunker_console is not None
    bm15.bunker_console.interact(bm15)
    assert not bm15.siege_prompt and any(_DENIED15 in ln_.text for ln_ in bm15.dialogue.lines) and _audio15.played("error", t15)
    r15.bunker_built = False                                                          # planos sí, Búnker no
    r15.factory_blueprints = True
    assert not r15.can_start_siege
    bm15.request_siege()
    assert not bm15.siege_prompt
    r15.bunker_built = True                                                           # las dos condiciones: adelante
    assert r15.can_start_siege
    bm15.request_siege()
    assert bm15.siege_prompt
    bm15.siege_prompt = False
    game.machine.transition(GameState.MENU)
    # --- red: conectado todo lo que toca un círculo de red (aunque su centro quede fuera), en cualquier punto de la cadena
    a15 = new_act2(game, metal=6000)
    w15 = a15.world
    assert build(a15, "pylon", (540, 620)) and build(a15, "pylon", (660, 620)) and build(a15, "pylon", (780, 620))
    foco15 = Building("foco", (942, 620))                                             # centro a 162 px del último pilón...
    a15._register(foco15)
    a15.grid.update()
    a15._sync_energy()
    last15 = max(w15.pylons, key=lambda p_: p_.pos.x)
    assert last15.pos.distance_to(foco15.pos) > C.POWER_RADIUS and _reaches15(last15.pos, foco15.rect)
    assert foco15.is_powered and foco15.active                                         # ...pero su huella está dentro: con energía
    # suministro: si la demanda cabe en la capacidad, todo lo conectado tiene energía; si no, se apaga solo lo más nuevo
    rng15 = random.Random(15)
    for _ in range(25):
        nodes15 = [a15.core] + [p_ for p_ in w15.pylons if p_.is_powered]
        bt15 = rng15.choice(["pylon", "tower", "foco", "balista"])
        a15.build_choice = bt15
        a15._try_build(rng15.choice(nodes15).pos + Vector2(rng15.uniform(-180, 180), rng15.uniform(-180, 180)))
        a15.build_choice = None
        step(game, 1)
        cons15 = [b_ for b_ in w15.structures if b_.energy_cost > 0 and b_.building_type != "pylon" and b_.is_powered]
        if sum(b_.energy_cost for b_ in cons15) + a15._upkeep() <= a15.energy_capacity():
            assert all(b_.energized for b_ in cons15)
        powered15 = [a15.core] + [p_ for p_ in w15.pylons if p_.is_powered]
        assert all(b_.is_powered for b_ in w15.structures if b_.energy_cost > 0 and b_.building_type != "pylon"
                   and any(_reaches15(n_.pos, b_.rect) for n_ in powered15))
    game.machine.transition(GameState.MENU)


def test_040_base_central_en_modo_comandante_sin_operador_camara_libre_y(game):
    """Base Central en modo Comandante: sin Operador, cámara libre y VULCANO constructor"""
    screens = game.machine.screens
    # --- arranca sin la entidad Operador
    assert not hasattr(_bmmod, "Player")                                                    # la escena ni siquiera la importa
    game.new_campaign()
    rc = game.resources
    rc.vulcano_online = True
    rc.metal = 300
    game.machine.transition(GameState.BASE_MANAGEMENT)
    bmc = screens[GameState.BASE_MANAGEMENT]
    assert not isinstance(bmc.player, _Player) and not any(isinstance(s_, _Player) for s_ in bmc.all_sprites)
    assert bmc.sites == [] and bmc.campaign_terminal is not None and bmc.INSTANT_BUILD is False
    game.machine.draw(game.screen)
    # --- cámara libre tipo RTS: WASD / flechas / bordes, limitada al mapa
    cam_ = bmc.camera
    off0 = Vector2(cam_.offset)
    held[pygame.K_d] = True
    step(game, 30)
    held.clear()
    assert cam_.offset.x > off0.x and cam_.offset.y == off0.y                               # WASD mueve la cámara
    off1 = Vector2(cam_.offset)
    held[pygame.K_UP] = True
    step(game, 30)
    held.clear()
    assert cam_.offset.y < off1.y                                                           # las flechas también
    held[pygame.K_a] = True
    step(game, 600)
    held.clear()
    assert cam_.offset.x == 0                                                               # límites del mapa
    held[pygame.K_s] = True
    held[pygame.K_d] = True
    step(game, 1500)
    held.clear()
    assert cam_.offset.x == bmc.map_w - cam_.view.x and cam_.offset.y == bmc.map_h - cam_.view.y
    mpos[0], mpos[1] = 3, 300                                                               # borde izquierdo de la pantalla
    x_edge_ = cam_.offset.x
    step(game, 30)
    assert cam_.offset.x < x_edge_                                                          # el borde desplaza la cámara
    mpos[0], mpos[1] = 640, 300
    cam_.offset = Vector2(100, 100)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(500, 300), rel=(20, 10), buttons=(0, 1, 0)))
    assert cam_.offset == Vector2(80, 90)                                                   # clic central arrastrado
    # --- VULCANO: ordenar la obra coloca un sitio y no cobra nada todavía
    cam_.offset = Vector2(max(0, bmc.CC_POS.x - 640), max(0, bmc.CC_POS.y - 360))
    spot_ = bmc.CC_POS + Vector2(200, 80)
    bmc.build_choice = "wall"
    bmc._try_build(spot_)
    bmc.build_choice = None
    assert len(bmc.sites) == 1 and bmc.sites[0].btype == "wall" and rc.metal == 300 and not bmc.world.walls
    site_c = bmc.sites[0]
    assert site_c in bmc.world.solids and site_c.total == 400 and site_c.scrap_cost == 30
    assert not build_bm(bmc, "wall", spot_)                                                 # nada se construye sobre la obra
    assert bmc.hover_card(bmc.camera.to_screen(site_c.pos))[1]["title"] == "OBRA: MURO DE ACERO"
    d_start = bmc.vulcano.pos.distance_to(site_c.pos)
    step(game, 30)
    assert bmc.vulcano_status == "moving" and bmc.vulcano.pos.distance_to(site_c.pos) < d_start   # acude a su velocidad normal
    assert d_start - bmc.vulcano.pos.distance_to(site_c.pos) <= C.VULCANO_SPEED * 0.5 + 1
    for _ in range(1200):
        step(game, 1)
        if bmc.vulcano_status == "building":
            break
    assert bmc.vulcano_status == "building" and bmc.vulcano.pos.distance_to(site_c.pos) <= C.VULCANO_WORK_RANGE + site_c.rect.w / 2 + 1
    m_a, p_a = rc.metal, site_c.progress
    step(game, 60)
    assert site_c.progress - p_a == C.VULCANO_REPAIR_RATE or abs((site_c.progress - p_a) - C.VULCANO_REPAIR_RATE) < 1.5   # 80 HP/s
    assert rc.metal < m_a and not bmc.world.walls                                           # cobra mientras construye
    for _ in range(900):
        step(game, 1)
        if not bmc.sites:
            break
    wall_c = next(iter(bmc.world.walls))
    assert not bmc.sites and rc.metal == 300 - 30 and wall_c.hp == wall_c.max_hp == 400     # descuenta 30 y queda al 100%
    step(game, 2)
    assert wall_c.pos == Vector2(site_c.pos) and not site_c.alive() and bmc.vulcano_status == "idle"        # sin más órdenes: flota junto al Núcleo
    # --- sin chatarra la obra espera; con chatarra continúa
    rc.metal = 0
    spot2_ = bmc.CC_POS + Vector2(-100, 200)
    assert build_bm(bmc, "wall", spot2_, frames=1) is False and len(bmc.sites) == 1
    site_w = bmc.sites[0]
    step(game, 600)
    assert bmc.vulcano_status == "waiting_scrap" and site_w.waiting and 0 <= site_w.progress < 100 and rc.metal == 0
    rc.metal = 100
    for _ in range(900):
        step(game, 1)
        if not bmc.sites:
            break
    assert not bmc.sites and rc.metal == 100 - 30 and len(bmc.world.walls) == 2          # con chatarra termina y cobra los 30
    # --- prioridad: lo crítico (niveles 0-2) se repara antes que la obra
    wall_c.hp = 50
    bmc.build_choice = "wall"
    bmc._try_build(bmc.CC_POS + Vector2(-100, -100))
    bmc.build_choice = None
    site_p = bmc.sites[0]
    step(game, 5)
    assert bmc.vulcano_status == "repairing" and site_p.progress == 0                       # ocupado reparando: la obra espera
    for _ in range(1200):
        step(game, 1)
        if not bmc.sites:
            break
    assert wall_c.hp == wall_c.max_hp and not bmc.sites and len(bmc.world.walls) == 3       # repara primero y luego construye
    # --- cancelar reembolsa lo gastado; desplegar cancela las obras pendientes
    rc.metal = 500
    bmc.build_choice = "tower"
    bmc._try_build(bmc.CC_POS + Vector2(120, 120))
    bmc.build_choice = None
    site_t = bmc.sites[0]
    for _ in range(1200):
        step(game, 1)
        if site_t.progress > 80:
            break
    spent_ = site_t.paid
    assert spent_ > 0 and rc.metal == 500 - spent_
    right_click(game, site_t.pos)                                                           # clic derecho sobre la obra: cancela
    assert not bmc.sites and rc.metal == 500 and not site_t.alive()
    bmc.build_choice = "wall"
    bmc._try_build(bmc.CC_POS + Vector2(-160, 120))
    bmc.build_choice = None
    step(game, 200)
    paid_ = bmc.sites[0].paid
    assert paid_ > 0
    press(game, pygame.K_SPACE)                                                             # desplegar: las obras sin terminar no viajan
    assert not bmc.sites and rc.metal == 500                                              # y se reembolsó lo gastado
    assert not any(e_["type"] == "wall" and tuple(e_["pos"]) == tuple(bmc.CC_POS + Vector2(-160, 120)) for e_ in rc.base_layout)
    # --- terminales con un clic y cursor contextual
    game.new_campaign()
    rt2 = game.resources
    rt2.vulcano_online = True
    rt2.command_module = True
    rt2.metal, rt2.cores = 450, 2
    game.machine.transition(GameState.BASE_MANAGEMENT)
    bmt = screens[GameState.BASE_MANAGEMENT]
    mp_ = bmt.camera.to_screen(bmt.campaign_terminal.pos)
    mpos[0], mpos[1] = int(mp_.x), int(mp_.y)
    step(game, 2)
    assert bmt.campaign_terminal.near and bmt._interactive_at(bmt.campaign_terminal.pos) and bmt._cursor == pygame.SYSTEM_CURSOR_HAND
    mpos[0], mpos[1] = 640, 20
    step(game, 2)
    assert not bmt._interactive_at(Vector2(bmt.camera.to_world((640, 20)))) and bmt._cursor == pygame.SYSTEM_CURSOR_ARROW
    left_click(game, bmt.campaign_terminal.pos)                                            # sin incursión inicial: avisa, no abre
    assert game.machine.current_state is GameState.BASE_MANAGEMENT and any("incursión inicial" in ln_.text for ln_ in bmt.dialogue.lines)
    left_click(game, bmt.bunker_site.pos)                                                  # el Búnker, con un clic (sin proximidad)
    assert rt2.bunker_built and bmt.bunker_console is not None
    assert bmt._interactive_at(bmt.bunker_console.pos)
    rt2.initial_done = True
    left_click(game, bmt.campaign_terminal.pos)                                            # tras la inicial: abre el menú de campaña
    assert game.machine.current_state is GameState.CAMPAIGN_MENU
    game.machine.transition(GameState.MENU)
    # --- la incursión mantiene al Operador con sus controles directos
    game.new_campaign()
    game.resources.incursion_level = 1
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.INCURSION, mode="raid")
    isc = game.machine.active
    assert isinstance(isc.player, _Player) and isc.player.alive() and isc.player in isc.all_sprites
    p_before_ = Vector2(isc.player.pos)
    held[pygame.K_d] = True
    step(game, 30)
    held.clear()
    assert isc.player.pos.x > p_before_.x                                                  # WASD mueve al Operador
    shots_ = isc.player.shots_fired
    mouse[0] = True
    step(game, 10)
    mouse[0] = False
    assert isc.player.shots_fired > shots_ or isc.player.ammo < isc.player.capacity        # el clic izquierdo dispara
    game.machine.transition(GameState.MENU)


def test_070_reintento_de_sub_acto(game):
    """Reintento de sub-acto"""
    screens = game.machine.screens
    a2 = new_act2(game, metal=2000, threat=2)
    assert build(a2, "wall", (620, 500))
    a2.core.take_damage(99999)
    step(game, 100)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT and game.machine.sub_act is SubAct.S2_1
    press(game, pygame.K_r)
    assert game.machine.current_state is GameState.ACT_2_SETUP
    assert game.resources.metal == C.RESCUE_METAL == 120 and game.resources.threat_level == 2
    a2 = screens[GameState.ACT_2_SETUP]
    assert a2.core.hp == 500 and len(a2.world.structures) == 1
    step(game, 5)
    a2.core.take_damage(10 ** 6)                         # también al caer el Centro de Control (no hay piloto en el mapa)
    step(game, 100)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT
    press(game, pygame.K_ESCAPE)
    assert game.machine.current_state is GameState.MENU
    # 1.1: el reintento reaparece en el refugio, sin traje y con los suministros iniciales
    press(game, pygame.K_RETURN)
    s = screens[GameState.SUB_ACT_1_1]
    dismiss(game)
    s.res.equipped = True
    game.resources.add_metal(300)
    s.player.take_damage(9999)
    step(game, 120)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT and game.machine.sub_act is SubAct.S1_1
    press(game, pygame.K_r)
    s = screens[GameState.SUB_ACT_1_1]
    assert game.machine.current_state is GameState.SUB_ACT_1_1
    assert game.resources.metal == C.STARTING_METAL_ACT1 and not game.resources.equipped and not s.player.equipped
    assert s.player.pos.distance_to(s.level.marker("start")) < 1 and len(s.world.enemies) == 1
    # 1.2 / 1.3 / 1.4: checkpoint con el progreso del sub-acto anterior
    game.machine.transition(GameState.MENU)                               # salir antes: la misma pantalla activa no se reinicia
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    dismiss(game)
    game.resources.aura_linked = True
    s.player.take_damage(9999)
    step(game, 120)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT and game.machine.sub_act is SubAct.S1_2
    press(game, pygame.K_r)
    s = screens[GameState.SUB_ACT_1_2]
    assert game.machine.current_state is GameState.SUB_ACT_1_2
    assert game.resources.equipped and not game.resources.aura_linked          # vuelve al checkpoint del 1.2
    assert s.ram.alive() and len(s.world.enemies) == 6
    assert not s.dialogue.blocking_active                               # al reintentar no se repite la historia
    game.machine.transition(GameState.SUB_ACT_1_3)
    s = screens[GameState.SUB_ACT_1_3]
    dismiss(game)
    game.resources.metal = 10
    s.core.take_damage(99999)                            # caen los condensadores de AURA
    step(game, 100)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT and game.machine.sub_act is SubAct.S1_3
    press(game, pygame.K_r)
    s = screens[GameState.SUB_ACT_1_3]
    assert game.machine.current_state is GameState.SUB_ACT_1_3 and s.core.alive()
    assert game.resources.metal >= C.SUPPLY_METAL_1_3 and s.charge == C.AURA_CHARGE_TIME
    assert len(s.world.structures) == 1                  # solo los condensadores: construcciones reiniciadas


def test_102_flujo_completo_5_oleadas_asalto_victoria(game):
    """Flujo completo: 5 oleadas -> asalto -> victoria"""
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=6000, threat=3)
    w = a2.world
    LAYOUT = [("pylon", (540, 620)), ("pylon", (660, 620)), ("pylon", (780, 620)),
              ("pylon", (540, 540)), ("pylon", (540, 700)),
              ("balista", (820, 540)), ("balista", (820, 700)), ("balista", (860, 620)),
              ("tower", (780, 540)), ("tower", (780, 700)), ("balista", (820, 580)), ("tower", (820, 660)),
              ("foco", (700, 540)),
              ("pylon", (420, 500)), ("pylon", (380, 700)), ("pylon", (300, 600)), ("pylon", (660, 700)),
              ("tower", (480, 520))]                       # sin piloto: una Ligera (con su energía) cubre el núcleo
    for kind, pos in LAYOUT:
        assert build(a2, kind, pos), (kind, pos)
    next(t_ for t_ in w.towers if t_.pos == Vector2(820, 580)).choose_route("B")       # Tesla
    next(t_ for t_ in w.towers if t_.pos == Vector2(820, 660)).choose_route("B")       # Lanzallamas
    next(t_ for t_ in w.towers if t_.pos == Vector2(820, 540)).choose_route("A")       # Perforante
    a2._sync_energy()
    assert all(t_.is_powered for t_ in w.towers) and all(f_.is_powered for f_ in w.focos)
    assert a2.energy_free() >= 0, a2.energy_free()
    a2.wave.timer = 0.5
    random.seed(3)
    frames = 0
    wave_marks = {}
    while frames < 60 * 900 and a2.wave.phase != "assault":
        step(game, 1)
        frames += 1
        for b in w.structures:                       # solo se valida el flujo: defensas inmortales (modo Comandante)
            b.hp = b.max_hp
            b.breaking = False
        a2.core.hp = a2.core.max_hp
        wave_marks.setdefault(a2.wave.wave, frames)
    mouse[0] = False
    assert a2.wave.phase == "assault" and game.machine.current_state is GameState.ACT_2_PLAY, (a2.wave.phase, a2.wave.wave, frames)
    assert a2.dialogue.blocking_active                                   # el aviso del asalto también es historia
    dismiss(game)
    print("  asalto tras", frames, "fotogramas; robado:", a2.stolen, "| tiers Fundicion:", a2.foundry.tiers)
    for t in list(a2.foundry_core.perimeter):
        t.take_damage(9999)
    a2.foundry_core.take_damage(99999)
    step(game, 60)
    assert game.machine.current_state is not GameState.VICTORY                  # quedan bases enemigas
    for b_ in a2.enemy_bases:
        raze(b_)
    step(game, 60 * 4)
    assert game.machine.current_state is GameState.VICTORY
    press(game, pygame.K_RETURN)
    assert game.machine.current_state is GameState.MENU


def test_103_los_modificadores_viven_en_el_mundo_de_cada_escena(game):
    """Estado global: AURA, la rama de Mando y los premios viven en world.mods y no pasan de una escena o partida a otra"""
    nodes = {"linea_montaje", "reciclaje_campo", "red_eficiente", "artilleria_pesada"}
    a2 = new_act2(game, metal=2000, before=lambda r_: r_.op_nodes.update(nodes))
    m = a2.world.mods
    assert (m.factory_time_mult, m.scrap_mult, m.turret_energy_mult, m.command_turret_damage) == (0.75, 1.25, 0.80, 0.15)
    m.reward_turret_damage = 0.25                                       # premio «Munición incendiaria» de este mapa
    assert build(a2, "pylon", (520, 600)) and build(a2, "tower", (600, 660))
    tw = next(iter(a2.world.towers))
    assert abs(tw.hit_damage - tw.damage * (1 + 0.25 + m.aura_turret_damage + 0.15)) < 1e-9
    assert tw.energy_draw() == 4                                        # Red Eficiente: 5 -> 4
    # otra partida a la vez: empieza sin nada de la primera, y la primera conserva lo suyo
    otra = new_act2(new_game(), metal=2000)
    mo = otra.world.mods
    assert (mo.factory_time_mult, mo.scrap_mult, mo.turret_energy_mult, mo.command_turret_damage) == (1.0, 1.0, 1.0, 0.0)
    assert mo.reward_turret_damage == 0.0 and m.reward_turret_damage == 0.25
    assert tw.energy_draw() == 4 and Modifiers().turret_damage_mult == 1.0
    # escena del Operador: mundo nuevo, sin premio y sin rama de Mando
    game.machine.transition(GameState.MENU)
    game.machine.transition(GameState.SUB_ACT_1_2)
    m12 = game.machine.screens[GameState.SUB_ACT_1_2].world.mods
    assert (m12.factory_time_mult, m12.scrap_mult, m12.command_turret_damage, m12.reward_turret_damage) == (1.0, 1.0, 0.0, 0.0)
