"""Drones de la Fábrica: producción, cola, despegue, selección RTS y especializaciones."""
import json
import time as _t17
import time as _t19

import pygame
from pygame.math import Vector2

from src.config import UNITS as U
from src.core.audio_manager import audio as _au17, audio as _au19
from src.entities.drones import AttackDrone, BomberDrone, ReconDrone, TrooperDrone
from src.entities.enemy import Enemy
from src.entities.factory import drone_stats, explorer_cap, explorer_count, Factory as _Fb3, fleet_capacity as _cap3, fleet_count as _cnt3
from src.managers.resource_manager import CampaignRun as _CR, CampaignRun as _CR3, ResourceManager
from src.managers.state_machine import GameState
from src.mechanics.base_layout import capture_base as _cap18, restore_base as _restore3
from src.mechanics.selection import formation as _form19

from helpers import build, build_bm, disarm, new_act2, press, right_click, step


def test_034_produccion_de_drones_menu_de_la_fabrica_y_del_bunker_cobro(game):
    """Producción de drones: menú de la Fábrica y del Búnker (cobro, cola, energía y despegue)"""
    a17 = new_act2(game, metal=1000, before=lambda r_: setattr(r_, "bunker_built", True))
    res17 = game.resources
    assert a17.bunker is not None
    assert build(a17, "pylon", (540, 620)) and build(a17, "fabrica", (640, 720))
    f17 = a17.factory
    f17.build_left = 0
    step(game, 1)


    def rclick17(pos):
        sp_ = a17.camera.to_screen(pos)
        game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(int(sp_.x), int(sp_.y))))


    # --- clic derecho sobre la Fábrica: menú de producción [1]-[4] con coste, atajo y tarjeta de estadísticas
    rclick17(f17.pos)
    assert a17.menu is not None and a17.menu.building is f17
    assert [o_["action"] for o_ in a17.menu.options[:4]] == [("drone", k_) for k_ in U.PRODUCTION_MENU]
    assert [o_["scrap"] for o_ in a17.menu.options[:4]] == [40, 25, 75, 50] and all(o_["enabled"] for o_ in a17.menu.options[:4])
    assert a17.menu.options[4]["action"][0] == "sell"                                         # vender pasa a [5]
    game.machine.draw(game.screen)
    row17 = a17.menu.row_rect(a17.camera, 0)
    card17 = a17.hover_card(row17.center)
    assert card17[0] == ("menu", 0) and card17[1]["title"] == "DRON DE ASALTO" and card17[1]["rows"][0][0] == "cost"
    # --- tecla [1]: cobra la chatarra y encola en esta Fábrica; clic izq. en [3] también; el menú sigue abierto
    m17 = res17.metal
    press(game, pygame.K_1)
    assert res17.metal == m17 - 40 and f17.production_queue == ["attack"] and a17.menu is not None
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=a17.menu.row_rect(a17.camera, 2).center))
    assert res17.metal == m17 - 40 - 75 and f17.load() == 2 and a17.menu is not None
    # --- al terminar el tiempo de fabricación, el dron despega de la Fábrica
    step(game, 2)
    assert f17.current_production == "attack" and f17.production_queue == ["bomber"]
    f17.production_time_left = 0.01
    step(game, 2)
    assert any(d_.kind == "attack" for d_ in a17.factory_drones()) and f17.current_production == "bomber"
    # --- [ESC] cierra; clic fuera también
    press(game, pygame.K_ESCAPE)
    assert a17.menu is None and game.machine.current_state is GameState.ACT_2_SETUP
    a17.open_menu(f17)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 300)))
    assert a17.menu is None
    # --- sin chatarra: opción deshabilitada y tono de error (no cobra ni encola)
    res17.metal = 10
    a17.open_menu(f17)
    assert not a17.menu.options[0]["enabled"] and "Chatarra insuficiente" in a17.menu.options[0]["desc"]
    t17 = _t17.monotonic()
    press(game, pygame.K_1)
    assert res17.metal == 10 and f17.load() == 1 and _au17.played("error", t17)
    a17.close_menu()
    # --- sin energía (batería roja): deshabilitada con aviso
    res17.metal = 1000
    f17.is_powered = False
    a17.open_menu(f17)
    assert not a17.menu.options[2]["enabled"] and "sin energía" in a17.menu.options[2]["desc"]
    t17 = _t17.monotonic()
    press(game, pygame.K_3)
    assert res17.metal == 1000 and f17.load() == 1 and _au17.played("error", t17)
    a17.close_menu()
    a17.grid.mark_dirty()
    a17.grid.update()
    step(game, 1)
    assert f17.is_powered
    # --- desde el Búnker: el encargo va a la Fábrica libre más cercana (con energía); varias fábricas
    assert build(a17, "fabrica", (560, 800))
    f17b = next(f_ for f_ in a17.factories if f_ is not f17)
    f17b.build_left = 0
    step(game, 1)
    assert f17b.is_powered and f17.load() == 1 and f17b.load() == 0
    rclick17(a17.bunker.pos)
    assert a17.menu is not None and a17.menu.building is a17.bunker and "más cercana" in a17.menu.options[1]["desc"]
    m17 = res17.metal
    press(game, pygame.K_2)                                                                     # [2] Explorador
    assert res17.metal == m17 - 25 and f17b.production_queue == ["recon"] and f17.load() == 1
    game.machine.draw(game.screen)
    press(game, pygame.K_ESCAPE)
    # sin ninguna Fábrica con energía, el Búnker no puede encargar
    for f_ in a17.factories:
        f_.is_powered = False
    a17.open_menu(a17.bunker)
    assert not any(o_["enabled"] for o_ in a17.menu.options[:4]) and "Ninguna Fábrica" in a17.menu.options[0]["desc"]
    a17.close_menu()
    game.machine.transition(GameState.MENU)


