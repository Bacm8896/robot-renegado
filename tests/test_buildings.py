"""Estructuras: torretas, muros, Compuerta, Búnker, desbloqueo y construcción."""
import math
import time as _time16

import pygame
from pygame.math import Vector2

import config as C
from src.config import UNITS as _U2, UNITS as _U4, UNITS as U
from src.core.audio_manager import audio as _audio16
from src.entities import WorldRefs
from src.entities.building import BUILD_MENU, BUILD_MENU as _BM0, BUILD_MENU as _BM4, Building, create_building as _cb4
from src.entities.drones import ReconDrone
from src.entities.enemy import Enemy
from src.entities.factory import drone_stats as _ds3
from src.entities.player import Player
from src.entities.projectile import Projectile
from src.entities.scrap import ScrapItem
from src.managers.resource_manager import CampaignRun as _CR4, ResourceManager as _RM, ResourceManager as _RM4
from src.managers.state_machine import GameState
from src.mechanics import combat
from src.mechanics.base_layout import capture_base, capture_base as _capture4
from src.mechanics.pathing import FlowField
from src.ui.hud import HUD
from src.ui.tooltips import locked_card, structure_card as _scard

from helpers import build, build_bm, dismiss, held, left_click, mpos, new_act2, press, right_click, step, teleport


def test_016_base_central_acciones_estrategicas_de_vulcano(game):
    """Base Central: acciones estratégicas de VULCANO"""
    screens = game.machine.screens
    game.new_campaign()
    game.resources.vulcano_online = True
    game.machine.transition(GameState.SUB_ACT_1_4)
    game.advance(GameState.ACT_2_BASE)                                     # VULCANO en línea: antes pasa por la base
    assert game.machine.current_state is GameState.BASE_MANAGEMENT
    bm = screens[GameState.BASE_MANAGEMENT]
    res = game.resources
    res.metal = 100
    res.chassis_found = 0
    press(game, pygame.K_c)                                                # sin componentes: nada
    assert res.chassis_installed == 0
    res.chassis_found = 1
    res.metal = 0
    press(game, pygame.K_c)                                                # gratis: se monta aunque no quede chatarra
    assert res.chassis_installed == 1 and res.metal == 0
    res.chassis_installed = 0
    res.metal = 500
    assert build_bm(bm, "pylon", (520, 600)) and build_bm(bm, "tower", (600, 700)) and build_bm(bm, "wall", (740, 660))
    assert not build_bm(bm, "pylon", (1400, 900))                             # la regla del enlace obligatorio sigue vigente
    tower_bm = next(iter(bm.world.towers))
    wall_bm = next(iter(bm.world.walls))
    assert tower_bm.is_powered                                             # la torreta está dentro del radio del pilón
    # reparar: una a una y todas a la vez, respetando el metal disponible
    tower_bm.hp, wall_bm.hp = 10, 40                                       # torreta al 20%, muro al 40%
    cost_t, cost_w = bm.repair_cost(tower_bm), bm.repair_cost(wall_bm)
    assert (cost_t, cost_w) == (58, 72)                                    # ceil(faltante * 0.2)
    res.metal = 60
    press(game, pygame.K_f)                                                # repara primero la más dañada; el resto, si alcanza
    assert tower_bm.hp == tower_bm.max_hp and wall_bm.hp == 40 and res.metal == 2
    res.metal = 5
    press(game, pygame.K_f)
    assert wall_bm.hp == 40 and res.metal == 5                             # sin metal suficiente no repara
    res.metal = 200
    press(game, pygame.K_f)
    assert wall_bm.hp == wall_bm.max_hp and not bm.damaged()
    # reubicar = desmontar (reembolso 70%) + construir
    held[pygame.K_x] = True
    m0 = res.metal
    right_click(game, wall_bm.pos)
    held.clear()
    assert not wall_bm.alive() and res.metal == m0 + 21 and len(bm.world.walls) == 0     # 70% de 30
    assert build_bm(bm, "wall", (780, 620)) and len(bm.world.walls) == 1
    # el núcleo no se puede desmontar
    held[pygame.K_x] = True
    right_click(game, bm.core.pos)
    held.clear()
    assert bm.core.alive()
    # desplegar con clic en el botón (no solo con ESPACIO)
    bm.core.hp = bm.core.max_hp * 0.6
    next_state = bm.next_state
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bm.buttons["deploy"].center))
    assert game.machine.current_state is next_state
    assert res.base_core_hp == 300 and {e["type"] for e in res.base_layout} == {"pylon", "tower", "wall"}


def test_032_autodefensa_del_centro_de_control_y_bono_de_despliegue_del(game):
    """Autodefensa del Centro de Control y bono de despliegue del Acto 2"""
    screens = game.machine.screens
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r16 = game.resources
    r16.initial_done = True
    r16.metal = 500
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.ACT_2_SETUP)
    a16 = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    assert r16.metal == 500 + C.ACT2_DEPLOY_BONUS == 540                              # +40 al desplegar el 2.1
    a16.wave.timer = 99999
    assert a16.core.self_defense
    spec16 = U.BUILDINGS["core"]
    sc16 = Enemy("scout", a16.core.pos + Vector2(spec16["defense_range"] - 30, 0), a16.CC_POS, a16.world.enemies)
    sc16.speed = 0
    a16.world.enemies.add(sc16); a16.world.targets.add(sc16); a16.all_sprites.add(sc16)
    t16 = _time16.monotonic()
    for _ in range(60 * 3):
        step(game, 1)
        if not sc16.alive():
            break
    assert not sc16.alive() and _audio16.played("core_shot", t16)                     # el núcleo abate al Scout que se cuela
    far16 = Enemy("scout", a16.core.pos + Vector2(spec16["defense_range"] + 120, 0), a16.CC_POS, a16.world.enemies)
    far16.speed = 0
    a16.world.enemies.add(far16); a16.world.targets.add(far16); a16.all_sprites.add(far16)
    step(game, 60)
    assert far16.alive() and far16.hp == far16.max_hp                                # corto alcance: lo lejano es de las torretas
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_3)
    assert not screens[GameState.SUB_ACT_1_3].core.self_defense                        # el tutorial (con piloto) no lo lleva
    game.machine.transition(GameState.MENU)


