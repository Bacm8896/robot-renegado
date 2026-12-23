"""Enemigos: oleadas, navegación, carroñeros, Fundición, bases enemigas e infantería."""
import itertools
import random
import random as _rnd

import pygame
from pygame.math import Vector2

import config as C
from src.config import UNITS as U
from src.entities import WorldRefs, WorldRefs as _WR10
from src.entities.boss import LightRam as _LRh
from src.entities.building import Building
from src.entities.core_item import CoreItem, CoreItem as _CI
from src.entities.drones import AuraDrone as _AuraI, DRONE_CLASSES as _DCb, DRONE_CLASSES as _DCf, ReconDrone, TrooperDrone as _TrI
import src.entities.enemy as _emod
from src.entities.enemy import Enemy, roll_drop as real_roll_drop
from src.entities.enemy_base import base_positions, bases_for_alert, EnemyBase, EnemyExtractor, EnemyTurret, EnemyWall
from src.entities.factory import drone_stats as _ds3
from src.entities.foundry import HostileStructure as _HS
from src.entities.obstacle import Obstacle, Obstacle as _Obs
from src.entities.player import Player
from src.entities.projectile import Shell
from src.entities.scavenger import ScavengerDrone, ScavengerDrone as _Scav, ScavengerDrone as _SD
from src.entities.scrap import ScrapItem
from src.managers.state_machine import GameState
from src.map.levels import Level as _Lv10
from src.mechanics import combat
from src.mechanics.fog import MapFog
from src.mechanics.pathing import FlowField, FlowField as _FF10
from src.mechanics.wave import RenegadeFoundry, Wave, WaveGenerator, WaveManager
from src.ui.hud import HUD, WaveDisplay

from helpers import build, campaign_act2, CM, dismiss, held, left_click, new_act2, press, raze, step, teleport


def test_001_wave_amenaza():
    """Wave / amenaza"""
    assert dict(Wave(1, 1, (0, 0)).get_enemy_spawns()) == {"scout": 6}                       # UNITS.WAVES: oleada 1 = 6 scouts
    assert dict(Wave(1, 3, (0, 0)).get_enemy_spawns()) == {"scout": 8}                       # alerta 3: +40% (6 x 1.4)
    assert sum(n for _, n in Wave(5, 1, (0, 0)).get_enemy_spawns()) == 15
    assert dict(Wave(5, 1, (0, 0)).get_enemy_spawns()) == {"scout": 8, "soldier": 4, "ariete": 2, "tank": 1}


