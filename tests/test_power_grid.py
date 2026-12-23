"""Red eléctrica: pilones, energía, apagón en cascada y red visible."""
import pygame
from pygame.math import Vector2

import config as C
from src.config import UNITS as U
from src.entities import WorldRefs
from src.entities.building import BUILD_MENU as _BMi, Building
from src.entities.enemy import Enemy
from src.entities.resource_node import ScrapDeposit
from src.entities.scavenger import ScavengerDrone as _SDi
from src.managers.resource_manager import ResourceManager
from src.managers.state_machine import GameState
from src.mechanics import combat
from src.mechanics.base_layout import restore_base

from helpers import build, held, mpos, new_act2, press, step


def test_019_red_electrica_pilones_bfs_orientado_a_eventos(game):
    """Red electrica: pilones, BFS orientado a eventos"""
    a2 = new_act2(game)
    w = a2.world
    assert a2.core.hp == 500 and a2.wave.build_discount == 0.5 and a2.vulcano is None
    assert a2._cost("tower") == round(45 * 0.5) and a2._cost("pylon") == 15
    far = a2._ghost_rect("pylon", Vector2(a2.CC_POS.x + 300, a2.CC_POS.y))
    assert not a2._can_place("pylon", far)               # pilon flotante: prohibido
    assert build(a2, "pylon", (520, 600))                # dentro de 160 px del nucleo (fuente)
    p1 = next(iter(w.pylons))
    assert p1.is_powered
    assert build(a2, "pylon", (660, 600))                # enlazado al pilon energizado
    p2 = [p for p in w.pylons if p is not p1][0]
    assert p2.is_powered
    assert not build(a2, "pylon", (860, 600))            # fuera de alcance de ambos
    assert build(a2, "tower", (700, 700))
    tower = next(iter(w.towers))
    assert tower.is_powered
    assert build(a2, "tower", (1000, 900))
    lone = [t for t in w.towers if t is not tower][0]
    assert not lone.is_powered                           # torreta sin energia
    en = Enemy("scout", lone.pos + Vector2(90, 0), a2.CC_POS, w.enemies)
    w.enemies.add(en); w.all_sprites.add(en); w.targets.add(en)
    step(game, 60)
    assert len(w.bullets) == 0                           # torreta apagada no dispara
    en.kill()
    calls = []
    original = a2.grid.recompute
    a2.grid.recompute = lambda: (calls.append(1), original())[1]
    step(game, 90)
    assert not calls                                     # el BFS solo se ejecuta al cambiar la red
    p1.take_damage(9999)
    step(game, 2)
    assert len(calls) == 1
    assert not p2.is_powered and not tower.is_powered
    a2.grid.recompute = original


def test_063_apagon_en_cascada_sin_pilon_no_hay_capacidad_ni_torretas(game):
    """Apagón en cascada: sin pilón no hay capacidad ni torretas activas"""
    a2 = new_act2(game, metal=3000, cores=10)
    w = a2.world
    res = game.resources
    for d_ in list(w.drones):
        d_.kill()
    assert build(a2, "pylon", (540, 620)) and build(a2, "pylon", (660, 620)) and build(a2, "tower", (700, 700))
    tw_c = next(iter(w.towers))
    pyl_a = min(w.pylons, key=lambda p: p.pos.x)
    pyl_b = max(w.pylons, key=lambda p: p.pos.x)
    assert tw_c.active and a2.energy_capacity() == 60 and res.energy == 7                  # torreta 5 + 2 de mantenimiento de pilones
    pyl_a.take_damage(9999)                                                              # cae el primer pilón: se corta la cadena
    step(game, 3)
    assert not pyl_b.is_powered and not tw_c.is_powered and not tw_c.active
    assert a2.energy_capacity() == 50 and res.energy == 0                                # sin red no consume; la capacidad pierde ambos pilones
    assert combat.FX.sparks or tw_c._was_active is False                                 # chispas al apagarse
    probe = pygame.Surface((300, 300))
    tw_c.draw_overlay(probe, pygame.Rect(120, 120, 40, 40), Vector2())
    assert tw_c.requires_power
    assert build(a2, "pylon", (540, 620)) and tw_c.is_powered is True and a2.energy_capacity() == 60   # reconstruir restablece la red
    step(game, 3)
    assert tw_c.active