def test_039_bunker_de_mando(game):
    """Búnker de Mando"""
    screens = game.machine.screens
    # --- datos y estructura
    assert (_U4.BUNKER["cost"], _U4.BUNKER["cores"], _U4.BUNKER["hp"], _U4.BUNKER["cells"]) == (400, 2, 800, 3)
    bk4 = _cb4("bunker", (300, 300))
    assert (bk4.max_hp, bk4.rect.size, bk4.core_cost, bk4.energy_cost, bk4.requires_power) == (800, (120, 120), 2, 0, False)
    assert "bunker" not in [b_ for _, b_ in _BM4]                                          # solo se monta en su sitio de obra
    # --- persistencia (CampaignRun, snapshot y ResourceManager)
    cr4 = _CR4()
    assert cr4.bunker_built is False and cr4.to_dict()["bunker_built"] is False
    cr4.bunker_built = True
    assert _CR4.from_dict(cr4.to_dict()).bunker_built is True
    leg4 = cr4.to_dict()
    del leg4["bunker_built"]
    assert _CR4.from_dict(leg4).bunker_built is False                                      # partida antigua: sin Búnker
    rm4 = _RM4()
    snap4 = rm4.snapshot()
    rm4.bunker_built = True
    snap4b = rm4.snapshot()
    assert snap4["bunker_built"] is False and snap4b["bunker_built"] is True and rm4.campaign_run.bunker_built is True
    rm4.restore(snap4)
    assert rm4.bunker_built is False
    rm4.restore(snap4b)
    assert rm4.bunker_built is True
    del snap4["bunker_built"]
    rm4.restore(snap4)
    assert rm4.bunker_built is False                                                       # checkpoint antiguo
    rm4.bunker_built = True
    rm4.reset()
    assert rm4.bunker_built is False                                                       # campaña nueva
    # --- ensamblaje: exige el módulo y cobra chatarra y núcleos a la vez (todo o nada)
    rm4.metal, rm4.cores = 1000, 5
    ok4, msg4 = rm4.build_bunker()
    assert not ok4 and "Módulo de Mando" in msg4 and (rm4.metal, rm4.cores) == (1000, 5) and not rm4.bunker_built
    rm4.command_module = True
    rm4.metal = 399
    ok4, msg4 = rm4.build_bunker()
    assert not ok4 and "1 de chatarra" in msg4 and (rm4.metal, rm4.cores) == (399, 5)
    rm4.metal, rm4.cores = 1000, 1
    ok4, msg4 = rm4.build_bunker()
    assert not ok4 and "1 núcleo" in msg4 and (rm4.metal, rm4.cores) == (1000, 1)           # sin chatarra cobrada a medias
    rm4.cores = 2
    ok4, msg4 = rm4.build_bunker()
    assert ok4 and (rm4.metal, rm4.cores) == (600, 0) and rm4.bunker_built and "Búnker de Mando ensamblado" in rm4.history[-1]
    ok4, msg4 = rm4.build_bunker()
    assert not ok4 and "ya está" in msg4 and (rm4.metal, rm4.cores) == (600, 0)             # no se cobra dos veces
    # --- sitio de obra en el Acto 2 (el Comandante lo monta con el cursor encima y E, o con un clic)
    a2b = new_act2(game, metal=1000, cores=5)
    rb = game.resources
    site4 = a2b.bunker_site
    assert site4 is not None and site4.rect.size == (120, 120) and site4 in a2b.world.solids and a2b.bunker is None
    assert a2b.bunker_console is None and a2b.map_rect.contains(site4.rect)
    assert not any(site4.rect.colliderect(s_.rect) for s_ in a2b.world.structures)         # el sitio no pisa la base
    card4 = a2b.hover_card(a2b.camera.to_screen(site4.pos))
    assert card4[1]["title"].startswith("SITIO DE OBRA") and any("Requiere: 400" in r_[1] and "Módulo de Mando" in r_[1] for r_ in card4[1]["rows"] if r_[0] == "text")
    assert not build(a2b, "tower", site4.pos)                                              # nada se construye encima
    sp4 = a2b.camera.to_screen(site4.pos)
    mpos[0], mpos[1] = int(sp4.x), int(sp4.y)
    step(game, 2)
    assert site4.near
    press(game, pygame.K_e)                                                                # sin Módulo de Mando: no monta
    assert not rb.bunker_built and rb.metal == 1000 and a2b.bunker_site is site4 and a2b.bunker is None
    rb.command_module = True
    press(game, pygame.K_e)                                                                # con módulo y recursos: monta
    assert rb.bunker_built and (rb.metal, rb.cores) == (600, 3)
    assert not site4.alive() and site4 not in a2b.world.solids and a2b.bunker_site is None
    assert a2b.bunker.alive() and a2b.bunker.building_type == "bunker" and a2b.bunker.max_hp == 800 and a2b.bunker in a2b.world.structures
    assert a2b.bunker.pos == site4.pos and a2b.bunker in a2b.world.solids
    con4 = a2b.bunker_console
    assert con4 is not None and con4.label == _U4.BUNKER["console_label_remote"] and "Bloqueada" not in con4.label    # fuera de la Base Central, remota
    sp4 = a2b.camera.to_screen(con4.pos)
    mpos[0], mpos[1] = int(sp4.x), int(sp4.y)
    step(game, 2)
    assert con4.near
    press(game, pygame.K_e)                                                                # la consola remite a la Base Central
    assert any("Base Central" in ln_.text for ln_ in a2b.dialogue.lines)
    assert a2b.hover_card(a2b.camera.to_screen(con4.pos))[1]["title"] == "CONSOLA DE MANDO TÁCTICO"
    mpos[0], mpos[1] = 640, 300
    step(game, 3)                                                                          # dibuja Búnker, consola y sus avisos
    # --- no se vende y viaja con la base
    assert not a2b.sell(a2b.bunker) and a2b.bunker.alive()
    a2b.open_menu(a2b.bunker)
    assert len(a2b.menu.options) == 5 and not a2b.menu.options[-1]["enabled"] and "no se puede vender" in a2b.menu.options[-1]["label"]
    assert [o_["action"] for o_ in a2b.menu.options[:4]] == [("drone", k_) for k_ in ("attack", "recon", "bomber", "trooper")]
    a2b.close_menu()
    a2b.bunker.hp = 500
    _capture4(a2b, rb)
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.ACT_2_SETUP)                                         # otro mapa: la base guardada vuelve
    dismiss(game)
    a2c = game.machine.screens[GameState.ACT_2_SETUP]
    assert a2c.bunker_site is None and a2c.bunker is not None and a2c.bunker.hp == 500 and a2c.bunker_console is not None
    assert sum(1 for s_ in a2c.world.structures if s_.building_type == "bunker") == 1 and rb.bunker_built
    rb.base_layout = []                                                                    # el estado manda: si falta la estructura, se recrea
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.ACT_2_SETUP)
    dismiss(game)
    assert a2c.bunker is not None and a2c.bunker.hp == 800 and sum(1 for s_ in a2c.world.structures if s_.building_type == "bunker") == 1
    # --- si cae, vuelve el sitio de obra y hay que ensamblarlo otra vez
    a2c.bunker.take_damage(99999)
    step(game, 2)
    assert not rb.bunker_built and a2c.bunker is None and a2c.bunker_console is None
    assert a2c.bunker_site is not None and a2c.bunker_site.alive() and a2c.bunker_site in a2c.world.solids
    rb.metal, rb.cores = 500, 2
    left_click(game, a2c.bunker_site.pos)                                                  # clic del Comandante sobre el sitio
    assert rb.bunker_built and a2c.bunker is not None and (rb.metal, rb.cores) == (100, 0)
    # --- fase de gestión (Comandante, sin Operador): VULCANO monta con un clic
    game.new_campaign()
    rg = game.resources
    rg.vulcano_online = True
    rg.factory_blueprints = True                                                           # planos de la Fábrica (para el asedio)
    game.machine.transition(GameState.BASE_MANAGEMENT)
    bmx = screens[GameState.BASE_MANAGEMENT]
    sitex = bmx.bunker_site
    assert sitex is not None and sitex in bmx.world.solids and bmx.bunker is None
    rg.metal, rg.cores = 450, 2
    left_click(game, sitex.pos)                                                            # falta el Módulo de Mando
    assert not rg.bunker_built and (rg.metal, rg.cores) == (450, 2) and bmx.bunker_site is sitex
    rg.command_module = True
    left_click(game, sitex.pos)
    assert rg.bunker_built and (rg.metal, rg.cores) == (50, 0) and bmx.bunker.max_hp == 800 and bmx.bunker_console is not None
    left_click(game, bmx.bunker_console.pos)                                               # la consola ya no está bloqueada: pide confirmar
    assert bmx.siege_prompt and bmx.bunker_console.label == "Iniciar Asedio Táctico a la Fortaleza de FORJA"
    press(game, pygame.K_ESCAPE)
    assert not bmx.siege_prompt
    game.machine.draw(game.screen)
    game.machine.transition(GameState.MENU)