def test_035_base_central_la_fabrica_que_termina_vulcano_queda_operativa(game):
    """Base Central: la Fábrica que termina VULCANO queda operativa (sin ensamblaje eterno)"""
    screens = game.machine.screens
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r18 = game.resources
    r18.vulcano_online = r18.initial_done = True
    r18.incursion_level = 2                                                                  # Fábrica desbloqueada
    r18.metal = 2000
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm18 = screens[GameState.BASE_MANAGEMENT]
    assert build_bm(bm18, "pylon", (520, 600))
    # colocar el andamio: VULCANO se asigna la obra al instante
    bm18.build_choice = "fabrica"
    bm18._try_build(Vector2(640, 720))
    bm18.build_choice = None
    site18 = bm18.sites[-1]
    assert site18.btype == "fabrica" and bm18.vulcano_status == "moving" and "sin órdenes" not in bm18.vulcano_status_text()
    for _ in range(60 * 120):                                                                # avance del tiempo de obra
        game.machine.update(1 / 60)
        if site18 not in bm18.sites:
            break
    assert site18 not in bm18.sites                                                          # andamio -> Fábrica real
    f18 = next(iter(bm18.world.factories))
    assert f18.built and f18.build_left == 0 and f18.is_powered and f18.alive()             # operativa, sin ensamblaje
    assert f18.can_queue("attack", r18) == (True, "")
    step(game, 2)
    assert bm18.vulcano_status == "idle" and f18.built
    # menú de producción: operativa (se fabrica aquí mismo), las 4 compras habilitadas
    bm18.open_menu(f18)
    assert all(o_["enabled"] for o_ in bm18.menu.options[:4]) and "Se ensambla en esta Fábrica" in bm18.menu.options[0]["desc"]
    assert not any("ensamblando" in o_["desc"] for o_ in bm18.menu.options)
    game.machine.draw(game.screen)
    m18 = r18.metal
    press(game, pygame.K_1)
    assert r18.metal == m18 - 40 and f18.production_queue == ["attack"]
    bm18.close_menu()
    # el encargo pagado viaja con la base y se fabrica al desplegar
    _cap18(bm18, r18)
    assert [e_.get("queue") for e_ in r18.base_layout if e_["type"] == "fabrica"] == [["attack"]]
    # Fábrica restaurada a medio ensamblar (partidas anteriores): en la Base Central el ensamblaje sigue avanzando
    f18.build_left = 1.0
    step(game, 70)
    assert f18.build_left == 0 and f18.built
    # catálogo: con una Fábrica en la base (o los planos), la tecla [7] no lleva candado
    rU18 = ResourceManager()
    assert not rU18.structure_unlocked("fabrica")
    rU18.base_layout = [{"type": "fabrica", "pos": (0, 0), "hp": 600}]
    assert rU18.structure_unlocked("fabrica")
    rU18.base_layout = []
    rU18.factory_blueprints = True
    assert rU18.structure_unlocked("fabrica")
    game.machine.transition(GameState.MENU)