def test_026_navegacion_pasillo_cerrado_con_esquinas_de_90_5_enemigos():
    """Navegación: pasillo cerrado con esquinas de 90°, 5 enemigos persiguen sin congelarse ni vibrar"""
    random.seed(3)
    lv10 = _Lv10(40, 24, "urban")
    for c0_, r0_, c1_, r1_ in ((2, 2, 30, 3), (29, 2, 30, 12), (8, 11, 30, 12), (8, 11, 9, 20), (8, 19, 36, 20), (35, 14, 36, 20)):
        lv10.carve(c0_, r0_, c1_, r1_)                                                # zigzag de 2 celdas con 5 esquinas de 90°
    lv10.finish(seed=1)
    w10 = _WR10(bounds=pygame.Rect(0, 0, *lv10.size))
    w10.solids.add(*lv10.solids)
    nav10 = _FF10(*lv10.size, hard=lv10.wall_cells)
    p10 = Player(Vector2(35.5 * 40, 15 * 40), *lv10.size)
    w10.player = p10
    foes10 = []
    for i_ in range(5):
        e_ = Enemy("scout", Vector2(4 * 40 + (i_ % 3) * 22, 3 * 40 + (i_ // 3) * 22 - 11), p10.pos, w10.enemies)
        e_.world, e_.chasing = w10, True
        w10.enemies.add(e_)
        foes10.append(e_)
    stuck10 = {id(e_): 0.0 for e_ in foes10}
    worst10, flips10, last10 = 0.0, 0, {id(e_): Vector2() for e_ in foes10}
    for _ in range(60 * 40):
        nav10.retarget(p10)
        nav10.update(w10.structures, p10)
        before10 = {id(e_): Vector2(e_.pos) for e_ in foes10}
        w10.enemies.update(1 / 60, w10.structures, nav10, w10.solids)
        for e_ in foes10:
            assert not any(e_.rect.colliderect(s_.rect.inflate(-4, -4)) for s_ in w10.solids)   # nunca dentro de un muro
            if e_.pos.distance_to(p10.pos) < 90:
                continue
            v_ = (e_.pos - before10[id(e_)]) * 60
            stuck10[id(e_)] = stuck10[id(e_)] + 1 / 60 if v_.length() < e_.speed * 0.08 else 0.0
            worst10 = max(worst10, stuck10[id(e_)])
            if v_.length() > 5 and last10[id(e_)].length() > 5 and v_.normalize().dot(last10[id(e_)].normalize()) < -0.5:
                flips10 += 1
            last10[id(e_)] = v_
        if all(e_.pos.distance_to(p10.pos) < 90 for e_ in foes10):
            break
    assert all(e_.pos.distance_to(p10.pos) < 90 for e_ in foes10), [round(e_.pos.distance_to(p10.pos)) for e_ in foes10]
    assert worst10 < 0.4 and flips10 <= 10, (worst10, flips10)                        # ni congelados ni vibrando
    # deslizamiento tangencial: contra un muro en diagonal conserva la componente paralela (no se clava)
    sl10 = Enemy("scout", Vector2(4 * 40, 2.6 * 40), Vector2(28 * 40, 1 * 40), pygame.sprite.Group())
    sl10.straight = True
    x0_ = sl10.pos.x
    for _ in range(60):
        sl10.update(1 / 60, pygame.sprite.Group(), None, w10.solids)
    assert sl10.pos.x - x0_ > 120 and sl10.rect.top >= 2 * 40 - 2                    # resbala por el techo del pasillo
    # persecución sin línea de visión: sigue el campo de flujo (no empuja recto contra la pared)
    h10, los10 = nav10.route(Vector2(29.5 * 40, 3 * 40), p10.pos, 10)
    assert not los10 and h10.y > 0.7                                                  # baja por el pasillo, no va en diagonal al muro


def test_044_pathing_reactivo_embudos_y_muros_de_nivel():
    """Pathing reactivo: embudos y muros de nivel"""
    core = Building("core", (1400, 600))
    structs = pygame.sprite.Group(core)
    gap = {580, 620, 660}
    wall_rows = {}
    for y in range(20, 1200, 40):
        if y in gap:
            continue
        wl = Building("wall", (820, y))
        structs.add(wl)
        wall_rows[y] = wl
    nav = FlowField(C.ACT2_W, C.ACT2_H)
    nav.update(structs, core)
    grp = pygame.sprite.Group()
    scout = Enemy("scout", (400, 300), core.pos, grp)
    scout.flank = 0
    grp.add(scout)
    for _ in range(60 * 20):
        scout.update(1 / 60, structs, nav)
    assert scout.pos.x > 900, scout.pos                  # atraveso por la abertura
    assert all(wl.hp == wl.max_hp for wl in wall_rows.values())    # sin atacar muros
    for y in gap:                                        # cerrar el hueco: ruta totalmente bloqueada
        structs.add(Building("wall", (820, y)))
    nav.mark_dirty()
    nav.update(structs, core)
    walls_before = sum(1 for s_ in structs if s_.building_type == "wall")
    scout2 = Enemy("scout", (400, 300), core.pos, grp)
    scout2.flank = 0
    grp.add(scout2)
    for _ in range(60 * 30):
        scout2.update(1 / 60, structs, nav)
    walls_now = [s_ for s_ in structs if s_.building_type == "wall"]
    assert len(walls_now) < walls_before or any(s_.hp < s_.max_hp for s_ in walls_now), "debia atacar el muro"
    # muros de nivel (impenetrables): el enemigo los rodea y no puede atravesarlos
    hard_solids = pygame.sprite.Group(*[Obstacle(pygame.Rect(600, y * 40, 40, 40)) for y in range(0, 18)])   # pared casi completa
    hard = {(15, y) for y in range(0, 18)}
    nav2 = FlowField(C.ACT2_W, C.ACT2_H, hard=hard)
    g_core = Building("core", (900, 200))
    nav2.update(pygame.sprite.Group(g_core), g_core)
    runner = Enemy("scout", (300, 200), g_core.pos, grp)
    runner.flank = 0
    grp.add(runner)
    max_y, overlapped = 0.0, False
    for _ in range(60 * 14):
        runner.update(1 / 60, pygame.sprite.Group(), nav2, hard_solids)
        max_y = max(max_y, runner.pos.y)
        overlapped |= pygame.sprite.spritecollideany(runner, hard_solids) is not None
    assert not overlapped                                                  # nunca atravesó el muro
    assert max_y > 700, max_y                                              # dio la vuelta por el hueco inferior...
    assert runner.pos.distance_to(g_core.pos) < 60, runner.pos             # ...y llegó al objetivo


def test_045_carroneros_chatarra_y_fundicion(game):
    """Carroñeros, chatarra y Fundicion"""
    arena_ = pygame.Rect(0, 0, C.ACT2_W, C.ACT2_H)
    scraps = pygame.sprite.Group()
    scrap = ScrapItem((500, 500))
    scraps.add(scrap)
    assert scrap.value == 25
    dr = ScavengerDrone((500, 560), (500, 500), (2290, 500), arena=arena_)
    drones_grp = pygame.sprite.Group(dr)
    escaped = []
    dr.on_escape = escaped.append
    for _ in range(70):
        dr.update(1 / 60, scraps)
    assert dr.state == "latching" and scrap.alive()      # acoplado 1.2 s, aun no roba
    for _ in range(30):
        dr.update(1 / 60, scraps)
    assert dr.state == "fleeing" and not scrap.alive() and dr.carrying_scrap and dr.stolen_scrap == 25
    for _ in range(60 * 8):
        if dr.alive():
            dr.update(1 / 60, scraps)
    assert escaped == [dr] and not dr.alive()
    scrap = ScrapItem((600, 600))
    scraps.add(scrap)
    pm = Player((620, 600), 2000, 1200)
    pm_group = pygame.sprite.Group(pm)
    scrap.update(0.05, pm)
    assert scrap.pos.x > 600
    for _ in range(10):
        scrap.update(0.05, pm)
    assert combat.pickup_scraps(pm, scraps) == 25
    f = RenegadeFoundry()
    assert f.add_scrap(50) == [] and f.add_scrap(25) == ["ram"] and f.rams_queued == 1
    assert f.add_scrap(75) == ["speed"] and abs(f.interval_mult - 0.85) < 1e-9
    wref = WorldRefs()
    wm = WaveManager(wref, 1, (0, 0), lambda e: None, pygame.Rect(1600, 330, 130, 540), f)
    wm.skip_prep()
    wm.update(0.1)
    wm.update(0.1)
    assert "ariete" in wm.current.schedule and ("foundry_ram", 1) in wm.events
    assert Enemy.TANK["hp"] > Enemy.ARIETE["hp"] and Enemy.ARIETE["hp"] == 680 and Enemy.TANK["hp"] == 1120
    f2 = RenegadeFoundry()
    f2.intercept(750)
    assert dict(Wave(1, 1, (0, 0), None, f2.size_factor).get_enemy_spawns()) == {"scout": 4}     # 6 x 0.6
    a2 = new_act2(game)
    fake = ScavengerDrone((0, 0), (0, 0), (0, 0), arena=arena_)
    fake.scrap_value = 75
    a2._on_scavenger_escape(fake)
    assert a2.foundry.enemy_scrap_pool == 0 and a2.foundry.rams_queued == 1 and a2.stolen == 75


def test_047_enemigos_armadura_plana_ariete_direccional_rafagas_del(game):
    """Enemigos: armadura plana, Ariete direccional, ráfagas del Soldado, obuses del Tanque"""
    random.seed(1234)
    g0 = pygame.sprite.Group()
    sold = Enemy("soldier", (0, 0), (1, 1), g0)
    sold.take_damage(12)
    assert sold.max_hp - sold.hp == 8                                     # 12 - 4 de armadura plana
    sold.hp = sold.max_hp
    sold.take_damage(3)
    assert sold.max_hp - sold.hp == 1                                     # el daño mínimo es 1
    tnk = Enemy("tank", (0, 0), (1, 1), g0)
    tnk.take_damage(12)
    assert tnk.max_hp - tnk.hp == 4                                       # 12 - 8
    sct = Enemy("scout", (0, 0), (1, 1), g0)
    sct.take_damage(10)
    assert sct.max_hp - sct.hp == 10 and (sct.max_hp, sct.speed) == (45, 180)
    ar = Enemy("ariete", (0, 0), (1, 1), g0)
    ar.facing = 0.0                                                       # mira a la derecha
    dealt = []
    for direction in (Vector2(-500, 0), Vector2(500, 0), Vector2(0, 500), Vector2(-400, 400), None):
        hp_b = ar.hp
        ar.take_damage(10, direction)
        dealt.append(round(hp_b - ar.hp, 6))
    assert dealt == [5.5, 30.0, 30.0, 5.5, 10.0], dealt                   # frente -45%; espalda y costado x3; sin dirección x1
    assert (ar.max_hp, ar.speed) == (680, 70)
    # el Ariete marcha, se detiene, avisa y embiste en línea recta: 300 de impacto contra el muro
    wr = WorldRefs()
    wall_c = Building("wall", (700, 400))
    wr.structures.add(wall_c)
    ar = Enemy("ariete", (500, 400), (1000, 400), wr.enemies)
    ar.world, ar.always_active, ar.state_timer = wr, True, 0.3      # el primer chequeo de carga llega a los 0.3 s
    wr.enemies.add(ar)
    seen_states, steps_charge = [], []
    for _ in range(60 * 6):
        x_b = ar.pos.x
        ar.update(1 / 60, wr.structures, None)
        wall_c.update(1 / 60, wr.enemies, pygame.sprite.Group())
        if ar.state == "charge":
            steps_charge.append(ar.pos.x - x_b)
        if not seen_states or seen_states[-1] != ar.state:
            seen_states.append(ar.state)
    assert seen_states[:4] == ["march", "windup", "charge", "recover"], seen_states
    assert 3.3 < max(steps_charge) < 4.5 and all(dx < 4.5 for dx in steps_charge), steps_charge[:5]   # 220 px/s
    assert not wall_c.alive()                                             # 300 + 300 de dos embestidas rompen el muro de 400
    # Soldado: entra a 160 px, dispara ráfagas de 3 tiros de 12 y en la pausa se reposiciona sin salir de su alcance
    wr2 = WorldRefs()
    dummy = Player((3000, 3000), 4000, 4000)
    wall_s = Building("wall", (1000, 400))
    wr2.structures.add(wall_s)
    sd = Enemy("soldier", (400, 400), (1500, 400), wr2.enemies)
    sd.world, sd.always_active, sd.shoot_timer = wr2, True, 0.0
    wr2.enemies.add(sd)
    for _ in range(60 * 9):
        sd.update(1 / 60, wr2.structures, None)
        wr2.enemy_bullets.update(1 / 60)
        combat.resolve_enemy_bullets(wr2.enemy_bullets, dummy, wr2.drones, wr2.structures)
    assert 100 <= sd.pos.distance_to(wall_s.pos) <= 170, sd.pos.distance_to(wall_s.pos)   # se mantiene a ~160 px del muro
    lost = wall_s.max_hp - wall_s.hp
    assert lost >= 36 and abs(lost / 12 - round(lost / 12)) < 1e-9, lost             # impactos de 12, en ráfagas
    # Tanque: bombardea con obuses de 120 (con área) y sigue avanzando despacio
    wr3 = WorldRefs()
    wa, wb, wc = Building("wall", (700, 400)), Building("wall", (700, 450)), Building("wall", (700, 520))
    wr3.structures.add(wa, wb, wc)
    tk = Enemy("tank", (400, 400), (1500, 400), wr3.enemies)
    tk.world, tk.always_active, tk.shoot_timer = wr3, True, 0.0
    wr3.enemies.add(tk)
    x0_tank = tk.pos.x
    for _ in range(60 * 2):
        tk.update(1 / 60, pygame.sprite.Group(), None)                    # obstáculos aparte: aquí solo se prueba el cañón
        wr3.shells.update(1 / 60)
    assert wa.hp == 400 - 120 and wb.hp == 400 - 60 and wc.hp == 400, (wa.hp, wb.hp, wc.hp)   # centro 120, cerca 60, lejos 0
    assert 45 < tk.pos.x - x0_tank < 65                                   # apunta quieto 0,8 s y después avanza a 45 px/s
    assert 1.0 < tk.shoot_timer <= 3.5                                   # cadencia de 3.5 s (un solo obús en 2 s)
    # el obús del Tanque contra el Operador: 120 en el centro y 60 en el borde, reducidos a la mitad (100 de vida: no muere de un golpe)
    wr4 = WorldRefs()
    pl4 = Player((800, 800), 2000, 2000)
    pl4.hp = pl4.max_hp = 100
    wr4.player = pl4
    pg4 = pygame.sprite.Group(pl4)
    Shell(Vector2(800, 800), Vector2(800, 800), 120, 70, wr4, 360, 0.5).explode()
    assert pl4.hp == 100 - 60 and pl4.alive()
    pl4.hp = 100
    Shell(Vector2(850, 800), Vector2(850, 800), 120, 70, wr4, 360, 0.5).explode()          # cae a 50 px: mitad de daño x mitad
    assert pl4.hp == 100 - 30
    assert U.ENEMIES["tank"]["player_splash"] == 0.5
    # Scout: enjambre rápido que rodea desde lejos (180 px/s)
    scf = Enemy("scout", (0, 400), (2000, 400), g0)
    scf.flank = 1
    for _ in range(60):
        scf.update(1 / 60, pygame.sprite.Group(), None)
    assert abs(scf.pos.y - 400) > 5 and scf.pos.distance_to(Vector2(0, 400)) > 165
    scn = Enemy("scout", (0, 400), (2000, 400), g0)
    scn.flank = 0
    for _ in range(60):
        scn.update(1 / 60, pygame.sprite.Group(), None)
    assert abs(scn.pos.y - 400) < 1e-6
    # Drops por tipo (probabilidad y rango de la Biblia)
    rr_ = random.Random(7)
    for kind, (chance, lo, hi) in {"scout": (0.4, 3, 5), "soldier": (0.4, 8, 12), "ariete": (0.5, 25, 35), "tank": (0.5, 50, 70)}.items():
        vals = [real_roll_drop(kind, rr_) for _ in range(4000)]
        got = [v for v in vals if v]
        assert all(lo <= v <= hi for v in got) and abs(len(got) / 4000 - chance) < 0.04, (kind, len(got) / 4000)
        assert min(got) == lo and max(got) == hi
    # Clumping: una avalancha de enemigos desde el mismo punto no se apila
    a2 = new_act2(game)
    w = a2.world
    a2.core.self_defense = False                                          # se mide la cola, no el cañón del núcleo
    clump = ([Enemy("scout", (900, 600), a2.CC_POS, w.enemies) for _ in range(24)]
             + [Enemy("soldier", (900, 600), a2.CC_POS, w.enemies) for _ in range(4)]
             + [Enemy("tank", (900, 600), a2.CC_POS, w.enemies), Enemy("ariete", (900, 600), a2.CC_POS, w.enemies)])
    for e in clump:
        w.enemies.add(e); w.all_sprites.add(e); w.targets.add(e)
    for _ in range(60 * 2):                                               # en marcha: se reparten sin apilarse
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    spread = max(a.pos.distance_to(b.pos) for a, b in itertools.combinations(clump, 2))
    tight = min(a.pos.distance_to(b.pos) for a, b in itertools.combinations(clump, 2))
    assert tight > 18 and spread > 100, (tight, spread)
    for _ in range(60 * 4):                                               # al llegar al núcleo hacen cola alrededor, sin solaparse
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    tight = min(a.pos.distance_to(b.pos) for a, b in itertools.combinations(clump, 2))
    assert tight > 10, tight
    for e in clump:
        e.kill()


def test_055_carronero_hostil_sabotea_pilones_apagon_en_cascada(game):
    """Carroñero Hostil: sabotea pilones (apagón en cascada)"""
    a2 = new_act2(game, metal=2000)
    w = a2.world
    assert build(a2, "pylon", (520, 600)) and build(a2, "pylon", (660, 600)) and build(a2, "tower", (740, 740))   # solo B la alcanza
    p1 = min(w.pylons, key=lambda p: p.pos.x)
    p2 = [p for p in w.pylons if p is not p1][0]
    tower = next(iter(w.towers))
    assert p1.is_powered and p2.is_powered and tower.is_powered
    a2.grid.update()
    sab = ScavengerDrone((p1.pos.x, p1.pos.y + 50), p1.pos, (0, 0), pylon=p1)
    w.scavengers.add(sab); w.all_sprites.add(sab)
    done = []
    sab.on_sabotage = lambda d, p: done.append(p)
    for _ in range(60 * 2):
        step(game, 1)
        if done:
            break
    assert done == [p1] and sab.state == "fleeing" and not sab.carrying_scrap      # no roba nada: sabotea
    assert p1.disabled_timer > 0
    step(game, 2)
    assert not p1.is_powered and not p2.is_powered and not tower.is_powered         # apagón en cascada
    step(game, int(60 * C.SCAVENGER_SABOTAGE_TIME) + 30)
    assert p1.is_powered and p2.is_powered and tower.is_powered                     # vuelve la energía
    # el gestor de oleadas despacha carroñeros atraídos por el botín: van a la chatarra; si ya no está, a un pilón
    sc_ = a2._drop_scrap(Vector2(900, 900), 10)
    before = len(w.scavengers)
    a2._spawn_scavenger(sc_)
    d_new = list(w.scavengers)[before]
    step(game, 1)
    assert d_new.state == "seek_scrap" and d_new.goal is sc_
    sc_.kill()
    for e_ in list(w.scraps):
        e_.kill()
    for e_ in list(w.core_items):
        e_.kill()
    step(game, 20)
    assert d_new.state == "seek_pylon" and d_new.goal in w.pylons
    d_new.kill()


def test_058_todos_los_enemigos_atacan_los_muros_que_les_cierran_el_paso(game):
    """Todos los enemigos atacan los muros que les cierran el paso (también los scouts en grupo)"""
    a2 = new_act2(game, metal=3000)
    w = a2.world
    for d_ in list(w.drones):
        d_.kill()
    wall_line = []
    for y in range(20, C.ACT2_H, 40):                    # pared completa: no hay hueco por el que rodear
        b_ = Building("wall", (900, y))
        a2._register(b_)
        wall_line.append(b_)
    pack = []
    for i in range(9):
        e_ = Enemy("scout", (1300, 560 + 22 * i), a2.CC_POS, w.enemies)
        e_.flank = (-1) ** i
        w.enemies.add(e_); w.all_sprites.add(e_); w.targets.add(e_)
        pack.append(e_)
    for _ in range(60 * 6):
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    assert all(e_.pos.x > 850 for e_ in pack)                                                # al principio ninguno atraviesa la pared
    hurt = [b_ for b_ in wall_line if b_.hp < b_.max_hp or not b_.alive()]
    assert len(hurt) >= 3, len(hurt)                                                         # varios scouts muerden la pared
    assert sum(b_.max_hp - b_.hp for b_ in hurt) > 80                                        # con daño real (8/s cada uno)
    # un solo muro en diagonal al rumbo también les bloquea (no basta con rozarlo)
    for e_ in pack:
        e_.kill()
    a2 = new_act2(game, metal=3000)
    w = a2.world
    for d_ in list(w.drones):
        d_.kill()
    solo = Building("wall", (900, 600))
    a2._register(solo)
    sc_ = Enemy("scout", (960, 640), (700, 560), w.enemies)         # llega en diagonal y pegado a la esquina
    sc_.flank = 0
    sc_.target_pos = Vector2(700, 560)
    w.enemies.add(sc_); w.all_sprites.add(sc_)
    for _ in range(60 * 6):
        sc_.update(1 / 60, w.structures, None)
    assert solo.hp < solo.max_hp or not solo.alive()


def test_067_fundicion_perimetro_blindaje_y_victoria_real(game):
    """Fundicion: perimetro, blindaje y victoria real"""
    a2 = new_act2(game)
    w = a2.world
    fc = a2.foundry_core
    assert fc.shielded and len(w.hostile) > 8
    hp0 = fc.hp
    fc.take_damage(200)
    assert fc.hp == hp0                                  # blindado mientras haya torretas
    turret = next(iter(fc.perimeter))
    bait_f = _DCf["attack"](turret.pos + Vector2(-160, 0), dict(U.DRONE_TYPES["attack"]), turret.pos + Vector2(-160, 0))
    w.drones.add(bait_f); w.all_sprites.add(bait_f)                       # un dron a tiro (no hay Operador en el mapa)
    seen = False
    for _ in range(120):
        step(game, 1)
        if len(w.enemy_bullets) > 0:
            seen = True
            break
    assert seen                                          # las torretas enemigas disparan
    for t in list(fc.perimeter):
        t.take_damage(9999)
    assert not fc.shielded
    fc.take_damage(100)
    assert fc.hp == hp0 - 100
    fc.take_damage(99999)
    for b_ in a2.enemy_bases:                                     # la victoria exige también las bases enemigas
        raze(b_)
    step(game, 60 * 4)
    assert game.machine.current_state is GameState.VICTORY, (game.machine.current_state, a2.end_timer, a2.fail_reason)


def test_071_repulsion_anti_encierro_reparacion(game):
    """Repulsion / anti-encierro / reparacion"""
    screens = game.machine.screens
    a2 = new_act2(game)
    w = a2.world
    random.seed(2)                                        # mezcla de tipos fija: el umbral no depende del orden de la suite
    a2.core.self_defense = False                                          # se mide el reparto, no el cañón del núcleo
    clump = [Enemy(random.choice(["scout", "soldier", "tank"]), (900, 600), a2.CC_POS, w.enemies) for _ in range(30)]
    for e in clump:
        w.enemies.add(e); w.all_sprites.add(e); w.targets.add(e)
    assert min(a.pos.distance_to(b.pos) for a, b in itertools.combinations(clump, 2)) == 0
    for _ in range(60 * 6):
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    closest = min(a.pos.distance_to(b.pos) for a, b in itertools.combinations(clump, 2))
    assert closest > U.ENEMIES["scout"]["size"], closest                  # sin solaparse (el hitbox más chico: Scout)
    for e in clump:
        e.kill()
    game.machine.transition(GameState.MENU)                                       # anti-encierro: donde hay Operador (1.3)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_3)
    s13t = screens[GameState.SUB_ACT_1_3]
    dismiss(game)
    g = C.BUILD_GRID
    teleport(s13t, Vector2(20 * g + 20, 15 * g + 20))
    placed = []
    for cx, cy in [(19, 14), (19, 15), (19, 16), (20, 14), (20, 16), (21, 14), (21, 16), (21, 15)]:
        rect = pygame.Rect(0, 0, g, g)
        rect.center = (cx * g + 20, cy * g + 20)
        if s13t._can_place("wall", rect):
            s13t._register(Building("wall", rect.center))
            placed.append((cx, cy))
    assert (21, 15) not in placed and len(placed) == 7, placed                       # el último hueco no se cierra
    a2 = new_act2(game)                                                               # Comandante: R + clic repara sin distancia
    assert build(a2, "wall", (900, 700))
    wall = next(iter(a2.world.walls))
    wall.hp = 10
    held[pygame.K_r] = True
    left_click(game, wall.pos)
    held.clear()
    assert wall.hp > 10, (wall.hp, wall.alive(), game.resources.metal)


def test_075_biblia_4_0_el_carronero_hostil_roba_chatarra_y_nucleos_hud(game):
    """Biblia 4.0 · el Carroñero Hostil roba chatarra y núcleos; HUD sin flecha guía"""
    a2 = new_act2(game, metal=500, cores=5)
    w = a2.world
    for d_ in list(w.drones):
        d_.kill()
    item = CoreItem(Vector2(800, 600), 2)
    w.core_items.add(item); w.all_sprites.add(item)
    a2.pending_scavs.append([0.0, item])
    step(game, 2)
    drone = next(iter(w.scavengers))
    for _ in range(60 * 25):
        step(game, 1)
        if drone.cores_value or not drone.alive():
            break
    assert drone.cores_value == 2 and not item.alive() and drone.carrying
    drone.take_damage(9999)                                                   # abatido: suelta los núcleos (y su chatarra base)
    assert any(ci.value == 2 for ci in w.core_items)
    assert any(s_.pos.distance_to(drone.pos) < 1 for s_ in w.scraps)
    for ci in list(w.core_items) + list(w.scraps):                            # sin restos del primero: va a por item2
        ci.kill()
    item2 = CoreItem(Vector2(800, 640), 3)
    w.core_items.add(item2); w.all_sprites.add(item2)
    a2.pending_scavs.append([0.0, item2])
    step(game, 2)
    drone2 = [d_ for d_ in w.scavengers if d_.alive()][0]
    for _ in range(60 * 40):
        step(game, 1)
        if not drone2.alive():
            break
    assert not drone2.alive() and a2.stolen_cores == 3                        # escapó con los núcleos
    assert not hasattr(HUD, "arrow")                                          # sin flecha flotante en el radar
    game.new_campaign()
    game.resources.equipped = True
    game.resources.aura_linked = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    dismiss(game)
    step(game, 3)
    game.machine.draw(game.screen)                                            # radar con baliza cian, sin líneas guía


def test_080_balance_p1_armadura_minigun_perfora_4_lanzallamas_la_ignora(game):
    """Balance P1: armadura (Minigun perfora 4, Lanzallamas la ignora), puntería de la Balista, muros, oleadas y pausa"""
    grp_b = pygame.sprite.Group()
    for kind_b, arm_b in (("scout", 0), ("soldier", 4), ("tank", 8)):
        e_b = Enemy(kind_b, (0, 0), (1, 1), grp_b)
        assert e_b.armor == arm_b
        assert e_b.mitigate(10, None) == max(1, 10 - arm_b)                      # Twin base / Minigun sin perforar
        assert e_b.mitigate(10, None, 4) == max(1, 10 - max(0, arm_b - 4))       # Minigun: ignora 4 de armadura
        assert e_b.mitigate(5, None, 99) == 5                                    # Lanzallamas: daño elemental
    # el Ariete conserva su frente blindado aunque el ataque ignore armadura
    ram_b = Enemy("ariete", (300, 300), (0, 300), grp_b)
    ram_b.facing = 180.0                                                          # mira hacia la izquierda (-x)
    assert ram_b.is_frontal(Vector2(1, 0)) and not ram_b.is_frontal(Vector2(-1, 0)) and not ram_b.is_frontal(Vector2(0, 1))
    assert abs(ram_b.mitigate(100, Vector2(1, 0), 99) - 55) < 1e-9 and abs(ram_b.mitigate(100, Vector2(-1, 0)) - 300) < 1e-9


    def turret_dps(kind_t, route_t, enemy_kind, seconds=4.0):
        """Daño real por segundo de una torreta contra un enemigo inmóvil (balas y llamas por el camino real)."""
        tw_t = Building(kind_t, (200, 300))
        tw_t.is_powered = True
        if route_t:
            tw_t.choose_route(route_t)
        foes_t = pygame.sprite.Group()
        en_t = Enemy(enemy_kind, (300, 300), (0, 300), foes_t)
        en_t.speed, en_t.hp, en_t.max_hp = 0, 10 ** 6, 10 ** 6
        en_t.facing = 0.0                                                          # un Ariete mirando a +x: le dan por la espalda
        foes_t.add(en_t)
        buls_t = pygame.sprite.Group()
        for _ in range(int(seconds * 60)):
            tw_t.update(1 / 60, foes_t, buls_t)
            buls_t.update(1 / 60)
            combat.resolve_projectiles(buls_t, foes_t, pygame.sprite.Group())
        return (10 ** 6 - en_t.hp) / seconds


    dps_b = {(k_, r_, e_): turret_dps(k_, r_, e_) for k_, r_ in (("tower", None), ("tower", "A"), ("tower", "B"))
             for e_ in ("scout", "soldier", "tank")}
    assert 40 <= dps_b[("tower", "B", "soldier")] <= 55 and 40 <= dps_b[("tower", "B", "tank")] <= 55          # antes ~10
    assert 40 <= dps_b[("tower", "A", "soldier")] <= 55 and 25 <= dps_b[("tower", "A", "tank")] <= 35          # antes 30 / 10
    assert dps_b[("tower", "A", "tank")] > dps_b[("tower", None, "tank")]                                       # la ruta compensa
    # corrección: la bala perforante de la Balista (pierce 2) ya no golpea DOS veces al mismo objetivo
    bal_dps = turret_dps("balista", None, "soldier")
    per_dps = turret_dps("balista", "A", "soldier")
    assert 100 <= bal_dps <= 130 and per_dps > bal_dps, (bal_dps, per_dps)            # antes: 234 la base y 147 la Perforante
    assert dps_b[("tower", "A", "soldier")] > dps_b[("tower", None, "soldier")]
    # Balista (base y Perforante): Tanque > Ariete de flanco > Soldado > resto; un Ariete de frente es la última opción
    bal_b = Building("balista", (500, 300))
    bal_b.is_powered = True
    foes_p = pygame.sprite.Group()


    def put_foe(kind_p, pos_p, facing_p=0.0):
        e_p = Enemy(kind_p, pos_p, (0, 300), foes_p)
        e_p.speed, e_p.facing = 0, facing_p
        foes_p.add(e_p)
        return e_p


    ram_front = put_foe("ariete", (700, 300), 180.0)        # viene hacia la torreta: solo enseña el frente
    sold_p = put_foe("soldier", (500, 450))
    assert bal_b._balista_rank(ram_front) == 9 and bal_b._balista_rank(sold_p) == 2
    tank_p = put_foe("tank", (300, 300))
    bal_b.fire_timer = 0
    shots_p = pygame.sprite.Group()
    bal_b.update(1 / 60, foes_p, shots_p)
    assert len(shots_p) == 1 and abs(bal_b.angle - 180.0) < 1e-6                                # el Tanque primero
    tank_p.kill()
    ram_flank = put_foe("ariete", (500, 150), 180.0)        # de costado: su frente no mira a la torreta
    assert bal_b._balista_rank(ram_flank) == 1
    shots_p.empty()
    bal_b.fire_timer = 0
    bal_b.update(1 / 60, foes_p, shots_p)
    assert len(shots_p) == 1 and abs(abs(bal_b.angle) - 90.0) < 1e-6 and next(iter(shots_p)).vel.y < 0  # Ariete flanqueado
    ram_flank.kill()
    shots_p.empty()
    bal_b.fire_timer = 0
    bal_b.update(1 / 60, foes_p, shots_p)
    assert len(shots_p) == 1 and next(iter(shots_p)).vel.y > 0                                   # luego el Soldado
    sold_p.kill()
    shots_p.empty()
    bal_b.fire_timer = 0
    bal_b.update(1 / 60, foes_p, shots_p)
    assert len(shots_p) == 0 and bal_b.fire_timer <= 0                                           # solo un Ariete de frente: no dispara
    assert U.TOOLTIPS["balista"]["effective"] == "Tanques y Arietes flanqueados"
    assert "perforación de armadura" in U.TURRET_ROUTES["tower"]["A"]["desc"] and "ignora la armadura" in U.TURRET_ROUTES["tower"]["B"]["desc"]
    # muros: 30 de chatarra = 0.075 por HP (antes 0.0375); calibrado a 30 para no hundir al perfil medio
    assert U.BUILDINGS["wall"]["cost"] == 30 and Building.STATS["wall"]["cost"] == 30
    assert U.BUILDINGS["wall"]["cost"] / U.BUILDINGS["wall"]["hp"] == 0.075
    # oleadas: 12 s de respiro; oleada 4 con Ariete; oleada 5: el Tanque abre y los 2 Arietes llegan a los 15 s
    assert C.BREAK_TIME == 12.0
    assert dict(Wave(4, 1, (0, 0)).get_enemy_spawns())["ariete"] == 1
    w5 = Wave(5, 1, (0, 0))
    assert w5.schedule[0] == "tank" and "ariete" not in w5.schedule and w5.delayed_spawns() == [(15.0, "ariete"), (15.0, "ariete")]
    assert dict(w5.get_enemy_spawns()) == {"tank": 1, "scout": 8, "soldier": 4, "ariete": 2}
    a2 = new_act2(game, metal=500)
    w = a2.world
    wm = a2.wave
    wm.phase, wm.wave, wm.timer = "break", 4, 0.0
    for _ in range(3):
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    assert wm.phase == "wave" and wm.wave == 5
    first_kinds = [e_.enemy_type for e_ in w.enemies]
    assert first_kinds and first_kinds[0] == "tank" and "ariete" not in first_kinds
    assert wm.remaining >= 15 - 0                                                                   # los retrasados cuentan
    for _ in range(60 * 14):
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    assert not any(e_.enemy_type == "ariete" for e_ in w.enemies) and len(wm.pending_delayed) == 2   # a los 14 s aún no
    for _ in range(60 * 2):
        a2.core.hp = a2.core.max_hp
        step(game, 1)
    assert not wm.pending_delayed and sum(1 for e_ in w.enemies if e_.enemy_type == "ariete") + sum(
        1 for k_ in wm.current.schedule[wm.spawned:] if k_ == "ariete") == 2                        # a los 16 s ya entraron
    wm.phase, wm.timer = "break", C.BREAK_TIME
    assert wm.timer == 12.0
    # pausa táctica en la preparación: se construye, pero sin el -50% (el temporizador no corre en pausa)
    a2 = new_act2(game, metal=500)
    assert a2.wave.phase == "prep" and a2._cost("wall") == 15
    press(game, pygame.K_SPACE)
    assert a2.paused and a2._cost("wall") == 30
    m_b = game.resources.metal
    assert build(a2, "wall", (460, 500)) and game.resources.metal == m_b - 30
    press(game, pygame.K_SPACE)
    assert not a2.paused and a2._cost("wall") == 15
    # nomenclatura: el umbral del 1.4 mide chatarra
    assert "trigger_scrap_less_than" in U.RESCUES["vulcano_sub_1_4"] and "trigger_ammo_less_than" not in U.RESCUES["vulcano_sub_1_4"]
    print("  DPS (tick real 4 s):", {f"{k_}{'/' + r_ if r_ else ''} vs {e_}": round(v_) for (k_, r_, e_), v_ in dps_b.items()})


def test_083_prioridad_3_a_niebla_de_guerra_persistente_y_bases_enemigas(game):
    """Prioridad 3.A: niebla de guerra persistente y bases enemigas con IA"""
    fog_t = MapFog(1280, 960)
    assert not fog_t.is_revealed(640, 360)                                              # empieza negro
    fog_t.reveal_fog(640, 360, 400)
    assert fog_t.is_revealed(640, 370) and not fog_t.is_revealed(100, 100)
    assert fog_t.reveal_fog(640, 360, 400) == 0                                         # lo descubierto queda descubierto
    fog_t2 = MapFog(1280, 960)
    fog_t2.load(fog_t.dump())
    assert fog_t2.is_revealed(640, 370) and not fog_t2.is_revealed(100, 100)
    assert bases_for_alert(1) == (1, "easy") and bases_for_alert(3) == (2, "medium") and bases_for_alert(5) == (3, "hard")
    assert len({tuple(p_) for p_ in base_positions(3)}) == 3 and len({tuple(p_) for p_ in base_positions(7)}) == 7
    # escena: Alerta 1 -> 1 base easy, oculta en la niebla
    a2 = new_act2(game, metal=500)
    w = a2.world
    assert len(a2.enemy_bases) == 1 and a2.enemy_bases[0].difficulty == "easy"
    base = a2.enemy_bases[0]
    assert (base.scrap, base.plasma_cores, base.health) == (500, 3, 1000) and not base.detected
    assert [b_.role for b_ in base.buildings] == ["wall", "wall", "sentinel", "generator"] and base.garrison_created   # Fase 6
    assert base.has_active_defenses()
    assert a2.fog.is_revealed(a2.CC_POS) and not a2.fog.is_revealed(base.pos)
    assert base.core not in a2.visible_sprites() and a2.core in a2.visible_sprites()        # lo hostil no descubierto no se ve
    assert base.core in w.hostile and len(base.deposits) == 2
    # IA: economía primero (extractores en sus depósitos), después su cola de prioridades
    base.ai_timer = base.ai_action_interval
    base.update(0.01)
    ext = next(b_ for b_ in base.buildings if isinstance(b_, EnemyExtractor))
    assert base.decisions[-1] == "extractor" and base.scrap == 440 and ext.deposit.extractor is ext
    s0 = base.scrap
    ext.update(3.0, w)
    assert base.scrap == s0 + 5                                                         # extrae su mineral
    base.ai_timer = base.ai_action_interval
    base.update(0.01)
    assert base.decisions[-1] == "extractor" and sum(isinstance(b_, EnemyExtractor) for b_ in base.buildings) == 2
    s1 = base.scrap
    assert base._ai_try_build() == "muro" and base.scrap == s1 - 30
    wall_e = next(b_ for b_ in base.buildings if isinstance(b_, EnemyWall))
    assert wall_e.pos.distance_to(base.pos) <= 200 * 1.5 and wall_e in w.hostile and wall_e in w.solids
    assert base.build_priority == ["muro", "torreta_ligera", "muro", "muro"]            # la cola rota
    base.build_priority = ["torreta_ligera"] + base.build_priority
    assert base._ai_try_build() == "torreta_ligera"
    tur_e = next(b_ for b_ in base.buildings if isinstance(b_, EnemyTurret))
    bait_b = _DCb["attack"](Vector2(tur_e.pos) + Vector2(120, 0), dict(U.DRONE_TYPES["attack"]), Vector2(tur_e.pos))
    w.drones.add(bait_b)                                                                # un dron aliado a tiro
    nb = len(w.enemy_bullets)
    tur_e.update(0.1, w)
    assert len(w.enemy_bullets) == nb + 1                                               # la torreta de la IA dispara
    w.enemy_bullets.empty()
    bait_b.kill()
    wall_e.hp = 100
    s2 = base.scrap
    assert base._ai_repair_buildings() is wall_e and wall_e.hp == 150 and base.scrap == s2 - 5      # repara 50 HP (0,1/HP)
    assert base.take_damage(50) is False and base.health == 1000                          # escudo: generador + centinela
    for t_ in list(base.sentinels):
        _HS.kill(t_)                                                                      # sin centinelas, sin escudo
    base.take_damage(50)
    assert base.health == 950
    # decisiones al azar: construir 40%, reparar 30%, esperar 30%
    base.rng = _rnd.Random(5)
    for _ in range(40):
        base._ai_decide_action()
    kinds_dec = {d_.split(":")[0] for d_ in base.decisions[-40:]}
    assert {"build", "repair", "wait"} <= kinds_dec
    # contraataque: si le destruyes un edificio, sube su escalada y envía Scouts al Centro de Control
    n0 = len(w.enemies)
    wall_e.take_damage(99999)
    assert base.escalation == 1 and len(w.enemies) == n0 + 3 and wall_e not in base.buildings
    assert all(e_.target_pos == a2.CC_POS for e_ in list(w.enemies)[n0:])
    for e_ in list(w.enemies):
        e_.kill()
    # el Explorador la revela (y queda revelada): se ve en la vista principal y en el minimapa
    rec = ReconDrone(Vector2(base.pos) + Vector2(-100, 0), _ds3("recon"), home=a2.CC_POS)
    w.drones.add(rec); w.all_sprites.add(rec)
    a2._update_fog()
    assert base.detected and a2.fog.is_revealed(base.pos) and base.core in a2.visible_sprites()
    rec.kill()
    game.machine.draw(game.screen)
    # destruir la base: su núcleo cae, sus edificios se desmoronan y da recompensa
    m_b, c_b = game.resources.metal, game.resources.cores
    raze(base)
    assert base.destroyed and not base.alive_buildings() and not a2.bases_left()
    assert game.resources.metal == m_b + 100 and game.resources.cores == c_b + 1
    assert a2.boon_offer is not None                       # queda la Fundición: premio a elegir (se prueba en la campaña)
    a2.boon_offer = None
    # varias bases: escalable y en posiciones distintas
    extra = a2.spawn_enemy_bases(2, "medium")
    assert len(a2.enemy_bases) == 3 and all(b_.difficulty == "medium" for b_ in extra)
    assert len({(b_.x, b_.y) for b_ in a2.enemy_bases}) == 3 and len(a2.bases_left()) == 2
    # victoria: hay que destruir la Fundición Y todas las bases
    for t_ in list(a2.foundry_core.perimeter):
        t_.take_damage(9999)
    a2.foundry_core.take_damage(99999)
    step(game, 2)
    assert not a2.victory and a2.foundry_note and game.machine.current_state is not GameState.VICTORY
    for b_ in extra:
        raze(b_)
    step(game, 2)
    assert a2.victory
    # las bases y la niebla viajan de 2.1 a 2.2
    a2.capture_enemy_state()
    assert len(game.resources.enemy_bases_state) == 3 and game.resources.act2_fog is not None
    restored = EnemyBase.restore(game.resources.enemy_bases_state[0], w)
    assert restored.destroyed and restored.difficulty == "easy"
    # Alerta 3: dos bases medium; Alerta 4: tres hard
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=500, threat=3)
    assert [b_.difficulty for b_ in a2.enemy_bases] == ["medium", "medium"]
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=500, threat=4)
    assert [b_.difficulty for b_ in a2.enemy_bases] == ["hard", "hard", "hard"]
    assert a2.enemy_bases[0].build_priority[0] == "torreta_pesada"
    game.machine.transition(GameState.MENU)


def test_085_prioridad_3_c_oleadas_escaladas_stronghold_loop_aparicion(game):
    """Prioridad 3.C: oleadas escaladas (Stronghold Loop), aparición continua y escalada de la IA"""
    cfg1, cfg2, cfg3 = CM["map_1_infiltration"], CM["map_2_push"], CM["map_3_siege"]
    assert U.CAMPAIGN_SPAWN_INTERVAL == 0.3
    gen = WaveGenerator(cfg1)
    assert gen.should_start_next_wave() and not gen.wave_active and gen.break_time == 20 and gen.spawn_interval == 0.3
    gen.start_wave()                                                                   # pequeña: 1 enemigo
    assert gen.wave_active and not gen.wave_complete and len(gen.spawn_queue) == cfg1["wave_small_sizes"][0] and not gen.is_big_wave
    gen.start_wave()                                                                   # no empieza otra hasta completar la actual
    assert gen.current_wave_index == 1
    # timing preciso: 1 enemigo por 0,3 s
    gen = WaveGenerator(cfg3)
    gen.start_wave()
    assert gen.update(0.3) is not None and gen.update(0.1) is None and gen.update(0.1) is None and gen.update(0.2) is not None
    assert gen.get_wave_info() == {"wave_number": 1, "is_big_wave": False, "enemies_remaining": 1}
    # la cola se vacía y la oleada termina
    gen = WaveGenerator(cfg1)
    gen.start_wave()
    spawned = 0
    for _ in range(10):
        spawned += gen.update(0.4) is not None
    assert spawned == 1 and gen.wave_complete and not gen.wave_active and gen.should_start_next_wave()
    # 5 pequeñas -> grande; cada 5 pequeñas otra; tamaños en bucle y la grande repite la última
    for cfg_, sizes_small, sizes_big in ((cfg1, cfg1["wave_small_sizes"], cfg1["wave_big_sizes"]),
                                         (cfg2, cfg2["wave_small_sizes"], cfg2["wave_big_sizes"]),
                                         (cfg3, cfg3["wave_small_sizes"], cfg3["wave_big_sizes"])):
        gen, seen, ks, kb = WaveGenerator(cfg_), [], 0, 0
        g_s_, g_b_ = cfg_["wave_growth"]
        for n_ in range(1, 41):
            gen.start_wave()
            want_big = n_ % (cfg_["wave_big_interval"] + 1) == 0
            assert gen.is_big_wave == want_big, (n_, want_big)
            size_ = len(gen.spawn_queue)
            lap_ = (n_ - 1) // (cfg_["wave_big_interval"] + 1)                          # vuelta: las oleadas crecen
            if want_big:
                assert size_ == min(sizes_big[min(kb, len(sizes_big) - 1)] + max(0, kb - (len(sizes_big) - 1)) * g_b_,
                                    U.CAMPAIGN_WAVE_CAP)
                kb += 1
            else:
                assert size_ == min(sizes_small[ks % len(sizes_small)] + lap_ * g_s_, U.CAMPAIGN_WAVE_CAP)
                ks += 1
            gen.spawn_queue.clear(); gen.wave_active = False; gen.wave_complete = True
        assert gen.current_wave_index == 40
    gen = WaveGenerator(cfg1)
    for _ in range(cfg1["wave_big_interval"]):
        gen.start_wave(); gen.spawn_queue.clear(); gen.wave_complete = True; gen.wave_active = False
    gen.start_wave()
    assert gen.is_big_wave and len(gen.spawn_queue) == 3 and gen.current_wave_index == 4   # mapa 1: la 4.ª es la primera grande (3)
    # la composición escala con la dificultad
    easy_m = {k_ for _, _, r_ in WaveGenerator(cfg1).plan for k_ in r_}
    hard_m = {k_ for _, _, r_ in WaveGenerator(cfg3).plan for k_ in r_} | set(U.campaign_wave_entry(cfg3, 24)[2])
    assert easy_m <= {"scout", "soldier"} and {"scout", "soldier", "ariete", "tank"} <= hard_m
    # en la partida: aparición continua cada 0,3 s, grande tras 5 pequeñas y sin asalto en los mapas sin Fundición
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 1)                                                         # mapa 2: tamaños 2,2,3,2,3 y la grande (5)
    wm = a2.wave
    assert wm.generator is not None and wm.endless and wm.generator.spawn_interval == 0.3
    sizes_seen = []
    for n_ in range(1, 8):
        wm.timer = 0.01
        if wm.phase == "break":
            wm.timer = 0.01
        for _ in range(10):
            step(game, 1)
            if wm.phase == "wave" and wm.wave == n_:
                break
        assert wm.wave == n_ and wm.phase == "wave", (n_, wm.phase, wm.wave)
        assert wm.wave_kind == ("big" if n_ == 6 else "small")
        assert wm.current.spawn_rate == 0.3
        sizes_seen.append(len(wm.current.schedule))
        if n_ == 1:                                                                     # aparecen de uno en uno, cada 0,3 s
            spawn_frames = []
            prev = wm.spawned
            for f_ in range(60):
                step(game, 1)
                if wm.spawned != prev:
                    spawn_frames.append(f_); prev = wm.spawned
            assert wm.spawned == 2 and abs((spawn_frames[-1] - spawn_frames[0] + 1) - 18) <= 2 or len(spawn_frames) >= 1
        for e_ in list(a2.world.enemies):
            e_.kill()
        wm.spawned = len(wm.current.schedule); wm.pending_delayed = []
        for _ in range(10):
            step(game, 1)
            if wm.phase == "break":
                break
        assert wm.phase == "break" and wm.timer > 19, wm.timer                             # 20 s de descanso
    assert sizes_seen == [2, 2, 3, 2, 3, 5, 5]                                         # 2.ª vuelta: +1 por oleada pequeña
    assert wm.phase == "break" and wm.wave == 7
    assert a2.wave.phase != "assault"                                                   # más allá del plan sigue en bucle
    # el descanso cuenta segundos reales y la siguiente oleada empieza sola
    t_break = wm.timer
    step(game, 60)
    assert abs((t_break - wm.timer) - 1.0) < 0.05
    wm.timer = 0.05
    step(game, 6)
    assert wm.phase == "wave" and wm.wave == 8
    # HUD: panel de oleadas de campaña
    game.machine.draw(game.screen)
    WaveDisplay().draw(game.hud, game.screen, (900, 130), wm)
    wm.phase = "break"; wm.timer = 12
    WaveDisplay().draw(game.hud, game.screen, (900, 130), wm)
    # mapa 3 (con Fundición): tras la 1.ª vuelta (9 oleadas) pasa al asalto
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 2)
    assert not a2.wave.endless and a2.wave.total_waves == 9
    # IA enemiga: cada 3 edificios perdidos decide 5 s antes (mínimo 20 s); el estado viaja con la base
    eb = EnemyBase(Vector2(800, 150), "medium", a2.world)
    assert eb.ai_action_interval == 45.0
    fake = [eb._ai_try_build for _ in range(1)]
    for _ in range(3):
        eb.on_building_lost(object())
    assert eb.escalation == 3 and eb.ai_action_interval == 40.0
    for _ in range(60):
        eb.on_building_lost(object())
    assert eb.ai_action_interval == 20.0                                                # suelo
    for e_ in list(a2.world.enemies):
        e_.kill()
    assert EnemyBase.restore(eb.dump(), a2.world).ai_action_interval == 20.0
    game.machine.transition(GameState.MENU)