def test_041_desbloqueo_progresivo_de_estructuras(game):
    """Desbloqueo progresivo de estructuras"""
    rU = _RM()
    assert set(_U2.STARTER_STRUCTURES) == {"wall", "tower", "pylon"} and all(rU.structure_unlocked(k) for k in _U2.STARTER_STRUCTURES)
    assert not any(rU.structure_unlocked(k) for k in _U2.STRUCTURE_UNLOCKS)               # al empezar solo Muro, Pilón y Torreta Ligera
    assert set(_U2.STRUCTURE_UNLOCKS) | set(_U2.STARTER_STRUCTURES) == {b_ for _, b_ in _BM0}   # el resto del menú, todo con requisito
    assert rU.structure_requirement("pylon") == "" and rU.structure_requirement("wall") == ""
    assert rU.structure_requirement("extractor") == "Alcanza el nivel de incursión 3"
    assert rU.structure_requirement("balista") == "Gana el mapa «Infiltración Inicial»" and rU.structure_requirement("balista", short=True) == "Gana mapa 1"
    rU.incursion_level = 2                                                                 # incursión inicial hecha
    assert not rU.structure_unlocked("extractor") and not rU.structure_unlocked("balista")
    assert rU.structure_unlocked("fabrica")                                                # planos de la Fábrica: entrada al Acto 2
    rU.campaign_run.completed_maps.add("map_1_infiltration")
    assert rU.structure_unlocked("balista") and not rU.structure_unlocked("foco")
    rU.campaign_run.completed_maps.add("map_2_push")
    assert rU.structure_unlocked("foco") and not rU.structure_unlocked("compuerta")
    rU.campaign_run.completed_maps.add("map_3_siege")
    rU.incursion_level = 3
    assert all(rU.structure_unlocked(k) for k in _U2.STRUCTURE_UNLOCKS)
    rU.reset()
    assert not rU.structure_unlocked("balista")                                            # campaña nueva: vuelve a bloquearse
    rU.unlock_all_structures()
    assert all(rU.structure_unlocked(k) for k in _U2.STRUCTURE_UNLOCKS)
    a2l = new_act2(game, before=lambda r_: setattr(r_, "all_structures_unlocked", False))
    assert not build(a2l, "balista", (620, 500)) and not build(a2l, "foco", (620, 500)) and not build(a2l, "fabrica", (620, 500))
    assert build(a2l, "tower", (620, 500))                                                 # las de inicio sí
    a2l.handle_build_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_3))               # [3] Balista: bloqueada, no se elige
    assert a2l.build_choice is None
    a2l.handle_build_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1))
    assert a2l.build_choice == "wall"
    card_l = locked_card("balista", game.resources)
    assert card_l["rows"][0][1] == "BLOQUEADA" and "Gana el mapa" in card_l["rows"][1][1]
    slot_b = next(rect_ for rect_, bt_ in game.hud.build_slots(a2l.build_menu, a2l.panel_shift) if bt_ == "balista")
    assert a2l.hover_card(slot_b.center)[1]["rows"][0][1] == "BLOQUEADA"                  # el tooltip del botón dice qué la desbloquea
    slot_w = next(rect_ for rect_, bt_ in game.hud.build_slots(a2l.build_menu, a2l.panel_shift) if bt_ == "wall")
    assert a2l.hover_card(slot_w.center)[1]["rows"][0][0] == "cost"                        # las abiertas, su tarjeta de siempre
    step(game, 2)                                                                          # el panel dibuja candados y requisitos
    game.resources.campaign_run.completed_maps.add("map_1_infiltration")                   # ganar el mapa 1 desbloquea la Balista
    assert game.resources.structure_unlocked("balista") and build(a2l, "balista", (620, 440))


def test_043_biblia_4_0_el_baluarte_la_tesla_y_el_lanzallamas_ya_no_son(game):
    """Biblia 4.0: el Baluarte, la Tesla y el Lanzallamas ya no son edificios"""
    a2 = new_act2(game)
    w = a2.world
    for gone in ("bastion", "tesla", "flamethrower"):
        assert gone not in Building.STATS and gone not in U.BUILDINGS and gone not in dict(
            (b_, k_) for k_, b_ in BUILD_MENU), gone
    assert not hasattr(w, "bastions") and not hasattr(a2.player, "is_elevated")
    assert [bt for _, bt in BUILD_MENU] == ["wall", "tower", "balista", "pylon", "extractor",
                                            "foco", "fabrica", "compuerta"]                 # sin Generador: el Pilón hace la red
    press(game, pygame.K_e)                                  # E ya no sube a ningún baluarte
    assert a2.player.alive()