def test_036_drones_despegue_visible_en_la_fabrica_y_seleccion_rts_clic(game):
    """Drones: despegue visible en la Fábrica y selección RTS (clic, caja, formación y foco de ataque)"""
    a19 = new_act2(game, metal=3000)
    assert build(a19, "pylon", (540, 620)) and build(a19, "fabrica", (640, 720))
    f19 = a19.factory
    f19.build_left = 0
    step(game, 1)
    # --- fin de la cola: el dron se instancia en el helipuerto, entra en drones y en los sprites y se dibuja sobre la niebla
    assert f19.produce_drone("attack", game.resources) and f19.produce_drone("bomber", game.resources)
    step(game, 2)
    f19.production_time_left = 0.01
    step(game, 1)
    d19 = next(d_ for d_ in a19.world.drones if d_.kind == "attack")
    assert d19 in a19.all_sprites and d19 in a19.world.drones and d19.pos.distance_to(f19.pos) < 30
    step(game, 2)
    f19.production_time_left = 0.01
    step(game, 2)
    b19 = next(d_ for d_ in a19.world.drones if d_.kind == "bomber")
    drawn19 = []
    _orig_draw19 = type(d19).draw
    type(d19).draw = lambda self_, s_, o_=None: (drawn19.append(self_), _orig_draw19(self_, s_, o_))[1]
    game.machine.draw(game.screen)
    type(d19).draw = _orig_draw19
    assert d19 in drawn19                                                                     # visible en pantalla
    # --- clic izquierdo sobre un dron: lo selecciona solo a él
    for d_ in (d19, b19):
        d_.order, d_.order_arrived = Vector2(a19.camera.to_world((500, 300))), True          # quietos para apuntar
    d19.pos, b19.pos = Vector2(a19.camera.to_world((500, 300))), Vector2(a19.camera.to_world((560, 330)))
    for d_ in (d19, b19):
        d_.rect.center = (round(d_.pos.x), round(d_.pos.y))


    def click19(button, pos, up=True):
        game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=pos))
        if up:
            game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=pos))


    click19(1, (500, 300))
    assert a19.selected_drones() == [d19]
    game.machine.draw(game.screen)                                                            # anillo cian bajo el seleccionado
    # --- caja de selección (arrastre): ambos
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(460, 260)))
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(600, 360), rel=(140, 100), buttons=(1, 0, 0)))
    game.machine.draw(game.screen)                                                            # recuadro de arrastre
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(600, 360)))
    assert set(a19.selected_drones()) == {d19, b19}
    # --- clic derecho en el suelo: formación hacia el punto y guardia allí (con sonido táctico)
    t19 = _t19.monotonic()
    dest19 = (700, 420)
    click19(3, dest19, up=False)
    wdest19 = a19.camera.to_world(dest19)
    assert {tuple(d_.order) for d_ in (d19, b19)} == {tuple(p_) for p_ in _form19(wdest19, 2)}
    assert all(not d_.order_arrived and d_.focus is None for d_ in (d19, b19)) and _au19.played("order", t19)
    assert a19.order_marker is not None
    # --- clic derecho sobre un enemigo: foco prioritario (marcador rojo); al caer, guardia
    e19 = Enemy("soldier", a19.camera.to_world((820, 300)), a19.CC_POS, a19.world.enemies)
    e19.world = a19.world
    a19.world.enemies.add(e19)
    a19.world.targets.add(e19)
    a19.all_sprites.add(e19)
    assert a19.fog.is_revealed(e19.pos)
    click19(3, (820, 300), up=False)
    assert all(d_.focus is e19 for d_ in (d19, b19)) and a19.focus_marker[0] is e19
    game.machine.draw(game.screen)
    step(game, 2)
    assert d19.order.distance_to(e19.pos) < 1                                                # el punto sigue al blanco
    # una orden de mover cancela el foco: van al nuevo punto y ya no persiguen al blanco
    click19(3, (640, 520), up=False)
    step(game, 2)
    assert all(d_.focus is None for d_ in (d19, b19)) and d19.order.distance_to(e19.pos) > 50
    # foco de nuevo; si el blanco se blinda, se suelta el foco
    click19(3, a19.camera.to_screen(e19.pos), up=False)
    assert d19.focus is e19
    e19.shielded = True
    step(game, 2)
    assert d19.focus is None and b19.focus is None
    # un blanco con escudo activo no admite foco: tono de error y nadie lo persigue
    t19 = _t19.monotonic()
    assert a19.order_focus(e19) == 0 and _au19.played("error", t19) and d19.focus is None
    e19.shielded = False
    click19(3, a19.camera.to_screen(e19.pos), up=False)
    assert d19.focus is e19
    e19.take_damage(10 ** 6)
    step(game, 2)
    assert d19.focus is None and d19.order_arrived                                           # objetivo caído: guardia
    # --- ESC suelta la selección; sin selección el clic derecho es la orden global de ataque
    press(game, pygame.K_ESCAPE)
    assert a19.selected_drones() == []
    click19(1, (40, 400))                                                                     # clic en vacío: nada seleccionado
    assert a19.selected_drones() == []
    assert a19.issue_attack_move(a19.camera.to_world((300, 200))) == 2
    # --- pausa táctica: el marcador de orden y el del foco de ataque no caducan mientras dura
    a19.order_marker = [Vector2(300, 300), 1.0]
    a19.focus_marker = [d19, 1.0]
    a19.paused = True
    step(game, 30)
    assert a19.order_marker[1] == 1.0 and a19.focus_marker[1] == 1.0
    a19.paused = False
    step(game, 6)
    assert a19.order_marker[1] < 1.0 and a19.focus_marker[1] < 1.0
    # --- fin de mapa con dos Fábricas: lo encargado en ambas viaja al siguiente mapa
    assert build(a19, "fabrica", (840, 720))
    f19b = [f_ for f_ in a19.world.factories if f_ is not f19][0]
    f19b.build_left = 0
    step(game, 1)
    f19.production_queue[:] = ["attack"]
    f19b.production_queue[:] = ["bomber", "trooper"]
    run19 = _CR("map_1_infiltration")
    run19.on_map_complete(True, a19)
    kinds19 = sorted((e_["slot"], e_["drone_type"]) for e_ in run19.factory_queue_data)
    assert {k_ for _, k_ in kinds19} >= {"attack", "bomber", "trooper"} and {sl_ for sl_, _ in kinds19} == {0, 1}, kinds19
    game.machine.transition(GameState.MENU)