def test_072_biblia_4_0_energia_integrada_pilon_foco_y_extractor_de(game):
    """Biblia 4.0 · energía integrada: pilón, foco y Extractor de chatarra; apagón en cascada"""
    a2 = new_act2(game, metal=5000, cores=20)
    w = a2.world
    res = game.resources
    assert a2.energy_capacity() == 50 and res.energy == 0
    assert build(a2, "wall", (460, 500)) and a2.energy_used() == 0          # el muro base no consume
    assert build(a2, "pylon", (500, 540)) and a2.energy_capacity() == 55 and a2.energy_used() == 1   # +5 y 1 de mantenimiento
    assert build(a2, "foco", (340, 660)) and a2.energy_used() == 4          # Foco Vigía: 3
    assert build(a2, "pylon", (500, 700)) and build(a2, "pylon", (380, 520))
    assert a2.energy_capacity() == 65 and a2.energy_used() == 6             # 3 pilones: +15 y 3 de mantenimiento
    for pos in ((300, 700), (340, 700), (380, 700), (420, 700)):
        assert build(a2, "balista", pos)
    assert a2.energy_used() == 54 and res.energy == 54 and res.energy_free == 11
    c0, m0 = res.cores, res.metal
    dep_t = ScrapDeposit(Vector2(380, 660))                                  # depósito con suministro activo
    w.deposits.add(dep_t); w.all_sprites.add(dep_t); a2.deposit_list.append(dep_t)
    assert build(a2, "extractor", (380, 660))
    ex = next(iter(w.extractors))
    assert (ex.max_hp, res.metal, res.cores) == (120, m0 - a2._cost("extractor"), c0) and ex.energy_cost == 8
    assert a2.energy_used() == 62 and ex.active
    m1 = res.metal
    ex.timer = C.EXTRACTOR_INTERVAL - 0.01                                   # +5 de chatarra cada 1,2 s (x2,5) si tiene energía
    step(game, 3)
    assert res.metal == m1 + C.EXTRACTOR_INCOME and ex.timer < 1 and res.cores == c0     # chatarra, nunca núcleos
    assert C.EXTRACTOR_INTERVAL == 1.2 and abs(C.EXTRACTOR_INCOME / C.EXTRACTOR_INTERVAL / (5 / 3.0) - 2.5) < 1e-9   # tasa x2,5
    assert ex.pulse > 0                                                      # al entregar chatarra late el anillo de feedback
    ex.draw_overlay(pygame.Surface((160, 160)), pygame.Rect(60, 60, 40, 40), Vector2())      # barra de ciclo + anillo, sin errores
    step(game, 40)
    assert ex.pulse == 0                                                     # el pulso se apaga hasta la siguiente entrega
    gen = next(p_ for p_ in w.pylons if p_.pos == Vector2(500, 700))
    gen.take_damage(9999)                                                    # capacidad 60 < 61: se apaga la más nueva (el extractor)
    step(game, 2)
    assert a2.energy_capacity() == 60 and not ex.energized and not ex.active
    m2 = res.metal
    ex.timer = C.EXTRACTOR_INTERVAL - 0.01
    step(game, 5)
    assert res.metal == m2 and ex.timer == C.EXTRACTOR_INTERVAL - 0.01        # apagado: no produce ni avanza
    surf = pygame.Surface((120, 120))
    ex.blink = 0.0
    ex.draw_overlay(surf, pygame.Rect(40, 40, 40, 40), Vector2())           # icono de batería vacía en rojo
    assert surf.get_at((60, 27))[0] > 200 and surf.get_at((60, 27))[1] < 90
    assert build(a2, "pylon", (500, 700)) and ex.energized and ex.active    # al volver la energía, reanuda
    # construir sin energía suficiente se bloquea con mensaje claro y sin cobrar
    dep_u = ScrapDeposit(Vector2(300, 660))
    w.deposits.add(dep_u); w.all_sprites.add(dep_u); a2.deposit_list.append(dep_u)
    res.metal, res.cores = 5000, 20
    snap_r = (res.metal, res.cores)
    a2.energy_warning = 0
    assert a2.energy_free() < 8 and a2._can_place("extractor", a2._ghost_rect("extractor", Vector2(300, 660)))
    assert not build(a2, "extractor", (300, 660)) and (res.metal, res.cores) == snap_r and a2.energy_warning > 0
    # apagón en cascada local: sin el pilón A, el B y la torreta que dependían de él se apagan
    a2 = new_act2(game, metal=5000, cores=20)
    w = a2.world
    assert build(a2, "pylon", (500, 540)) and build(a2, "pylon", (620, 460)) and build(a2, "tower", (700, 460))
    tw = next(iter(w.towers))
    pa = min(w.pylons, key=lambda p_: p_.pos.x)
    step(game, 2)
    assert tw.is_powered and tw.active and a2.energy_capacity() == 60
    surf = pygame.Surface((120, 120))
    tw.blink = 0.0
    tw.draw_overlay(surf, pygame.Rect(40, 40, 40, 40), Vector2())            # LED cian parpadeante en una torreta operativa
    assert surf.get_at((75, 45))[2] > 200 and surf.get_at((75, 45))[0] < 80
    pa.take_damage(99999)
    step(game, 2)
    assert not any(p_.is_powered for p_ in w.pylons) and not tw.is_powered and not tw.active
    assert a2.energy_capacity() == 50                                          # el pilón B huérfano ya no aporta capacidad
    surf.fill((0, 0, 0))
    tw.draw_overlay(surf, pygame.Rect(40, 40, 40, 40), Vector2())            # sin energía: batería vacía roja
    assert surf.get_at((60, 27))[0] > 200
    # HUD: "⚡ usada/capacidad" en la barra superior
    assert game.hud.TOP == 30 and game.hud.resources_line(res).endswith(f"{res.energy}/{res.energy_cap}")