def test_048_torretas_twin_autocannon_balista_perforante_tesla_ruta_b_de(game):
    """Torretas: Twin-Autocannon, Balista perforante, Tesla (ruta B de la Balista), Lanzallamas (ruta B del Twin) y Foco Vigía"""
    a2 = new_act2(game, metal=5000)
    w = a2.world
    assert build(a2, "pylon", (500, 660))                                   # amplía la red hasta las torretas
    assert build(a2, "pylon", (500, 780)) and build(a2, "pylon", (540, 780))   # capacidad extra: la Tesla gasta 27
    twin = build(a2, "tower", (500, 700)) and next(t_ for t_ in w.towers if t_.building_type == "tower")
    assert (twin.max_hp, twin.damage, twin.range, twin.fire_rate) == (300, 14, 200, 0.35)
    bal = build(a2, "balista", (340, 700)) and max(w.towers, key=lambda t_: t_.build_order)
    assert (bal.max_hp, bal.damage, bal.range, bal.fire_rate, bal.pierce) == (450, 160, 320, 1.8, 2)
    tes = build(a2, "balista", (580, 700)) and max(w.towers, key=lambda t_: t_.build_order)
    assert tes.mode == "balista" and tes.energy_cost == 12
    assert tes.choose_route("B") and tes.mode == "tesla" and tes.energy_cost == 27          # 12 + 15 de la ruta Tesla
    assert (tes.max_hp, tes.damage, tes.range, tes.fire_rate, tes.jumps) == (450, 45, 160, 1.0, 4)
    assert all(t_.is_powered for t_ in w.towers)
    buls = pygame.sprite.Group()
    foes = pygame.sprite.Group()


    def mk(kind, pos):
        e_ = Enemy(kind, pos, a2.CC_POS, foes)
        e_.speed = 0
        foes.add(e_)
        return e_


    def ang(a, b):
        d_ = Vector2(b) - Vector2(a)
        return math.degrees(math.atan2(d_.y, d_.x))


    # Twin: prioriza Scouts aunque haya algo más cerca
    sc_t, so_t = mk("scout", twin.pos + Vector2(150, 0)), mk("soldier", twin.pos + Vector2(0, 90))
    twin.fire_timer = 0
    twin.update(1 / 60, foes, buls)
    assert abs(twin.angle - ang(twin.pos, sc_t.pos)) < 1e-6 and len(buls) == 1
    assert next(iter(buls)).damage == 14 and next(iter(buls)).owner == "tower"
    for e_ in list(foes):
        e_.kill()
    buls.empty()
    # Balista (Balance P1): Tanque > Ariete de flanco > Soldado > resto
    s1, s2, s3 = mk("soldier", bal.pos + Vector2(100, 0)), mk("tank", bal.pos + Vector2(0, -200)), mk("ariete", bal.pos + Vector2(-250, 0))
    bal.fire_timer = 0
    bal.update(1 / 60, foes, buls)
    assert abs(bal.angle - ang(bal.pos, s2.pos)) < 1e-6
    shot = next(iter(buls))
    assert shot.damage == 160 and shot.pierce == 2 and shot.owner == "balista"
    for e_ in list(foes):
        e_.kill()
    buls.empty()
    # ...y su proyectil atraviesa 2 objetivos (el tercero se salva); con la ruta A (perforante) atraviesa 4
    line = [mk("scout", bal.pos + Vector2(120 + 60 * i, 0)) for i in range(3)]
    bal.fire_timer = 0
    bal.update(1 / 60, foes, buls)
    for _ in range(60):
        buls.update(1 / 60)
        combat.resolve_projectiles(buls, foes, pygame.sprite.Group())
    assert [e_.alive() for e_ in line] == [False, False, True], [e_.alive() for e_ in line]
    assert bal.choose_route("A") and bal.pierce == 4 and bal.damage == 200  # ruta A: perforante (4 objetivos, daño 200)
    line2 = [mk("scout", bal.pos + Vector2(120 + 60 * i, 0)) for i in range(4)]
    for e_ in (line[2],):
        e_.kill()
    bal.fire_timer = 0
    bal.update(1 / 60, foes, buls)
    for _ in range(60):
        buls.update(1 / 60)
        combat.resolve_projectiles(buls, foes, pygame.sprite.Group())
    assert not any(e_.alive() for e_ in line2)
    for e_ in list(foes):
        e_.kill()
    buls.empty()
    # Tesla: el arco salta entre 4 enemigos cercanos (6 con +Saltos), con daño y aturdimiento
    cluster = [mk("soldier", tes.pos + Vector2(90 + 22 * (i % 3), 20 * (i // 3) - 10)) for i in range(7)]
    lonely = mk("soldier", tes.pos + Vector2(-130, 0))
    tes.fire_timer = 0
    tes.update(1 / 60, foes, buls)
    hit = [e_ for e_ in cluster if e_.hp < e_.max_hp]
    assert len(hit) == 4 and lonely.hp == lonely.max_hp                   # 4 saltos, dentro del grupo más aglomerado
    assert all(abs((e_.max_hp - e_.hp) - (45 - 4)) < 1e-6 and e_.slow_timer > 0 for e_ in hit)    # 45 - armadura 4; aturdidos
    assert all(abs(e_.slow_factor - 0.40) < 1e-9 for e_ in hit)             # aturdimiento base: -40%
    assert not tes.choose_route("A") and tes.route == "B"                     # una sola especialización por torreta
    assert not any(k in U.TURRET_ROUTES for k in ("tesla", "flamethrower"))  # ya no hay rutas propias de esas torretas
    for e_ in list(foes):
        e_.kill()
    # Lanzallamas: daño continuo en un sector frente a la torreta (50 por segundo)
    fl = build(a2, "tower", (460, 780)) and max(w.towers, key=lambda t_: t_.build_order)
    assert fl.choose_route("B") and fl.mode == "flame"
    assert fl.damage == 50 and fl.range == 120 and fl.max_hp == 300 and fl.energy_cost == 8 and fl.cone == 70
    front, behind, side = mk("scout", fl.pos + Vector2(70, 0)), mk("scout", fl.pos + Vector2(-70, 0)), mk("scout", fl.pos + Vector2(10, 90))
    front.hp = behind.hp = side.hp = 1000
    for _ in range(60):
        fl.update(1 / 60, foes, buls)
    assert 42 <= 1000 - front.hp <= 55, 1000 - front.hp                   # ~50 por segundo
    assert behind.hp == 1000                                              # nada fuera del sector
    for e_ in list(foes):
        e_.kill()
    # Foco Vigía: +30 px de alcance a las torretas energizadas cercanas
    assert twin.effective_range() == 200
    foco = build(a2, "foco", (540, 740)) and next(iter(w.focos))
    assert foco.is_powered and twin.effective_range() == 230 and bal.effective_range() == 320 + 30 * (bal.pos.distance_to(foco.pos) <= 160)
    assert (foco.max_hp, foco.stats["cost"], foco.stats["cores"], foco.stats["energy"]) == (150, 50, 0, 3)     # Foco Vigía: 50 de chatarra, 3 de energía
    assert U.BUILDINGS["foco"]["range_bonus"] == 30
    # estructuras de arte nuevo se dibujan sin errores
    surf = pygame.Surface((1280, 720))
    tes.arcs = [[tuple(tes.pos), tuple(tes.pos + Vector2(60, 0)), 0.1]]
    fl.flame = 0.1
    step(game, 2)
    a2.camera.update(a2.CC_POS, (C.ACT2_W, C.ACT2_H))
    for b_ in w.structures:
        b_.draw(surf, a2.camera.offset)


def test_049_muros_que_se_rompen_venta_al_70_y_energia(game):
    """Muros que se rompen, venta al 70% y energía"""
    a2 = new_act2(game, metal=5000)
    w = a2.world
    res = game.resources
    assert build(a2, "wall", (620, 500))
    wall = next(iter(w.walls))
    assert (wall.max_hp, wall.stats["cost"]) == (400, 30)          # Balance P1: 15 -> 30
    assert not wall.take_damage(399) and not wall.breaking
    crumbles0 = len(combat.FX.crumbles)
    assert wall.take_damage(10) and not wall.alive() and wall.hp == 0 and wall not in w.walls     # desaparece al instante
    assert not wall.breaking and len(combat.FX.crumbles) == crumbles0 + 1                      # y deja un destello rojo
    assert not wall.take_damage(50)                                                            # ya no recibe más golpes
    wall.update(1 / 60, pygame.sprite.Group(), pygame.sprite.Group())                          # un muro retirado no revive ni falla
    # venta: 70% del costo (15 -> 10)
    assert build(a2, "wall", (660, 500))
    wall = next(iter(w.walls))
    m0 = res.metal
    right_click(game, wall.pos)
    assert a2.menu is not None and a2.menu.building is wall and len(a2.menu.options) == 2     # Nivel 2 + desmantelar
    assert a2.menu.options[0]["label"] == "Nivel 2: REFORZADO"
    assert "Desmantelar" in a2.menu.options[1]["label"] and "+21" in a2.menu.options[1]["label"]   # 70% de 30
    press(game, pygame.K_2)
    assert not wall.alive() and res.metal == m0 + 21 and a2.menu is None
    assert build(a2, "tower", (700, 700))
    tw = next(iter(w.towers))
    m0 = res.metal
    a2.sell(tw)
    assert res.metal == m0 + int(45 * 0.7) and not tw.alive()             # 31
    # energía: consumo / capacidad. El núcleo da 50 y cada pilón energizado +5 (1 de mantenimiento); las torretas ACTIVAS consumen
    a2 = new_act2(game, metal=5000, cores=20)
    w = a2.world
    res = game.resources
    assert a2.energy_capacity() == 50 and a2.energy_used() == 0 and res.energy == 0 and res.energy_cap == 50
    spots = [(340, 700), (380, 700), (420, 700), (460, 700), (500, 700)]
    for pos in spots[:4]:
        assert build(a2, "balista", pos)
    assert a2.energy_used() == 48 and res.energy == 48 and res.energy_free == 2        # 4 x 12
    m0, c0 = res.metal, res.cores
    assert not build(a2, "balista", spots[4])                             # sin energía no se construye...
    assert res.metal == m0 and res.cores == c0                            # ...ni se cobra chatarra ni núcleos
    assert a2.energy_warning > 0                                          # aviso central "INSUFICIENTE ENERGÍA"
    assert build(a2, "pylon", (540, 660)) and a2.energy_capacity() == 55 and a2.energy_used() == 49     # pilón: +5 y 1 de mantenimiento
    assert not build(a2, "balista", spots[4])                             # 49 + 12 > 55: aún no cabe
    assert build(a2, "pylon", (380, 660)) and build(a2, "pylon", (460, 540))
    assert a2.energy_capacity() == 65 and a2.energy_used() == 51          # 3 pilones: +15 de capacidad y 3 de mantenimiento
    assert build(a2, "balista", spots[4]) and a2.energy_used() == 63 and res.energy_free == 2
    pyl = next(p_ for p_ in w.pylons if p_.pos.x > 500)
    assert pyl.is_powered
    pyl.take_damage(9999)                                                 # cae un pilón: capacidad 60 y consumo 62
    step(game, 2)
    newest = max(w.towers, key=lambda b_: b_.build_order)
    assert a2.energy_capacity() == 60 and a2.energy_used() == 50 and res.energy == 50   # 4 balistas + 2 pilones
    assert not newest.energized and not newest.active and all(b_.active for b_ in w.towers if b_ is not newest)   # se apaga la más nueva
    assert a2.energy_warning > 0 and combat.FX.sparks                      # chispas y aviso
    vacio = pygame.Surface((300, 300))
    newest.draw_overlay(vacio, pygame.Rect(120, 120, 40, 40), Vector2())  # el icono de advertencia se dibuja sobre la torreta
    step(game, 40)
    before = len(w.bullets)
    foe = Enemy("scout", newest.pos + Vector2(80, 0), a2.CC_POS, w.enemies)
    foe.speed = 0
    w.enemies.add(foe); w.all_sprites.add(foe); w.targets.add(foe)
    newest.fire_timer = 0
    step(game, 30)
    assert not any(b_.owner == "balista" and b_.pos.distance_to(newest.pos) < 30 for b_ in w.bullets)    # inactiva: no dispara
    foe.kill()
    assert build(a2, "tower", (300, 700)) and a2.energy_used() == 55       # 50 + 5 = 55 <= 60: sí cabe
    assert not build(a2, "balista", (260, 700)) and a2.energy_warning > 0     # 55 + 12 > 60
    assert game.hud.resources_line(res) == f"Chatarra: {res.metal} | Núcleos: {res.cores} | Energía: 55/60"


def test_050_dual_build_de_torretas_clic_derecho_2_torretas_base_4(game):
    """Dual-build de torretas (clic derecho): 2 torretas base, 4 especializaciones"""
    screens = game.machine.screens
    a2 = new_act2(game, metal=3000, cores=30)
    w = a2.world
    res = game.resources
    assert set(U.TURRET_ROUTES) == {"tower", "balista"}                   # solo las 2 torretas base se especializan
    for pos_ in ((460, 660), (500, 660), (540, 660), (580, 660)):
        assert build(a2, "pylon", pos_)                                                   # capacidad 50 + 20 (y 4 de mantenimiento)
    assert build(a2, "tower", (500, 700)) and build(a2, "tower", (540, 700)) and build(a2, "balista", (340, 700))
    assert build(a2, "balista", (380, 700))
    twins = sorted((t_ for t_ in w.towers if t_.building_type == "tower"), key=lambda b_: b_.pos.x)
    balis = sorted((t_ for t_ in w.towers if t_.building_type == "balista"), key=lambda b_: b_.pos.x)
    twin = twins[0]
    m0, c0 = res.metal, res.cores
    right_click(game, twin.pos)
    assert a2.menu is not None and a2.menu.building is twin
    opts = a2.menu.options
    assert [o["label"] for o in opts[:2]] == ["Ruta A: MINIGUN", "Ruta B: LANZALLAMAS"] and opts[2]["label"].startswith("Vender")
    assert (opts[0]["scrap"], opts[0]["cores"]) == (60, 0) and (opts[1]["scrap"], opts[1]["cores"]) == (60, 0)
    assert "enjambres" in opts[0]["desc"] and "fuego" in opts[1]["desc"]
    assert (opts[0]["energy"], opts[1]["energy"]) == (0, 3)
    press(game, pygame.K_1)                                               # las teclas del menú mandan sobre la construcción
    assert a2.build_choice is None and twin.route == "A"
    assert (twin.fire_rate, twin.damage, twin.range) == (0.20, 10, 200)  # minigun: más cadencia, menos daño
    assert res.metal == m0 - 60 and res.cores == c0                       # economía separada: los núcleos no se tocan
    assert [o["label"] for o in a2.menu.options] == ["Ruta A: MINIGUN (activa)", a2.menu.options[1]["label"]] and not a2.menu.options[0]["enabled"]
    press(game, pygame.K_1)                                               # una sola ruta por torreta
    assert res.metal == m0 - 60 and twin.route == "A"
    a2.close_menu()
    # ruta B del Twin (Lanzallamas) con clic izquierdo sobre la fila
    twin2 = twins[1]
    right_click(game, twin2.pos)
    row = a2.menu.row_rect(a2.camera, 1).center
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=row))
    assert twin2.route == "B" and twin2.mode == "flame" and (twin2.fire_rate, twin2.damage, twin2.range) == (0.1, 50, 120)
    assert twin2.energy_cost == 8 and twin2.label == "Lanzallamas"
    # el comportamiento cambia de verdad: la minigun dispara más seguido; el lanzallamas quema en cono pero a 120 px
    foes_ = pygame.sprite.Group()
    buls_ = pygame.sprite.Group()
    far_e = Enemy("scout", twin2.pos + Vector2(150, 0), a2.CC_POS, foes_)
    far_e.speed = 0
    far_e.hp = 1000
    foes_.add(far_e)
    twin2.fire_timer = 0
    twin2.update(1 / 60, foes_, buls_)
    assert far_e.hp == 1000 and len(buls_) == 0                           # 150 px: fuera de los 120 del lanzallamas
    far_e.pos = twin2.pos + Vector2(80, 0)
    twin2.fire_timer = 0
    twin2.update(1 / 60, foes_, buls_)
    assert far_e.hp < 1000 and len(buls_) == 0                            # el lanzallamas no dispara proyectiles
    shots_ = 0
    foes_.empty()
    near_e = Enemy("scout", twin.pos + Vector2(100, 0), a2.CC_POS, foes_)
    near_e.speed = 0
    foes_.add(near_e)
    for _ in range(120):
        n_before = len(buls_)
        twin.update(1 / 60, foes_, buls_)
        shots_ += max(0, len(buls_) - n_before)
    assert 9 <= shots_ <= 11, shots_                                      # 0.20 s: ~10 disparos en 2 s (la base: 5-6)
    a2.close_menu()
    # Balista: A perforante (4 objetivos, daño 200) / B Tesla (arco de 4 saltos, consume 12 + 15 = 27)
    res.metal, res.cores = 1000, 30
    for key, b_, cost in (("A", balis[0], (90, 0)), ("B", balis[1], (110, 0))):
        a2.open_menu(b_)
        idx = [o["action"][1] for o in a2.menu.options if o["action"][0] == "route"].index(key)
        assert (a2.menu.options[idx]["scrap"], a2.menu.options[idx]["cores"]) == cost
        assert a2.menu_choose(idx)
    assert balis[0].route == "A" and balis[0].pierce == 4 and balis[0].damage == 200 and balis[0].mode == "balista"
    assert balis[1].route == "B" and balis[1].mode == "tesla" and balis[1].jumps == 4 and balis[1].damage == 45
    assert balis[1].energy_cost == 27 and balis[1].label == "Tesla"
    assert res.metal == 1000 - 200 and res.cores == 30
    # la explosiva daña en área alrededor del impacto (el directo, 156; los cercanos, 46 tras armadura; los lejanos, nada)
    grp = pygame.sprite.Group()
    e1, e2, e3 = (Enemy("soldier", p_, a2.CC_POS, grp) for p_ in ((200, 100), (240, 100), (400, 100)))
    for e_ in (e1, e2, e3):
        e_.speed = 0
        grp.add(e_)
    bullet = Projectile(Vector2(100, 100), Vector2(1, 0), 160, "balista", pierce=1, splash=50, splash_radius=80)
    pg_ = pygame.sprite.Group(bullet)
    for _ in range(30):
        pg_.update(1 / 60)
        combat.resolve_projectiles(pg_, grp, pygame.sprite.Group())
    assert e1.max_hp - e1.hp == 156 and e2.max_hp - e2.hp == 46 and e3.hp == e3.max_hp
    # sin chatarra no se elige ruta; los núcleos no cuentan (economía separada: la ruta es una compra táctica)
    fresh = Building("tower", (800, 800))
    a2._register(fresh)
    res.metal, res.cores = 1000, 0
    a2.open_menu(fresh)
    assert a2.menu.options[0]["enabled"] and fresh.route is None and res.metal == 1000       # 0 núcleos: no importa
    res.metal, res.cores = 10, 5
    a2.open_menu(fresh)
    assert not a2.menu.options[0]["enabled"] and not a2.menu_choose(0)
    res.metal, res.cores = 1000, 5
    a2._refresh_menu()
    # sin energía libre tampoco se elige la ruta Tesla (+15): no se cobra nada y suena el aviso
    res.metal, res.cores = 1000, 30
    assert build(a2, "balista", (420, 700))
    bal3 = max(w.towers, key=lambda b_: b_.build_order)
    a2.open_menu(bal3)
    idx_b = [o["action"][1] for o in a2.menu.options if o["action"][0] == "route"].index("B")
    assert a2.energy_free() < 15 and not a2.menu.options[idx_b]["enabled"]
    snap_res = (res.metal, res.cores)
    a2.energy_warning = 0
    assert not a2.menu_choose(idx_b) and bal3.route is None and (res.metal, res.cores) == snap_res and a2.energy_warning > 0
    a2.close_menu()
    res.metal, res.cores = 1000, 5
    cam = a2.camera
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 5)))     # clic fuera: cierra
    assert a2.menu is None
    right_click(game, fresh.pos)
    right_click(game, (900, 300))                                         # clic derecho en el aire con menú: solo lo cierra
    assert a2.menu is None
    m1, c1 = res.metal, res.cores
    a2.open_menu(balis[0])
    sale_ = balis[0].sell_value                                           # 70% de la chatarra invertida (base + ruta)
    assert sale_ == int(balis[0].invested_scrap * 0.70) and balis[0].core_refund == 0
    a2.menu_choose(len(a2.menu.options) - 1)
    assert res.metal == m1 + sale_ and res.cores == c1 and not balis[0].alive()
    # la ruta elegida viaja con la base (checkpoint / Base Central)
    capture_base(a2, res)
    assert [e["route"] for e in res.base_layout if e["type"] == "balista" and e["route"] == "B"] == ["B"]
    game.machine.transition(GameState.MENU)
    game.machine.transition(GameState.ACT_2_SETUP)
    a2b = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    tes_b = [t_ for t_ in a2b.world.towers if t_.building_type == "balista" and t_.route == "B"]
    twin_a = [t_ for t_ in a2b.world.towers if t_.building_type == "tower" and t_.route == "A"]
    fl_b = [t_ for t_ in a2b.world.towers if t_.building_type == "tower" and t_.route == "B"]
    assert len(tes_b) == 1 and (tes_b[0].damage, tes_b[0].range, tes_b[0].mode) == (45, 160, "tesla")
    assert len(twin_a) == 1 and twin_a[0].fire_rate == 0.20
    assert len(fl_b) == 1 and fl_b[0].mode == "flame" and fl_b[0].energy_cost == 8