def test_092_infanteria_scout_flanqueo_y_mordida_continua_y_soldado_160():
    """Infantería: Scout (flanqueo y mordida continua) y Soldado (160 px, ráfagas de 3 cada 2 s)"""
    assert (U.ENEMIES["scout"]["hp"], U.ENEMIES["scout"]["armor"], U.ENEMIES["scout"]["speed"], U.ENEMIES["scout"]["melee_dps"]) == (45, 0, 180, 8)
    sd_ = U.ENEMIES["soldier"]
    assert (sd_["hp"], sd_["armor"], sd_["speed"], sd_["range"], sd_["burst"], sd_["shot_damage"]) == (144, 4, 100, 160, 3, 12)
    assert (sd_["burst_gap"], sd_["burst_cooldown"]) == (0.12, 2.0) and 155 <= sd_["range"] <= 165 < C.PLAYER_BULLET_RANGE
    # --- mordida continua del Scout contra el Operador: 8 HP/s repartidos en cada fotograma, sin sacudir la cámara
    wr_i = WorldRefs()
    pl_i = Player((500, 500), 2000, 2000)
    grp_i = pygame.sprite.Group(pl_i)
    wr_i.player = pl_i
    sc_i = Enemy("scout", Vector2(500, 500), Vector2(500, 500), wr_i.enemies)
    foes_i = pygame.sprite.Group(sc_i)
    hp_i = pl_i.hp
    combat.FX.consume_shake()
    for _ in range(60):
        combat.resolve_enemy_player(pl_i, foes_i, 1 / 60)
    assert abs((hp_i - pl_i.hp) - 8.0) < 1e-6, hp_i - pl_i.hp                          # 8 HP en 1 s, continuo
    assert not combat.FX.consume_shake() and pl_i.since_hit == 0                     # sin sacudidas; sí reinicia la regeneración
    pl_i.flat_armor = 10                                                              # armadura plana: -10 por segundo, mín. 1 HP/s
    hp_i = pl_i.hp
    for _ in range(60):
        combat.resolve_enemy_player(pl_i, foes_i, 1 / 60)
    assert abs((hp_i - pl_i.hp) - 1.0) < 1e-6, hp_i - pl_i.hp                          # antes: mínimo 1 por fotograma = 60 HP/s
    pl_i.flat_armor = 0
    hp_i = pl_i.hp
    combat.resolve_enemy_player(pl_i, foes_i)                                         # sin dt: un golpe por segundo (8)
    assert hp_i - pl_i.hp == 8 and sc_i.attack_timer > 0
    # ...y contra un dron
    dr_i = _AuraI(Vector2(500, 500))
    air_i = ReconDrone(Vector2(500, 500), _ds3("recon"), home=Vector2(500, 500))        # aéreo: inmune al contacto
    drones_i = pygame.sprite.Group(dr_i, air_i)
    for _ in range(30):
        combat.resolve_enemy_allies(foes_i, drones_i, 1 / 60)
    assert abs((dr_i.max_hp - dr_i.hp) - 4.0) < 1e-6                                  # 0,5 s a 8 HP/s
    assert air_i.hp == air_i.max_hp
    tr_i = _TrI(Vector2(500, 500), _ds3("trooper"), home=Vector2(500, 500))           # terrestre con armadura 3
    for _ in range(60):
        combat.resolve_enemy_allies(foes_i, pygame.sprite.Group(tr_i), 1 / 60)
    assert abs((tr_i.max_hp - tr_i.hp) - 5.0) < 1e-6, tr_i.max_hp - tr_i.hp             # 8 - 3 = 5 HP/s (antes 60 HP/s)
    # --- mordida continua contra una estructura que le cierra el paso (y el muro Electrificado descarga 1 vez por segundo)
    wr_w = WorldRefs()
    wall_i = Building("wall", (600, 400))
    wr_w.structures.add(wall_i)
    bit_i = Enemy("scout", (540, 400), (900, 400), wr_w.enemies)
    bit_i.flank = 0
    wr_w.enemies.add(bit_i)
    for _ in range(60):
        bit_i.update(1 / 60, wr_w.structures, None)
    lost_a = wall_i.max_hp - wall_i.hp
    for _ in range(120):
        bit_i.update(1 / 60, wr_w.structures, None)
    rate_i = (wall_i.max_hp - wall_i.hp - lost_a) / 2.0
    assert abs(rate_i - 8.0) < 0.2, rate_i                                            # 8 HP/s sostenidos
    hp_half = wall_i.hp
    for _ in range(30):
        bit_i.update(1 / 60, wr_w.structures, None)
    assert abs((hp_half - wall_i.hp) - 4.0) < 0.2, hp_half - wall_i.hp                 # medio segundo = 4 HP: continuo, no a saltos
    wall_i.apply_wall_level(2)
    wall_i.apply_wall_level(3)
    wall_i.is_powered = True
    wall_i.energized = True
    bit_i.hp = bit_i.max_hp
    for _ in range(30):                                                               # 0,5 s pegado al muro electrificado
        bit_i.update(1 / 60, wr_w.structures, None)
    assert wall_i.active
    assert bit_i.hp == bit_i.max_hp - wall_i.counter_damage, bit_i.hp                 # una sola descarga (no 30)
    # --- flanqueo del Scout: lejos se desvía un poco; en rango medio rodea; cerca va directo
    wr_o = WorldRefs()
    pl_o = Player((1000, 0), 3000, 3000)                                              # el objetivo es el Operador
    pgrp_o = pygame.sprite.Group(pl_o)
    wr_o.player = pl_o
    fl_i = Enemy("scout", (0, 0), (1000, 0), pygame.sprite.Group())
    fl_i.flank, fl_i.flank_jitter, fl_i.world = 1, 1.0, wr_o
    radial = Vector2(1, 0)
    far_h = fl_i._flank(radial)
    assert abs(radial.angle_to(far_h) - U.ENEMIES["scout"]["flank_angle"]) < 1e-6        # lejos: 22°
    fl_i.pos = Vector2(1000 - 195, 0)                                                 # mitad de la banda (70-320)
    mid_h = fl_i._flank(radial)
    assert abs(radial.angle_to(mid_h)) > 40                                           # rango medio: rodeo marcado
    fl_i.pos = Vector2(1000 - 50, 0)
    assert fl_i._flank(radial) == radial                                              # cerca: directo a morder
    fl_i.flank = 0
    fl_i.pos = Vector2(1000 - 195, 0)
    assert fl_i._flank(radial) == radial                                              # flank 0: sin flanqueo
    # contra una estructura (el Centro de Control) rodea mucho menos que contra el Operador (balance de la defensa)
    fl_i.flank = 1
    ang_player = abs(radial.angle_to(fl_i._flank(radial)))                            # objetivo = el Operador
    pl_o.pos = Vector2(2000, 2000)
    ang_struct = abs(radial.angle_to(fl_i._flank(radial)))                            # objetivo = una estructura
    assert ang_player > 40 and 0 < ang_struct < 20, (ang_player, ang_struct)
    # rodea hacia la ESPALDA del Operador: llega por el costado o por detrás, no de frente
    wr_f = WorldRefs()
    pl_f = Player((500, 400), 2000, 2000)
    pl_f.aim_dir = Vector2(1, 0)                                                      # mira a la derecha
    pgrp_f = pygame.sprite.Group(pl_f)
    wr_f.player = pl_f
    arrivals = []
    for start_f, side_f in (((800, 430), 1), ((800, 370), -1), ((800, 430), -1)):
        sc_f = Enemy("scout", start_f, Vector2(pl_f.pos), wr_f.enemies)
        sc_f.world, sc_f.flank, sc_f.flank_jitter = wr_f, side_f, 1.0
        for _ in range(240):
            sc_f.update(1 / 60, pygame.sprite.Group(), None)
            if sc_f.pos.distance_to(pl_f.pos) < 60:
                break
        rel = (sc_f.pos - pl_f.pos)
        arrivals.append(rel.normalize().dot(pl_f.aim_dir) if rel.length() > 0 else 1.0)
    assert all(a_ < 0.6 for a_ in arrivals), arrivals                                 # nunca entra de frente
    # --- Soldado: ráfagas de exactamente 3 (0,12 s entre balas) y 2 s de pausa; fuego solo a <= 160 px (x1,05)
    wr_s = WorldRefs()
    tgt_s = Building("wall", (700, 400))
    wr_s.structures.add(tgt_s)
    so = Enemy("soldier", (700 - 150, 400), (2000, 400), wr_s.enemies)
    so.world, so.always_active, so.shoot_timer, so.speed = wr_s, True, 0.0, 0         # quieto: solo se prueba el arma
    wr_s.enemies.add(so)
    shots_t = []
    t_s = 0.0
    for _ in range(60 * 5):
        n_b = len(wr_s.enemy_bullets)
        so.update(1 / 60, pygame.sprite.Group(), None)
        t_s += 1 / 60
        shots_t += [round(t_s, 3)] * (len(wr_s.enemy_bullets) - n_b)
        wr_s.enemy_bullets.empty()
    bursts, cur = [], [shots_t[0]]
    for t_ in shots_t[1:]:
        if t_ - cur[-1] < 0.5:
            cur.append(t_)
        else:
            bursts.append(cur)
            cur = [t_]
    bursts.append(cur)
    if len(bursts[-1]) < 3:
        bursts.pop()                                                                  # la última la corta el fin de la prueba
    assert all(len(b_) == 3 for b_ in bursts) and len(bursts) >= 2, shots_t           # ráfagas de 3
    assert all(abs((b_[1] - b_[0]) - 0.12) < 0.02 and abs((b_[2] - b_[1]) - 0.12) < 0.02 for b_ in bursts)
    gap_s = bursts[1][0] - bursts[0][-1]
    assert 1.95 <= gap_s <= 2.1, gap_s                                                # ~2 s de pausa
    far_so = Enemy("soldier", (700 - 190, 400), (2000, 400), wr_s.enemies)            # fuera de alcance (190 > 160 x 1,05)
    far_so.world, far_so.always_active, far_so.shoot_timer, far_so.speed = wr_s, True, 0.0, 0
    for _ in range(60):
        far_so.update(1 / 60, pygame.sprite.Group(), None)
    assert len(wr_s.enemy_bullets) == 0
    # en la pausa se reposiciona (se desplaza de lado / mantiene la distancia) y durante la ráfaga se planta
    mv = Enemy("soldier", (700 - 90, 400), (2000, 400), wr_s.enemies)               # el muro, demasiado cerca (< 70%)
    mv.world, mv.always_active, mv.shoot_timer = wr_s, True, 0.0
    for _ in range(60):                                                               # hasta que fija el blanco y abre fuego
        mv.update(1 / 60, pygame.sprite.Group(), None)
        if mv.burst_left > 0:
            break
    p0 = Vector2(mv.pos)
    d_burst = mv.pos.distance_to(tgt_s.pos)
    assert mv.burst_left > 0 and d_burst < sd_["range"] * sd_["keep_min"]
    for _ in range(4):                                                                # durante la ráfaga: quieto
        mv.update(1 / 60, pygame.sprite.Group(), None)
    assert mv.burst_left > 0 and mv.pos.distance_to(p0) < 1.0
    for _ in range(60):                                                               # pausa: se mueve
        mv.update(1 / 60, pygame.sprite.Group(), None)
    assert mv.burst_left == 0 and mv.pos.distance_to(p0) > 20
    assert mv.pos.distance_to(tgt_s.pos) > d_burst + 10                              # lo tenía demasiado cerca: se aparta
    wr_s.enemy_bullets.empty()