def test_046_fabrica_de_drones_ensamblaje_cola_limite_de_8_energia_f1_f4(game):
    """Fábrica de Drones: ensamblaje, cola, límite de 8, energía, F1-F4 y los 4 tipos"""
    screens = game.machine.screens
    empty = pygame.sprite.Group()
    a2 = new_act2(game, metal=3000, cores=20)
    w = a2.world
    res = game.resources
    for b_ in a2.enemy_bases:                     # la centinela de la guarnición derribaría al Explorador que patrulla cerca
        disarm(b_)
    assert len(w.drones) == 0 and a2.factory is None                                   # ya no hay escuadrón gratuito
    press(game, pygame.K_F2)
    assert any("Fábrica" in ln.text for ln in a2.dialogue.lines)                       # sin Fábrica, F2 solo avisa
    assert build(a2, "pylon", (540, 620))                                              # la Fábrica necesita red
    m0, c0 = res.metal, res.cores
    assert build(a2, "fabrica", (640, 720))
    fac = a2.factory
    assert fac.rect.size == (80, 80) and fac.max_hp == 600 and res.cores == c0 and res.metal == m0 - a2._cost("fabrica")
    assert not fac.built and fac.energy_cost == 0 and not a2.queue_drone("attack")      # ensamblándose (20 s)
    step(game, 60 * 20 + 5)
    assert fac.built
    m1, c1 = res.metal, res.cores
    press(game, pygame.K_F2)                                                            # Asalto: ⚙85 (solo chatarra)
    assert res.metal == m1 - 40 and res.cores == c1 and fac.production_queue == ["attack"]
    for key_ in (pygame.K_F1, pygame.K_F3, pygame.K_F4):
        press(game, key_)
    assert fac.production_queue == ["attack", "recon", "bomber", "trooper"]
    m2 = res.metal
    assert not a2.queue_drone("recon") and res.metal == m2                              # cola llena (4): no se cobra
    used0 = a2.energy_used()
    step(game, 2)
    assert fac.current_production == "attack" and fac.energy_cost == 3 and a2.energy_used() == used0 + 3
    left0 = fac.production_time_left
    fac.is_powered = False                                                              # sin energía se detiene
    fac.update(1.0, empty, empty)
    assert fac.production_time_left == left0
    fac.is_powered = True
    a2.grid.mark_dirty()
    step(game, 60 * 10 + 5)
    atk = next(d for d in w.drones if isinstance(d, AttackDrone))
    assert atk.damage == 16 and atk.max_hp == 140 and atk.aerial and atk in fac.drones and fac.get_active_drones_count() == 1
    # Asalto: láser continuo sobre el enemigo cercano a la Fábrica (16 de daño cada 0,5 s = 32 DPS, alcance 190)
    foe_d = Enemy("scout", Vector2(fac.pos) + Vector2(160, 0), a2.CC_POS, w.enemies)
    foe_d.speed, foe_d.hp, foe_d.max_hp = 0, 500, 500
    w.enemies.add(foe_d); w.all_sprites.add(foe_d); w.targets.add(foe_d)
    step(game, 60 * 5)
    shots_d = (500 - foe_d.hp) / 16
    assert (500 - foe_d.hp) % 16 == 0 and 7 <= shots_d <= 11, shots_d                   # ~10 disparos en 5 s
    foe_d.kill()
    step(game, 60 * 31)                                                                 # el resto de la cola
    kinds_d = sorted(d.kind for d in a2.factory_drones())
    assert kinds_d == ["attack", "bomber", "recon", "trooper"] and fac.energy_cost == 0
    recon = next(d for d in w.drones if isinstance(d, ReconDrone))
    trooper = next(d for d in w.drones if isinstance(d, TrooperDrone))
    bomber = next(d for d in w.drones if isinstance(d, BomberDrone))
    assert any(abs(r_ - 400) < 1e-6 and c_ == recon.pos for c_, r_ in a2.revealers())     # revela 400 px en el minimapa
    assert (recon.max_hp, recon.speed, bomber.max_hp, trooper.max_hp, trooper.stats["armor"]) == (70, 240, 130, 220, 3)
    assert [d.aerial for d in (recon, atk, bomber, trooper)] == [True, True, True, False]
    # Capas: el contacto cuerpo a cuerpo no toca a los aéreos, pero sí a los terrestres; los proyectiles alcanzan a ambos
    brute = Enemy("scout", Vector2(fac.pos) + Vector2(0, 150), a2.CC_POS, w.enemies)
    brute.speed, brute.hp, brute.max_hp, brute.damage = 0, 9999, 9999, 20
    w.enemies.add(brute); w.all_sprites.add(brute); w.targets.add(brute)
    hp_a, hp_t = atk.hp, trooper.hp
    for _ in range(30):
        for d_ in (atk, trooper):
            d_.pos = Vector2(brute.pos)
            d_.rect.center = brute.rect.center
        step(game, 6)
    assert atk.hp == hp_a and trooper.hp < hp_t                                         # el aéreo es inmune al contacto
    atk.take_damage(10)
    assert atk.hp == hp_a - 10                                                          # pero un proyectil sí le hace daño
    trooper.hp = trooper.max_hp
    trooper.take_damage(10)
    assert trooper.max_hp - trooper.hp == 7                                             # armadura 3
    brute.kill()
    atk.hp = atk.max_hp
    # Bombardero: bombas en caída libre sobre un grupo (75 de daño en radio 60, cooldown 2,5 s)
    cluster = []
    for dx_, dy_ in ((0, 0), (25, 10), (-20, 20)):
        f_ = Enemy("scout", Vector2(fac.pos) + Vector2(200 + dx_, -60 + dy_), a2.CC_POS, w.enemies)
        f_.speed, f_.hp, f_.max_hp = 0, 900, 900
        w.enemies.add(f_); w.all_sprites.add(f_); w.targets.add(f_)
        cluster.append(f_)
    seen_bomb = False
    for _ in range(60 * 7 // 6):
        step(game, 6)
        seen_bomb = seen_bomb or len(w.bombs) > 0
    assert seen_bomb and sum(1 for f_ in cluster if f_.hp < 900) >= 2                   # una bomba alcanzó a varios
    assert max(900 - f_.hp for f_ in cluster) >= 75
    for f_ in cluster:
        f_.kill()
    # Explorador: detecta chatarra, la guarda en carried_scrap y la lleva en línea recta al Centro de Control
    res_m = res.metal
    a2.auto_collect_delay = 10 ** 9                                     # solo el Explorador recoge en esta prueba
    spot = Vector2(a2.CC_POS) + Vector2(0, -70)
    recon.pos = spot + Vector2(80, 0); recon.rect.center = (round(recon.pos.x), round(recon.pos.y))
    sc_a = a2._drop_scrap(spot, 40)
    carried_seen = 0
    for _ in range(60 * 10 // 6):
        step(game, 6)
        carried_seen = max(carried_seen, recon.carried_scrap)
        if res.metal >= res_m + 40:
            break
    assert carried_seen == 40 and recon.carried_scrap == 0 and res.metal >= res_m + 40 and not sc_a.alive()   # depositó
    # Penalización: derribado en tránsito suelta la carga en el suelo (y libera un hueco del tope)
    spot2 = Vector2(a2.CC_POS) + Vector2(0, -100)
    recon.pos = spot2 + Vector2(60, 0); recon.rect.center = (round(recon.pos.x), round(recon.pos.y))
    sc_b = a2._drop_scrap(spot2, 33)
    for _ in range(60 * 4 // 6):
        step(game, 6)
        if recon.carried_scrap:
            break
    assert recon.carried_scrap == 33 and explorer_count(w) == 1
    res_m = res.metal
    n_sc = len(w.scraps)
    recon.take_damage(9999)
    assert not recon.alive() and recon.carried_scrap == 0 and len(w.scraps) == n_sc + 1 and res.metal == res_m
    assert any(s_.value == 33 for s_ in w.scraps) and explorer_count(w) == 0
    for s_ in list(w.scraps):
        s_.kill()
    # Tope de Exploradores (UNITS.EXPLORER_CAP): con 1 fábrica son 2; F1 se bloquea al alcanzarlo (cuenta cola + vivos)
    assert explorer_cap(w) == 2
    assert a2.queue_drone("recon") and a2.queue_drone("recon")
    m_cap = res.metal
    ok_cap, why_cap = fac.can_queue("recon", res)
    assert not ok_cap and "Tope" in why_cap and not a2.queue_drone("recon") and res.metal == m_cap
    assert fac.can_queue("attack", res)[0]                                              # el tope solo afecta al Explorador
    fac.production_queue.clear()
    fac.current_production, fac.production_time_left = None, 0.0
    res.metal += U.DRONE_TYPES["recon"]["cost"] * 2
    # límite GLOBAL de 8 drones vivos (Fase 6): con el límite lleno se puede encargar, pero el dron espera un hueco
    for _ in range(5):
        fac._spawn_drone("attack")
    assert fac.world_drone_count() == 8 and fac.at_limit
    assert fac.can_queue("recon", res)[0] and a2.queue_drone("recon") and fac.production_queue == ["recon"]
    step(game, 60 * 12)
    assert fac.current_production is None and fac.production_queue == ["recon"] and fac.world_drone_count() == 8
    assert fac.energy_cost == 0 and "espera" in a2.drone_status() and "Expl. 0/2" in a2.drone_status()   # parado sin gastar energía
    atk.take_damage(9999)                                                               # cae uno: hay hueco
    step(game, 60 * 12)
    assert not atk.alive() and fac.world_drone_count() == 8 and fac.production_queue == []     # nace el encargado
    assert explorer_count(w) == 1
    # vender y reconstruir la Fábrica NO reinicia el contador (es el estado del mundo, no de la Fábrica)
    fac.kill()
    step(game, 2)
    assert a2.factory is None and len(a2.factory_drones()) == 8
    assert build(a2, "fabrica", (640, 720))
    fac = a2.factory
    fac.build_left = 0
    assert fac.drones == [] and fac.world_drone_count() == 8 and fac.at_limit and fac.committed() == 8
    assert a2.queue_drone("attack")
    step(game, 60 * 12)
    assert fac.world_drone_count() == 8 and fac.production_queue == ["attack"]          # sigue esperando: nada de 9
    fac.production_queue.clear()
    # mejoras permanentes (Terminal): se suman al nacer
    assert drone_stats("attack", {"Damage_Attack"})["damage"] == 24 and drone_stats("recon", {"Velocity_Recon"})["speed"] == 290
    assert drone_stats("bomber", {"Payload_Bomber"})["bomb_damage"] == 100
    assert drone_stats("trooper", {"Plating_Trooper"})["hp"] == 280
    res.drone_upgrades.add("Damage_Attack")
    assert fac.upgrades is res.drone_upgrades
    assert fac._spawn_drone("attack").damage == 24
    for d_ in list(w.drones):
        d_.kill()
    # Terminal Táctico: las 4 mejoras se compran con clic y viajan en los checkpoints
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.initial_done = True
    game.resources.metal, game.resources.cores, game.resources.alloy = 300, 2, 0
    game.machine.transition(GameState.ACT_2_BASE)
    term_d = screens[GameState.ACT_2_BASE]
    assert set(term_d.drone_rects) == set(U.DRONE_UPGRADES)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term_d.drone_rects["Velocity_Recon"].center))
    assert "Velocity_Recon" not in game.resources.drone_upgrades and "aleación" in term_d.upgrade_msg   # sin aleación no
    game.machine.draw(game.screen)
    game.resources.alloy = 3
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term_d.drone_rects["Velocity_Recon"].center))
    assert "Velocity_Recon" in game.resources.drone_upgrades
    assert (game.resources.metal, game.resources.cores, game.resources.alloy) == (300, 2, 1)   # solo aleación (2)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term_d.drone_rects["Velocity_Recon"].center))
    assert game.resources.alloy == 1 and "ya instalada" in term_d.upgrade_msg
    game.machine.draw(game.screen)
    snap_d = game.resources.snapshot()
    game.resources.drone_upgrades.clear()
    game.resources.restore(snap_d)
    assert game.resources.drone_upgrades == {"Velocity_Recon"}
    game.machine.transition(GameState.MENU)