def test_060_linea_de_tiro_en_niveles_y_deteccion_del_foco_vigia(game):
    """Línea de tiro en niveles y detección del Foco Vigía"""
    nav_t = FlowField(1200, 400, hard={(10, y) for y in range(0, 10)})            # pared vertical entre x=400 y x=440
    wr_t = WorldRefs()
    pl_t = Player((520, 200), 1200, 400)
    wr_t.player = pl_t
    pg_t = pygame.sprite.Group(pl_t)
    soldier_t = Enemy("soldier", (380, 200), (900, 200), wr_t.enemies)          # a 140 px (alcance 160), tras la pared
    soldier_t.world, soldier_t.always_active = wr_t, True
    assert soldier_t._acquire(None) is pl_t                                       # sin pared: lo ve
    assert soldier_t._acquire(nav_t) is None                                      # con la pared por medio: no hay tiro
    soldier_t.pos = Vector2(450, 200)
    assert soldier_t._acquire(nav_t) is pl_t                                      # del mismo lado: sí
    assert nav_t.has_clear_shot((330, 200), (330, 100)) and not nav_t.has_clear_shot((330, 200), (520, 200))
    # el soldado que no tiene tiro sigue avanzando en lugar de quedarse parado disparando a la pared
    soldier_t.pos = Vector2(330, 200)
    soldier_t.rect.center = (330, 200)
    x_t = soldier_t.pos.x
    for _ in range(30):
        soldier_t.update(1 / 60, pygame.sprite.Group(), nav_t)
    assert soldier_t.pos.x != x_t or soldier_t.pos.y != 200
    # Foco Vigía: amplía lo que el minimapa detecta
    assert HUD.is_revealed((100, 100), [(Vector2(0, 0), 420)]) and not HUD.is_revealed((2000, 1000), [(Vector2(0, 0), 420)])
    assert HUD.is_revealed((2000, 1000), None)
    a2 = new_act2(game, metal=2000)
    w = a2.world
    base_rev = len(a2.revealers())
    assert base_rev == 1                                                          # el núcleo (modo Comandante: sin Operador)
    assert build(a2, "pylon", (500, 660)) and build(a2, "foco", (540, 740))
    rev = a2.revealers()
    assert len(rev) == 2 and rev[1][1] == 320
    far = Vector2(540, 740) + Vector2(300, 0)
    assert HUD.is_revealed(far, rev) and not HUD.is_revealed(far, rev[:1])        # el Foco amplía la detección
    next(iter(w.focos)).take_damage(9999)
    assert len(a2.revealers()) == 1                                                # sin foco, vuelve a lo normal
    game.machine.draw(game.screen)                                                 # el minimapa se dibuja con detección
    game.machine.transition(GameState.MENU)
    game.machine.draw(game.screen)                                                 # el menú lista los controles nuevos