def test_074_biblia_4_0_red_de_energia_visible_cian_ambar_lineas_entre(game):
    """Biblia 4.0 · red de energía visible (cian/ámbar), líneas entre pilones y cámara táctica"""
    a2 = new_act2(game, metal=5000, cores=20)
    w = a2.world
    assert build(a2, "pylon", (500, 540)) and build(a2, "pylon", (620, 460)) and build(a2, "tower", (700, 460))
    step(game, 2)
    tw = next(iter(w.towers))
    cam = a2.camera
    assert a2._in_power_zone(Vector2(460, 700)) and not a2._in_power_zone(Vector2(1100, 800))
    black = pygame.Surface((1280, 720))
    a2.build_choice = "tower"
    a2.draw_network_overlay(black)
    mid = cam.to_screen(Vector2(560, 500))                                   # línea de energía entre los pilones: blanca/amarilla
    px = black.get_at((int(mid.x), int(mid.y)))
    assert px[0] > 200 and px[1] > 200
    center = cam.to_screen(Vector2(500, 540))                                 # círculo cian translúcido de cobertura
    ring = black.get_at((int(center.x + C.POWER_RADIUS - 1), int(center.y)))
    assert ring[2] > 60 and ring[0] < 40
    # vista previa: verde en la red, ámbar fuera de ella (se construye pero quedará apagada)
    frame = pygame.Surface((1280, 720))
    for world_pt, expect in ((Vector2(460, 700), "verde"), (Vector2(1100, 800), "ambar")):
        sp = cam.to_screen(world_pt)
        mpos[0], mpos[1] = int(sp.x), int(sp.y)
        a2.build_choice = "tower"
        a2.draw(frame)
        cp = frame.get_at((int(sp.x) - 17, int(sp.y) + 17))
        if expect == "verde":
            assert cp[1] > cp[0] and cp[1] > 60, cp
        else:
            assert cp[0] > cp[2] + 40 and cp[0] > 60, cp
    mpos[0], mpos[1] = 640, 300
    a2.build_choice = None
    # cámara del Comandante: libre siempre (WASD, bordes, clic central), también en la pausa táctica
    step(game, 5)
    base_off = Vector2(cam.offset)
    held[pygame.K_d] = True
    step(game, 30)
    held.clear()
    assert cam.offset.x > base_off.x + 100                                     # sin pausa: la cámara se mueve
    press(game, pygame.K_SPACE)
    assert a2.paused
    base_off = Vector2(cam.offset)
    held[pygame.K_d] = True
    step(game, 30)
    held.clear()
    assert cam.offset.x > base_off.x + 100                                     # en la pausa, también
    panned = Vector2(cam.offset)
    mpos[0], mpos[1] = 3, 300                                                  # borde izquierdo de la pantalla
    step(game, 20)
    assert cam.offset.x < panned.x - 50
    mpos[0], mpos[1] = 640, 300
    x_before = cam.offset.x
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(300, 300), rel=(40, 0), buttons=(0, 1, 0)))
    assert abs(cam.offset.x - (x_before - 40)) < 1e-6 or cam.offset.x == 0   # clic central arrastrado
    held[pygame.K_a] = True
    step(game, 60 * 4)
    held.clear()
    assert cam.offset.x == 0                                                    # límites del mapa
    held[pygame.K_s] = True
    step(game, 60 * 6)
    held.clear()
    assert cam.offset.y == C.ACT2_H - cam.view.y
    # superposición de pausa: radios de cobertura, líneas de energía y alcance al pasar el ratón por una torreta
    black.fill((0, 0, 0))
    cam.offset = Vector2(300, 100)
    tsp = cam.to_screen(tw.pos)
    mpos[0], mpos[1] = int(tsp.x), int(tsp.y)
    step(game, 1)
    a2.draw_network_overlay(black)
    edge = black.get_at((int(tsp.x + tw.effective_range() - 1), int(tsp.y)))
    assert edge[0] > 90 and edge[1] > 90 and edge[2] < 80                      # proyección de alcance (amarillo)
    mpos[0], mpos[1] = 640, 300
    press(game, pygame.K_SPACE)
    assert not a2.paused
    off_keep = Vector2(cam.offset)
    step(game, 60)
    assert cam.offset == off_keep and not cam.returning                         # al reanudar no salta a ningún piloto