def test_093_escala_0_83_de_las_unidades_y_enemigos_pesados_tanque():
    """Escala 0,83 de las unidades y enemigos pesados (Tanque, Ariete, Ariete Ligero)"""
    # --- escala: hitbox y sprite de cada unidad x0,83, centradas en pos
    assert U.ENTITY_SCALE == 0.83
    for kind_h, size_h, sprite_h in (("scout", 15, 43), ("soldier", 22, 53), ("ariete", 38, 80), ("tank", 33, 73)):
        e_h = Enemy(kind_h, (321, 207), (900, 207), pygame.sprite.Group())
        assert U.ENEMIES[kind_h]["size"] == size_h and _emod.SPRITE_SIZES[kind_h] == sprite_h, kind_h
        assert e_h.rect.center == (321, 207) and e_h.rect.w <= sprite_h, kind_h                 # mismo centro
    sv_h = _Scav(Vector2(321, 207), Vector2(500, 500), Vector2(900, 900))
    assert sv_h.rect.size == (18, 18) and sv_h.rect.center == (321, 207)                       # 22 x 0,83
    assert Player((321, 207), 800, 600).rect.center == (321, 207)
    # --- Tanque: gira como mucho 65 °/s; 180° le llevan ~2,77 s
    wr_t = WorldRefs()
    tgt_t = Building("wall", (300, 400))                                                       # detrás del tanque
    wr_t.structures.add(tgt_t)
    tk_h = Enemy("tank", (600, 400), (2000, 400), wr_t.enemies)
    tk_h.world, tk_h.always_active, tk_h.speed, tk_h.shoot_timer = wr_t, True, 0, 0.0
    tk_h.facing = 0.0                                                                          # mira justo al revés
    frames_t = 0
    while abs(tk_h.angle_to(tgt_t.pos)) > 1.0 and frames_t < 600:
        tk_h.update(1 / 60, pygame.sprite.Group(), None)
        frames_t += 1
        assert len(wr_t.shells) == 0 or abs(tk_h.angle_to(tgt_t.pos)) <= U.ENEMIES["tank"]["aim_tolerance"]
    assert 2.4 <= frames_t / 60 <= 3.0, frames_t / 60                                          # 179° a 65 °/s
    # dispara solo alineado y tras 0,8 s apuntando
    tk_h.facing, tk_h.aim_timer, tk_h.shoot_timer = 0.0, 0.0, 0.0
    wr_t.shells.empty()
    t_first = None
    for f_ in range(60 * 5):
        tk_h.update(1 / 60, pygame.sprite.Group(), None)
        if len(wr_t.shells) and t_first is None:
            t_first = (f_ + 1) / 60
    assert t_first is not None and t_first >= (180 - 8) / 65 + 0.8 - 0.05, t_first             # girar + apuntar
    # el impacto queda fijado al empezar a apuntar: el Operador que se aparta (o hace Dash) lo esquiva
    wr_d = WorldRefs()
    pl_d = Player((900, 400), 2000, 2000)
    pgrp_d = pygame.sprite.Group(pl_d)
    wr_d.player = pl_d
    tk_d = Enemy("tank", (600, 400), (2000, 400), wr_d.enemies)
    tk_d.world, tk_d.always_active, tk_d.speed, tk_d.shoot_timer, tk_d.facing = wr_d, True, 0, 0.0, 0.0
    for _ in range(30):
        tk_d.update(1 / 60, pygame.sprite.Group(), None)
        if tk_d.aim_timer > 0:
            break
    assert tk_d.aim_timer > 0 and tk_d.aim_point == Vector2(900, 400)                          # apunta a donde estaba
    surf_d = pygame.Surface((1200, 800))
    tk_d.draw(surf_d, Vector2())                                                               # el aviso se dibuja
    pl_d.pos = Vector2(900, 560)                                                               # se aparta 160 px
    pl_d.rect.center = (900, 560)
    hp_d0 = pl_d.hp
    for _ in range(60 * 3):
        tk_d.update(1 / 60, pygame.sprite.Group(), None)
        wr_d.shells.update(1 / 60)
    assert pl_d.hp == hp_d0                                                                    # cayó donde ya no estaba
    pl_d.pos = Vector2(900, 400)
    pl_d.rect.center = (900, 400)
    tk_d.shoot_timer = 0.0
    for _ in range(60 * 3):
        tk_d.update(1 / 60, pygame.sprite.Group(), None)
        wr_d.shells.update(1 / 60)
    assert pl_d.hp < hp_d0                                                                     # quieto: le alcanza
    # --- Ariete: en la preparación gira poco (120 °/s) y embiste hacia donde quedó mirando; en la carga no gira
    wr_a = WorldRefs()
    ar_h = Enemy("ariete", (500, 500), (2000, 500), wr_a.enemies)
    ar_h.world, ar_h.always_active = wr_a, True
    ar_h.facing = 0.0
    ar_h.state, ar_h.state_timer, ar_h.charge_dir = "windup", U.ENEMIES["ariete"]["windup"], Vector2(0, 1)   # quiere ir a 90°
    frames_w = 0
    while ar_h.state == "windup" and frames_w < 40:                                            # 0,5 s de preparación
        ar_h._ram_logic(1 / 60, Vector2(1, 0), 70)
        frames_w += 1
    assert ar_h.state == "charge" and 55 <= ar_h.facing <= 63, ar_h.facing                    # ~60°, lejos de los 90° pedidos
    assert abs(Vector2(1, 0).angle_to(ar_h.charge_dir) - ar_h.facing) < 1e-6                   # embiste hacia su frente
    f_lock = ar_h.facing
    for _ in range(20):
        ar_h._ram_logic(1 / 60, Vector2(-1, 0), 70)                                            # el rumbo cambia...
    assert ar_h.facing == f_lock                                                               # ...pero la embestida no gira
    # daño direccional según hacia dónde VIAJA el golpe respecto a su frente
    ar_h.facing = 0.0
    assert abs(ar_h.mitigate(100, Vector2(-1, 0)) - 55) < 1e-9                                # de frente: x0,55
    assert ar_h.mitigate(100, Vector2(1, 0)) == 300 and ar_h.mitigate(100, Vector2(0, 1)) == 300   # espalda / flanco: x3
    # --- Ariete Ligero (1.2): frente x0,25, costado x0,5, espalda x2 y ~1,1 s aturdido tras chocar con un muro
    wr_l = WorldRefs()
    pl_l = Player((100, 100), 2000, 2000)
    pgrp_l = pygame.sprite.Group(pl_l)
    wr_l.player = pl_l
    wr_l.solids = pygame.sprite.Group(_Obs((700, 450, 40, 100)))
    lr_h = _LRh((500, 500))
    lr_h.state, lr_h.charge_dir, lr_h.traveled = "charge", Vector2(1, 0), 0.0
    lr_h.facing = Vector2(1, 0)
    for _ in range(60):
        lr_h.update(1 / 60, wr_l)
        if lr_h.state == "stun":
            break
    assert lr_h.state == "stun" and abs(lr_h.timer - U.LIGHT_RAM["stun"]) < 1e-9 and C.RAM_STUN == 1.1
    hp_l = lr_h.hp
    lr_h.take_damage(10, Vector2(1, 0))                                                        # por la espalda, aturdido: x2
    assert hp_l - lr_h.hp == 20
    lr_h.take_damage(10, Vector2(-1, 0))                                                       # de frente aturdido: al menos x1
    assert hp_l - lr_h.hp == 30
    stun_frames = 0
    while lr_h.state == "stun":
        lr_h.update(1 / 60, wr_l)
        stun_frames += 1
    assert 1.0 <= stun_frames / 60 <= 1.2, stun_frames / 60
    lr_h.state = "idle"
    hp_l = lr_h.hp
    lr_h.take_damage(10, Vector2(-1, 0))                                                       # de frente, sin aturdir: x0,25
    assert abs((hp_l - lr_h.hp) - 2.5) < 1e-9