def test_073_biblia_4_0_mejoras_del_muro_reforzado_y_electrificado(game):
    """Biblia 4.0 · mejoras del muro: Reforzado y Electrificado"""
    screens = game.machine.screens
    a2 = new_act2(game, metal=5000, cores=20)
    w = a2.world
    res = game.resources
    assert build(a2, "wall", (460, 500))
    wall = next(iter(w.walls))
    imgs = {1: pygame.image.tostring(wall.image, "RGBA")}
    right_click(game, wall.pos)
    opts = a2.menu.options
    assert [o["label"] for o in opts] == ["Nivel 2: REFORZADO", "Desmantelar (+21)"]
    assert (opts[0]["scrap"], opts[0]["cores"], opts[0]["energy"]) == (30, 0, 0)
    m0 = res.metal
    press(game, pygame.K_1)
    assert wall.level == 2 and wall.max_hp == 900 and wall.hp == 900 and res.metal == m0 - 30
    assert wall.ram_reduction == 0.30 and wall.energy_cost == 0
    imgs[2] = pygame.image.tostring(wall.image, "RGBA")
    wall.take_damage(300, ram=True)                                           # el impacto del Ariete llega reducido un 30%
    assert abs(wall.hp - (900 - 210)) < 1e-6
    wall.hp = 900
    wall.take_damage(100)                                                     # el resto del daño, sin reducción
    assert wall.hp == 800
    ar = Enemy("ariete", (700, 500), a2.CC_POS, w.enemies)
    hp0 = wall.hp
    ar._ram_impact(wall)                                                      # por el camino real de la embestida
    assert abs((hp0 - wall.hp) - 300 * ar.power * 0.70) < 1e-6
    wall.hp = 900
    # Nivel 3: +⚙60 ⚡2 (solo chatarra), 1400 HP, contraataque eléctrico
    right_click(game, wall.pos)
    opts = a2.menu.options
    assert [o["label"] for o in opts] == ["Nivel 3: ELECTRIFICADO", "Desmantelar (+42)"]
    assert (opts[0]["scrap"], opts[0]["cores"], opts[0]["energy"]) == (60, 0, 2)
    m0, c0, used0 = res.metal, res.cores, a2.energy_used()
    a2.close_menu()
    a2.energy_free = lambda: 1                                                # sin energía libre: la mejora se bloquea
    a2.open_menu(wall)
    assert not a2.menu.options[0]["enabled"] and not a2.menu_choose(0) and wall.level == 2 and res.metal == m0
    a2.energy_warning = 0
    a2.menu_choose(0)
    assert a2.energy_warning > 0
    del a2.energy_free
    a2.close_menu()
    right_click(game, wall.pos)
    press(game, pygame.K_1)
    step(game, 2)
    assert wall.level == 3 and wall.max_hp == 1400 and wall.hp == 1400
    assert res.metal == m0 - 60 and res.cores == c0 and wall.energy_cost == 2
    assert wall.requires_power and wall.is_powered and wall.active and a2.energy_used() == used0 + 2
    imgs[3] = pygame.image.tostring(wall.image, "RGBA")
    assert len({imgs[1], imgs[2], imgs[3]}) == 3                              # tres aspectos distintos
    assert [o["label"] for o in a2._menu_options(wall)][0].startswith("Nivel 3: ELECTRIFICADO (activo)")
    sc_ = Enemy("scout", wall.pos + Vector2(40, 0), a2.CC_POS, w.enemies)
    so_ = Enemy("soldier", wall.pos + Vector2(40, 20), a2.CC_POS, w.enemies)
    tk_ = Enemy("tank", wall.pos + Vector2(40, 40), a2.CC_POS, w.enemies)
    w.enemies.add(sc_, so_, tk_)
    h_sc, h_so, h_tk = sc_.hp, so_.hp, tk_.hp
    wall.take_damage(8, attacker=sc_)
    wall.take_damage(8, attacker=so_)
    wall.take_damage(8, attacker=tk_)
    assert sc_.hp == h_sc - 20 and so_.hp == h_so - (20 - U.ENEMIES["soldier"]["armor"]) and tk_.hp == h_tk   # solo Scouts y Soldados
    assert wall.hp == 1400 - 24
    for e_ in (sc_, so_, tk_):
        e_.kill()
    surf = pygame.Surface((200, 200))
    wall.draw_dynamic(surf, pygame.Rect(80, 80, 40, 40), Vector2())         # chispas eléctricas
    # camino real: un Scout que muerde el muro electrificado se hace daño
    wall2 = Building("wall", (500, 600))
    a2._register(wall2)
    wall2.apply_wall_level(2)
    wall2.apply_wall_level(3)
    a2.grid.mark_dirty()
    a2.grid.update()
    a2._sync_energy()
    assert wall2.active
    bite = Enemy("scout", (570, 600), a2.CC_POS, w.enemies)
    bite.flank = 0
    bite.target_pos = Vector2(a2.CC_POS)
    w.enemies.add(bite); w.all_sprites.add(bite)
    for _ in range(60 * 6):
        bite.update(1 / 60, w.structures, None)
        if not bite.alive():
            break
    assert not bite.alive() or bite.hp < bite.max_hp                          # la descarga lo castiga
    # fuera de la red, el muro no contraataca y muestra la batería vacía
    far = Building("wall", (1000, 300))
    a2._register(far)
    far.apply_wall_level(2)
    far.apply_wall_level(3)
    a2.grid.mark_dirty()
    a2.grid.update()
    a2._sync_energy()
    assert not far.is_powered and not far.active
    victim = Enemy("scout", (1040, 300), a2.CC_POS, w.enemies)
    w.enemies.add(victim)
    hv = victim.hp
    far.take_damage(8, attacker=victim)
    assert victim.hp == hv
    victim.kill()
    # venta: 70% de todo lo invertido (30 + 30 + 60 = 120 -> 84 de chatarra; sin núcleos)
    assert wall.sell_value == int((30 + 30 + 60) * 0.70) and wall.core_refund == 0      # 84: Electrificado = +⚙60
    m1 = res.metal
    a2.sell(wall)
    assert res.metal == m1 + 84 and not wall.alive()
    # la mejora viaja con la base (Base Central / checkpoint)
    capture_base(a2, res)
    assert sorted(e["level"] for e in res.base_layout if e["type"] == "wall") == [3, 3]
    game.machine.transition(GameState.MENU)
    game.machine.transition(GameState.ACT_2_SETUP)
    a2b = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    assert sorted(b_.level for b_ in a2b.world.walls) == [3, 3] and all(b_.max_hp == 1400 for b_ in a2b.world.walls)
    # E sobre el muro lo mejora (alternativa al menú); con el cursor lejos, E sigue recogiendo
    a2 = new_act2(game, metal=5000, cores=20)
    w = a2.world
    assert build(a2, "wall", (460, 500))
    wall = next(iter(w.walls))
    sp = a2.camera.to_screen(wall.pos)
    mpos[0], mpos[1] = int(sp.x), int(sp.y)
    m0 = game.resources.metal
    press(game, pygame.K_e)
    assert wall.level == 2 and game.resources.metal == m0 - 30
    mpos[0], mpos[1] = 640, 300
    press(game, pygame.K_e)
    assert wall.level == 2
    scrap_ = ScrapItem(a2.CC_POS + Vector2(0, 230), 7)                     # modo Comandante: E no recoge (no hay piloto)
    w.scraps.add(scrap_); w.all_sprites.add(scrap_)
    m0 = game.resources.metal
    press(game, pygame.K_e)
    assert game.resources.metal == m0 and scrap_.alive()
    scrap_.kill()