def test_098_bloque_3_especializaciones_bloqueadas_por_el_tech_tree_y(game):
    """Bloque 3: especializaciones bloqueadas por el Tech-Tree y varias Fábricas con capacidad dinámica"""
    screens = game.machine.screens

    # --- costes: nada de plasma; chatarra y energía
    assert U.BUILDINGS["fabrica"]["cost"] == 220 and U.BUILDINGS["fabrica"]["cores"] == 0 and U.DRONES_PER_FACTORY == 8
    assert [U.DRONE_TYPES[k]["cost"] for k in ("recon", "attack", "bomber", "trooper")] == [25, 40, 75, 50]
    assert all(U.DRONE_TYPES[k]["cores"] == 0 for k in U.DRONE_TYPES) and U.BUILDINGS["balista"]["cores"] == 0
    assert [U.TURRET_ROUTES[t][r]["cost"] for t, r in (("tower", "A"), ("tower", "B"), ("balista", "A"), ("balista", "B"))] == [60, 60, 90, 110]
    assert all(U.TURRET_ROUTES[t][r]["cores"] == 0 for t in U.TURRET_ROUTES for r in "AB")
    assert not hasattr(U, "MAX_DRONES") and "max_drones" not in U.STRUCTURES["fabrica"]

    # --- Tech-Tree: sin desbloquear, la especialización sale bloqueada (no se elige ni se cobra)
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=3000, tech=False)
    w, res = a2.world, game.resources
    assert res.unlocked_tech == set()
    assert build(a2, "pylon", (540, 620)) and build(a2, "tower", (580, 700)) and build(a2, "balista", (500, 700))
    tw3 = next(t_ for t_ in w.towers if t_.building_type == "tower")
    bl3 = next(t_ for t_ in w.towers if t_.building_type == "balista")
    right_click(game, tw3.pos)
    opts3 = a2.menu.options
    assert [o["unlocked"] for o in opts3[:2]] == [False, False] and not any(o["enabled"] for o in opts3[:2])
    assert "[BLOQUEADA]" in opts3[0]["label"] and "Terminal" in opts3[0]["desc"] and "aleación 2" in opts3[0]["desc"]
    game.machine.draw(game.screen)                                                      # el menú con candados se dibuja
    m3 = res.metal
    press(game, pygame.K_1)
    press(game, pygame.K_2)
    assert tw3.route is None and res.metal == m3 and any("Terminal" in ln.text for ln in a2.dialogue.lines)
    a2.close_menu()
    right_click(game, bl3.pos)
    assert [o["unlocked"] for o in a2.menu.options[:2]] == [False, False]               # la Balista también
    a2.close_menu()
    # desbloqueo en el Terminal (aleación): la rama A de la Ligera queda disponible; la B y las de la Balista, no
    res.alloy = 1
    assert not res.unlock_route("tower_A") and res.alloy == 1                            # con 1 de aleación no alcanza
    res.alloy = 2
    assert res.unlock_route("tower_A") and res.alloy == 0 and res.unlocked_tech == {"tower_A"} and res.route_unlocked("tower", "A")
    assert not res.unlock_route("tower_A") and not res.unlock_route("tower_B") and not res.route_unlocked("tower", "B")
    right_click(game, tw3.pos)
    opts3 = a2.menu.options
    assert opts3[0]["unlocked"] and opts3[0]["enabled"] and not opts3[1]["unlocked"] and opts3[0]["label"] == "Ruta A: MINIGUN"
    press(game, pygame.K_2)                                                              # la B sigue bloqueada
    assert tw3.route is None
    press(game, pygame.K_1)
    assert tw3.route == "A" and res.metal == m3 - 60 and tw3.damage == 10 and tw3.armor_pierce == 4   # +60⚙, solo chatarra
    # una torreta ya especializada en una partida guardada conserva su ruta aunque esté bloqueada (derecho adquirido)
    a2.res.campaign_run.tech_unlocked.clear()
    a2.res.base_layout = [{"type": "tower", "pos": (620.0, 740.0), "hp": 300, "route": "B", "level": 1}]
    _restore3(a2, a2.res)
    assert any(t_.route == "B" for t_ in w.towers)
    # --- Terminal Táctico: botones de desbloqueo
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.initial_done = True
    game.resources.alloy = 3
    game.machine.transition(GameState.ACT_2_BASE)
    term3 = screens[GameState.ACT_2_BASE]
    assert set(term3.tech_rects) == set(U.TURRET_TECH)
    rects_all = list(term3.tech_rects.values()) + list(term3.drone_rects.values()) + list(term3.node_rects.values())
    assert all(0 <= r_.left and r_.right <= 1280 and r_.bottom <= 720 for r_ in term3.tech_rects.values())
    assert not any(a_.colliderect(b_) for a_ in term3.tech_rects.values() for b_ in rects_all if a_ is not b_)   # sin solapes
    click3 = lambda key_: game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term3.tech_rects[key_].center))
    click3("tower_B")
    assert game.resources.unlocked_tech == {"tower_B"} and game.resources.alloy == 1 and "Lanzallamas desbloqueada" in term3.upgrade_msg
    click3("tower_B")
    assert game.resources.alloy == 1 and "ya desbloqueada" in term3.upgrade_msg
    click3("balista_A")
    assert game.resources.unlocked_tech == {"tower_B"} and "Falta aleación" in term3.upgrade_msg
    game.machine.draw(game.screen)
    # persistencia: checkpoints, guardado de CampaignRun y paso de mapa; una campaña nueva lo borra
    res3 = game.resources
    snap3 = res3.snapshot()
    res3.campaign_run.tech_unlocked.clear()
    res3.restore(snap3)
    assert res3.unlocked_tech == {"tower_B"}
    legacy = dict(snap3)
    legacy.pop("tech_unlocked")
    res3.restore(legacy)
    assert res3.unlocked_tech == set()                                                   # checkpoint antiguo: nada desbloqueado
    res3.campaign_run.tech_unlocked.add("balista_B")
    saved3 = res3.campaign_run.to_dict()
    assert saved3["tech_unlocked"] == ["balista_B"] and json.dumps(saved3)
    assert _CR3.from_dict(saved3).tech_unlocked == {"balista_B"}
    assert _CR3.from_dict({"tech_unlocked": ["balista_B", "inventada"]}).tech_unlocked == {"balista_B"}
    game.campaign_run.start_map("map_1_infiltration", res=res3)
    assert res3.unlocked_tech == {"balista_B"}                                           # persiste entre mapas
    game.new_campaign()
    assert game.resources.unlocked_tech == set()

    # --- varias Fábricas: construcción, capacidad dinámica (8 por fábrica operativa) y colas individuales
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=8000, tech=False)
    w, res = a2.world, game.resources
    for b_ in a2.enemy_bases:                                       # la centinela enemiga derribaría a los Exploradores en patrulla
        disarm(b_)
    assert build(a2, "pylon", (540, 620))
    m0 = res.metal
    assert build(a2, "fabrica", (640, 720)) and build(a2, "fabrica", (560, 800))        # ya no hay "una por base" (solo el pilón las alimenta)
    f1, f2 = a2.factories
    assert len(w.factories) == 2 and f1.build_order < f2.build_order and a2.factory is f1
    assert m0 - res.metal == 2 * a2._cost("fabrica") == 2 * 110                           # 220 con el -50% de la preparación
    assert (f1.stats["cost"], f1.max_hp, f1.stats["energy"], f1.stats["build_time"], f1.stats["production_time"]) == (220, 600, 3, 20.0, 10.0)
    assert _cap3(w) == 0 and not f1.operational                                          # sin desplegar no suman
    used_idle = a2.energy_used()
    step(game, 60 * 20 + 5)                                                               # 20 s de despliegue
    assert f1.built and f2.built and f1.operational and f2.operational and _cap3(w) == 16
    assert a2.energy_used() == used_idle                                                  # inactivas: 0 de energía
    assert "0/16" in a2.drone_status()
    res.metal = 5000
    for key_ in (pygame.K_F2, pygame.K_F1, pygame.K_F3, pygame.K_F4):                    # attack, recon, bomber, trooper
        press(game, key_)
    assert f1.production_queue == ["attack", "bomber"] and f2.production_queue == ["recon", "trooper"]   # cada una, su cola
    assert res.metal == 5000 - 40 - 25 - 75 - 50
    step(game, 2)
    assert a2.energy_used() == used_idle + 6                                              # 3 de energía por fábrica que produce
    step(game, 60 * 10)
    assert _cnt3(w) == 2 and [d_.drone_type for d_ in f1.drones] == ["attack"] and [d_.drone_type for d_ in f2.drones] == ["recon"]
    step(game, 60 * 10)
    assert _cnt3(w) == 4 and len(f1.drones) == 2 and len(f2.drones) == 2 and a2.energy_used() == used_idle    # (10 s por dron)
    assert "4/16" in a2.drone_status() and "2 fábr." in a2.drone_status()
    # flota llena (16): se puede encargar, pero el dron espera; otra fábrica da +8 y lo libera
    for _ in range(12):
        f1._spawn_drone("attack")
    assert _cnt3(w) == 16 and f1.at_limit and f2.at_limit
    assert a2.queue_drone("trooper")
    step(game, 60 * 12)
    assert _cnt3(w) == 16 and "flota completa" in a2.drone_status() and f1.current_production is None
    assert f1.production_queue == ["trooper"]                                             # esperando hueco, ya pagado
    # se destruye una fábrica: sus drones sobreviven y no se fabrican reemplazos mientras la flota exceda la capacidad
    f1_drones = [d_ for d_ in f1.drones if d_.alive()]
    f1.take_damage(99999)
    step(game, 2)
    assert not f1.alive() and _cap3(w) == 8 and _cnt3(w) == 16 and all(d_.alive() for d_ in f1_drones)
    assert a2.factories == [f2]
    assert a2.queue_drone("trooper") and f2.production_queue == ["trooper"]
    step(game, 60 * 12)
    assert _cnt3(w) == 16 and f2.current_production is None and f2.production_queue == ["trooper"]       # pausada
    fleet3 = [d_ for d_ in w.drones if d_.alive() and hasattr(d_, "home")]
    for d_ in fleet3[:8]:
        d_.kill()
    assert _cnt3(w) == 8
    step(game, 60 * 12)
    assert _cnt3(w) == 8 and f2.production_queue == ["trooper"]                           # 8 = capacidad: sigue pausada
    fleet3[8].kill()
    step(game, 60 * 11)
    assert _cnt3(w) == 8 and f2.production_queue == [] and f2.current_production is None   # 7 < 8: fabrica el reemplazo
    # sin red (sabotaje del pilón) la fábrica no cuenta y no produce
    pyl3 = next(iter(w.pylons))
    pyl3.sabotage(U.SCAVENGER["sabotage_time"])
    step(game, 2)
    assert not f2.operational and _cap3(w) == 0 and "Drones" in a2.drone_status() and "/0" in a2.drone_status()
    step(game, int(60 * U.SCAVENGER["sabotage_time"]) + 30)
    assert f2.operational and _cap3(w) == 8
    # --- colas con varias fábricas: guardado por fábrica de origen, reparto al restaurar y reembolso de lo que no cabe
    fa, fb = _Fb3((100, 100)), _Fb3((300, 100))
    fa.build_order, fb.build_order = 1, 2
    fa.production_queue = ["attack"]
    fb.current_production, fb.production_time_left, fb.production_queue = "recon", 4.0, ["bomber"]
    data3 = _CR3.serialize_factory_queue([fa, fb])
    assert [(e_["drone_type"], e_["slot"]) for e_ in data3] == [("attack", 0), ("recon", 1), ("bomber", 1)]
    assert data3[1]["time_left"] == 4.0 and json.dumps(data3)
    fa2, fb2 = _Fb3((100, 100)), _Fb3((300, 100))
    fa2.build_order, fb2.build_order = 1, 2
    rm3 = ResourceManager()
    rm3.metal = 0
    got3 = rm3.campaign_run.deserialize_factory_queue([fa2, fb2], rm3, data=data3)
    assert got3 == ["attack", "recon", "bomber"] and fa2.production_queue == ["attack"]
    assert fb2.current_production == "recon" and fb2.production_time_left == 4.0 and fb2.production_queue == ["bomber"]
    fc = _Fb3((100, 100))                                                                 # solo queda una fábrica
    rm3.campaign_run.deserialize_factory_queue(fc, rm3, data=data3 + [{"drone_type": "recon", "cost": (50, 0), "slot": 0}] * 3)
    assert fc.current_production == "recon" and fc.production_queue == ["attack", "bomber", "recon", "recon"]   # cola de 4
    assert rm3.metal == 50                                                                # lo que no cupo se devuelve (1 recon)
    # supervivientes: los drones guardados vuelven todos y se reparten entre las fábricas
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=8000, tech=False)
    w = a2.world
    assert build(a2, "pylon", (540, 620)) and build(a2, "fabrica", (640, 720)) and build(a2, "fabrica", (480, 760))
    g1, g2 = a2.factories
    g1.build_left = g2.build_left = 0.0
    step(game, 2)
    run3 = _CR3()
    run3.drone_data = [{"type": "recon", "hp": 40.0, "x": 700.0, "y": 700.0, "upgrades": {}} for _ in range(10)]
    made3 = run3.deserialize_drones(w, factories=[g1, g2], origin=a2.CC_POS)
    assert len(made3) == 10 and len(g1.drones) == 5 and len(g2.drones) == 5 and _cnt3(w) == 10   # 10 < 16: caben
    game.machine.transition(GameState.MENU)