def test_096_infraestructura_y_red_catalogo_purga_del_plasma_y_foco(game):
    """Infraestructura y red: catálogo, purga del plasma y Foco Vigía (detección de Carroñeros)"""
    # --- catálogo exacto
    UB = U.BUILDINGS
    assert (UB["core"]["hp"], UB["core"]["energy_output"]) == (500, 50)
    assert (UB["pylon"]["cost"], UB["pylon"]["hp"], UB["pylon"]["range"], UB["pylon"]["energy_output"]) == (30, 120, 160, 5)
    assert "generator" not in UB and "generator" not in Building.STATS                      # el Pilón es la única red
    assert (UB["extractor"]["cost"], UB["extractor"]["hp"], UB["extractor"]["energy"], UB["extractor"]["income"],
            UB["extractor"]["interval"]) == (60, 120, 8, 5, 1.2)
    assert (UB["foco"]["cost"], UB["foco"]["cores"], UB["foco"]["energy"], UB["foco"]["hp"], UB["foco"]["range_bonus"],
            UB["foco"]["reveal_radius"]) == (50, 0, 3, 150, 30, 320)
    # --- purga: sin Extractor de Plasma en ningún sitio, y ningún edificio cuesta ni genera núcleos
    assert "plasma_extractor" not in UB and "plasma_extractor" not in Building.STATS and not hasattr(WorldRefs(), "plasma_extractors")
    assert "plasma_extractor" not in [b_ for _, b_ in _BMi] and all(spec_.get("cores", 0) == 0 for k_, spec_ in UB.items() if k_ != "bunker") and UB["bunker"]["cores"] == 2   # el Búnker es la excepción
    try:
        Building("plasma_extractor", (0, 0))
        raise AssertionError("no debería existir")
    except KeyError:
        pass
    rm_old = ResourceManager()
    rm_old.base_layout = [{"type": "plasma_extractor", "pos": (100.0, 100.0), "hp": 250, "route": None, "level": 1}]
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000)
    a2.res.base_layout = list(rm_old.base_layout)
    restore_base(a2, a2.res)                                                          # partida guardada con el extractor: se ignora
    assert not any(getattr(b_, "building_type", "") == "plasma_extractor" for b_ in a2.world.structures)
    # --- Centro de Control: HP 500, +50 de energía; si cae a 0, derrota
    assert a2.core.max_hp == 500 and a2.energy_capacity() == 50
    a2.core.take_damage(99999)
    step(game, 100)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT
    # --- Foco Vigía: detección temprana de Carroñeros
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=3000)
    w = a2.world
    for e_ in list(w.scraps) + list(w.core_items):
        e_.kill()
    assert build(a2, "pylon", (520, 600)) and build(a2, "foco", (560, 640)) and build(a2, "tower", (560, 700))
    foco_i = next(iter(w.focos))
    tower_i = next(iter(w.towers))
    assert foco_i.active and a2.res.energy_cap >= 50 and foco_i.energy_cost == 3
    assert tower_i.linked_foco() is foco_i and tower_i.effective_range() == tower_i.range + 30
    far_i = _SDi(Vector2(foco_i.pos) + Vector2(400, 0))                               # fuera de los 320 px
    near_i = _SDi(Vector2(foco_i.pos) + Vector2(310, 0))                              # dentro
    for sc_i in (far_i, near_i):
        sc_i.hp = 9999                                                                  # que no caiga durante la prueba
        w.scavengers.add(sc_i); w.targets.add(sc_i); w.all_sprites.add(sc_i)
        sc_i.state, sc_i.goal = "latching", None                                       # quietos: solo se prueba la detección
        sc_i.latch_timer = 99
    foco_i.update(1 / 60, w.targets, w.bullets)
    assert near_i.detected and not far_i.detected
    assert near_i in a2.visible_sprites() and any(e_ is near_i for e_ in a2.visible_sprites())
    game.machine.draw(game.screen)                                                      # marca y minimapa sin errores
    # el Foco revela 320 px de niebla (persistente) en cuanto está operativo
    step(game, 2)
    assert a2.fog.is_revealed(foco_i.pos + Vector2(300, 0)) and a2.fog.is_revealed(foco_i.pos + Vector2(0, -300))
    assert not a2.fog.is_revealed(foco_i.pos + Vector2(700, 0))                          # más allá de los 320 px: sigue oscuro
    # prioridad de blanco: la torreta enlazada dispara al Carroñero detectado aunque haya un Scout más cerca
    scout_i = Enemy("scout", Vector2(tower_i.pos) + Vector2(60, 0), a2.CC_POS, w.enemies)
    scout_i.speed = 0
    w.enemies.add(scout_i); w.targets.add(scout_i); w.all_sprites.add(scout_i)
    near_i.pos = Vector2(tower_i.pos) + Vector2(0, -150)                                # a tiro, más lejos que el Scout
    near_i.rect.center = (round(near_i.pos.x), round(near_i.pos.y))
    near_i.detected_timer = 1.0
    tower_i.fire_timer = 0.0
    bul_i = pygame.sprite.Group()
    tower_i._turret_logic(1 / 60, w.targets, bul_i)
    shot_i = next(iter(bul_i))
    aim_i = (Vector2(near_i.pos) - tower_i.pos).normalize()
    assert shot_i.vel.normalize().dot(aim_i) > 0.99                                     # apuntó al Carroñero, no al Scout
    near_i.detected_timer = 0.0                                                         # sin marcar: vuelve la regla normal
    tower_i.fire_timer = 0.0
    bul_i2 = pygame.sprite.Group()
    tower_i._turret_logic(1 / 60, w.targets, bul_i2)
    assert next(iter(bul_i2)).vel.normalize().dot((Vector2(scout_i.pos) - tower_i.pos).normalize()) > 0.99    # el Scout (primero)
    # sin Foco enlazado no hay prioridad
    tower_free = Building("tower", Vector2(1500, 900))
    tower_free.world = w
    assert tower_free.linked_foco() is None
    # el marcado caduca si el Carroñero sale del radio o el Foco se apaga
    near_i.detected_timer = Building.DETECT_HOLD
    near_i.update(Building.DETECT_HOLD + 0.1, pygame.sprite.Group())
    assert not near_i.detected
    # --- red: el sabotaje de un pilón apaga al Foco y al Extractor que alimenta; al volver la red, reanudan
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=5000)
    w = a2.world
    dep_f = ScrapDeposit(Vector2(740, 540))
    w.deposits.add(dep_f); w.all_sprites.add(dep_f); a2.deposit_list.append(dep_f)
    assert build(a2, "pylon", (540, 620)) and build(a2, "pylon", (660, 540))           # cadena: núcleo -> A -> B
    assert build(a2, "foco", (740, 620)) and build(a2, "extractor", (740, 540))        # solo B los alcanza
    foco_g = next(iter(w.focos))
    ext_g = next(iter(w.extractors))
    pyl_b = max(w.pylons, key=lambda p_: p_.pos.x)
    step(game, 2)
    assert foco_g.active and ext_g.active and foco_g.is_powered and ext_g.is_powered
    dep_f.total_metal = 0                                                              # sin suministro en el depósito: no produce
    assert dep_f.depleted and not ext_g.active
    dep_f.total_metal = C.DEPOSIT_METAL
    assert ext_g.active
    pyl_b.sabotage(U.SCAVENGER["sabotage_time"])
    step(game, 2)
    assert not foco_g.is_powered and not ext_g.is_powered and not foco_g.active and not ext_g.active
    surf_g = pygame.Surface((120, 120))
    foco_g.draw_overlay(surf_g, pygame.Rect(40, 40, 40, 40), Vector2())               # sin red: se dibuja sin errores
    ext_g.timer = C.EXTRACTOR_INTERVAL - 0.01
    m_g = game.resources.metal
    step(game, 30)
    assert game.resources.metal == m_g and ext_g.timer == C.EXTRACTOR_INTERVAL - 0.01     # apagado: no produce
    near_sc = _SDi(Vector2(foco_g.pos) + Vector2(200, 0))
    near_sc.state, near_sc.latch_timer = "latching", 99
    w.scavengers.add(near_sc); w.targets.add(near_sc); w.all_sprites.add(near_sc)
    step(game, 2)
    assert not near_sc.detected                                                          # Foco apagado: no detecta
    near_sc.kill()
    step(game, int(60 * U.SCAVENGER["sabotage_time"]) + 30)
    assert foco_g.active and ext_g.active                                              # la red vuelve sola
    pyl_b.take_damage(99999)                                                           # ahora cae el pilón: sin red, sin errores
    step(game, 3)
    assert not pyl_b.alive() and not foco_g.active and not ext_g.active
    assert all(c_ is not pyl_b and n_ is not pyl_b for c_, n_ in a2.grid.feeds)
    # --- energía neta insuficiente: al caer un pilón, se apaga lo más nuevo (aquí el Foco) y nada consume de más
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=5000)
    w = a2.world
    assert build(a2, "pylon", (500, 540)) and build(a2, "pylon", (380, 520)) and a2.energy_capacity() == 60
    for pos_ in ((300, 700), (340, 700), (380, 700), (420, 700)):
        assert build(a2, "balista", pos_)
    assert build(a2, "tower", (460, 700)) and a2.energy_used() == 55
    assert build(a2, "foco", (340, 660))
    foco_e = next(iter(w.focos))
    assert a2.energy_used() == 58 and foco_e.active
    max(w.pylons, key=lambda p_: p_.build_order).take_damage(99999)                  # capacidad 60 -> 55 < 57
    step(game, 3)
    assert a2.energy_capacity() == 55 and not foco_e.energized and not foco_e.active
    assert a2.energy_used() <= a2.energy_capacity() and all(t_.active for t_ in w.towers)   # las torretas siguen operativas
    bal_e = next(iter(w.towers))
    assert bal_e.linked_foco() is None and bal_e.effective_range() == bal_e.range           # sin Foco operativo, sin bonus
    game.machine.transition(GameState.MENU)