def test_097_bloque_2_muros_por_cursor_clic_y_e_sin_distancia_y(game):
    """Bloque 2: muros por cursor (clic y E, sin distancia) y Compuerta ligada a la red"""
    screens = game.machine.screens
    class _Foe:
        enemy_type = "scout"




    def hover(scene, world_pos):
        """Pone el cursor sobre una posición del MUNDO (como haría el jugador con el ratón)."""
        sp = Vector2(world_pos) - scene.camera.offset
        mpos[0], mpos[1] = int(sp.x), int(sp.y)
        assert 0 <= mpos[0] < 1280 and 0 <= mpos[1] < 720, (world_pos, mpos)


    def newest(scene, kind):
        return max((b_ for b_ in scene.world.structures if b_.building_type == kind), key=lambda b_: b_.build_order)


    # --- Acto 2: mejora del muro con el cursor, lejos del Operador (ningún chequeo de distancia)
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=3000, vulcano=True)
    w = a2.world
    res = game.resources
    assert build(a2, "pylon", (540, 620)) and build(a2, "wall", (620, 500))       # fuera del radio del núcleo: depende del pilón
    wall_b = newest(a2, "wall")
    step(game, 2)
    assert wall_b.level == 1 and wall_b.max_hp == 400 and wall_b.energy_cost == 0
    # 1) E con el cursor sobre el muro: Reforzado (+30⚙, 900 HP, -30% a la embestida)
    m0, c0 = res.metal, res.cores
    hover(a2, wall_b.pos)
    assert a2.structure_under(a2.camera.to_world(pygame.mouse.get_pos())) is wall_b      # la detección del cursor da el muro
    press(game, pygame.K_e)
    assert wall_b.level == 2 and wall_b.max_hp == 900 and wall_b.ram_reduction == 0.30
    assert res.metal == m0 - 30 and res.cores == c0 and wall_b.energy_cost == 0
    hp0 = wall_b.hp
    wall_b.take_damage(300, ram=True)
    assert abs((hp0 - wall_b.hp) - 210) < 1e-9                                         # 300 de embestida -30%
    wall_b.hp = wall_b.max_hp
    # 2) E con el cursor fuera del muro (o sobre otra estructura): no hace nada
    hover(a2, wall_b.pos + Vector2(150, 100))
    m1 = res.metal
    press(game, pygame.K_e)
    assert wall_b.level == 2 and res.metal == m1
    hover(a2, next(iter(w.pylons)).pos)
    press(game, pygame.K_e)
    assert wall_b.level == 2 and res.metal == m1
    # 3) E de nuevo sobre el muro: Electrificado (+60⚙, 2⚡, 0 núcleos, 1400 HP)
    e_before = a2.energy_used()
    hover(a2, wall_b.pos)
    press(game, pygame.K_e)
    step(game, 2)
    assert wall_b.level == 3 and wall_b.max_hp == 1400 and wall_b.counter_damage == 20
    assert res.metal == m1 - 60 and res.cores == c0 and wall_b.energy_cost == 2
    assert a2.energy_used() == e_before + 2 and wall_b.is_powered and wall_b.active
    press(game, pygame.K_e)                                                            # ya no hay más niveles
    assert wall_b.level == 3 and res.metal == m1 - 60
    # 4) Electrificado con energía: refleja 20 al Scout que lo muerde (una vez por segundo); sin energía actúa como Reforzado
    sc_b = Enemy("scout", Vector2(wall_b.pos) + Vector2(30, 0), a2.CC_POS, w.enemies)
    sc_b.speed = 0
    w.enemies.add(sc_b); w.all_sprites.add(sc_b)
    hp_w = wall_b.hp
    wall_b.take_damage(8, attacker=sc_b)
    assert sc_b.hp == sc_b.max_hp - 20 and wall_b.hp == hp_w - 8                       # refleja 20
    sc_b.hp, sc_b.counter_timer = sc_b.max_hp, 0.0
    pyl_b2 = next(iter(w.pylons))
    pyl_b2.sabotage(U.SCAVENGER["sabotage_time"])                                      # corte de energía
    step(game, 2)
    assert not wall_b.is_powered and not wall_b.active
    hp_w = wall_b.hp
    wall_b.take_damage(8, attacker=sc_b)
    assert sc_b.hp == sc_b.max_hp and wall_b.hp == hp_w - 8                            # sin reflejo
    assert wall_b.max_hp == 1400 and wall_b.ram_reduction == 0.30                     # actúa como Reforzado (conserva 1400 HP)
    hp_w = wall_b.hp
    wall_b.take_damage(300, ram=True)
    assert abs((hp_w - wall_b.hp) - 210) < 1e-9                                        # -30% a la embestida igualmente
    step(game, int(60 * U.SCAVENGER["sabotage_time"]) + 30)
    assert wall_b.active
    sc_b.hp, sc_b.counter_timer = sc_b.max_hp, 0.0
    wall_b.take_damage(8, attacker=sc_b)
    assert sc_b.hp == sc_b.max_hp - 20                                                 # vuelve la red: vuelve el reflejo
    sc_b.kill()
    # 5) lo mismo con el menú de clic derecho (otro muro): mismas cifras, sin distancia
    assert build(a2, "wall", (620, 540))
    wall_c = newest(a2, "wall")
    m2 = res.metal
    right_click(game, wall_c.pos)
    assert a2.menu is not None and a2.menu.building is wall_c
    opt_ = a2.menu.options[0]
    assert (opt_["scrap"], opt_["cores"], opt_["energy"]) == (30, 0, 0)
    press(game, pygame.K_1)
    assert wall_c.level == 2 and res.metal == m2 - 30
    right_click(game, wall_c.pos)
    opt_ = a2.menu.options[0]
    assert (opt_["scrap"], opt_["cores"], opt_["energy"]) == (60, 0, 2)
    press(game, pygame.K_1)
    assert wall_c.level == 3 and res.metal == m2 - 30 - 60
    # sin chatarra o sin energía libre, la mejora no se aplica ni se cobra
    assert build(a2, "wall", (660, 540))
    wall_d = newest(a2, "wall")
    res.metal = 20
    hover(a2, wall_d.pos)
    press(game, pygame.K_e)
    assert wall_d.level == 1 and res.metal == 20
    res.metal = 3000
    # --- Compuerta: red, aliados (dron y V.U.L.C.A.N.O.), corte y restablecimiento
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=3000, vulcano=True)
    w = a2.world
    cc_ = a2.CC_POS
    assert build(a2, "pylon", (cc_.x + 120, cc_.y + 20))
    m0, e0 = a2.res.metal, a2.res.energy
    assert build(a2, "compuerta", (cc_.x + 200, cc_.y + 40))
    gate = next(iter(w.gates))
    pyl_g = next(iter(w.pylons))
    step(game, 2)
    assert (gate.stats["cost"], gate.max_hp, gate.energy_cost) == (45, 500, 1) and a2.res.energy == e0 + 1
    assert gate.requires_power and gate.is_powered and gate.active and not gate.is_open
    teleport(a2, gate.pos + Vector2(0, 600))                                            # el Operador, lejos
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert not gate.is_open
    v_g = a2.vulcano
    assert v_g is not None and w.vulcano is v_g
    v_g.pos = Vector2(gate.pos) + Vector2(30, 0)                                        # V.U.L.C.A.N.O. se acerca
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert gate.is_open                                                                 # se abre sola
    v_g.pos = Vector2(gate.pos) + Vector2(900, 900)
    gate.update(1.0, pygame.sprite.Group(), pygame.sprite.Group())
    assert gate.is_open
    gate.update(1.2, pygame.sprite.Group(), pygame.sprite.Group())
    assert not gate.is_open                                                             # se cierra tras su paso (2 s)
    assert gate.check_collision(_Foe()) is False                                        # a los enemigos los bloquea siempre
    rd2 = ReconDrone(Vector2(gate.pos) + Vector2(30, 0), _ds3("recon"), home=a2.CC_POS)
    w.drones.add(rd2)
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert gate.is_open                                                                 # y a un dron
    rd2.kill()
    step(game, 150)
    assert not gate.is_open
    # corte de energía (sabotaje del pilón): congelada cerrada, sólida incluso para aliados
    pyl_g.sabotage(U.SCAVENGER["sabotage_time"])
    step(game, 2)
    assert not gate.is_powered and not gate.active and not gate.is_open
    rd3 = ReconDrone(Vector2(gate.pos) + Vector2(30, 0), _ds3("recon"), home=a2.CC_POS)
    w.drones.add(rd3)
    v_g.pos = Vector2(gate.pos) + Vector2(30, 0)
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert not gate.is_open and not gate.ally_passable                                  # ni dron ni V.U.L.C.A.N.O. la abren
    rd3.kill()
    v_g.pos = Vector2(gate.pos) + Vector2(900, 900)
    pg8_ = Player((0, 0), a2.map_w, a2.map_h)                                          # Operador de prueba (el Acto 2 es de mando)
    pg8_.equipped = True
    pg8_grp = pygame.sprite.Group(pg8_)                                                 # (un sprite «vive» si está en un grupo)
    w.player = pg8_                                                                     # la Compuerta lo reconoce como aliado
    pg8_.pos = Vector2(gate.pos.x - 50, gate.pos.y)
    pg8_.rect.center = (round(pg8_.pos.x), round(pg8_.pos.y))
    pg8_.vel = Vector2(300, 0)
    for _ in range(6):
        pg8_._move(1 / 20, w.solids)
    assert pg8_.pos.x < gate.pos.x and not gate.is_open                            # el Operador tampoco pasa: muro sólido
    assert gate.check_collision(type("A", (), {"is_ally": True})()) is False
    surf_c = pygame.Surface((200, 200))
    gate.draw_overlay(surf_c, pygame.Rect(80, 60, 40, 80), Vector2())                   # congelada: se dibuja sin errores
    card = _scard(gate)
    assert any("CONGELADA" in r_[1] for r_ in card["rows"] if r_[0] == "text")
    # vuelve la red: se reactiva sola y vuelve a abrirse
    step(game, int(60 * U.SCAVENGER["sabotage_time"]) + 30)
    assert gate.active and gate.is_open                                                 # el Operador sigue pegado: se abre sola
    pg8_.pos = Vector2(gate.pos.x - 50, gate.pos.y)
    pg8_.rect.center = (round(pg8_.pos.x), round(pg8_.pos.y))
    pg8_.vel = Vector2(300, 0)
    for _ in range(6):
        pg8_._move(1 / 20, w.solids)
    assert pg8_.pos.x > gate.pos.x + 20 and gate.is_open                           # ahora sí lo franquea
    w.player = None
    # red saturada (sin energía neta): también se congela
    gate.energized = False
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert not gate.is_open and not gate.ally_passable
    gate.energized = True
    # --- Gestión de base (control táctico por cursor, sin avatar): la tecla E también mejora el muro bajo el cursor
    game.new_campaign()
    game.resources.vulcano_online = True
    game.machine.transition(GameState.SUB_ACT_1_4)
    game.advance(GameState.ACT_2_BASE)
    assert game.machine.current_state is GameState.BASE_MANAGEMENT
    bm = screens[GameState.BASE_MANAGEMENT]
    res = game.resources
    res.metal = 500
    assert build_bm(bm, "wall", (740, 660))
    wall_m = next(iter(bm.world.walls))
    mp = Vector2(wall_m.pos) - bm.camera.offset
    mpos[0], mpos[1] = int(mp.x), int(mp.y)
    m0 = res.metal
    press(game, pygame.K_e)
    assert wall_m.level == 2 and wall_m.max_hp == 900 and res.metal == m0 - 30         # Reforzado por cursor + E
    mpos[0], mpos[1] = 5, 5                                                            # cursor fuera de cualquier estructura
    press(game, pygame.K_e)
    assert wall_m.level == 2 and res.metal == m0 - 30
    game.machine.transition(GameState.MENU)