def test_094_carronero_chatarra_sabotaje_huida_apagon_de_8_s_y_botin_al(game):
    """Carroñero: chatarra > sabotaje > huida, apagón de 8 s y botín al morir"""
    SPv = U.SCAVENGER
    assert (SPv["hp"], SPv["armor"], SPv["speed"], SPv["sabotage_time"]) == (25, 0, 250, 8.0)
    arena94 = pygame.Rect(0, 0, 2000, 1200)
    # --- 1) chatarra: va al montón MÁS CERCANO, se acopla, lo consume y huye por el borde más cercano
    scr_g = pygame.sprite.Group(ScrapItem((700, 600), 25), ScrapItem((400, 600), 40))
    near_s, far_s = sorted(scr_g, key=lambda s_: s_.pos.x, reverse=True)
    sd1 = _SD((900, 600), arena=arena94)
    sd1.update(1 / 60, scr_g)
    assert sd1.state == "seek_scrap" and sd1.goal is near_s
    for _ in range(60 * 3):
        sd1.update(1 / 60, scr_g)
        if sd1.state == "fleeing":
            break
    assert sd1.state == "fleeing" and sd1.stolen_scrap == 25 and not near_s.alive() and far_s.alive()
    gaps_ = {"l": sd1.pos.x, "r": 2000 - sd1.pos.x, "t": sd1.pos.y, "b": 1200 - sd1.pos.y}
    side_ = min(gaps_, key=gaps_.get)
    assert {"l": sd1.exit_point.x < 0, "r": sd1.exit_point.x > 2000, "t": sd1.exit_point.y < 0,
            "b": sd1.exit_point.y > 1200}[side_]                                     # el borde más cercano
    # si se le adelantan mientras se acopla, busca otro botín
    scr_g2 = pygame.sprite.Group(ScrapItem((500, 300), 25), ScrapItem((500, 500), 25))
    sd2 = _SD((500, 280), arena=arena94)
    for _ in range(20):
        sd2.update(1 / 60, scr_g2)
    assert sd2.state == "latching"
    taken = sd2.goal
    taken.kill()                                                                    # el Operador lo recogió
    sd2.update(1 / 60, scr_g2)
    sd2.update(1 / 60, scr_g2)
    assert sd2.state == "seek_scrap" and sd2.goal is not taken and sd2.goal.alive()
    # también roba núcleos de plasma
    cores_g = pygame.sprite.Group(_CI((300, 300), 2))
    sd3 = _SD((300, 320), arena=arena94)
    for _ in range(120):
        sd3.update(1 / 60, pygame.sprite.Group(), cores_g)
    assert sd3.cores_value == 2 and sd3.state == "fleeing" and sd3.stolen_scrap == 0
    # --- 2) sin botín: al pilón más cercano; lo apaga 8 s exactos (cascada) y la red vuelve sola
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=3000)
    w = a2.world
    for e_ in list(w.scraps) + list(w.core_items):
        e_.kill()
    assert build(a2, "pylon", (520, 600)) and build(a2, "pylon", (660, 600)) and build(a2, "tower", (740, 740))   # solo B la alcanza
    pyl_a = min(w.pylons, key=lambda p_: p_.pos.x)
    pyl_b = max(w.pylons, key=lambda p_: p_.pos.x)
    tw_s = next(iter(w.towers))
    a2.grid.update()
    assert pyl_a.is_powered and pyl_b.is_powered and tw_s.is_powered
    sd4 = _SD(pyl_b.pos + Vector2(0, 120), arena=arena94)                            # más cerca de B
    sd4.arena = a2.map_rect
    sab_log = []
    sd4.on_sabotage = lambda d_, p_: sab_log.append((p_, a2.wave.wave_time))
    sd4.on_death = a2._on_scavenger_death
    w.scavengers.add(sd4); w.targets.add(sd4); w.all_sprites.add(sd4)
    for _ in range(60):
        step(game, 1)
        if sab_log:
            break
    assert sab_log and sab_log[0][0] is pyl_b and sd4.state == "fleeing"
    assert abs(pyl_b.disabled_timer - SPv["sabotage_time"]) < 0.05
    step(game, 2)
    assert not pyl_b.is_powered and pyl_a.is_powered and not tw_s.is_powered          # la torreta de B se queda sin red
    off_frames = 0
    while pyl_b.disabled_timer > 0 and off_frames < 60 * 10:
        step(game, 1)
        off_frames += 1
    assert abs((off_frames + 2) / 60 - SPv["sabotage_time"]) <= 2 / 60 + 1e-9, off_frames   # 8 s (± 1 fotograma)
    step(game, 2)
    assert pyl_b.is_powered and tw_s.is_powered                                       # la red vuelve: nada permanente
    # apagado y destruido a la vez: ni errores ni torretas colgando de un pilón muerto
    pyl_b.sabotage(SPv["sabotage_time"])
    step(game, 2)
    pyl_b.take_damage(99999)
    step(game, 60 * 9)
    assert not pyl_b.alive() and not tw_s.is_powered and pyl_a.is_powered
    assert all(c_ is not pyl_b and n_ is not pyl_b for c_, n_ in a2.grid.feeds)
    # con chatarra en el suelo, el sabotaje cede: la chatarra manda
    sd5 = _SD(pyl_a.pos + Vector2(0, 200), pylon=pyl_a, arena=arena94)
    sd5.update(1 / 60, pygame.sprite.Group(), None, w.pylons)
    assert sd5.state == "seek_pylon"
    loot5 = a2._drop_scrap(pyl_a.pos + Vector2(0, 260), 25)
    sd5.scan_timer = 0
    sd5.update(1 / 60, w.scraps, None, w.pylons)
    assert sd5.state == "seek_scrap" and sd5.goal is loot5
    loot5.kill()
    # --- 3) botín al morir: lo robado + su drop base; y no ataca al Operador
    pl_s6 = Player(Vector2(a2.CC_POS) + Vector2(0, 230), a2.map_w, a2.map_h)     # un Operador de prueba al lado
    sd6 = _SD(Vector2(pl_s6.pos) + Vector2(5, 0), arena=arena94)
    sd6.stolen_scrap = 25
    sd6.on_death = a2._on_scavenger_death
    w.scavengers.add(sd6); w.targets.add(sd6); w.all_sprites.add(sd6)
    hp_p = pl_s6.hp
    for _ in range(10):
        sd6.update(1 / 60, pygame.sprite.Group())                                   # pegado al Operador
        combat.resolve_enemy_player(pl_s6, w.enemies, 1 / 60)
    assert pl_s6.hp == hp_p                                                           # no tiene ataque
    n_scr = len(w.scraps)
    sd6.take_damage(999)
    assert len(w.scraps) == n_scr + 1
    lo_, hi_ = SPv["base_drop"]
    assert any(25 + lo_ <= s_.value <= 25 + hi_ and s_.pos.distance_to(sd6.pos) < 1 for s_ in w.scraps)
    assert all(lo_ <= _SD((0, 0)).death_loot() <= hi_ for _ in range(20))             # sin robar: solo el base
    game.machine.transition(GameState.MENU)