def test_106_red_eficiente_el_menu_de_rutas_pide_la_energia_real(game):
    """Menú de rutas con la Red Eficiente: muestra y exige el aumento real de consumo (Tesla +12, no +15)"""
    a2 = new_act2(game, metal=3000, before=lambda r_: r_.op_nodes.update({"linea_montaje", "reciclaje_campo",
                                                                          "red_eficiente"}))
    assert a2.world.mods.turret_energy_mult == 0.80
    assert build(a2, "pylon", (520, 600)) and build(a2, "balista", (600, 660)) and build(a2, "tower", (440, 660))
    a2.grid.update()
    step(game, 2)
    ba = next(b for b in a2.world.towers if b.building_type == "balista")
    tw = next(b for b in a2.world.towers if b.building_type == "tower")
    assert (ba.energy_draw(), ba.route_energy_delta("B"), ba.route_energy_delta("A")) == (10, 12, 0)   # 10 -> 22
    assert (tw.energy_draw(), tw.route_energy_delta("B")) == (4, 2)                                    # 4 -> 6
    tesla = next(o for o in a2._menu_options(ba) if o["action"] == ("route", "B"))
    assert tesla["energy"] == 12
    a2.energy_free = lambda: 12                                          # justo lo que pide de verdad: cabe
    assert next(o for o in a2._menu_options(ba) if o["action"] == ("route", "B"))["enabled"]
    a2.open_menu(ba)
    idx = next(i for i, o in enumerate(a2.menu.options) if o["action"] == ("route", "B"))
    a2.energy_free = lambda: 11                                          # uno menos: no cabe
    assert not a2.menu_choose(idx) and ba.route is None
    a2.energy_free = lambda: 12
    assert a2.menu_choose(idx) and ba.route == "B" and ba.energy_draw() == 22
    del a2.energy_free
    # sin la Red Eficiente, los +15 de siempre
    a2.world.mods.turret_energy_mult = 1.0
    ba2 = Building("balista", (0, 0))
    ba2.world = a2.world
    assert ba2.route_energy_delta("B") == U.TURRET_ROUTES["balista"]["B"]["energy_extra"] == 15
    game.machine.transition(GameState.MENU)


def test_107_los_textos_del_acto_2_citan_las_teclas_reales_del_menu_de_construccion():
    """Los diálogos que citan una tecla del menú de construcción (pilones, Fábrica...) usan la de BUILD_MENU"""
    import ast
    import pathlib
    import re
    keys = {btype: str(i + 1) for i, (_, btype) in enumerate(_BMi)}
    words = {"pilones": "pylon", "pilón": "pylon", "drones": "fabrica", "muros": "wall", "torretas": "tower",
             "balistas": "balista", "extractores": "extractor", "focos": "foco", "compuertas": "compuerta"}
    cited = 0
    for name in ("act2.py", "base_management.py", "siege_scene.py"):
        src = pathlib.Path("src/scenes", name).read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(src)):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            for word, key in re.findall(r"(\w+) \((?:tecla )?([1-8])\)", node.value):
                assert word.lower() in words, f"{name}: «{word} ({key})» no está en la lista de la prueba"
                assert keys[words[word.lower()]] == key, f"{name}: «{word} ({key})», la tecla es {keys[words[word.lower()]]}"
                cited += 1
    assert cited >= 2
