"""Campaña: incursiones, mapas, Guerra de Asedio, premios y estado entre mapas."""
import json
import logging as _lg6
import random
import time as _t21
from types import SimpleNamespace, SimpleNamespace as _NS, SimpleNamespace as _NS6

import pygame
from pygame.math import Vector2

import config as C
from main import Game
from src.config import UNITS as _U4, UNITS as _U5, UNITS as _U7, UNITS as U
from src.core.audio_manager import audio as _au21
from src.entities import factory as _fac, WorldRefs
from src.entities.building import Building, create_building
from src.entities.drones import AuraDrone as _AD21, Bomb as _Bomb5, DRONE_CLASSES as _DC5, DRONE_CLASSES as _DC7, DRONE_CLASSES as _DCa, FactoryDrone, ReconDrone
from src.entities.enemy import Enemy
from src.entities.enemy_base import EnemyBase, EnemyBase as _EB, EnemyBase as _EB6, SentinelTower
from src.entities.enemy_fortress import EnemyFortress as _EF5, EnemyFortress as _EF7
from src.entities.factory import drone_stats as _ds, drone_stats as _dstats
from src.entities.foundry import HostileStructure as _HS5, HostileStructure as _HS6
from src.entities.plasma_node import PlasmaNode as _PN5
from src.entities.player import Player
from src.managers.resource_manager import CampaignRun, CampaignRun as _CR, CampaignRun as _CR6, ResourceManager, ResourceManager as _RM2, ResourceManager as _RM4, ResourceManager as _RM5, validate_structure_position
from src.managers.state_machine import GameState, SubAct
from src.map import levels
from src.map.levels import build_incursion_level, build_incursion_level as _bil, build_siege_level as _bsl
from src.mechanics import aura_chassis as _ac, combat, incursion as _inc2, incursion as incr, save_manager as _sv21
from src.mechanics.bunker import OP4_REQUIRED as _OP4
from src.mechanics.fog import FogOfWar
from src.mechanics.rewards import RewardTracker
from src.mechanics.scenario import Scenario
from src.mechanics.threat_clock import ROMAN as _ROMAN5, SpawnQueue as _SQ6, ThreatClock as _TC5
from src.mechanics.wave import Wave, WaveGenerator as _WG, WaveManager
from src.scenes.act2 import Act2State
from src.scenes.base_management import SIEGE_DENIED as _DEN21
from src.scenes.campaign_menu import CampaignMenuState as _CMS
from src.scenes.endings import victory_texts
from src.ui.dialogue_box import SENDER_COLORS as _SC, SENDER_ROLES as _SR

from helpers import build, build_bm, campaign_act2, campaign_menu, clear_stages, CM, dismiss, held, left_click, mpos, new_act2, press, raze, SAVE_TMP, step, teleport


def test_004_mapas_transitables_de_extremo_a_extremo():
    """Mapas: transitables de extremo a extremo"""
    l1, l2, l3, l4 = (levels.build_level_1_1(), levels.build_level_1_2(), levels.build_level_1_3(),
                      levels.build_level_1_4())
    assert l1.is_reachable(l1.marker("start"), l1.marker("beacon"))
    assert l1.is_reachable(l1.marker("start"), l1.marker("reinforce", 0))
    for name in ("patrol_a", "patrol_b", "patrol_c", "ram", "console", "aura"):
        assert all(l2.is_reachable(l2.marker("start"), pos) for pos in l2.markers[name]), name
    assert l3.is_reachable(l3.marker("spawn_w"), l3.marker("supply")) and l3.is_reachable(l3.marker("spawn_e"), l3.marker("supply"))
    assert l4.is_reachable(l4.marker("start"), l4.marker("exit"))


def test_014_incursiones_escalado_niebla_y_generacion_de_mapas():
    """Incursiones: escalado, niebla y generación de mapas"""
    assert incr.enemy_scale(1) == 1.0 and abs(incr.enemy_scale(5) - 1.4) < 1e-9
    rng = random.Random(1)
    kinds = lambda lv: set(incr.pick_kinds(lv, 600, rng))
    assert kinds(1) == kinds(2) == {"scout"}                                       # niveles iniciales: solo scouts
    assert kinds(3) == kinds(4) == {"scout", "soldier"}
    assert kinds(5) == kinds(6) == {"scout", "soldier", "tank"}
    assert kinds(7) == {"scout", "soldier", "tank", "ariete"}                      # niveles altos: pesados y arietes
    assert incr.loot_per_deposit(1) == 150 < incr.loot_per_deposit(2) < incr.loot_per_deposit(6)
    assert incr.scrap_value(1) == 25 < incr.scrap_value(3)
    assert incr.part_chance(1) == 0.10 < incr.part_chance(4) and incr.part_chance(99) == C.INCURSION_PART_MAX
    assert incr.part_chance(3, heavy=True) == 2 * incr.part_chance(3)
    assert incr.patrol_size(1) == 3 < incr.patrol_size(4) and incr.patrol_size(99) == 7
    fog = FogOfWar(20, 20, 40, 200)
    fog.update(Vector2(100, 100))
    assert fog.is_visible(Vector2(250, 100)) and not fog.is_visible(Vector2(500, 100))
    assert fog.is_explored(Vector2(200, 100)) and not fog.is_explored(Vector2(700, 700))
    n1 = fog.explored_count()
    fog.update(Vector2(100, 100))
    assert fog.explored_count() == n1
    fog.update(Vector2(400, 400))
    assert fog.explored_count() > n1 and fog.is_explored(Vector2(100, 100))        # lo explorado se recuerda
    for seed in range(40):
        lv = build_incursion_level(seed)
        origin = lv.marker("start")
        assert len(lv.markers["deposit"]) == 3
        assert all(lv.is_reachable(origin, p) for p in lv.markers["deposit"] + lv.markers["extract"])
        assert origin.distance_to(lv.marker("extract")) > 1500
    assert len({tuple(map(tuple, build_incursion_level(s).wall)) for s in range(5)}) > 1     # cada salida es distinta
    # complejo industrial: 12 salas cerradas unidas por pasillos, con barricadas de chatarra sólidas y borde de muro
    lv_r = build_incursion_level(5, 2)
    assert len(lv_r.rooms) == 12 and len(lv_r.barricades) >= 5
    assert all(lv_r.wall[r_][c_] for pile_ in lv_r.barricades for c_ in range(pile_.x, pile_.right) for r_ in range(pile_.y, pile_.bottom))
    assert all(lv_r.wall[0][c_] and lv_r.wall[-1][c_] for c_ in range(lv_r.cols)) and all(lv_r.wall[r_][0] and lv_r.wall[r_][-1] for r_ in range(lv_r.rows))
    assert lv_r.room_rect(lv_r.marker("deposit")) is not None and lv_r.room_rect(Vector2(5, 5)) is None
    open_cells_ = sum(1 for row_ in lv_r.wall for v_ in row_ if not v_)
    assert 0.25 < open_cells_ / (lv_r.cols * lv_r.rows) < 0.6                            # ni vacío ni todo muros
    assert {(c_, r_) for r_ in range(lv_r.rows) for c_ in range(lv_r.cols) if lv_r.wall[r_][c_]} == lv_r.wall_cells    # la decoración no añade colisión
    assert len(lv_r.solids) < 400                                                         # muros fusionados: colisión barata
    # rutas y patrullas: tamaños, rutas con tramos rectos libres, patrullas que caminan y refuerzos al saquear
    assert incr.patrol_size(1) == 3 and incr.patrol_size(5) == incr.patrol_size(99) == 7
    assert incr.roamer_groups(1) == 2 < incr.roamer_groups(7) == 4 and incr.reinforcement_size(1) == 2 < incr.reinforcement_size(9)
    st_, ex_ = lv_r.marker("start"), lv_r.marker("extract")
    wp_ = lv_r.waypoints(st_, ex_)
    assert wp_ and wp_[-1].distance_to(ex_) < 1 and all(lv_r.line_clear(a_, b_, 18) for a_, b_ in zip([st_] + wp_, wp_))
    assert not lv_r.line_clear(st_, ex_, 18)                                              # hay muros por medio
    sgame2 = Game()
    sgame2.new_campaign()
    sgame2.machine.transition(GameState.ACT_2_BASE)
    sgame2.machine.transition(GameState.INCURSION, op="recon")
    sp_ = sgame2.machine.active


    def run_scene(scene_game, frames):
        for _ in range(frames):
            scene_game.machine.active.player.hp = scene_game.machine.active.player.max_hp
            scene_game.machine.update(1 / 60)


    roamers_ = [e_ for e_ in sp_.world.enemies if getattr(e_, "patrol", None)]
    assert len(roamers_) == incr.roamer_groups(1) * incr.roamer_size(1)
    p0_ = {id(e_): Vector2(e_.pos) for e_ in roamers_}
    run_scene(sgame2, 60 * 12)
    assert sum(1 for e_ in roamers_ if e_.pos.distance_to(p0_[id(e_)]) > 100) >= len(roamers_) - 1    # caminan por salas y pasillos
    assert all(e_.speed < e_.run_speed for e_ in roamers_ if not e_.chasing)                     # paseando: a menor velocidad
    n_before_ = len(sp_.world.enemies)
    sp_._loot_cache(sp_, sp_.caches[0])                                                           # alarma: acuden refuerzos
    alert_ = [e_ for e_ in sp_.world.enemies if getattr(e_, "patrol", None) and e_.patrol["alert"]]
    assert len(sp_.world.enemies) == n_before_ + incr.reinforcement_size(1) == n_before_ + len(alert_)
    assert all(e_.pos.distance_to(sp_.player.pos) > 150 for e_ in alert_)                              # salen de salas alejadas
    d0_ = sum(e_.pos.distance_to(sp_.player.pos) for e_ in alert_)
    run_scene(sgame2, 60 * 40)
    assert sum(e_.pos.distance_to(sp_.player.pos) for e_ in alert_ if e_.alive()) < d0_ * 0.5       # llegan hasta el Operador
    # reintento tras caer: [R] genera al instante otra incursión de la misma operación, sin subir la alerta
    sp_.loot = 120
    threat_before_ = sgame2.resources.threat_level
    sp_.player.take_damage(9999)
    for _ in range(120):
        sgame2.machine.update(1 / 60)
        sgame2.machine.draw(sgame2.screen)                                                        # dibuja la pantalla de fallo
    assert sp_.fail_menu and sgame2.machine.current_state is GameState.INCURSION and not sp_.player.alive()
    metal_before_ = sgame2.resources.metal
    level_before_, seed_before_ = sp_.inc_level, sp_.seed
    press(sgame2, pygame.K_r)
    assert not sp_.fail_menu and sp_.player.alive() and sp_.loot == 0 and sp_.inc_level == level_before_
    assert sgame2.machine.current_state is GameState.INCURSION and sp_.world.enemies and len(sp_.caches) == 3
    assert sgame2.resources.metal == metal_before_ + 60                                            # conserva la mitad de lo que llevaba
    assert sgame2.resources.threat_level == threat_before_ and sp_.op == "recon"
    sp_.player.take_damage(9999)
    for _ in range(120):
        sgame2.machine.update(1 / 60)
    assert sp_.fail_menu
    click_ = sp_._fail_buttons["base"].center if sp_._fail_buttons else (0, 0)
    sgame2.machine.draw(sgame2.screen)
    sgame2.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=sp_._fail_buttons["base"].center))
    assert sgame2.machine.current_state is GameState.ACT_2_BASE                                    # botón de volver a la base
    # niebla con muros: no se ve ni se explora a través de ellos; el minimapa recuerda lo explorado
    wl_ = {(5, r_) for r_ in range(10)}
    fw2 = FogOfWar(12, 12, 40, 400, walls=wl_)
    fw2.update(Vector2(100, 100))
    assert fw2.is_visible(Vector2(180, 100)) and fw2.is_visible(Vector2(220, 100))        # antes del muro y el propio muro
    assert not fw2.is_visible(Vector2(340, 100)) and not fw2.is_explored(Vector2(340, 100))   # tras el muro: ni visible ni explorado
    mm2 = fw2.minimap((12, 12))
    assert mm2.get_at((8, 2))[:3] == (0, 0, 0) and mm2.get_at((2, 2))[:3] == FogOfWar.MINI_FLOOR
    assert mm2.get_at((5, 2))[:3] == FogOfWar.MINI_WALL
    v_ = fw2.version
    fw2.update(Vector2(100, 100))
    assert fw2.version == v_                                                              # sin celda nueva no se rehace
    fw2.update(Vector2(100, 440))                                                         # camina hasta el hueco del muro
    mm3 = fw2.minimap((12, 12))
    assert fw2.version > v_ and mm3.get_at((2, 2))[:3] == FogOfWar.MINI_FLOOR             # lo ya explorado persiste
    assert FogOfWar(20, 20, 40, 200).walls is None                                        # sin muros: visión por radio, como antes
    # calibración del botín: alijos 120-180 y total 350-500 a nivel 1; el nivel lo escala después
    for s_ in range(300):
        am_ = incr.loot_amounts(1, 3, random.Random(s_))
        assert all(120 <= a_ <= 180 and a_ % 5 == 0 for a_ in am_) and 350 <= sum(am_) <= 500, am_
    assert abs(sum(incr.loot_amounts(3, 3, random.Random(1))) - 1.5 * sum(incr.loot_amounts(1, 3, random.Random(1)))) <= 3
    # escalado dentro de la escena: niveles altos traen unidades pesadas y más piezas del chasis
    sgame = Game()
    sgame.new_campaign()
    sgame.machine.transition(GameState.ACT_2_BASE)
    sgame.machine.transition(GameState.INCURSION, op="recovery")                     # Op 5: nivel 3, guardia reforzada
    sc = sgame.machine.active
    assert {e.enemy_type for e in sc.world.enemies if e.rect.center != (0, 0)} <= {"scout", "soldier", "tank"}
    assert all(abs(e.hp - e.stats["hp"] * 1.2) < 1e-6 for e in sc.world.enemies)
    assert len(sc.world.enemies) == len(sc.caches) * sc.spec["extra_guards"] \
        + (len(sc.caches) + 1) * incr.patrol_size(3) + incr.patrol_size(3) + 2 \
        + incr.roamer_groups(3) * incr.roamer_size(3)      # + alijo de plasma + extractor (guardia pesada) + patrullas errantes
    assert sc.inc_level == 3
    for _ in range(40):                                                                 # la tasa de piezas sube con el nivel
        e = sc.spawn_enemy("scout", sc.player.pos + Vector2(40, 0))
        e.take_damage(9999)
    hi = sum(1 for _ in range(2000) if random.random() < incr.part_chance(9))
    lo = sum(1 for _ in range(2000) if random.random() < incr.part_chance(1))
    assert hi > lo * 2


def test_020_infiltracion_tecnologica_y_modulo_de_mando():
    """Infiltración Tecnológica y Módulo de Mando"""
    # --- persistencia del Módulo de Mando (CampaignRun, snapshot y ResourceManager)
    cr0 = _CR()
    assert cr0.command_module is False and cr0.to_dict()["command_module"] is False
    cr0.command_module = True
    assert _CR.from_dict(cr0.to_dict()).command_module is True                            # ida y vuelta
    legacy_ = cr0.to_dict()
    del legacy_["command_module"]
    assert _CR.from_dict(legacy_).command_module is False                                 # partida antigua: sin módulo
    rm2 = _RM2()
    assert rm2.command_module is False
    snap_a = rm2.snapshot()
    rm2.command_module = True
    snap_b = rm2.snapshot()
    assert snap_a["command_module"] is False and snap_b["command_module"] is True and rm2.campaign_run.command_module is True
    rm2.restore(snap_a)
    assert rm2.command_module is False
    rm2.restore(snap_b)
    assert rm2.command_module is True
    del snap_a["command_module"]
    rm2.restore(snap_a)
    assert rm2.command_module is False                                                    # checkpoint antiguo: sin módulo
    rm2.command_module = True
    rm2.reset()
    assert rm2.command_module is False                                                    # campaña nueva: se limpia
    # --- reglas: solo extraer con vida (y con el objetivo cumplido) asegura el módulo y los planos; morir los pierde
    rm2.finish_op("tech", 100, cleared=False)
    assert not rm2.command_module and not rm2.factory_blueprints and not rm2.op_cleared("tech")
    assert "objetivo incompleto" in rm2.history[-1]
    rm2.finish_op("tech", 100, cores=2, alloy=2, module=True, blueprints=True)
    assert rm2.command_module and rm2.factory_blueprints and rm2.op_cleared("tech")
    assert "Op 4" in rm2.history[-1] and "Módulo de Mando" in rm2.history[-1] and "Planos de la Fábrica de Drones" in rm2.history[-1]
    cr4_ = _CR.from_dict(rm2.campaign_run.to_dict())                                      # persisten en el perfil
    assert cr4_.factory_blueprints and cr4_.ops_cleared == {"tech"}
    legacy4_ = rm2.campaign_run.to_dict()
    del legacy4_["ops_cleared"], legacy4_["factory_blueprints"]
    assert not _CR.from_dict(legacy4_).factory_blueprints and not _CR.from_dict(legacy4_).ops_cleared   # partida antigua
    rm2.reset()
    assert not rm2.factory_blueprints and not rm2.campaign_run.ops_cleared                # campaña nueva: se limpia
    rm2.fail_op("tech", 10, 10, module_lost=True)
    assert not rm2.command_module and "Módulo de Mando perdido" in rm2.history[-1] and "fallida" in rm2.history[-1]
    assert [rm2.op_unlocked(k_) for k_ in _U4.OPS_ORDER] == [True, False, False, False, False]
    # --- reglas de botín y nido
    for s_ in range(300):
        v_ = _inc2.vault_loot(1, random.Random(s_))
        assert 150 <= v_ <= 200 and v_ % 5 == 0                                           # la cámara suelta 150-200 de chatarra
        k_ = _inc2.nest_kinds(1, random.Random(s_))
        assert len(k_) == _inc2.patrol_size(1) + C.INCURSION_TECH_NEST_EXTRA
        assert sum(1 for x_ in k_ if x_ != "scout") >= C.INCURSION_TECH_NEST_HEAVY        # guardia pesada desde el nivel 1
    assert _inc2.vault_loot(3, random.Random(1)) > _inc2.vault_loot(1, random.Random(1))   # escala con el nivel como el resto del botín
    # --- mapas: una cámara fuerte conectada y lejos del inicio; el económico no cambia
    for seed_ in range(30):
        for lvl_ in (1, 4):
            lt_ = _bil(seed_, lvl_, "tech")
            o_ = lt_.marker("start")
            assert len(lt_.markers["vault"]) == 1 and "deposit" not in lt_.markers and "plasma_cache" not in lt_.markers
            assert lt_.is_reachable(o_, lt_.marker("vault")) and lt_.is_reachable(o_, lt_.marker("extract"))
            assert o_.distance_to(lt_.marker("vault")) > 640 and o_.distance_to(lt_.marker("extract")) > 1500
            assert lt_.room_rect(lt_.marker("vault")) is not None and lt_.kind == "tech"
    for seed_ in range(8):
        le_ = _bil(seed_, 1)
        assert len(le_.markers["deposit"]) == 3 and "vault" not in le_.markers and le_.kind == "eco"
    # --- Terminal: tablero de 5 operaciones (teclas 1-5, flechas + ENTER y clic)
    tg = Game()
    tg.new_campaign()
    rt = tg.resources
    rt.equipped = rt.aura_linked = rt.vulcano_online = True
    tg.machine.transition(GameState.ACT_2_BASE)
    term = tg.machine.active
    assert list(term.op_rects) == _U4.OPS_ORDER and term.selected == 0
    tg.machine.draw(tg.screen)
    press(tg, pygame.K_DOWN)
    assert term.selected == 1
    press(tg, pygame.K_RETURN)                                                            # la Op 2 aún está bloqueada
    assert tg.machine.current_state is GameState.ACT_2_BASE and "supera antes la Op 1" in term.board_msg
    press(tg, pygame.K_UP)
    press(tg, pygame.K_UP)
    assert term.selected == 4                                                             # las flechas dan la vuelta
    tg.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term.op_rects["tech"].center))
    assert tg.machine.current_state is GameState.ACT_2_BASE and "Op 3" in term.board_msg  # clic en una bloqueada
    tg.machine.draw(tg.screen)
    rt.campaign_run.ops_cleared.update({"recon", "drill", "convoy"})
    rt.initial_done = True
    tg.machine.transition(GameState.MENU)
    tg.machine.transition(GameState.ACT_2_BASE)
    term = tg.machine.active
    assert term.selected == 3 and not rt.factory_blueprints                              # preselecciona la Op 4
    tg.machine.draw(tg.screen)
    tg.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term.op_rects["tech"].center))
    ts = tg.machine.active
    assert tg.machine.current_state is GameState.INCURSION and ts.op == "tech" and ts.kind == "tech" and ts.inc_level == 3
    # --- Op 4 (Complejo Tecnológico): terminal del nido custodiada por Tanques
    assert ts.vault is not None and not ts.caches and ts.vault.kind == "module" and ts.vault.enabled and ts.drill is None
    assert 150 * _inc2.loot_growth(3) - 3 <= ts.vault.amount <= 200 * _inc2.loot_growth(3) + 3
    nest_ = [e_ for e_ in ts.world.enemies if e_.pos.distance_to(ts.vault.pos) < 400]
    assert sum(1 for e_ in nest_ if e_.enemy_type == "tank") >= ts.spec["tanks"]
    assert len(nest_) >= _inc2.patrol_size(3) + C.INCURSION_TECH_NEST_EXTRA + ts.spec["tanks"]
    assert not any(e_.chasing for e_ in ts.world.enemies)                                 # sin spawner: la guardia está quieta
    assert ts.radar_targets()[0][0] == ts.vault.pos and ts.radar_targets()[-1][0] == ts.beacon.pos
    assert "terminal del nido" in ts.objective() and ts.checklist()[0] == ("Terminal del nido hackeada", False)
    assert "Op 4" in ts.banner()
    n_enemies_ = len(ts.world.enemies)
    press(tg, pygame.K_e)                                                                 # lejos de la terminal: no pasa nada
    assert not ts.vault.hacking
    teleport(ts, ts.vault.pos + Vector2(0, 40))
    step(tg, 2)
    press(tg, pygame.K_e)                                                                 # empieza el hackeo: alarma del nido
    assert ts.vault.hacking and sum(1 for e_ in ts.world.enemies if e_.chasing) >= len(nest_) // 2
    n_reinf_ = _inc2.reinforcement_size(3)


    def run_tech(scene_game, scene, frames):
        """Hackeo con el Operador invulnerable: dos obuses de Tanque en el mismo fotograma lo abatirían estando quieto."""
        scene.player.take_damage = lambda *a_, **k_: None
        for _ in range(frames):
            scene_game.machine.update(1 / 60)
            scene_game.machine.draw(scene_game.screen)
            if scene.loot_module:
                break
        del scene.player.take_damage


    run_tech(tg, ts, 60 * 2)                                                              # a medias: aro de progreso
    assert 0.3 < ts.vault.progress < 0.5 and not ts.loot_module
    teleport(ts, ts.vault.pos + Vector2(400, 0))
    run_tech(tg, ts, 60)
    assert ts.vault.progress < 0.3 and not ts.loot_module                                 # alejarse lo hace retroceder
    teleport(ts, ts.vault.pos + Vector2(0, 40))
    run_tech(tg, ts, int(60 * C.INCURSION_TECH_HACK_TIME) + 60)
    assert ts.loot_module and ts.loot_blueprints and ts.goal_done and not ts.vault.enabled
    assert ts.loot >= ts.vault.amount and ts.loot_alloy == 2 and ts.loot_cores >= 2      # planos + módulo + botín, en riesgo
    assert len(ts.world.enemies) >= n_enemies_ + n_reinf_ - 5                             # alarma de escape: llegan refuerzos
    assert sum(1 for e_ in ts.world.enemies if getattr(e_, "patrol", None) and e_.patrol["alert"]) == n_reinf_
    assert not rt.factory_blueprints and "Planos de la Fábrica obtenidos" in ts.objective()   # aún no asegurados
    assert "EN RIESGO" in ts.banner() and ts.radar_targets() == [(ts.beacon.pos, C.GREEN)]
    # morir con los planos y el módulo los pierde (y conservas la mitad de la chatarra)
    metal_before_, alloy_before_ = rt.metal, rt.alloy
    loot_at_death_ = ts.loot
    ts.player.take_damage(9999)
    for _ in range(120):
        tg.machine.update(1 / 60)
        tg.machine.draw(tg.screen)                                                        # la pantalla de fallo avisa del módulo
    assert ts.fail_menu
    press(tg, pygame.K_r)                                                                 # reintento: la misma operación, de nuevo
    assert ts.op == "tech" and not ts.fail_menu and not ts.loot_module and not ts.loot_blueprints and ts.vault.enabled
    assert not rt.command_module and not rt.factory_blueprints and rt.alloy == alloy_before_
    assert rt.metal == metal_before_ + int(loot_at_death_ * C.INCURSION_DEATH_KEEP)          # conserva la mitad de la chatarra
    assert "Módulo de Mando perdido" in rt.history[-1] and not rt.op_cleared("tech")
    # extraer con vida asegura los planos: el asedio queda permitido (con el Búnker) y se abre la Op 5
    teleport(ts, ts.vault.pos + Vector2(0, 40))
    step(tg, 2)
    press(tg, pygame.K_e)
    run_tech(tg, ts, int(60 * C.INCURSION_TECH_HACK_TIME) + 60)
    assert ts.loot_blueprints
    loot_, cores4_ = ts.loot, ts.loot_cores
    m_extract_, c_extract_, a_extract_, thr_ = rt.metal, rt.cores, rt.alloy, rt.threat_level
    teleport(ts, ts.beacon.pos)
    ts.player.take_damage = lambda *a_, **k_: None                                        # los Tanques del nido persiguen
    for _ in range(200):
        step(tg, 1)
        if ts.pending_next is not None:
            break
    assert ts.done and rt.command_module and rt.factory_blueprints and rt.op_cleared("tech") and rt.op_unlocked("recovery")
    assert rt.metal == m_extract_ + loot_ + _U4.INCURSION_OPS["tech"]["first_bonus"]
    assert (rt.cores, rt.alloy, rt.threat_level) == (c_extract_ + cores4_, a_extract_ + 2, thr_ + 1)
    assert "Op 4" in tg.report[0] and "Planos de la Fábrica de Drones" in rt.history[-1]
    rt.bunker_built = True
    assert rt.can_start_siege
    # --- Op 5 (Recuperación Crítica): alijos contrarreloj con la guardia reforzada
    tg.machine.transition(GameState.ACT_2_BASE)
    press(tg, pygame.K_5)
    tr = tg.machine.active
    assert tg.machine.current_state is GameState.INCURSION and tr.op == "recovery" and tr.goal == "timed"
    assert tr.time_left == 180 and len(tr.caches) == 3 and "antes de 3:00" in tr.objective() and "Tiempo 3:00" in tr.banner()
    step(tg, 60)
    assert 178.5 < tr.time_left < 179.5
    tr.time_left = 0.01                                                                   # se acaba el tiempo: fallida
    step(tg, 100)
    assert tr.fail_menu and tr.fail_title == "TIEMPO AGOTADO"
    tg.machine.draw(tg.screen)
    press(tg, pygame.K_r)
    assert not tr.fail_menu and tr.time_left == 180 and tr.op == "recovery"
    for c_ in tr.caches:
        tr._loot_cache(tr, c_)
    assert tr.goal_done and 4 <= tr.loot_cores <= 5 and tr.loot_alloy == 2
    t5_ = tr.time_left
    step(tg, 30)
    assert tr.time_left == t5_                                                            # objetivo cumplido: el reloj se para
    loot5_, cores5_ = tr.loot, tr.loot_cores
    m5_, c5_, a5_ = rt.metal, rt.cores, rt.alloy
    teleport(tr, tr.beacon.pos)
    tr.player.take_damage = lambda *a_, **k_: None
    for _ in range(200):
        step(tg, 1)
        if tr.pending_next is not None:
            break
    assert tr.done and rt.op_cleared("recovery") and rt.metal == m5_ + loot5_ + _U4.INCURSION_OPS["recovery"]["first_bonus"]
    assert (rt.cores, rt.alloy) == (c5_ + cores5_, a5_ + 2)
    assert rt.threat_level == C.THREAT_LEVEL_BASE + _U4.OP_ALERT_CAP                      # tope de alerta por operaciones
    tg.machine.transition(GameState.ACT_2_BASE)
    assert tg.machine.active.selected == 4 and all(rt.op_cleared(k_) for k_ in _U4.OPS_ORDER)
    tg.machine.draw(tg.screen)


def test_021_guerra_de_asedio_mapa_a_gran_escala_reloj_de_amenaza(game):
    """Guerra de Asedio: mapa a gran escala, reloj de amenaza, fortaleza evolutiva y nodos de plasma"""
    # --- mapa: dimensiones, separación, rutas conectadas y Tierra de Nadie en 30 semillas
    for seed_ in range(30):
        ls = _bsl(seed_)
        a_, b_ = ls.marker("player_base"), ls.marker("fortress")
        assert ls.size == (3000, 2000) and ls.background.get_size() == (3000, 2000) and ls.kind == "siege"
        assert a_.distance_to(b_) >= 2200 and a_.x < 600 and b_.x > 2400                      # extremos opuestos
        assert ls.is_reachable(a_, b_)                                                         # hay ruta por los pasos
        nodes_ = ls.markers["plasma_node"]
        assert 2 <= len(nodes_) <= 3 and all(ls.is_reachable(a_, p_) for p_ in nodes_)
        assert all(ls.barriers[0].x < p_.x < b_.x - 200 for p_ in nodes_)                      # en la Tierra de Nadie
        assert len(ls.barriers) == 3 and len(ls.passes) >= 3 and all(p_.h >= 160 and p_.w == 120 for p_ in ls.passes)
        for bar_ in ls.barriers:                                                               # cuellos de botella: muro salvo en los pasos
            gaps_ = [p_ for p_ in ls.passes if p_.x == bar_.x]
            assert gaps_ and sum(g_.h for g_ in gaps_) < bar_.h * 0.35
            solid_rows_ = [r_ for r_ in range(ls.rows) if ls.wall[r_][bar_.x // 40 + 1]]
            assert len(solid_rows_) > ls.rows * 0.6
        for pos_ in (a_, b_):                                                                  # las bases nacen en terreno libre
            assert not any(ls.wall[r_][c_] for r_ in range(int(pos_.y // 40) - 3, int(pos_.y // 40) + 4)
                           for c_ in range(int(pos_.x // 40) - 3, int(pos_.x // 40) + 4))
    assert _bsl(4).wall == _bsl(4).wall and _bsl(4).markers == _bsl(4).markers                 # determinista por semilla
    assert len({tuple(map(tuple, _bsl(s_).wall)) for s_ in range(6)}) > 1                      # y distinto entre semillas
    # --- reloj de amenaza: transiciones exactas a los 4 y 8 minutos
    c5 = _TC5()
    assert c5.phase == 1 and c5.name == "I" and c5.time_to_next == 240 and c5.pop_orders() == []
    assert c5.update(239.5) == [] and c5.phase == 1 and abs(c5.time_to_next - 0.5) < 1e-9       # a los 239,5 s sigue la fase I
    assert c5.update(0.5) == [("phase", 2)] and c5.phase == 2 and c5.name == "II"                # a los 240 s (4 min): fase II
    assert c5.update(0.0) == [] and c5.t == 240.0                                                # dt = 0 (pausa): nada cambia
    c6 = _TC5()
    c6.update(479.5)
    assert c6.phase == 2 and c6.time_to_next == 0.5
    assert c6.update(0.5) == [("phase", 3)] and c6.phase == 3 and c6.name == "III" and c6.time_to_next is None   # 480 s (8 min)
    assert c6.update(300) == [] and c6.phase_progress == 1.0                                     # cada evento se emite una sola vez
    assert _TC5().update(500) == [("phase", 2), ("phase", 3)]                                    # un salto largo no se salta fases
    assert [_ROMAN5[n_] for n_ in (1, 2, 3)] == ["I", "II", "III"]
    # --- escalado de los envíos por fase
    seen_ = {1: [], 2: [], 3: []}
    c7 = _TC5()
    while c7.t < 760:
        c7.update(0.5)
        for o_ in c7.pop_orders():
            seen_[c7.phase].append((round(c7.t), o_))
    kinds_ = {n_: {k_ for _, o_ in seen_[n_] for k_ in o_.kinds} for n_ in seen_}
    assert kinds_[1] == {"scout", "scavenger"}                                                   # fase I: Scouts y Carroñeros
    assert {"soldier", "ariete"} <= kinds_[2] and "tank" not in kinds_[2]                        # fase II: Soldados y Arietes
    assert "tank" in kinds_[3]                                                                   # fase III: marchas de Tanques
    assert all(o_.target == "pylon" for _, o_ in seen_[2] + seen_[3] if o_.stream == "strike")   # dirigidos a pilones
    assert all(o_.requires == "factory" for _, o_ in seen_[3] if o_.stream == "armor")           # los Tanques dependen de la Factoría
    first_raid_ = next(t_ for t_, o_ in seen_[1] if o_.stream == "raiders")
    assert 12 <= first_raid_ <= 13                                                               # el primer envío sale a los ~12 s
    armor_ = [(t_, o_) for t_, o_ in seen_[3] if o_.stream == "armor"]
    assert armor_[0][1].kinds["tank"] == 1 and armor_[-1][1].kinds["tank"] > armor_[0][1].kinds["tank"]   # a más tiempo, marchas mayores
    assert len(seen_[2]) >= len(seen_[1]) * 0.5 and sum(o_.count for _, o_ in seen_[3]) / 280 > sum(o_.count for _, o_ in seen_[1]) / 240
    dumped_ = c7.dump()
    assert _TC5.restore(dumped_).t == c7.t and _TC5.restore(dumped_).phase == 3
    # --- fortaleza evolutiva: fase I, obras con tiempo, escudo y reconstrucción no instantánea
    fw = WorldRefs(bounds=pygame.Rect(0, 0, 3000, 2000))
    fort = _EF5(Vector2(2660, 1000), fw)
    assert fort.core.max_hp == 1200 and fort.phase == 1 and not fort.shielded and fort.factory is None and not fort.sites
    assert sorted(b_.kind for b_ in fort.buildings) == ["torreta_ligera", "torreta_ligera"]       # núcleo simple + 2 torretas ligeras
    fort.core.take_damage(100)
    assert fort.core.hp == 1100                                                                 # sin escudo: recibe daño
    fort.core.hp = 1200
    fort.apply_phase(2)                                                                           # fase II: se construye, no aparece
    assert len(fort.sites) == 3 and not fort.shielded and not any(b_.kind == "generador" for b_ in fort.buildings)
    fort.update(19.9)
    assert len(fort.sites) == 3 and not fort.shielded                                             # aún en obra (20 s)
    fort.update(0.2)
    kinds_f = sorted(b_.kind for b_ in fort.buildings if b_.alive() and b_.kind != "extractor")
    assert not fort.sites and kinds_f == ["generador", "torreta_ligera", "torreta_ligera", "torreta_pesada", "torreta_pesada"]
    assert fort.shielded and fort.core.take_damage(500) is False and fort.core.hp == 1200         # escudo: el núcleo es invulnerable
    fort.apply_phase(3)
    fort.update(20.1)
    assert fort.factory is not None and fort.factory.alive() and fort.phase == 3
    fort.generator.take_damage(9999)                                                              # cae el generador: sin escudo...
    assert not fort.shielded and len(fort.sites) == 1                                             # ...y NO reaparece al instante
    fort.update(29.0)
    assert not fort.shielded and len(fort.sites) == 1                                             # fase III: 30 s de retardo + obra
    fort.update(0.9)
    assert not fort.shielded
    fort.update(25.0)
    assert fort.shielded and not fort.sites and fort.rebuilt == 1                                 # vuelve, con su tiempo de obra
    gen_pos_ = fort.generator.pos
    fort.factory.take_damage(9999)
    assert fort.factory is None and any(s_.kind == "fabrica" for s_ in fort.sites)                # la Factoría tampoco vuelve al instante
    fort.update(60.0)
    assert fort.factory is not None and fort.factory.alive()
    fort.generator.take_damage(9999)
    for s_ in fort.sentinels:
        s_.take_damage(9999)
    fort.core.take_damage(5000)
    assert fort.destroyed and not fort.sites                                                      # núcleo destruido: la fortaleza cae
    # --- nodos de plasma: reserva finita de Núcleos (1 + 2), luego chatarra, tope por campaña
    class _Mark(pygame.sprite.Sprite):
        def __init__(self, pos):
            super().__init__()
            self.pos, self.home = Vector2(pos), Vector2(pos)


    nw = WorldRefs()
    node = _PN5(Vector2(500, 500))
    rn = _RM5()
    c_start = rn.cores
    ally = _Mark((510, 500))
    nw.drones.add(ally)
    for _ in range(19):
        node.update(0.25, nw, rn, rn.campaign_run)
    assert node.owner == "neutral" and rn.cores == c_start                                        # 4,75 s: aún no captura
    node.update(0.5, nw, rn, rn.campaign_run)
    assert node.owner == "player" and rn.cores == c_start + 1 and node.cores_given == 1           # capturado: 1 Núcleo
    for _ in range(int(45 / 0.25) * 2 + 4):
        node.update(0.25, nw, rn, rn.campaign_run)
    assert rn.cores == c_start + 3 and node.depleted and rn.campaign_run.siege_cores_earned == 3  # +1 y +1 de goteo: máximo 3 por nodo
    m_a = rn.metal
    for _ in range(int(30 / 0.25)):
        node.update(0.25, nw, rn, rn.campaign_run)
    assert rn.cores == c_start + 3 and rn.metal - m_a == 3 * _U5.PLASMA_NODE["scrap_trickle"]     # vacío: chatarra, nunca más Núcleos
    foe = _Mark((520, 500))
    nw.enemies.add(foe)
    contested_ = node.progress
    node.update(1.0, nw, rn, rn.campaign_run)
    assert node.progress == contested_                                                            # aliados y enemigos a la vez: disputado
    nw.drones.empty()
    for _ in range(45):
        node.update(0.25, nw, rn, rn.campaign_run)
    assert node.owner == "enemy"                                                                  # solo el enemigo cerca: lo captura
    rn2 = _RM5()
    rn2.campaign_run.siege_cores_earned = _U5.PLASMA_NODE["campaign_cap"] - 1
    node2 = _PN5(Vector2(500, 500))
    nw2 = WorldRefs()
    nw2.drones.add(_Mark((500, 500)))
    for _ in range(400):
        node2.update(0.25, nw2, rn2, rn2.campaign_run)
    assert rn2.cores == _RM5().cores + 1 and rn2.campaign_run.siege_cores_earned == _U5.PLASMA_NODE["campaign_cap"]   # tope de campaña
    # --- órdenes: la bomba solo daña estructuras hostiles en Attack-Move; el Explorador ignora las órdenes
    class _Wall5(_HS5):
        def _render(self, size):
            return pygame.Surface(size)


    hw = WorldRefs()
    hs5 = _Wall5((100, 100), 300, (40, 40))
    hw.hostile.add(hs5)
    _Bomb5((100, 100), 75, 60, 0.1).explode(hw)
    assert hs5.hp == 300                                                                          # Acto 2 / por defecto: no daña estructuras
    _Bomb5((100, 100), 75, 60, 0.1, hit_structures=True).explode(hw)
    assert hs5.hp == 225
    rec5 = _DC5["recon"](Vector2(0, 0), dict(_U5.DRONE_TYPES["recon"]))
    assert rec5.order is None and not rec5.order_arrived

    # --- escena de asedio: arranque sin Operador, cámara RTS, estructuras libres, orden Attack-Move y simulación de 10 minutos
    game.new_campaign()
    rs = game.resources
    rs.metal, rs.cores = 4000, 5
    assert not rs.structure_unlocked("fabrica") and not rs.siege_active                           # fuera del asedio, la Fábrica sigue bloqueada
    game.machine.transition(GameState.SIEGE)
    sg = game.machine.active
    assert game.machine.current_state is GameState.SIEGE and game.machine.sub_act is SubAct.S3_0
    assert rs.siege_active and rs.structure_unlocked("fabrica") and rs.structure_unlocked("pylon") and rs.structure_unlocked("balista")
    assert not rs.structure_unlocked("foco") and not rs.structure_unlocked("compuerta")        # solo las del asedio
    assert isinstance(sg, Act2State) and sg.INSTANT_BUILD is False                                # hereda del bucle del Acto 2
    assert not isinstance(sg.player, Player) and not any(isinstance(s_, Player) for s_ in sg.all_sprites)   # sin avatar del Operador
    assert (sg.map_w, sg.map_h) == (3000, 2000) and sg.CC_POS.distance_to(sg.FORTRESS_POS) >= 2200
    assert sg.core.alive() and sg.fortress.core.max_hp == 1200 and len(sg.nodes) >= 2 and len(sg.enemy_bases) == 1
    assert sg.world.player is None and sg.camera.offset.x <= sg.CC_POS.x
    while sg.dialogue.blocking_active:
        sg.dialogue.advance()
    game.machine.draw(game.screen)
    off_s = Vector2(sg.camera.offset)
    held[pygame.K_d] = True
    step(game, 30)
    held.clear()
    assert sg.camera.offset.x > off_s.x                                                           # cámara libre tipo RTS
    t_clock_ = sg.clock.t
    sg.paused = True
    step(game, 60)
    assert sg.clock.t == t_clock_                                                                 # la pausa detiene el reloj de amenaza
    sg.paused = False
    step(game, 60)
    assert sg.clock.t > t_clock_
    # VULCANO construye la Fábrica (obra ordenada con un clic) y los drones salen de ella
    sg.build_choice = "fabrica"
    sg._try_build(sg.CC_POS + Vector2(150, -120))
    sg.build_choice = None
    fsite_ = sg.sites[0]
    for _ in range(1800):
        step(game, 1)
        if not sg.sites:
            break
    assert not sg.sites and len(sg.factories) == 1 and sg.factory.alive()
    # Attack-Move: sin drones avisa; con drones los de combate marchan al punto y destruyen la fortaleza en fase I
    assert sg.issue_attack_move(sg.FORTRESS_POS) == 0
    drones_s = []
    for k_ in ["attack"] * 4 + ["bomber"] * 2 + ["trooper"] * 2 + ["recon"]:
        d_ = _DC5[k_](sg.CC_POS + Vector2(120, -60 + 20 * len(drones_s)), dict(_U5.DRONE_TYPES[k_]), sg.CC_POS + Vector2(120, 0))
        sg.world.drones.add(d_)
        sg.all_sprites.add(d_)
        drones_s.append(d_)
    assert sg.issue_attack_move(sg.FORTRESS_POS) == 8                                             # 8 de combate (el Explorador no)
    assert all(d_.order is not None for d_ in drones_s[:8]) and drones_s[8].order is None
    assert all(len(d_.route) >= 2 for d_ in drones_s if d_.kind == "trooper")                     # los terrestres rutean por los pasos
    assert sg.order_marker is not None
    fort_s = sg.fortress
    for _ in range(int(120 / 0.1)):
        sg.update(0.1)
        if sg.victory:
            break
    assert sg.victory and fort_s.destroyed and sg.end_timer is not None                           # la fortaleza es destruible
    assert sum(1 for d_ in drones_s if d_.alive()) >= 4 and sg.clock.phase == 1                   # rush temprano: aún fase I
    assert "destruido" in "".join(sg._stats())
    sg.update(3.1)
    assert game.machine.current_state is GameState.CAMPAIGN_VICTORY                               # cierre de campaña
    game.machine.draw(game.screen)
    game.machine.transition(GameState.MENU)
    assert not rs.siege_active and not rs.structure_unlocked("fabrica")                           # al salir se restablece
    # simulación de 10 minutos: fases, banner, composición de los envíos y marchas contra pilones
    game.new_campaign()
    rs = game.resources
    rs.metal, rs.cores = 6000, 5
    game.machine.transition(GameState.SIEGE)
    sg = game.machine.active
    while sg.dialogue.blocking_active:
        sg.dialogue.advance()
    pyl_ = create_building("pylon", sg.CC_POS + Vector2(-120, 200))
    sg._register(pyl_)
    phases_seen_, banners_ = [], []
    kinds_seen_ = {1: set(), 2: set(), 3: set()}
    for _ in range(int(620 / 0.25)):
        sg.update(0.25)
        sg.core.hp = sg.core.max_hp
        assert sg.active_enemies() <= 65                                                          # el tope duro nunca se supera
        if sg.active_enemies() > 50:                                                              # las defensas van abatiendo a los más viejos
            for old_ in sg.world.enemies.sprites()[:8]:
                old_.take_damage(10 ** 6)
        if not pyl_.alive():
            pyl_ = create_building("pylon", sg.CC_POS + Vector2(-120, 200))
            sg._register(pyl_)
        if sg.phase_banner and sg.phase_banner["title"] not in banners_:
            banners_.append(sg.phase_banner["title"])
        for e_ in sg.world.enemies:
            kinds_seen_[sg.clock.phase].add(e_.enemy_type)
        if not phases_seen_ or phases_seen_[-1] != sg.clock.phase:
            phases_seen_.append(sg.clock.phase)
    assert phases_seen_ == [1, 2, 3] and len(banners_) == 2 and "AMENAZA II" in banners_[0] and "AMENAZA III" in banners_[1]
    assert kinds_seen_[1] == {"scout"}                                                            # fase I: solo Scouts (y Carroñeros aparte)
    assert {"soldier", "ariete"} <= kinds_seen_[2] and "tank" not in kinds_seen_[2]
    assert "tank" in kinds_seen_[3] and sg.fortress.factory is not None and sg.fortress.shielded
    marchers_ = [e_ for e_ in sg.world.enemies if getattr(e_, "siege_target", None) == "pylon"]
    assert marchers_ and all(e_.target_pos is not None for e_ in marchers_)
    pyl_.take_damage(99999)                                                                       # cae el pilón: las marchas buscan otro o el núcleo
    sg._retarget_cd = 0
    sg._retarget_marchers(0.1)
    assert all(not e_.siege_goal is pyl_ for e_ in marchers_)
    game.machine.draw(game.screen)                                                                # HUD de amenaza III con todo en pantalla
    game.machine.transition(GameState.MENU)


def test_022_paso_e_tope_de_65_enemigos_consola_del_bunker_victoria_y(game):
    """Paso E: tope de 65 enemigos, consola del Búnker, victoria y derrota del asedio"""
    screens = game.machine.screens
    # --- cola con tope duro (lógica pura)
    q6 = _SQ6(65)
    q6.enqueue("scout", "core", 70)
    q6.enqueue("tank", "core", 3)
    assert q6.pending == 73 and len(q6.release(65)) == 0 and q6.pending == 73                  # lleno: nada se instancia
    assert len(q6.release(60)) == 5 and q6.pending == 68                                       # caben 5
    rel6 = q6.release(0)
    assert len(rel6) == 65 and q6.pending == 3 and [k_ for k_, _ in rel6].count("tank") == 0   # orden de llegada: los scouts primero
    assert [k_ for k_, _ in q6.release(62)] == ["tank"] * 3 and q6.pending == 0                # y los tanques, al final de la cola
    q6.clear()
    assert q6.pending == 0 and q6.release(0) == []
    # --- tope duro bajo estrés en la escena de asedio: 200 enviados a la vez, nunca más de 65 vivos
    game.new_campaign()
    r6 = game.resources
    r6.metal, r6.cores = 3000, 5
    game.machine.transition(GameState.SIEGE)
    s6 = game.machine.active
    while s6.dialogue.blocking_active:
        s6.dialogue.advance()
    s6.spawn_queue.enqueue("scout", "core", 150)
    s6.spawn_queue.enqueue("soldier", "pylon", 30)
    s6.spawn_queue.enqueue("tank", "core", 20)
    peak6 = 0
    for _ in range(240):
        s6.update(0.25)
        s6.core.hp = s6.core.max_hp
        peak6 = max(peak6, s6.active_enemies())
        assert s6.active_enemies() <= 65
    assert peak6 == 65 and s6.spawn_queue.pending > 100                                        # saturado: el resto espera en cola
    before6 = s6.spawn_queue.pending
    for e_ in s6.world.enemies.sprites()[:20]:
        e_.take_damage(10 ** 6)                                                                 # caen 20 bajas...
    s6.update(0.25)
    assert s6.active_enemies() == 65 and s6.spawn_queue.pending < before6                      # ...y salen de la cola para volver al tope
    game.machine.draw(game.screen)                                                              # el HUD muestra "enemigos activos 65/65"
    # --- persistencia de campaign_completed y retrocompatibilidad
    cr6 = _CR6()
    assert cr6.campaign_completed is False and cr6.to_dict()["campaign_completed"] is False
    cr6.campaign_completed = True
    assert _CR6.from_dict(cr6.to_dict()).campaign_completed is True
    leg6 = cr6.to_dict()
    del leg6["campaign_completed"]
    assert _CR6.from_dict(leg6).campaign_completed is False                                    # partida antigua: campaña sin completar
    game.new_campaign()
    assert game.resources.campaign_completed is False and game.resources.can_start_siege is False
    # --- consola del Búnker desbloqueada: Base Central con Búnker -> clic en la consola -> confirmar -> asedio con los recursos
    game.new_campaign()
    rb6 = game.resources
    rb6.vulcano_online = True
    rb6.command_module = True
    rb6.factory_blueprints = True                                                               # planos de la Fábrica (Op 4)
    rb6.metal, rb6.cores = 450, 2
    game.machine.transition(GameState.BASE_MANAGEMENT)
    bm6 = screens[GameState.BASE_MANAGEMENT]
    left_click(game, bm6.bunker_site.pos)                                                       # ensambla el Búnker (VULCANO)
    assert rb6.bunker_built and rb6.can_start_siege and bm6.bunker_console is not None
    con6 = bm6.bunker_console
    assert con6.label == "Iniciar Asedio Táctico a la Fortaleza de FORJA" and con6.prompt_key == "Clic / E" and "Bloqueada" not in con6.label
    card6 = bm6.hover_card(bm6.camera.to_screen(con6.pos))[1]
    assert card6["rows"][0][1] == "[Clic / E] Iniciar Asedio Táctico a la Fortaleza de FORJA"   # el tooltip pedido
    mp6 = bm6.camera.to_screen(con6.pos)
    mpos[0], mpos[1] = int(mp6.x), int(mp6.y)
    step(game, 2)
    assert con6.near and bm6._interactive_at(con6.pos) and bm6._cursor == pygame.SYSTEM_CURSOR_HAND   # cursor interactivo
    mpos[0], mpos[1] = 640, 20
    rb6.metal, rb6.cores = 1234, 4
    press(game, pygame.K_e)                                                                     # E lejos de la consola: no pasa nada
    assert not bm6.siege_prompt
    mpos[0], mpos[1] = int(mp6.x), int(mp6.y)
    press(game, pygame.K_e)                                                                     # E con el cursor sobre la consola: confirmación
    assert bm6.siege_prompt and game.machine.current_state is GameState.BASE_MANAGEMENT
    game.machine.draw(game.screen)                                                              # diálogo de confirmación con los recursos
    press(game, pygame.K_ESCAPE)
    assert not bm6.siege_prompt and game.machine.current_state is GameState.BASE_MANAGEMENT    # cancelar no despliega
    left_click(game, con6.pos)
    assert bm6.siege_prompt
    game.machine.draw(game.screen)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bm6.siege_buttons["go"].center))
    assert game.machine.current_state is GameState.SIEGE                                        # clic en confirmar: asedio
    sg6 = game.machine.active
    assert (rb6.metal, rb6.cores) == (1234, 4)                                                  # recursos de campaña persistidos
    assert any("1234" in ln_.text and "transferidos" in ln_.text for ln_ in sg6.dialogue.lines) and rb6.siege_transfer is None
    assert sg6.bunker is not None and sg6.bunker_console.label == _U5.BUNKER["console_label_remote"]   # en el asedio, la consola remite
    assert any(e_["type"] == "bunker" for e_ in rb6.base_layout)                                # la base quedó guardada al desplegar
    # --- derrota: pantalla de fallo táctico con [R] reintentar y [ESC] retirada a la Base Central
    while sg6.dialogue.blocking_active:
        sg6.dialogue.advance()
    rb6.metal = 777
    old_level6 = sg6.level
    sg6.core.take_damage(10 ** 6)
    sg6.update(0.1)
    assert sg6.end_timer is not None and not sg6.victory and "Centro de Control" in sg6.fail_reason
    sg6.update(1.6)
    assert sg6.fail_menu and game.machine.current_state is GameState.SIEGE and not rb6.campaign_completed
    t_dead6 = sg6.clock.t
    sg6.update(5.0)
    assert sg6.clock.t == t_dead6                                                               # el mundo está parado tras el fallo
    game.machine.draw(game.screen)                                                              # pantalla de fallo táctico
    press(game, pygame.K_r)                                                                     # [R] reintentar asedio
    assert not sg6.fail_menu and game.machine.current_state is GameState.SIEGE and sg6.clock.t == 0
    assert sg6.level is not old_level6 and sg6.core.alive() and rb6.metal >= 777 and not sg6.spawn_queue.pending
    while sg6.dialogue.blocking_active:
        sg6.dialogue.advance()
    sg6.core.take_damage(10 ** 6)
    sg6.update(0.1)
    sg6.update(1.6)
    assert sg6.fail_menu
    game.machine.draw(game.screen)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=sg6._fail_buttons["retreat"].center))
    assert game.machine.current_state is GameState.BASE_MANAGEMENT                              # [ESC]/botón: retirada a la Base Central
    bmr6 = screens[GameState.BASE_MANAGEMENT]
    assert rb6.bunker_built and bmr6.bunker is not None and bmr6.bunker_console is not None and not rb6.siege_active
    # --- victoria: se detienen los envíos, se apagan las torretas y la pantalla de campaña guarda campaign_completed
    game.new_campaign()
    rv6 = game.resources
    rv6.metal, rv6.cores = 3000, 3
    rv6.bunker_built = True
    game.machine.transition(GameState.SIEGE)
    sv6 = game.machine.active
    while sv6.dialogue.blocking_active:
        sv6.dialogue.advance()
    sv6.spawn_queue.enqueue("scout", "core", 30)
    for _ in range(40):
        sv6.update(0.25)
    fort6 = sv6.fortress
    assert fort6.core.max_hp == 1200 and not fort6.destroyed
    for b_ in list(fort6.buildings):
        if b_.kind != "extractor":
            b_.take_damage(10 ** 6)
    fort6.core.take_damage(10 ** 6)                                                             # cae el núcleo de 1200 HP
    assert fort6.destroyed and sv6.victory and sv6.spawn_queue.pending == 0 and sv6.end_timer is not None
    assert not any(b_.alive() for b_ in sv6.world.hostile)                                      # sin torretas enemigas en pie
    n6 = len(sv6.world.enemies)
    sv6.update(1.0)
    assert len(sv6.world.enemies) <= n6 and not rv6.campaign_completed                          # no salen más enemigos
    sv6.update(2.1)
    assert game.machine.current_state is GameState.CAMPAIGN_VICTORY and not rv6.campaign_completed   # aún sin guardar
    cv6 = game.machine.active
    labels6 = [lab_ for lab_, _ in cv6.stats]
    assert labels6 == ["Tiempo de asedio", "Bajas infligidas", "Recursos extraídos", "Fase de amenaza alcanzada"]
    assert cv6.stats[0][1] == "00:10" and cv6.stats[3][1] == "I de III" and "chatarra" in cv6.stats[2][1]
    game.machine.draw(game.screen)                                                              # Pantalla de Victoria de Campaña
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=cv6.button.center))
    assert game.machine.current_state is GameState.MENU and rv6.campaign_completed is True      # guardada y de vuelta al menú
    assert _CR6.from_dict(rv6.campaign_run.to_dict()).campaign_completed is True                # persistencia
    game.new_campaign()
    assert game.resources.campaign_completed is False                                           # campaña nueva: limpia
    game.machine.transition(GameState.CAMPAIGN_VICTORY, stats=[("Tiempo de asedio", "01:00")])
    press(game, pygame.K_RETURN)                                                                # ENTER también guarda y vuelve
    assert game.machine.current_state is GameState.MENU and game.resources.campaign_completed is True


def test_023_ajustes_de_balance_del_asedio_blanco_de_los_drones_dron_de(game):
    """Ajustes de balance del asedio: blanco de los drones, dron de asalto, Balista libre y chatarra por baja"""
    assert (_U7.DRONE_TYPES["attack"]["hp"], _U7.DRONE_TYPES["attack"]["damage"], _U7.DRONE_TYPES["attack"]["cost"]) == (140, 16, 40)
    assert _U7.DRONE_TYPES["attack"]["damage"] / _U7.DRONE_TYPES["attack"]["shot_interval"] == 32          # 32 DPS sostenidos
    assert _U7.SIEGE["free_structures"] == ("fabrica", "pylon", "balista") and _U7.SIEGE["kill_metal"] == 4
    # --- blanco: con el escudo activo se ignora el núcleo y se prioriza el Generador (luego torretas y unidades)
    tw7 = WorldRefs(bounds=pygame.Rect(0, 0, 3000, 2000))
    f7 = _EF7(Vector2(2660, 1000), tw7)
    f7.apply_phase(2)
    f7.update(25.0)
    assert f7.shielded
    dr7 = _DC7["attack"](Vector2(2660, 1000) + Vector2(-60, 0), dict(_U7.DRONE_TYPES["attack"]), Vector2(0, 0))   # pegado al núcleo
    tw7.drones.add(dr7)
    foe7 = dr7._order_foe(tw7, 400)
    assert foe7 is not None and foe7 is not f7.core and not getattr(foe7, "shielded", False)                 # nunca el núcleo blindado
    assert foe7 is f7.generator                                                                              # el Generador va primero
    f7.generator.take_damage(10 ** 6)
    assert not f7.shielded
    foe7b = dr7._order_foe(tw7, 400)
    assert foe7b is not None and foe7b is not f7.generator                                                    # sin escudo, el núcleo vuelve a ser blanco válido
    for b_ in list(f7.buildings):
        if b_.kind != "extractor":
            b_.take_damage(10 ** 6)
    f7.update(0.1)
    assert dr7._order_foe(tw7, 400) is not None                                                              # sin escudo, el núcleo ya es blanco
    # --- con el escudo activo, un asalto de 8 drones ya no malgasta el fuego en el núcleo
    random.seed(1)                                   # mapa del asedio fijo: el resultado no depende del azar de las pruebas previas
    game.new_campaign()
    r7 = game.resources
    r7.metal = 5000
    game.machine.transition(GameState.SIEGE)
    s7 = game.machine.active
    while s7.dialogue.blocking_active:
        s7.dialogue.advance()
    s7.clock.update = lambda dt: []
    s7.clock.pop_orders = lambda: []
    s7.fortress.apply_phase(2)
    s7.fortress.update(25.0)
    absorbed7 = [0.0]
    orig7 = s7.fortress.core.take_damage


    def tracked7(amount, direction=None):
        if s7.fortress.core.shielded:
            absorbed7[0] += amount
        return orig7(amount, direction)


    s7.fortress.core.take_damage = tracked7
    for k_ in range(10):
        d_ = _DC7["attack"](s7.CC_POS + Vector2(120, -60 + 14 * k_), dict(_U7.DRONE_TYPES["attack"]), s7.CC_POS + Vector2(120, 0))
        s7.world.drones.add(d_)
        s7.all_sprites.add(d_)
    s7.issue_attack_move(s7.FORTRESS_POS)
    for _ in range(int(150 / 0.1)):
        s7.update(0.1)
        if s7.victory:
            break
    assert absorbed7[0] == 0 and s7.victory                                                                  # nada al escudo y cae la fortaleza
    # --- chatarra directa por baja en el asedio (4 por baja, sin recoger nada)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r7 = game.resources
    r7.metal = 1000
    game.machine.transition(GameState.SIEGE)
    s7 = game.machine.active
    while s7.dialogue.blocking_active:
        s7.dialogue.advance()
    m7, k7 = r7.metal, s7.kills
    for i_ in range(5):
        e_ = s7._spawn_enemy("scout", "core", i_)
        e_.take_damage(10 ** 6)
    assert r7.metal - m7 == 5 * 4 and s7.kills - k7 == 5                                                      # +4 de chatarra por baja
    # --- la Balista se construye en el asedio sin haber ganado el mapa 1
    s7.build_choice = "balista"
    before7 = len(s7.sites)
    spot7 = next(s7.CC_POS + Vector2(dx_, dy_) for dx_ in range(-300, 301, 40) for dy_ in range(-300, 301, 40)
                 if s7._can_place("balista", s7._ghost_rect("balista", s7.CC_POS + Vector2(dx_, dy_))))
    s7._try_build(spot7)
    s7.build_choice = None
    assert len(s7.sites) == before7 + 1 and s7.sites[-1].btype == "balista"
    game.machine.transition(GameState.MENU)
    assert not r7.structure_unlocked("balista")                                                              # fuera del asedio sigue bloqueada


def test_038_op_4_persistente_drones_vivos_en_la_base_central_ariete(game):
    """Op 4 persistente, drones vivos en la Base Central, Ariete derribable y AURA de combate"""
    screens = game.machine.screens
    # --- 1) los planos de la Op 4 persisten: checkpoint, guardado y carga del perfil
    game.new_campaign()
    r21 = game.resources
    r21.campaign_run.player_name, r21.campaign_run.named = "Neo21", True
    r21.finish_op("tech", 0, module=True, blueprints=True)
    assert r21.campaign_run.factory_blueprints and r21.command_module
    snap21 = r21.snapshot()
    assert snap21["factory_blueprints"] is True
    r21.campaign_run.factory_blueprints = False
    r21.restore(snap21)
    assert r21.campaign_run.factory_blueprints                                                # el checkpoint no los pierde
    old21 = r21.snapshot()
    old21["factory_blueprints"] = False
    r21.restore(old21)
    assert r21.campaign_run.factory_blueprints                                                # uno más antiguo tampoco los quita
    path21 = _sv21.save_game(r21, "ACT_2_BASE", folder=SAVE_TMP)
    rl21 = ResourceManager()
    _sv21.apply_save(rl21, _sv21.read(path21))
    assert rl21.campaign_run.factory_blueprints and rl21.factory_blueprints and rl21.command_module
    # --- 2) sin la Op 4, el Búnker y su consola lo dicen claro (con tono de error)
    assert _DEN21 == _OP4 == "Requiere planos de Op 4: Complejo Tecnológico"
    game.new_campaign()
    r21 = game.resources
    r21.vulcano_online = True
    r21.incursion_level = 2                                                                   # Fábrica desbloqueada (Op 1)
    r21.metal, r21.cores = 1000, 5
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm21 = screens[GameState.BASE_MANAGEMENT]
    t21 = _t21.monotonic()
    left_click(game, bm21.bunker_site.pos)
    assert not r21.bunker_built and (r21.metal, r21.cores) == (1000, 5)
    assert any(_OP4 in ln_.text for ln_ in bm21.dialogue.lines) and _au21.played("error", t21)
    assert any(_OP4 in r_[1] for r_ in bm21.bunker_hover_card(bm21.bunker_site.pos)[1]["rows"] if r_[0] == "text")
    r21.command_module = True
    left_click(game, bm21.bunker_site.pos)
    assert r21.bunker_built and bm21.bunker_console is not None
    bm21.dialogue.clear()
    t21 = _t21.monotonic()
    bm21.bunker_console.interact(bm21)                                                        # Búnker sí, planos no
    assert not bm21.siege_prompt and any(_OP4 in ln_.text for ln_ in bm21.dialogue.lines) and _au21.played("error", t21)
    # --- 3) la Fábrica de la base fabrica drones de verdad: aparecen junto a ella, se seleccionan y obedecen
    r21.metal = 2000
    assert build_bm(bm21, "pylon", (520, 600)) and build_bm(bm21, "fabrica", (640, 720))
    f21 = next(iter(bm21.world.factories))
    assert f21.built and f21.is_powered
    bm21.open_menu(f21)
    assert "Se ensambla en esta Fábrica" in bm21.menu.options[0]["desc"]
    bm21.close_menu()
    assert bm21.order_drone(f21, "attack") and bm21.order_drone(f21, "bomber") and bm21.order_drone(f21, "recon")
    step(game, int(60 * (f21.stats["production_time"] * 3 + 2)))
    kinds21 = sorted(d_.kind for d_ in bm21.world.drones)
    assert kinds21 == ["attack", "bomber", "recon"], kinds21
    assert all(d_ in bm21.all_sprites for d_ in bm21.world.drones)                            # se ven en el mapa
    assert all(d_.pos.distance_to(f21.pos) < 160 for d_ in bm21.combat_drones())             # esperan junto a ella
    assert sorted(e_["type"] for e_ in r21.campaign_run.drone_data) == ["attack", "bomber", "recon"]       # ya cuentan en la campaña
    att21 = next(d_ for d_ in bm21.world.drones if d_.kind == "attack")
    bomb21 = next(d_ for d_ in bm21.world.drones if d_.kind == "bomber")
    rec21 = next(d_ for d_ in bm21.world.drones if d_.kind == "recon")
    sp21 = bm21.camera.to_screen(att21.pos)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(int(sp21.x), int(sp21.y))))
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(int(sp21.x), int(sp21.y))))
    assert bm21.selected_drones() == [att21]                                                  # clic: un dron
    box_a = bm21.camera.to_screen(f21.pos) - Vector2(250, 250)
    box_b = bm21.camera.to_screen(f21.pos) + Vector2(250, 250)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(int(box_a.x), int(box_a.y))))
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(int(box_b.x), int(box_b.y)), rel=(1, 1), buttons=(1, 0, 0)))
    game.machine.draw(game.screen)                                                            # caja de selección dibujada
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(int(box_b.x), int(box_b.y))))
    assert set(bm21.selected_drones()) == {att21, bomb21} and rec21 not in bm21.selected_drones()   # caja: los de combate
    goal21 = bm21.camera.to_world((300, 200))
    assert bm21.structure_at(goal21) is None and bm21.site_under(goal21) is None
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(300, 200)))
    assert att21.order is not None and bomb21.order is not None
    step(game, 60 * 6)
    assert att21.pos.distance_to(goal21) < 80 and bomb21.pos.distance_to(goal21) < 80 and att21.order_arrived
    game.machine.draw(game.screen)                                                            # anillos de selección
    press(game, pygame.K_ESCAPE)
    assert bm21.selected_drones() == []
    # clic sobre una estructura sigue siendo reparar (la selección no lo tapa)
    pyl21 = next(iter(bm21.world.pylons))
    pyl21.hp = pyl21.max_hp - 30
    left_click(game, pyl21.pos)
    assert pyl21.hp == pyl21.max_hp and bm21.selected_drones() == []
    # --- 4) la escuadra viaja fiel: al Acto 2 al desplegar y al asedio desde la consola del Búnker
    att21.hp = att21.max_hp - 25
    r21.factory_blueprints = True
    bm21.deploy()
    assert game.machine.current_state is GameState.ACT_2_BASE
    assert [round(e_["hp"]) for e_ in r21.campaign_run.drone_data if e_["type"] == "attack"] == [round(att21.max_hp - 25)]
    game.machine.transition(GameState.ACT_2_SETUP)
    a21 = screens[GameState.ACT_2_SETUP]
    assert sorted(d_.kind for d_ in a21.factory_drones()) == ["attack", "bomber", "recon"]
    assert round(next(d_ for d_ in a21.factory_drones() if d_.kind == "attack").hp) == round(att21.max_hp - 25)
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm21 = screens[GameState.BASE_MANAGEMENT]
    assert sorted(d_.kind for d_ in bm21.world.drones) == ["attack", "bomber", "recon"]       # vuelven a la base (sin duplicarse)
    bm21.request_siege()
    assert bm21.siege_prompt
    bm21._launch_siege()
    assert game.machine.current_state is GameState.SIEGE
    sg21 = game.machine.active
    assert sorted(d_.kind for d_ in sg21.factory_drones()) == ["attack", "bomber", "recon"]
    assert all(d_.pos.distance_to(sg21.CC_POS) < 400 for d_ in sg21.factory_drones())          # junto al nuevo Centro de Control
    game.machine.transition(GameState.MENU)
    # --- 5) Ariete: 680 HP y -45% de frente: el fuego concentrado lo derriba
    grp21 = pygame.sprite.Group()
    ram21 = Enemy("ariete", (0, 0), (1, 0), grp21)
    grp21.add(ram21)
    ram21.facing = 0.0
    assert ram21.max_hp == 680 and abs(ram21.mitigate(100, Vector2(-1, 0)) - 55.0) < 1e-6
    hits21 = 0
    while ram21.alive() and hits21 < 200:
        ram21.take_damage(14, Vector2(-1, 0))                                                 # torreta ligera, siempre de frente
        hits21 += 1
    assert ram21.hp <= 0 and hits21 <= 90, hits21                                            # antes, 340 disparos de frente
    # --- 6) piezas de AURA: con 6/6 no caen más; la sobrante da chatarra y núcleos
    a21 = new_act2(game, metal=500)
    r21 = game.resources
    r21.chassis_found = C.CHASSIS_TOTAL_PARTS
    parts0, scraps0, cores0 = len(a21.world.parts), len(a21.world.scraps), len(a21.world.core_items)
    a21._on_enemy_death(Enemy("ariete", (900, 600), a21.CC_POS, a21.world.enemies))
    assert len(a21.world.parts) == parts0 and len(a21.world.scraps) > scraps0 and len(a21.world.core_items) > cores0
    r21.chassis_found = C.CHASSIS_TOTAL_PARTS - 1
    a21._on_enemy_death(Enemy("ariete", (900, 600), a21.CC_POS, a21.world.enemies))
    a21._on_enemy_death(Enemy("ariete", (900, 600), a21.CC_POS, a21.world.enemies))
    assert len(a21.world.parts) == parts0                    # tampoco a 5/6: las piezas llegan con los premios de las bases
    # --- 6b) piezas de AURA al ritmo de la campaña: el premio es la SIGUIENTE pieza, y cada una instalada da una habilidad
    r21.chassis_found = 2                                                     # las 2 del Acto 1
    _shown = a21.reward_display(U.REWARD_DEFINITIONS["AURA_PART_1"], r21)      # premio de AURA del mapa 1
    assert _shown["name"].startswith("Pieza de AURA 3/6") and _shown["description"] == U.AURA_PART_INFO[2][1], _shown
    assert a21.reward_display(U.REWARD_DEFINITIONS["PLAYER_UPGRADE_1"], r21) is U.REWARD_DEFINITIONS["PLAYER_UPGRADE_1"]
    _spd0 = _fac.drone_stats("attack")["speed"]
    _m21 = a21.world.mods
    r21.chassis_installed = 0
    _ac.apply(r21, mods=_m21)
    assert (_m21.aura_turret_damage, _m21.repair_cost_mult, _m21.drone_speed) == (0.0, 1.0, 0.0)
    r21.chassis_installed = 5
    _ac.apply(r21, mods=_m21)
    assert _m21.aura_turret_damage == 0.10 and _m21.repair_cost_mult == 0.70 and _fac.drone_stats("attack", mods=_m21)["speed"] == round(_spd0 * 1.15)
    # pieza 5/6 instalada con drones ya desplegados: también ellos aceleran (y vuelven a su velocidad si se quita)
    r21.chassis_installed = 4
    _ac.apply(r21, mods=_m21)
    _dra = _DCa["attack"](Vector2(500, 500), _fac.drone_stats("attack", mods=_m21), home=Vector2(500, 500))
    assert _dra.speed == _spd0
    r21.chassis_installed = 5
    _ac.apply(r21, mods=_m21)
    _ac.refresh_drones([_dra], _m21)
    assert _dra.speed == _dra.stats["speed"] == round(_spd0 * 1.15)
    _ac.refresh_drones([_dra], _m21)
    assert _dra.speed == round(_spd0 * 1.15)                                  # no se acumula
    r21.chassis_installed = 0
    _ac.apply(r21, mods=_m21)
    _ac.refresh_drones([_dra], _m21)
    assert _dra.speed == _spd0
    r21.chassis_installed = 5                                                 # el resto del bloque sigue con 5/6
    _ac.apply(r21, mods=_m21)
    _tw = next((b_ for b_ in a21.world.structures if getattr(b_, "damage", 0)), None)
    if _tw is not None:
        assert abs(_tw.hit_damage - _tw.damage * (1 + _m21.reward_turret_damage + 0.10)) < 1e-9
    # 1/6: aviso de la próxima oleada, una sola vez
    a21.aura_warned = set()
    a21.wave.phase, a21.wave.timer = "break", U.AURA_CHASSIS["warn_lead"] - 2
    _nxt = a21.wave.wave + 1
    a21._aura_wave_warning()
    a21._aura_wave_warning()
    assert a21.aura_warned == {_nxt}
    r21.chassis_installed = 0
    a21.aura_warned = set()
    a21._aura_wave_warning()
    assert not a21.aura_warned                                                # sin la pieza 1, no hay aviso
    _ac.apply(r21, mods=_m21)
    assert _m21.aura_turret_damage == 0.0 and _fac.drone_stats("attack", mods=_m21)["speed"] == _spd0
    # premio de dron que ya habías comprado: se devuelve la aleación
    r21.drone_upgrades.add("Damage_Attack")
    _al0 = r21.alloy
    r21.reward_tracker.add_reward("DRONE_UPGRADE_ATTACK")
    a21._apply_reward_upgrade("DRONE_UPGRADE_ATTACK")
    assert r21.alloy == _al0 + U.DRONE_UPGRADES["Damage_Attack"]["alloy"]
    # chasis completo: la pieza de reserva del mapa 5 se convierte en núcleos, con su propio texto
    r21.chassis_found = C.CHASSIS_TOTAL_PARTS
    _c0 = r21.cores
    assert "reserva" in a21._apply_reward({"type": "AURA_PART", "id": "AURA_PART_6"}) and r21.cores == _c0 + U.CAMPAIGN_REWARD_FALLBACK["cores"]
    # --- 7) AURA 6/6: unidad de combate que dispara (Acto 2) y escolta al Operador (incursión)
    wa21 = WorldRefs()
    wa21.core = a21.core
    aura21 = _AD21(a21.CC_POS + Vector2(0, -60))
    foe21 = Enemy("soldier", aura21.pos + Vector2(120, 0), a21.CC_POS, wa21.enemies)
    wa21.enemies.add(foe21)
    hp21 = foe21.hp
    for _ in range(60 * 3):
        aura21.update(1 / 60, wa21)
    assert foe21.hp < hp21 and aura21.shots >= 3                                              # láser activo
    surf21 = pygame.Surface((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
    aura21.beam_to = Vector2(foe21.pos)
    aura21.draw_overlay(surf21, aura21.rect, Vector2())
    r21.chassis_installed = C.CHASSIS_TOTAL_PARTS
    assert r21.aura_drone
    game.machine.transition(GameState.MENU)
    game.resources.chassis_installed = C.CHASSIS_TOTAL_PARTS
    game.resources.initial_done = True
    game.machine.transition(GameState.INCURSION, op="recon")
    inc21 = screens[GameState.INCURSION]
    dismiss(game)
    assert inc21.aura_drone is not None and inc21.aura_drone in inc21.world.drones
    teleport(inc21, inc21.player.pos + Vector2(200, 0))
    step(game, 120)
    assert inc21.aura_drone.pos.distance_to(inc21.player.pos) < 140 and inc21.aura_drone.activity in (
        "Escoltando al Operador", "Interceptando enemigos")                                   # vuela de escolta
    game.machine.transition(GameState.MENU)


def test_062_incursion_alijo_de_plasma_extractor_de_riesgo_y_nucleos_en(game):
    """Incursión: alijo de plasma, extractor de riesgo y núcleos en riesgo hasta extraer"""
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.INCURSION, op="convoy")                          # mapa económico de nivel 2: con extractor
    sc = game.machine.active
    dismiss(game)
    res = game.resources
    assert sc.plasma_cache is not None and sc.plasma_point is not None and sc.loot_cores == 0
    assert sc.plasma_cache.pos == sc.level.marker("plasma_cache") and sc.plasma_point.pos == sc.level.marker("plasma_extractor")
    assert not any(c[1] == C.CYAN for c in sc.radar_targets())                       # sin escaneo táctico (chasis < 3/6) no
    res.chassis_installed = 3
    assert any(c[1] == C.CYAN for c in sc.radar_targets())                           # con 3/6, AURA los marca en el radar
    res.chassis_installed = 0
    # alijo de plasma: 1-3 núcleos, en riesgo hasta extraer
    teleport(sc, sc.plasma_cache.pos + Vector2(0, 40))
    step(game, 2)
    press(game, pygame.K_e)
    assert 1 <= sc.loot_cores <= 3 and not sc.plasma_cache.enabled and res.cores == 0
    press(game, pygame.K_e)
    assert 1 <= sc.loot_cores <= 3                                                      # no se saquea dos veces
    got = sc.loot_cores
    # extractor de plasma: hay que mantenerse 4 s; al empezar la guardia entera da la alarma
    pp = sc.plasma_point
    guards = [e for e in sc.world.enemies if e.pos.distance_to(pp.pos) < 700]
    assert guards
    for e in guards:
        e.chasing = False                                      # los guardias que vieron al Operador junto al alijo se calman
    teleport(sc, pp.pos)
    for _ in range(60 * 2):
        sc.player.hp = sc.player.max_hp
        step(game, 1)
    assert 0.4 < pp.progress < 0.6 and not pp.done and all(e.chasing for e in guards)   # alarma y captura a medias
    teleport(sc, pp.pos + Vector2(400, 0))
    step(game, 60)
    assert pp.progress < 0.3                                                            # salir de la zona la hace retroceder
    teleport(sc, pp.pos)
    for _ in range(60 * 6):
        sc.player.hp = sc.player.max_hp
        step(game, 1)
        if pp.done:
            break
    assert pp.done and sc.loot_cores == got + 5 and res.cores == 0                       # +5 núcleos, aún en riesgo
    game.machine.draw(game.screen)
    # morir: se conserva la mitad (redondeada); extraer: todo
    sc.loot_cores = 5
    sc.loot = 0
    sc.on_fail_timeout()
    assert sc.fail_menu and res.cores == 0                                               # primero la pantalla de fallo
    sc.back_to_base()
    assert res.cores == 2 and any("fallida" in h for h in res.history)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.incursion_level = 1
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.INCURSION, mode="initial")
    sc = game.machine.active
    assert sc.plasma_cache is not None and sc.plasma_point is None                       # nivel 1: sin extractor de plasma
    sc.loot_cores = 3
    sc.loot = 40
    sc._extract()
    assert game.resources.cores == 3 and any("3 núcleos" in h for h in game.resources.history)
    assert "núcleos" in game.report[0]


def test_081_prioridad_2_chasis_de_aura_escaneo_3_6_dron_6_6_iman(game):
    """Prioridad 2: chasis de AURA (escaneo 3/6, dron 6/6), Imán + Recolector, diálogos y victoria"""
    # escaneo táctico: con 3/6 el radar de la incursión marca todos los depósitos, el alijo de plasma y el extractor (⚡)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.ACT_2_BASE)
    game.machine.transition(GameState.INCURSION, op="recovery")                        # mapa económico con extractor de plasma
    inc_p = game.machine.active
    dismiss(game)
    assert not game.resources.aura_scan
    plain = inc_p.radar_targets()
    assert len(plain) == 2 and not any(len(t_) > 2 for t_ in plain)                     # sin escaneo: depósito cercano + baliza
    game.resources.chassis_installed = 3
    assert game.resources.aura_scan and not game.resources.aura_drone
    scan = inc_p.radar_targets()
    assert any(len(t_) > 2 and t_[2] == "energy" for t_ in scan)                        # extractor de plasma con icono ⚡
    assert sum(1 for t_ in scan if t_[1] == C.YELLOW and len(t_) == 2) == sum(1 for c_ in inc_p.caches if c_.enabled)
    game.machine.draw(game.screen)                                                       # el radar dibuja el icono
    # Dron Explorador: detecta chatarra a 450 px (el Módulo Imán ya no existe)
    assert ReconDrone((0, 0), _ds("recon")).scan_range == 450
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    a2 = new_act2(game, metal=500)
    assert not hasattr(a2.player, "magnet_radius")
    assert build(a2, "fabrica", (640, 720))
    a2.factory.build_left = 0
    assert a2.factory._spawn_drone("recon").scan_range == 450
    # dron AURA (6/6): aparece al empezar la primera oleada, pulso EMP cada 5 s si hay 2 de energía libre
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    a2 = new_act2(game, metal=500, before=lambda r_: setattr(r_, "chassis_installed", 6))
    w = a2.world
    assert a2.aura_drone is None
    a2.wave.timer = 0.01
    step(game, 3)
    aura = a2.aura_drone
    assert aura is not None and aura.alive() and aura in w.drones and aura.max_hp == 150
    foes_a = []
    for i_ in range(3):
        e_ = Enemy("scout", aura.pos + Vector2(30 + i_ * 10, 0), a2.CC_POS, w.enemies)
        foes_a.append(e_)
    tank_a = Enemy("tank", aura.pos + Vector2(0, 30), a2.CC_POS, w.enemies)
    far_a = Enemy("scout", aura.pos + Vector2(400, 0), a2.CC_POS, w.enemies)
    grp_a = pygame.sprite.Group(foes_a + [tank_a, far_a])
    class _W:
        pass
    fake_w = _W()
    fake_w.enemies, fake_w.core = grp_a, a2.core
    aura.pulse_timer = 0.0
    aura.energy_ok = lambda cost: cost == 2
    aura.update(1 / 60, fake_w)
    assert aura.pulses == 1 and all(e_.slow_timer > 1.4 and abs(e_.slow_factor - 0.40) < 1e-9 for e_ in foes_a)
    assert tank_a.slow_timer == 0 and far_a.slow_timer == 0                              # ni tanques ni fuera del radio
    assert abs(aura.pulse_timer - 5.0) < 1e-6
    aura.pulse_timer = 0.0
    aura.energy_ok = lambda cost: False                                                  # sin energía libre: no pulsa
    aura.update(1 / 60, fake_w)
    assert aura.pulses == 1 and abs(aura.pulse_timer - 1.0) < 1e-6
    aura.take_damage(999)
    step(game, 2)
    assert game.resources.aura_drone_lost and not aura.alive()
    a2._deploy_aura()
    assert a2.aura_drone is aura                                                         # no reaparece en el acto
    # diálogos contextuales: déficit de energía (AURA analiza, VULCANO estalla) y muro blindado destruido (solo VULCANO)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    a2 = new_act2(game, metal=5000, vulcano=True)
    w = a2.world
    a2.dialogue.clear()
    a2.energy_free = lambda: 5
    step(game, 2)
    said = [(ln_.sender, ln_.text) for ln_ in a2.dialogue.lines]
    assert ("AURA", "Alerta. Fallo de red detectado. Capacidad insuficiente.") in said
    assert ("VULCANO", "¡Maldita sea! Circuitos sobrecargados... ¡Desactiva algo!") in said
    n_lines = len(a2.dialogue.lines)
    step(game, 30)
    assert len(a2.dialogue.lines) <= n_lines                                             # no se repite (enfriamiento)
    del a2.energy_free
    a2.dialogue.clear()
    assert build(a2, "wall", (460, 500))
    wl_p = next(iter(w.walls))
    wl_p.apply_wall_level(2)
    wl_p.take_damage(99999)
    for _ in range(60):
        step(game, 1)
        if not wl_p.alive():
            break
    assert ("VULCANO", "Ese blindaje... el metal desperdiciado... mierda.") in [(ln_.sender, ln_.text) for ln_ in a2.dialogue.lines]
    assert not any(ln_.sender == "AURA" and "blindaje" in ln_.text for ln_ in a2.dialogue.lines)
    a2.dialogue.clear()
    assert build(a2, "wall", (500, 500))
    wl_q = next(iter(w.walls))
    wl_q.take_damage(99999)
    step(game, 60)
    assert not any(ln_.sender == "VULCANO" for ln_ in a2.dialogue.lines)                 # un muro básico no le duele
    # victoria diferenciada según el chasis
    rv = ResourceManager()
    rv.chassis_installed = 6
    assert victory_texts(rv)[0] == "CHASIS DE AURA COMPLETADO. AURA ESTÁ LIBRE."
    rv.chassis_installed = 4
    assert victory_texts(rv)[0] == "CHASIS INCOMPLETO. AURA SIGUE SIN CUERPO, SOLO EN TU TRAJE."
    for n_v in (4, 6):
        game.resources.chassis_installed = n_v
        game.machine.transition(GameState.VICTORY)
        game.machine.draw(game.screen)
        for txt_v in victory_texts(game.resources)[:2]:
            assert game.hud.fonts["l"].size(txt_v)[0] < 1280 or game.hud.fonts["m"].size(txt_v)[0] < 1280
    game.machine.transition(GameState.MENU)


def test_084_prioridad_3_b_mapas_de_campana_menu_bases_escalables_y(game):
    """Prioridad 3.B: mapas de campaña, menú, bases escalables y pantalla de victoria"""
    screens = game.machine.screens
    assert list(CM) == ["map_1_infiltration", "map_2_push", "map_3_siege", "map_4_convergence", "map_5_nexus"]
    assert [CM[k]["difficulty"] for k in CM] == ["easy", "medium", "hard", "hard", "hard"]
    assert [CM[k]["map_size"] for k in CM] == [(2000, 1500), (2250, 1750), (2500, 2000), (2750, 2000), (3000, 2250)]
    assert [CM[k]["enemy_bases"] for k in CM] == [1, 2, 3, 4, 5]
    assert all(len(CM[k]["enemy_spawn_positions"]) == CM[k]["enemy_bases"] >= len(CM[k]["rewards"]) for k in CM)
    assert [len(CM[k]["stages"]) for k in CM] == [2, 2, 3, 3, 3]                       # etapas: 2 en los mapas 1-2, 3 en el resto
    assert [U.map_reward_ids(CM[k])[-1].startswith("AURA_PART") for k in CM] == [True, True, True, False, True]   # la pieza, al cerrar el mapa (Convergencia no guarda)
    assert [CM[k]["total_duration"] for k in CM] == [600, 900, 1200, 1500, 1800] and all(CM[k]["break_time"] == 20 for k in CM)
    assert CM["map_3_siege"]["foundry"] and not CM["map_1_infiltration"].get("foundry")
    assert CM["map_5_nexus"]["foundry"] and not CM["map_4_convergence"].get("foundry")
    # mapas 4 y 5: mezcla "elite" (Arietes en las pequeñas grandes, Tanques cada 6 en las grandes) y los premios que faltaban
    assert U.campaign_wave_roster(7, "elite").count("ariete") == 1 and U.campaign_wave_roster(7, "hard").count("ariete") == 0
    assert U.campaign_wave_roster(12, "elite", big=True).count("tank") == 2
    _m4 = U.campaign_wave_entry(CM["map_4_convergence"], 6)
    assert _m4[0] == "big" and _m4[1] == 10 and "tank" in _m4[2] and _m4[2].count("ariete") >= 1
    _all_rw = [rid for k in CM for rid in U.map_reward_ids(CM[k])]
    assert sorted(_all_rw) == sorted(set(U.REWARD_DEFINITIONS) - {"AURA_PART_4", "AURA_PART_5"}) and len(_all_rw) == len(set(_all_rw))   # 14 de 16: piezas en los mapas 1, 2, 3 y 5
    assert [CM[k].get("label") for k in CM] == [None, None, None, "EXTREMO", "EXTREMO"]
    assert _EB((0, 0), "medium").garrison_key == "medium" and _EB((0, 0), "medium", garrison_key="medium_guard").garrison_key == "medium_guard"
    assert sum(1 for k_, _, r_g in U.ENEMY_BASES["garrison"]["medium_guard"] if r_g == "sentinel" and k_ == "torreta_pesada") == 2
    assert set(U.ENEMY_BASES["garrison_hp"]) <= set(U.ENEMY_BASES["garrison"])
    for k in CM:                                                       # cada mapa tiene plan de oleadas y todo dentro del mapa
        sc_ = Scenario(k)
        assert len(sc_.plan) == U.campaign_assault_after(CM[k]) and sc_.total_duration
        assert all(0 < p_.x < sc_.w and 0 < p_.y < sc_.h for p_, _ in sc_.base_slots) and 0 < sc_.cc_pos.x < sc_.w
    assert Scenario(None).classic and Scenario("nope").classic and Scenario(None).size == (C.ACT2_W, C.ACT2_H)
    assert [sum(1 for lab, _, _ in Scenario("map_1_infiltration").plan if lab == "big")] == [2]      # 1ª vuelta: 7 pequeñas + 2 grandes
    assert len(Scenario("map_1_infiltration").plan[0][2]) == 1                       # mapa 1, oleada 1: 1 enemigo
    assert len(U.campaign_wave_entry(CM["map_3_siege"], 24)[2]) == 20                 # la 4ª grande: 20
    assert len(U.campaign_wave_entry(CM["map_3_siege"], 30)[2]) == 24                 # agotada la lista, +4 por vuelta
    assert len(U.campaign_wave_entry(CM["map_3_siege"], 300)[2]) == U.CAMPAIGN_WAVE_CAP  # nunca pasa del tope
    m1_ = [len(U.campaign_wave_entry(CM["map_1_infiltration"], n_)[2]) for n_ in range(1, 19)]
    assert m1_ == [1, 1, 2, 3, 2, 3, 3, 5, 3, 3, 3, 8, 5, 4, 5, 10, 6, 5], m1_        # mapa 1: grande cada 3; crecen por vuelta
    assert U.campaign_wave_entry(CM["map_1_infiltration"], 4)[0] == "big"             # la 1ª grande del mapa 1: oleada 4 (~1:30)
    # Ajuste de dificultad: asalto del mapa 3 cada 40 s y respiro de 30 s al caer una base (WaveManager.grant_respite)
    _wm = WaveManager(None, 1, (0, 0), None, generator=_WG(CM["map_3_siege"]), plan=U.campaign_wave_plan(CM["map_3_siege"]))
    assert _wm.raid_interval == 40.0 and WaveManager(None, 1, (0, 0), None).raid_interval == C.ASSAULT_RAID_INTERVAL
    _wm.phase, _wm.raid_timer = "assault", 3.0
    assert _wm.grant_respite(30) and _wm.raid_timer == 30 and ("respite", 30) in _wm.pop_events()
    _wm.raid_timer = 50.0
    _wm.grant_respite(30)
    assert _wm.raid_timer == 50.0                                                     # nunca acorta lo que ya faltaba
    _wm.phase, _wm.timer = "break", 4.0
    _wm.grant_respite(30)
    assert _wm.timer == 30
    _wm.phase = "wave"
    _wm.grant_respite(30)
    assert _wm.respite_pending == 30 and _wm.phase == "wave"                          # la oleada en curso sigue
    assert not _wm.grant_respite(0)


    # --- menú: navegación con teclado y ratón
    game.machine.transition(GameState.MENU)
    menu = campaign_menu(game)
    assert game.machine.current_state is GameState.CAMPAIGN_MENU and len(menu.buttons) == 6
    assert menu.current_index == 0 and menu.buttons[0]["selected"] and menu.buttons[0]["name"] == CM["map_1_infiltration"]["name"]
    press(game, pygame.K_UP)
    assert menu.current_index == 0                                                    # no se sale por arriba
    press(game, pygame.K_DOWN); press(game, pygame.K_DOWN)
    assert menu.current_index == 2 and menu.buttons[2]["selected"] and not menu.buttons[0]["selected"]
    assert [b_["visible"] for b_ in menu.buttons] == [True] * 4 + [False] * 2          # 4 filas a la vista
    for _ in range(7):
        press(game, pygame.K_DOWN)
    assert menu.current_index == 5 and menu.buttons[5]["key"] is None                # el último: Acto 2 clásico
    assert menu.scroll == 2 and [b_["visible"] for b_ in menu.buttons] == [False] * 2 + [True] * 4   # la lista se desplazó
    assert menu.buttons[5]["rect"].bottom <= C.WINDOW_HEIGHT - 60 and menu.buttons[3]["label"] == "EXTREMO"
    game.machine.draw(game.screen)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=5))
    assert menu.current_index == 0 and menu.scroll == 0                               # la rueda vuelve arriba
    game.machine.draw(game.screen)
    assert all(_CMS.summary(b_) for b_ in menu.buttons)
    press(game, pygame.K_ESCAPE)
    assert game.machine.current_state is GameState.ACT_2_BASE
    press(game, pygame.K_6)
    # Fase 6 · desbloqueo lineal: sin ganar el mapa 1, el 2 y el 3 tienen candado y no se inician (el clásico sí)
    assert [b_["locked"] for b_ in menu.buttons] == [False, True, True, True, True, False]
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu.buttons[1]["rect"].center))
    assert game.machine.current_state is GameState.CAMPAIGN_MENU and "BLOQUEADO" in menu.notice
    assert menu.start_campaign("map_3_siege") is False and game.machine.current_state is GameState.CAMPAIGN_MENU
    game.machine.draw(game.screen)                                                     # candados en pantalla
    game.campaign_run.completed_maps.add("map_1_infiltration")
    press(game, pygame.K_ESCAPE)
    press(game, pygame.K_6)
    assert [b_["locked"] for b_ in menu.buttons] == [False, False, True, True, True, False] and menu.notice == ""
    assert menu.buttons[0]["completed"]
    r_ = game.resources
    r_.campaign_time, r_.campaign_rewards = 55.0, ["x"]
    r_.act2_fog = b"old"
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu.buttons[1]["rect"].center))
    assert game.machine.current_state is GameState.ACT_2_SETUP and r_.campaign_map == "map_2_push"
    assert r_.campaign_time == 0 and r_.campaign_rewards == [] and r_.act2_fog is None   # empieza limpio
    # el Terminal sigue sin dejar pasar sin incursión inicial
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.ACT_2_BASE)
    press(game, pygame.K_6)
    assert game.machine.current_state is GameState.ACT_2_BASE

    # --- Acto 2 carga la configuración del mapa: tamaño, bases, oleadas y sin Fundición (mapas 1 y 2)
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 0)
    assert a2.scenario.key == "map_1_infiltration" and (a2.map_w, a2.map_h) == (2000, 1500) and a2.CC_POS == Vector2(1000, 1125)
    assert a2.foundry_core is None and a2.enemy_bases == [] and a2.stage_index == 0 and len(a2.stages) == 2   # etapa 1: sin base
    assert a2.stage_banner().startswith("Etapa 1/2 · Resistir")
    assert a2.wave.total_waves == 9 and a2.wave.endless and a2.wave.break_time == 20 and a2.wave.plan is a2.scenario.plan
    assert a2.game_map.rect.size == (2000, 1500) and a2.world.player is None
    assert a2.core.pos == Vector2(1000, 1125) and 590 < a2.campaign_time_left() <= 600 and a2.time_limit() == 600
    assert len(a2.deposit_list) == 4 and a2.deposit_list[3].pos == a2.CC_POS + Vector2(460, -430)      # 3 de la base + 1 exterior
    assert a2.map_rect.contains(a2.deposit_list[3].rect) and a2.deposit_list[3] in a2.world.deposits
    step(game, 3)
    assert game.resources.campaign_time > 0 and a2.campaign_time_left() < 600
    a2.paused = True
    t_before = game.resources.campaign_time
    step(game, 5)
    assert game.resources.campaign_time == t_before                                   # en pausa el reloj se detiene
    a2.paused = False
    game.machine.draw(game.screen)
    # oleadas desde bajo la base enemiga y con el tamaño del mapa
    a2.wave.timer = 0.01
    step(game, 5)
    assert a2.wave.wave == 1 and a2.wave.phase == "wave" and a2.wave.wave_kind == "small"
    assert len(a2.world.enemies) == 1 and next(iter(a2.world.enemies)).pos.y < 400        # nace bajo la base enemiga (arriba)\nstep(game, 400)\nassert next(iter(a2.world.enemies)).pos.y > 700                                        # y marcha hacia el Centro de Control
    zones_ = a2._base_zones()
    assert len(zones_) == 1 and zones_[0].centerx == 1000                             # sin base aún: borde norte, sobre el núcleo
    # etapa 1 del mapa 1: aguantar 4 oleadas; después aparece la base y se pasa a la etapa 2
    assert not a2.check_victory_condition()
    r_ = game.resources
    chassis0 = r_.chassis_found
    a2.stage_waves = 3
    step(game, 1)
    assert a2.stage_index == 0 and r_.campaign_stage == 0
    a2.stage_waves = 4
    step(game, 1)
    assert a2.stage_index == 1 and r_.campaign_stage == 1 and len(a2.enemy_bases) == 1 and a2.dialogue.lines[-1].sender == "AURA"
    assert a2.enemy_bases[0].pos == Vector2(1000, 188) and a2.enemy_bases[0].base_id == "base_1a" and a2.enemy_bases[0].index == 0
    assert a2.enemy_bases[0].difficulty == "easy" and a2.enemy_bases[0].on_destroyed == a2._on_enemy_base_destroyed
    assert a2.wave.respite_pending == U.STAGE_RESPITE or a2.wave.timer >= U.STAGE_RESPITE - 1   # respiro al empezar la etapa
    assert a2.time_limit() == 600 and game.checkpoints[SubAct.S2_1]["campaign_stage"] == 1      # el reloj del mapa sigue
    r_.campaign_stage_t = 400.0
    assert a2.time_limit() == 700                                                      # cada etapa, al menos su tiempo
    r_.campaign_stage_t = game.checkpoints[SubAct.S2_1]["campaign_stage_t"]
    assert len(game.checkpoints[SubAct.S2_1]["enemy_bases_state"]) == 1                          # checkpoint de la etapa 2
    assert r_.chassis_found == chassis0 and not a2.check_victory_condition()
    game.machine.draw(game.screen)                                                     # "Etapa 2/2" en el HUD
    # victoria del mapa 1: destruir su única base cierra la última etapa y trae la pieza de AURA
    raze(a2.enemy_bases[0])
    assert a2.check_victory_condition()
    step(game, 2)
    assert a2.victory and r_.chassis_found == chassis0 + 1 and r_.campaign_rewards == ["AURA_PART_1"]
    for _ in range(300):
        step(game, 1)
        if game.machine.current_state is GameState.VICTORY:
            break
    assert game.machine.current_state is GameState.VICTORY
    title_, line_, _c = victory_texts(game.resources)
    assert "Infiltración" in line_ and "FÁCIL" in line_.upper() or "EASY" in line_.upper()
    assert any("Mapa:" in s_ for s_ in game.end_stats) and any(f"/{C.CHASSIS_TOTAL_PARTS}" in s_ for s_ in game.end_stats)
    game.machine.draw(game.screen)

    # --- mapa 2: dos bases, premios por base (parte de AURA + nodo gratis del árbol), victoria con ambas
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 1)
    r_ = game.resources
    assert a2.scenario.key == "map_2_push" and len(a2.enemy_bases) == 1 and a2.foundry_core is None   # etapa 1: solo la del oeste
    assert [b_.difficulty for b_ in a2.enemy_bases] == ["medium"] and [b_.pos for b_ in a2.enemy_bases] == [Vector2(500, 188)]
    assert a2.enemy_bases[0].base_id == "base_2a" and a2.wave.total_waves == 9 and a2.wave.endless
    assert len(a2.scenario.base_zones(a2.enemy_bases)) == 1
    assert all(b_.garrison_key == "medium_guard" and len(b_.sentinels) == 2 for b_ in a2.enemy_bases)   # guarnición reforzada
    assert all(b_.generator.max_hp == 450 and all(t_.max_hp == 450 for t_ in b_.sentinels) for b_ in a2.enemy_bases)
    assert a2.wave.raid_interval == C.ASSAULT_RAID_INTERVAL                            # sin Fundición: sin asalto propio
    n_nodes, m_, c_ = len(r_.op_nodes), r_.metal, r_.cores
    ch0 = r_.chassis_found
    raze(a2.enemy_bases[0])
    assert r_.chassis_found == ch0 and r_.campaign_rewards == ["PLAYER_UPGRADE_1"]     # la pieza de AURA llega al final
    assert len(a2.scenario.base_zones(a2.enemy_bases)) == 0                           # la base caída ya no genera enemigos
    assert not a2.check_victory_condition()
    # premio a elegir: quedan objetivos, así que la partida se congela con 3 ventajas distintas
    assert a2.boon_offer is not None and len(set(a2.boon_offer["ids"])) == U.BOON_CHOICES
    assert set(a2.boon_offer["ids"]) <= set(U.BASE_BOONS)
    t_ = a2.wave.timer
    step(game, 30)
    assert a2.wave.timer == t_ and a2.boon_offer["timer"] < U.BOON_AUTO_PICK          # congelada; solo corre la cuenta atrás
    game.machine.draw(game.screen)
    assert len(a2.boon_rects) == U.BOON_CHOICES
    assert all(a2.boon_context(b) for b in U.BASE_BOONS)                             # cada tarjeta dice qué cambia ahora
    assert a2.boon_context("botin") == f"Chatarra: {r_.metal} -> {r_.metal + U.BASE_BOONS['botin']['scrap']}"
    a2.offer_boons(list(U.BASE_BOONS)[:U.BOON_CHOICES])
    game.machine.draw(game.screen)                                                    # las 5 tarjetas se dibujan sin errores
    a2.offer_boons(list(U.BASE_BOONS)[-U.BOON_CHOICES:])
    game.machine.draw(game.screen)
    a2.offer_boons(["botin", "red", "municion"])
    press(game, pygame.K_9)                                                           # otras teclas: tragadas, sin efecto
    assert a2.boon_offer is not None
    cap_ = a2.energy_capacity()
    press(game, pygame.K_2)                                                           # 2 = Red sobrecargada
    assert a2.boon_offer is None and a2.boon_energy == 20 and a2.energy_capacity() == cap_ + 20
    a2.offer_boons(["municion", "botin", "red"])
    game.machine.draw(game.screen)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=a2.boon_rects[0].center))
    assert a2.boon_offer is None and a2.world.mods.reward_turret_damage == 0.25     # clic en la tarjeta: Munición
    a2.offer_boons(["escuadron", "botin", "red"])
    m_bn = r_.metal
    assert a2.take_boon(0) == "escuadron" and r_.metal == m_bn + 2 * U.DRONE_TYPES["attack"]["cost"]   # sin Fábrica: su valor
    a2.offer_boons(["reparacion", "botin", "red"])
    a2.core.hp = 1
    assert a2.take_boon(0) == "reparacion" and a2.core.hp == a2.core.max_hp
    a2.offer_boons(["botin", "red", "municion"])
    a2.boon_offer["timer"] = 0.01
    m_bn = r_.metal
    step(game, 2)                                                                     # sin elegir: se toma la primera
    assert a2.boon_offer is None and r_.metal == m_bn + U.BASE_BOONS["botin"]["scrap"]
    # FORJA, la IA de la Fundición, habla por la consola; cada pieza del chasis le devuelve un recuerdo a AURA
    assert _SC["FORJA"] == C.RED and _SR["FORJA"] == "IA de la Fundición Renegada"
    assert a2.forja("big_wave") in U.FORJA_LINES["big_wave"] and a2.dialogue.lines[-1].sender == "FORJA"
    a2.forja_said.discard("first_wave")
    assert a2.forja("first_wave") == U.FORJA_LINES["first_wave"] and a2.forja("first_wave") is None   # una vez por mapa
    a2.forja_said.discard("core_low")
    hp_ = a2.core.hp
    a2.core.hp = a2.core.max_hp * 0.4
    step(game, 1)
    assert "core_low" in a2.forja_said                                                # reactor por debajo de la mitad
    a2.core.hp = hp_
    assert len(U.AURA_MEMORIES) == C.CHASSIS_TOTAL_PARTS
    assert set(range(1, r_.chassis_found + 1)) <= r_.aura_memories                    # la pieza de esta base ya trajo recuerdo
    assert r_.take_aura_memories() == []                                              # nunca se repiten
    told_, ch_ = set(r_.aura_memories), r_.chassis_found
    r_.aura_memories, r_.chassis_found = set(), 2
    mem_ = r_.take_aura_memories()
    assert len(mem_) == 2 and mem_[0].startswith("Recuerdo recuperado 1/6:") and "Almacén 4" not in mem_[0]
    assert r_.forja_known and "FORJA" in mem_[0]                                     # FORJA ya habló en este mapa: con nombre
    r_.aura_memories, r_.forja_known = set(), False
    mem_ = r_.take_aura_memories()
    assert len(mem_) == 2 and not any("FORJA" in m for m in mem_)                    # antes de oírla (Acto 1): sin su nombre
    assert len(U.AURA_MEMORIES_UNNAMED) == len(U.AURA_MEMORIES)
    assert not any("FORJA" in m for m in U.AURA_MEMORIES_UNNAMED)
    r_.forja_known = True
    r_.aura_memories, r_.chassis_found = told_, ch_
    # tras cargar o reintentar, los recuerdos de las piezas que ya tienes no se repiten
    r_.aura_memories = set()
    r_.load_save(r_.to_save())
    assert r_.aura_memories == set(range(1, ch_ + 1)) and r_.take_aura_memories() == []
    r_.aura_memories = set()
    r_.restore(r_.snapshot())
    assert r_.take_aura_memories() == []
    step(game, 2)
    assert not a2.victory
    assert a2.stage_index == 1 and len(a2.enemy_bases) == 2 and a2.enemy_bases[1].base_id == "base_2b"   # etapa 2: la del este
    assert a2.enemy_bases[1].index == 1 and len(a2.scenario.base_zones(a2.enemy_bases)) == 1
    m_ = r_.metal - 100                                                               # descontar los premios ya cobrados
    raze(a2.enemy_bases[1])
    assert a2.boon_offer is None                                                      # la última base no ofrece premio
    assert r_.reward_tracker.is_unlocked("PLAYER_UPGRADE_1") and r_.reward_tracker.player_bonus("damage_reduction") == 0.2
    assert r_.metal == m_ + 200 and r_.cores == c_ + 2                                # recompensa de P3.A por cada base
    assert a2.check_victory_condition()
    step(game, 2)
    assert a2.victory and r_.chassis_found == ch0 + 1
    assert r_.campaign_rewards == ["PLAYER_UPGRADE_1", "AURA_PART_2"] and len(r_.op_nodes) == n_nodes
    # un premio repetido se convierte en núcleos
    cores_before = r_.cores
    assert "ya lo tenías" in a2._apply_reward({"type": "PLAYER_UPGRADE", "id": "PLAYER_UPGRADE_1"})
    assert r_.cores == cores_before + U.CAMPAIGN_REWARD_FALLBACK["cores"]
    assert a2._apply_reward({"type": "???", "id": "x"}) == ""

    # --- mapa 3: 3 bases + Fundición; hay que destruir TODO y los premios incluyen la mejora de drones
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 2)
    r_ = game.resources
    assert a2.scenario.key == "map_3_siege" and (a2.map_w, a2.map_h) == (2500, 2000) and a2.CC_POS == Vector2(525, 1250) and len(a2.deposit_list) == 5
    assert len(a2.enemy_bases) == 2 and a2.foundry_core is not None and a2.FOUNDRY_POS == Vector2(2125, 1250)
    assert [b_.base_id for b_ in a2.enemy_bases] == ["base_3a", "base_3b"]            # etapa 1: las avanzadas
    assert a2.foundry_core.sealed and a2.foundry_core.shielded                        # la Fundición, sellada hasta su etapa
    assert [b_.difficulty for b_ in a2.enemy_bases] == ["hard"] * 2 and a2.wave.total_waves == 9 and not a2.wave.endless
    assert a2.wave.raid_interval == 40.0 and all(b_.garrison_key == "hard" for b_ in a2.enemy_bases)
    _ph, _m0 = a2.wave.phase, r_.metal                                               # +10 chatarra por baja solo en el asalto
    a2.wave.phase = "assault"
    a2._on_enemy_death(SimpleNamespace(enemy_type="scout", pos=Vector2(900, 900)))
    assert r_.metal == _m0 + 10 + C.KILL_METAL
    a2.wave.phase = "prep"
    a2._on_enemy_death(SimpleNamespace(enemy_type="scout", pos=Vector2(900, 900)))
    assert r_.metal == _m0 + 10 + 2 * C.KILL_METAL
    a2.wave.phase = _ph
    for t_ in list(a2.foundry_core.perimeter):                                       # sellada: el perímetro cae, el núcleo no
        t_.take_damage(9999)
    assert a2.foundry_core.take_damage(99999) is False and a2.foundry_core.alive()
    for b_ in a2.enemy_bases[:2]:
        raze(b_)
    assert r_.campaign_rewards == ["PLAYER_UPGRADE_2", "DRONE_UPGRADE_ATTACK"] and "Damage_Attack" in r_.drone_upgrades
    assert a2.boon_offer is not None                                                  # quedan etapas: premio a elegir
    a2.take_boon(0)
    step(game, 1)
    assert a2.stage_index == 1 and [b_.base_id for b_ in a2.bases_left()] == ["base_3c"] and a2.foundry_core.sealed
    raze(a2.bases_left()[0])
    assert not a2.bases_left() and not a2.check_victory_condition()                   # falta la Fundición
    a2.take_boon(0)
    step(game, 2)
    assert a2.stage_index == 2 and not a2.foundry_core.sealed and a2.wave.phase == "assault" and not a2.victory
    a2.foundry_core.take_damage(99999)
    assert a2.check_victory_condition()
    step(game, 2)
    assert a2.victory and r_.campaign_rewards[-1] == "AURA_PART_3"

    # --- etapas: perder en la etapa 2 repite solo esa etapa, con la base, los drones y las bases enemigas de su inicio
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 1)
    r_ = game.resources
    wall_st = create_building("wall", a2.CC_POS + Vector2(140, 20))
    a2._register(wall_st)
    clear_stages(game, a2, upto=1)
    assert a2.stage_index == 1 and r_.campaign_stage == 1
    ck_ = game.checkpoints[SubAct.S2_1]
    assert ck_["campaign_stage"] == 1 and len(ck_["enemy_bases_state"]) == 2 and any(e["type"] == "wall" for e in ck_["base_layout"])
    t_stage = r_.campaign_time
    r_.campaign_time = a2.time_limit() + 1                                            # se acaba el tiempo de la etapa 2
    for _ in range(300):
        step(game, 1)
        if game.machine.current_state is GameState.RETRY_SUB_ACT:
            break
    assert game.machine.current_state is GameState.RETRY_SUB_ACT and "etapa 2" in screens[GameState.RETRY_SUB_ACT].reason
    press(game, pygame.K_r)
    dismiss(game)
    a2 = screens[GameState.ACT_2_SETUP]
    assert a2.stage_index == 1 and r_.campaign_stage == 1 and abs(r_.campaign_time - t_stage) < 0.1
    assert [b_.base_id for b_ in a2.enemy_bases] == ["base_2a", "base_2b"] and a2.enemy_bases[0].destroyed
    assert not a2.enemy_bases[1].destroyed and a2.enemy_bases[1].index == 1
    assert any(s_.building_type == "wall" for s_ in a2.world.structures) and r_.metal == C.RESCUE_METAL
    clear_stages(game, a2)
    assert a2.victory and r_.campaign_rewards[-1] == "AURA_PART_2"

    # --- etapas con VULCANO: la etapa de la Fundición se juega en el 2.2 (pasando por la Base Central)
    game.machine.transition(GameState.MENU)
    campaign_menu(game, unlock=2, metal=3000, vulcano_online=True)
    press(game, pygame.K_DOWN); press(game, pygame.K_DOWN); press(game, pygame.K_RETURN)
    a2 = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    a2.wave.timer = 99999
    r_ = game.resources
    clear_stages(game, a2, upto=2)
    for _ in range(10):
        if game.machine.current_state is not GameState.BASE_MANAGEMENT:
            break
        dismiss(game)
        press(game, pygame.K_SPACE)
    assert game.machine.current_state is GameState.ACT_2_ASSAULT, game.machine.current_state
    dismiss(game)
    a2 = screens[GameState.ACT_2_ASSAULT]
    assert a2.assault and a2.stage_index == 2 and r_.campaign_stage == 2 and a2.wave.phase == "assault"
    assert not a2.foundry_core.sealed and len(a2.enemy_bases) == 3 and not a2.bases_left()
    assert a2.time_limit() == 1200
    clear_stages(game, a2)
    assert a2.victory and r_.campaign_rewards[-1] == "AURA_PART_3"

    # --- límite de tiempo: sin destruir las bases, se acaba el tiempo
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 0)
    game.resources.campaign_time = 599.99
    step(game, 3)
    assert "TIEMPO AGOTADO" in a2.fail_reason and not a2.victory
    for _ in range(200):
        step(game, 1)
        if game.machine.current_state is GameState.RETRY_SUB_ACT:
            break
    assert game.machine.current_state is GameState.RETRY_SUB_ACT
    game.machine.draw(game.screen)
    # el reintento del sub-acto conserva el mapa y reinicia su reloj
    press(game, pygame.K_r)
    assert game.resources.campaign_map == "map_1_infiltration" and game.resources.campaign_time < 10
    assert screens[GameState.ACT_2_SETUP].scenario.key == "map_1_infiltration"

    # --- Base Central y persistencia: la base guardada se traslada al mapa elegido; las bases conservan su premio
    base_ = EnemyBase(Vector2(400, 150), "medium", None)
    base_.base_id, base_.index = "base_2a", 1
    rest_ = EnemyBase.restore(base_.dump(), None)
    assert (rest_.base_id, rest_.index) == ("base_2a", 1)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.campaign_map = "map_2_push"
    bm_ = screens[GameState.BASE_MANAGEMENT]
    game.machine.transition(GameState.BASE_MANAGEMENT)
    assert bm_.CC_POS == Vector2(1125, 1375) and (bm_.map_w, bm_.map_h) == (2250, 1750) and len(bm_.deposit_list) == 5
    game.machine.draw(game.screen)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    assert game.resources.campaign_map is None and game.resources.campaign_rewards == []   # nueva campaña: todo limpio
    # campaña clásica intacta: sin título de mapa y con la Fundición
    a2 = new_act2(game, metal=500)
    assert a2.scenario.classic and a2.foundry_core is not None and (a2.map_w, a2.map_h) == (C.ACT2_W, C.ACT2_H)
    assert a2.wave.plan is None and a2.campaign_time_left() is None and a2.wave.break_time == C.BREAK_TIME
    game.machine.transition(GameState.MENU)


def test_086_prioridad_4_rewards_system_16_desbloqueos_permanentes_popup(game):
    """Prioridad 4: Rewards System (16 desbloqueos permanentes, popup, progreso y persistencia entre mapas)"""
    screens = game.machine.screens
    RD = U.REWARD_DEFINITIONS
    assert len(RD) == 16 and sum(v["type"] == "aura_part" for v in RD.values()) == 6
    assert sum(v["type"] == "player_upgrade" for v in RD.values()) == 6 and sum(v["type"] == "drone_upgrade" for v in RD.values()) == 4
    for rid_, rw_ in RD.items():                                                       # definiciones bien formadas
        assert {"type", "name", "description"} <= set(rw_), rid_
        if rw_["type"] in ("player_upgrade", "drone_upgrade"):
            assert "operator_tree_node" in rw_ and rw_["bonus"], rid_
    for map_cfg in CM.values():                                                        # los premios de los mapas existen
        assert all(rw_["id"] in RD for rw_ in map_cfg["rewards"])
    # RewardTracker
    tr = RewardTracker()
    assert tr.add_reward("AURA_PART_1") and tr.is_unlocked("AURA_PART_1") and tr.aura_parts_count == 1
    assert not tr.add_reward("AURA_PART_1") and tr.aura_parts_count == 1               # sin duplicados
    assert not tr.add_reward("NO_EXISTE") and len(tr.unlocked_rewards) == 1
    tr.add_reward("PLAYER_UPGRADE_1"); tr.add_reward("DRONE_UPGRADE_ATTACK")
    assert tr.get_progress() == {"aura_parts": "1/6", "player_upgrades": "1/6", "drone_upgrades": 1, "total_rewards": 3}
    assert [h_["id"] for h_ in tr.reward_history] == ["AURA_PART_1", "PLAYER_UPGRADE_1", "DRONE_UPGRADE_ATTACK"]
    assert not tr.aura_complete()
    for i_ in range(2, 7):
        tr.add_reward(f"AURA_PART_{i_}")
    assert tr.aura_complete() and tr.aura_parts_count == 6
    for dt_ in ("RECON", "BOMBER", "TROOPER"):
        tr.add_reward("DRONE_UPGRADE_" + dt_)
    assert tr.get_progress()["drone_upgrades"] == 4 and all(tr.drone_upgrades.values())
    assert tr.player_bonus("damage_reduction") == 0.20 and tr.player_bonus("speed") == 0 and tr.drone_bonus("attack") == {"damage": 10}
    # efectos sobre el Operador (los 6) y persistencia en el ResourceManager / checkpoints
    rm = _RM4()
    base_hp, base_cap = rm.player_max_hp, rm.ammo_capacity()
    for i_ in range(1, 7):
        rm.reward_tracker.add_reward(f"PLAYER_UPGRADE_{i_}")
    assert rm.player_max_hp == base_hp + 50 and rm.ammo_capacity() == base_cap + 100
    snap = rm.snapshot(); rm.reward_tracker.unlocked_rewards.clear()                    # el snapshot es una copia profunda
    rm.restore(snap)
    assert len(rm.reward_tracker.unlocked_rewards) == 6 and rm.reward_tracker.player_upgrades_count == 6
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=500)
    pl = Player((420, 830), C.ACT2_W, C.ACT2_H)                                        # el Operador que se desplegará
    pl.apply_upgrades(a2.res)
    assert pl.speed == C.PLAYER_SPEED and pl.regen_rate == 0 and pl.vision_bonus == 0 and pl.armor_reduction == 0
    hp0, cap0 = pl.max_hp, pl.capacity
    for rid_ in ("PLAYER_UPGRADE_1", "PLAYER_UPGRADE_2", "PLAYER_UPGRADE_3", "PLAYER_UPGRADE_4", "PLAYER_UPGRADE_5", "PLAYER_UPGRADE_6"):
        a2._apply_reward({"type": "PLAYER_UPGRADE", "id": rid_})                        # se ganan en el Acto 2...
    pl.refresh_rewards(a2.res)                                                          # ...y el traje los recibe
    assert pl.armor_reduction == 0.2 and pl.speed == C.PLAYER_SPEED + 50 and pl.capacity == cap0 + 100
    assert pl.max_hp == hp0 + 50 and pl.hp == hp0 + 50 and pl.regen_rate == 3 and pl.vision_bonus == 100
    a2.res.reward_tracker.add_reward("AURA_PART_1")
    pl.take_damage(10)
    assert abs(pl.hp - (hp0 + 50 - 8)) < 1e-9                                           # -20% de daño recibido
    hp_now = pl.hp
    pl.update(1.0, pygame.key.get_pressed(), (640, 360), pygame.sprite.Group())
    assert pl.hp == hp_now                                                              # la regeneración espera sin daño
    for _ in range(round((C.PLAYER_REGEN_DELAY - 1.0 + 0.5) * 60)):                     # hasta medio segundo después
        pl.update(1 / 60, pygame.key.get_pressed(), (640, 360), pygame.sprite.Group())
    assert pl.hp > hp_now + 3 * 0.5 or pl.hp == pl.max_hp
    game.machine.draw(game.screen)
    # se vuelve a desplegar con los bonus (Acto 1 incluido) y el nuevo Operador los conserva
    pl2 = Player((0, 0), 2000, 1200)
    pl2.apply_upgrades(a2.res)
    assert pl2.speed == C.PLAYER_SPEED + 50 and pl2.max_hp == a2.res.player_max_hp and pl2.vision_bonus == 100
    # mejoras de dron: se suma el mayor entre lo comprado y el reward, y la mejora figura como instalada
    rt = RewardTracker()
    assert _dstats("attack", (), rt)["damage"] == U.DRONE_TYPES["attack"]["damage"]
    rt.add_reward("DRONE_UPGRADE_ATTACK"); rt.add_reward("DRONE_UPGRADE_RECON"); rt.add_reward("DRONE_UPGRADE_BOMBER"); rt.add_reward("DRONE_UPGRADE_TROOPER")
    assert _dstats("attack", (), rt)["damage"] == U.DRONE_TYPES["attack"]["damage"] + 10
    assert _dstats("attack", {"Damage_Attack"}, rt)["damage"] == U.DRONE_TYPES["attack"]["damage"] + 10      # no se acumulan
    assert _dstats("recon", (), rt)["speed"] == U.DRONE_TYPES["recon"]["speed"] + 70
    assert _dstats("bomber", {"Payload_Bomber"}, rt)["bomb_damage"] == U.DRONE_TYPES["bomber"]["bomb_damage"] + 35   # max(25, 35)
    assert _dstats("trooper", (), rt)["hp"] == U.DRONE_TYPES["trooper"]["hp"] + 80
    assert _dstats("bomber", (), RewardTracker())["bomb_damage"] == U.DRONE_TYPES["bomber"]["bomb_damage"]
    assert _dstats("recon", ())["speed"] == U.DRONE_TYPES["recon"]["speed"]
    game.machine.transition(GameState.MENU)

    # --- en la partida: reward al destruir la base, popup de 3 s, progreso y persistencia entre mapas
    a2 = campaign_act2(game, 0)
    r_ = game.resources
    assert r_.reward_tracker.get_progress()["total_rewards"] == 0 and a2.reward_popup is None
    ch0 = r_.chassis_found
    clear_stages(game, a2, upto=1)                                                        # etapa 1 (oleadas): sin premio
    assert a2.reward_popup is None
    raze(a2.enemy_bases[0])
    step(game, 1)                                                                         # cierra la última etapa: la pieza
    assert a2.reward_popup is not None and a2.reward_popup["reward"]["name"].startswith(f"Pieza de AURA {ch0 + 1}/6")   # la siguiente pieza
    assert r_.reward_tracker.is_unlocked("AURA_PART_1") and r_.chassis_found == ch0 + 1
    t_pop = a2.reward_popup["timer"]
    assert t_pop == 3.0
    a2.paused = True
    step(game, 10)
    assert a2.reward_popup["timer"] == t_pop                                              # en pausa no avanza
    a2.paused = False
    game.machine.draw(game.screen)
    step(game, 60)
    assert 1.9 < a2.reward_popup["timer"] < 2.1, a2.reward_popup["timer"]
    game.machine.draw(game.screen)
    game.hud.progress_bar.draw(game.hud, game.screen, (900, 170), r_)
    assert "AURA" in game.hud.progress_bar.text(r_) and f"/{C.CHASSIS_TOTAL_PARTS}" in game.hud.progress_bar.text(r_)
    for _ in range(130):
        step(game, 1)
        if a2.reward_popup is None or game.machine.current_state is not GameState.ACT_2_PLAY:
            break
    assert a2.reward_popup is None or game.machine.current_state is not GameState.ACT_2_PLAY
    # victoria: pantalla con los rewards del mapa y progreso; ENTER vuelve a elegir mapa y el tracker persiste
    for _ in range(300):
        step(game, 1)
        if game.machine.current_state is GameState.VICTORY:
            break
    assert game.machine.current_state is GameState.VICTORY and r_.campaign_rewards == ["AURA_PART_1"]
    assert game.campaign_run.last_result_message == "Primer viaje: +100⚙ +3🔷 +4▣"      # premio del primer viaje (+2 por el Centro sano)
    assert r_.alloy == U.ENEMY_BASES["destroy_reward"]["alloy"] + U.CAMPAIGN_MAP_ALLOY["map_1_infiltration"] + 2   # 1 + 2 + 2
    assert "map_1_infiltration" in game.campaign_run.completed_maps
    game.machine.draw(game.screen)
    press(game, pygame.K_RETURN)
    assert game.machine.current_state is GameState.CAMPAIGN_MENU
    assert not screens[GameState.CAMPAIGN_MENU].buttons[1]["locked"]                    # ganar el 1 desbloquea el 2
    press(game, pygame.K_DOWN)
    press(game, pygame.K_RETURN)                                                          # mapa 2
    assert r_.campaign_map == "map_2_push" and r_.campaign_rewards == []                  # lista del mapa limpia...
    assert r_.reward_tracker.is_unlocked("AURA_PART_1")                                   # ...pero el tracker persiste
    a2 = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    clear_stages(game, a2)
    assert r_.reward_tracker.get_progress() == {"aura_parts": "2/6", "player_upgrades": "1/6", "drone_upgrades": 0, "total_rewards": 3}
    assert a2.res.reward_tracker.player_bonus("damage_reduction") == 0.2
    step(game, 300)
    game.machine.draw(game.screen)
    # rejugar el mapa 1 (Fase 6, anti-farmeo): ni la base, ni la consolación, ni el premio de mapa pagan nada
    press(game, pygame.K_RETURN)
    assert game.machine.current_state is GameState.CAMPAIGN_MENU
    press(game, pygame.K_UP)
    press(game, pygame.K_RETURN)
    a2 = screens[GameState.ACT_2_SETUP]
    dismiss(game)
    assert game.campaign_run.is_repeat
    clear_stages(game, a2, upto=1)
    ch1, c1, m1 = r_.chassis_found, r_.cores, r_.metal
    raze(a2.enemy_bases[0])
    assert r_.chassis_found == ch1 and r_.cores == c1 and r_.metal == m1                 # 0/0 en la repetición
    assert r_.campaign_rewards == [] and a2.reward_popup is None
    for _ in range(300):
        step(game, 1)
        if game.machine.current_state is GameState.VICTORY:
            break
    assert game.machine.current_state is GameState.VICTORY and r_.metal == m1 and r_.cores == c1
    assert game.campaign_run.last_result_message == "Mapa repetido: sin recursos"
    game.machine.draw(game.screen)
    # la base guardada no se desplaza de más al cambiar de mapa repetidas veces
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    assert game.resources.reward_tracker.get_progress()["total_rewards"] == 0               # campaña nueva: todo limpio
    game.resources.initial_done = True
    game.machine.transition(GameState.ACT_2_BASE)
    press(game, pygame.K_6)
    mn = screens[GameState.CAMPAIGN_MENU]
    game.resources.base_layout = [{"type": "wall", "pos": (400.0, 600.0), "hp": 10}]
    game.campaign_run.completed_maps.update(CM)                                        # todos desbloqueados
    for target in (1, 0, 2):
        mn.current_index = 0
        mn.start_campaign(list(CM)[target])
        game.machine.transition(GameState.ACT_2_BASE)
        press(game, pygame.K_6)
        mn = screens[GameState.CAMPAIGN_MENU]
    exp = Vector2(400, 600) + (Vector2(CM["map_3_siege"]["player_base"]) - Vector2(C.ACT2_CC_POS))
    assert Vector2(game.resources.base_layout[0]["pos"]) == exp
    # la recompensa de dron mejora a los drones que fabrica la Fábrica
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000)
    assert build(a2, "pylon", (540, 620)) and build(a2, "pylon", (540, 540))
    assert build(a2, "fabrica", (600, 560))
    fac = a2.factory
    assert fac is not None and fac.rewards is a2.res.reward_tracker
    game.machine.transition(GameState.MENU)


def test_088_campaignrun_estado_persistente_entre_mapas_y_efimero_solo(game):
    """CampaignRun: estado persistente (entre mapas) y efímero (solo el mapa activo)"""
    screens = game.machine.screens

    # --- instancia limpia
    run_ = CampaignRun("map_1_infiltration")
    assert run_.current_map_key == "map_1_infiltration" and run_.completed_maps == set() and not run_.aura_drone_lost
    assert run_.layout_data == {} and run_.drone_data == [] and run_.factory_queue_data == [] and run_.timer == 0
    assert (run_.bases, run_.fog, run_.drones, run_.layout, run_.world) == (None, None, None, None, None)
    try:
        run_.timer = 5                                                      # el temporizador es de solo lectura
        raise AssertionError("timer debería ser de solo lectura")
    except AttributeError:
        pass
    assert isinstance(ResourceManager().campaign_run, CampaignRun)

    # --- start_map: limpia lo efímero, conserva lo persistente y reinicia a AURA
    run_.completed_maps.add("map_1_infiltration")
    run_.layout_data = {"control_center": (800.0, 900.0), "core_hp": 400, "deposits": [300, 250, 100],
                        "buildings": [{"type": "wall", "pos": (900.0, 900.0), "hp": 400, "route": None, "level": 2}]}
    run_.drone_data = [{"type": "attack", "hp": 30.0, "x": 850.0, "y": 950.0, "upgrades": {}}]
    run_.aura_drone_lost, run_._timer, run_.bases, run_.world = True, 77.0, ["vieja"], object()
    r_ = ResourceManager()
    r_.enemy_bases_state, r_.act2_fog, r_.campaign_rewards = [{}], b"x", ["AURA_PART_1"]
    run_.start_map("map_2_push", res=r_)
    assert run_.current_map_key == "map_2_push" and run_.difficulty == "medium"
    assert run_.timer == 0 and not run_.aura_drone_lost                                  # reloj y AURA reiniciados
    assert run_.bases == [] and run_.drones == [] and run_.world is None and run_.layout is None
    assert (run_.fog.cols, run_.fog.rows) == (2250 // 40 + 1, 1750 // 40 + 1)            # niebla nueva del tamaño del mapa
    assert run_.completed_maps == {"map_1_infiltration"} and len(run_.drone_data) == 1  # lo persistente no se toca
    assert run_.layout_data["control_center"] == (800.0, 900.0)                          # los datos guardados no mutan
    assert r_.enemy_bases_state is None and r_.act2_fog is None and r_.campaign_rewards == []
    assert r_.base_layout == [{"type": "wall", "pos": (1225.0, 1375.0), "hp": 400, "route": None, "level": 2}]
    assert r_.base_deposits == [300, 250, 100] and r_.base_core_hp == 400
    run_.start_map("map_2_push", res=r_)                                                 # repetir no desplaza de más
    assert r_.base_layout[0]["pos"] == (1225.0, 1375.0)

    # --- on_map_complete: solo la victoria registra el mapa
    run_._timer = 40.0
    run_.on_map_complete(False)
    assert run_.completed_maps == {"map_1_infiltration"} and run_.timer == 0
    run_.on_map_complete(True)                                                           # sin escena: registra y nada más
    assert run_.completed_maps == {"map_1_infiltration", "map_2_push"} and len(run_.drone_data) == 1
    classic_ = CampaignRun()
    classic_.on_map_complete(True)
    assert classic_.completed_maps == set()                                              # el clásico no es un mapa de campaña

    # --- validate_base_position y deserialize_layout: todo dentro del mapa, sin solapes
    eb_ = _NS(x=-50.0, y=5000.0, pos=Vector2(-50, 5000))
    CampaignRun.validate_base_position(eb_, 1600, 1200)
    assert (eb_.x, eb_.y) == (0, 1200) and eb_.pos == Vector2(0, 1200)
    ld_ = {"control_center": (800.0, 900.0), "buildings": [
        {"type": "wall", "pos": (20.0, 900.0), "hp": 1},                     # con el traslado (-380, +100) queda en x = -360
        {"type": "wall", "pos": (-20.0, 900.0), "hp": 2},                    # también se recoloca en x = 20: choca, se descarta
        {"type": "fabrica", "pos": (600.0, 600.0), "hp": 3}]}               # cabe donde va: se conserva tal cual
    out_ = run_.deserialize_layout(ld_, (420, 1000), (2000, 1600))
    assert [e["hp"] for e in out_] == [1, 3] and run_.last_layout_dropped == 1, (out_, run_.last_layout_dropped)
    assert out_[0]["pos"] == (20.0, 1000.0) and out_[1]["pos"] == (220.0, 700.0)
    for e_ in out_:
        half_ = Vector2(Building.SIZES[e_["type"]]) / 2
        assert half_.x <= e_["pos"][0] <= 2000 - half_.x and half_.y <= e_["pos"][1] <= 1600 - half_.y
    assert run_.deserialize_layout({}, (420, 1000), (2000, 1600)) == []

    # --- integración: map_1 -> victoria -> map_2 (base, drones, cola y AURA viajan) -> derrota -> reintento sin duplicados
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 0, metal=3000)
    run = game.campaign_run
    assert run is game.resources.campaign_run and run.current_map_key == "map_1_infiltration"
    assert run.world is a2.world and run.layout is a2 and run.bases is a2.enemy_bases and run.fog is a2.fog
    cc1 = Vector2(a2.core.pos)
    fac = create_building("fabrica", cc1 + Vector2(-260, 160))                 # fuera de la red (su huella no toca el núcleo)
    a2._register(fac)
    fac.build_left = 0
    wall_ = create_building("wall", cc1 + Vector2(140, 20))
    a2._register(wall_)
    d_attack = fac._spawn_drone("attack")
    fac._spawn_drone("trooper")
    fac._spawn_drone("recon")
    d_attack.hp = 25
    fac.current_production, fac.production_queue = "attack", ["bomber"]
    fac.production_time_left = 6.0                                           # a medio fabricar (la Fábrica no tiene red)
    data_ = CampaignRun.serialize_drones(a2.world.drones)
    assert sorted(e["type"] for e in data_) == ["attack", "recon", "trooper"] and json.dumps(data_)
    assert next(e for e in data_ if e["type"] == "attack")["hp"] == 25
    lay_ = CampaignRun.serialize_layout(a2)
    assert len(lay_["buildings"]) == len(a2.world.structures) - 1 and {"fabrica", "wall"} <= {e["type"] for e in lay_["buildings"]}
    assert lay_["control_center"] == (cc1.x, cc1.y) and json.dumps(lay_)
    game.resources.aura_drone_lost = True                                      # AURA cae en el mapa 1...
    assert run.aura_drone_lost
    clear_stages(game, a2)
    step(game, 60 * 4)
    assert game.machine.current_state is GameState.VICTORY
    assert run.completed_maps == {"map_1_infiltration"} and len(run.drone_data) == 3
    assert [e["drone_type"] for e in run.factory_queue_data] == ["attack", "bomber"]
    assert run.factory_queue_data[0]["time_left"] == 6.0
    assert run.world is None and run.layout is None                           # referencias vivas soltadas al terminar
    press(game, pygame.K_RETURN)
    assert game.machine.current_state is GameState.CAMPAIGN_MENU
    metal_before = game.resources.metal
    screens[GameState.CAMPAIGN_MENU].start_campaign("map_2_push")
    dismiss(game)
    a2b = screens[GameState.ACT_2_SETUP]
    a2b.wave.timer = 99999
    assert not game.resources.aura_drone_lost                                  # ...y vuelve en el mapa siguiente
    cc2 = Vector2(a2b.core.pos)
    assert cc2 == Vector2(CM["map_2_push"]["player_base"])
    types_b = [s_.building_type for s_ in a2b.world.structures]
    assert "fabrica" in types_b and "wall" in types_b                         # la base construida en el mapa 1 viaja
    assert any(s_.building_type == "wall" and s_.pos == cc2 + Vector2(140, 20) for s_ in a2b.world.structures)
    fac_b = a2b.factory
    assert fac_b is not None and len(a2b.factory_drones()) == 3 and len(fac_b.drones) == 3     # a cargo de la Fábrica
    assert sorted(d_.drone_type for d_ in fac_b.drones) == ["attack", "recon", "trooper"]
    assert next(d_ for d_ in fac_b.drones if d_.drone_type == "attack").hp == 25
    assert fac_b.built                                                                   # no vuelve a ensamblarse
    assert fac_b.current_production == "attack" and fac_b.production_time_left == 6.0     # sigue donde se quedó
    assert fac_b.production_queue == ["bomber"] and fac_b.committed() == 5               # cola pagada, sin cobrar de nuevo
    assert game.resources.metal >= metal_before
    assert all(isinstance(d_, FactoryDrone) for d_ in fac_b.drones)
    # derrota en el mapa 2 y reintento: no registra el mapa y recarga los drones una sola vez
    game.resources.aura_drone_lost = True
    old_world = a2b.world
    a2b.core.take_damage(99999)
    step(game, 60 * 3)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT
    assert run.completed_maps == {"map_1_infiltration"} and run.timer == 0
    press(game, pygame.K_r)
    a2c = screens[GameState.ACT_2_SETUP]
    assert game.machine.current_state is GameState.ACT_2_SETUP and a2c.world is not old_world   # mundo nuevo
    assert len(a2c.factory_drones()) == 3 and len(a2c.factory.drones) == 3     # sin duplicados
    assert len(run.drone_data) == 3 and not game.resources.aura_drone_lost
    assert run.completed_maps == {"map_1_infiltration"}                        # el checkpoint no deshace mapas ganados
    assert run.world is a2c.world and run.layout is a2c
    game.machine.transition(GameState.MENU)


def test_089_fase_6_blindaje_de_bases_drones_globales_desbloqueo_anti(game):
    """Fase 6: blindaje de bases, drones globales, desbloqueo/anti-farmeo y tope de reducción de daño"""
    screens = game.machine.screens

    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000)
    w = a2.world


    def _wipe(base_):
        for piece_ in [base_.core] + list(base_.buildings):
            _HS6.kill(piece_)
        for dep_ in base_.deposits:
            dep_.kill()


    # --- guarnición por dificultad: una sola vez, completa, dentro del mapa y sin solapes (también pegada a las esquinas)
    for diff_ in ("easy", "medium", "hard"):
        spec_ = U.ENEMY_BASES["garrison"][diff_]
        for pos_ in ((1100, 650), (10, 10), (C.ACT2_W - 5, C.ACT2_H - 5)):
            b6 = _EB6(pos_, diff_, w)
            assert b6.garrison_created and [x_.kind for x_ in b6.buildings] == [k_ for k_, _, _ in spec_], (diff_, pos_)
            assert b6.generator is not None and b6.generator.kind == "generador" and b6.generator.role == "generator"
            assert len(b6.sentinels) == sum(1 for _, _, r_ in spec_ if r_ == "sentinel")
            assert all(isinstance(t_, SentinelTower) for t_ in b6.sentinels)
            assert all(w.bounds.contains(pc_.rect) for pc_ in [b6.core] + b6.buildings), (diff_, pos_)
            for i_, pc_ in enumerate(b6.buildings):
                assert not pc_.rect.colliderect(b6.core.rect) and not any(pc_.rect.colliderect(d_.rect) for d_ in b6.deposits)
                assert not any(pc_.rect.colliderect(q_.rect) for q_ in b6.buildings[i_ + 1:]), (diff_, pos_, pc_.kind)
            assert b6.has_active_defenses() and b6.core.shielded
            _wipe(b6)

    # --- escudo del núcleo: generador Y al menos una centinela
    b7 = _EB6((1100, 650), "hard", w)
    hp7 = b7.core.hp
    assert b7.core.take_damage(5000) is False and b7.core.hp == hp7 and b7.core.alive()     # absorbido
    _HS6.kill(b7.sentinels[0])
    assert b7.has_active_defenses()                                                          # queda otra centinela
    data7 = b7.dump()
    n7 = len(b7.alive_buildings())
    _wipe(b7)
    r7 = _EB6.restore(data7, w)                                                              # 2.1 -> 2.2: sin duplicar
    assert r7.garrison_created and len(r7.buildings) == n7 and len(r7.sentinels) == 1 and r7.generator is not None
    assert r7.has_active_defenses() and r7.core.take_damage(100) is False
    _HS6.kill(r7.sentinels[0])
    assert not r7.has_active_defenses()                                                      # sin centinelas: vulnerable
    r7.core.take_damage(100)
    assert r7.core.hp == hp7 - 100
    _wipe(r7)
    b8 = _EB6((1100, 650), "medium", w)
    _HS6.kill(b8.generator)
    assert not b8.has_active_defenses() and b8.core.take_damage(50) is False and b8.core.hp == hp7 - 50   # sin generador
    _wipe(b8)

    # --- contraataque final: detonación y evacuación (no es oleada; quien sale del mapa desaparece sin botín)
    got_ev = []
    b9 = _EB6((1100, 650), "hard", w)
    b9.on_evacuate = lambda b_, roster_: got_ev.append(sorted(roster_))
    raze(b9)
    assert got_ev == [sorted(["scout"] * 8 + ["soldier"] * 2 + ["ariete"])]
    _wipe(b9)
    base = a2.enemy_bases[0]
    base.detected = True
    for e_ in list(w.enemies):
        e_.kill()
    combat.FX.blasts.clear()
    raze(base)
    a2.boon_offer = None                                   # (el premio a elegir congela la partida: aquí no se prueba)
    assert combat.FX.blasts and combat.FX.blasts[0][2] == U.ENEMY_BASES["evacuation"]["blast_radius"]
    evac = [e_ for e_ in w.enemies if e_.is_evacuation]
    assert sorted(e_.enemy_type for e_ in evac) == ["scout"] * 4 and len(evac) == len(w.enemies)
    assert all(abs(e_.pos.distance_to(base.pos) - 200) < 1.5 for e_ in evac)
    assert all(not w.bounds.collidepoint(e_.target_pos) for e_ in evac)                    # van hacia el borde
    a2.wave.phase, a2.wave.wave = "wave", 1
    a2.wave.current = Wave(1, 1, a2.CC_POS)
    a2.wave.spawned, a2.wave.pending_delayed = len(a2.wave.current.schedule), []
    assert a2.wave.remaining == 0
    step(game, 2)
    assert a2.wave.phase == "break" and any(e_.alive() for e_ in evac)                    # no retienen la oleada
    scraps6 = len(w.scraps)
    for e_ in evac:
        e_.pos = Vector2(e_.target_pos)
        e_.rect.center = (round(e_.pos.x), round(e_.pos.y))
    step(game, 2)
    assert not any(e_.alive() for e_ in evac) and len(w.scraps) == scraps6                 # se van sin soltar nada

    # --- drones: 24 DPS, los muertos no se guardan y la recarga respeta el límite global (fuera del mapa -> a la base)
    assert U.DRONE_TYPES["attack"]["damage"] / U.DRONE_TYPES["attack"]["shot_interval"] == 32
    fac6 = create_building("fabrica", a2.CC_POS + Vector2(-200, 140))
    a2._register(fac6)
    fac6.build_left = 0
    d_live = fac6._spawn_drone("attack")
    d_dead = fac6._spawn_drone("recon")
    d_dead.take_damage(9999)
    data6 = CampaignRun.serialize_drones(w.drones)
    assert [e_["type"] for e_ in data6] == ["attack"]                                      # el caído no se guarda
    run6 = CampaignRun()
    run6.drone_data = [dict(data6[0]) for _ in range(10)]
    made6 = run6.deserialize_drones(w, factory=fac6, origin=a2.CC_POS)
    assert len(made6) == 10 and fac6.world_drone_count() == 11                         # los supervivientes vuelven todos...
    assert fac6.at_limit                                                                # ...y la flota excede: no nacen más
    for d_ in made6:
        d_.kill()
    run6.drone_data = [{"type": "trooper", "hp": 100.0, "x": -900.0, "y": -900.0, "upgrades": {}}]
    made6 = run6.deserialize_drones(w, factory=fac6, origin=a2.CC_POS)
    assert made6[0].pos == Vector2(fac6.pos)                                               # fuera del mapa: a la base

    # --- drones y cola viajan de 2.1 a 2.2 (Base Central de por medio) y el reintento del 2.2 no los duplica
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000, vulcano=True)
    w = a2.world
    fac6 = create_building("fabrica", a2.CC_POS + Vector2(-200, 140))
    a2._register(fac6)
    fac6.build_left = 0
    fac6._spawn_drone("attack")
    fac6._spawn_drone("trooper")
    fac6.production_queue = ["recon"]
    a2.wave.phase = "wave"
    a2.wave.wave = a2.wave.total_waves
    a2.wave.current = Wave(5, 1, a2.CC_POS)
    a2.wave.spawned = len(a2.wave.current.schedule)
    step(game, 3)
    assert game.machine.current_state is GameState.BASE_MANAGEMENT
    assert [e_["type"] for e_ in game.resources.base_drones] == ["attack", "trooper"]
    press(game, pygame.K_SPACE)
    a3 = screens[GameState.ACT_2_ASSAULT]
    dismiss(game)
    assert game.machine.current_state is GameState.ACT_2_ASSAULT
    assert sorted(d_.drone_type for d_ in a3.factory_drones()) == ["attack", "trooper"]
    assert a3.factory is not None and a3.factory.built                                      # sin volver a ensamblarse
    assert [k_ for k_ in [a3.factory.current_production] + a3.factory.production_queue if k_] == ["recon"]   # el encargo sigue
    a3.core.take_damage(99999)
    step(game, 100)
    assert game.machine.current_state is GameState.RETRY_SUB_ACT
    press(game, pygame.K_r)
    assert len(a3.factory_drones()) == 2                                                  # sin duplicados
    assert [k_ for k_ in [a3.factory.current_production] + a3.factory.production_queue if k_] == ["recon"]

    # --- tope de reducción de daño: 20% (reward) + 20% (bono externo) = 40% -> 35%
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, before=lambda r_: r_.reward_tracker.add_reward("PLAYER_UPGRADE_1"))
    p6 = Player((0, 0), 2000, 1200)
    p6.apply_upgrades(a2.res)
    assert abs(p6.armor_reduction - 0.20) < 1e-9 and p6.damage_reduction == 0.20
    p6.damage_aura = 0.20
    assert p6.damage_reduction == U.DAMAGE_REDUCTION_CAP
    hp6 = p6.hp
    p6.take_damage(10, direct=True)
    assert abs((hp6 - p6.hp) - 6.5) < 1e-9                                                  # 10 * (1 - 0,35)
    game.machine.transition(GameState.MENU)
    p6b = Player((0, 0), 2000, 1200)
    p6b.apply_upgrades(a2.res)
    assert p6b.damage_reduction == 0.20                                                    # bajo el tope: sin cambios

    # --- validación de posiciones: se ajusta y queda en el log
    records6 = []
    handler6 = _lg6.Handler()
    handler6.emit = records6.append
    log6 = _lg6.getLogger("robot_renegado.campaign")
    log6.addHandler(handler6)
    log6.setLevel(_lg6.INFO)
    spot6 = _NS6(x=-5.0, y=50.0)
    assert validate_structure_position(spot6, 100, 100) and (spot6.x, spot6.y) == (0, 50.0)
    assert any("ajustada" in r_.getMessage() for r_ in records6)
    assert not validate_structure_position(_NS6(x=10.0, y=10.0), 100, 100)
    log6.removeHandler(handler6)
    game.machine.transition(GameState.MENU)


def test_109_premios_nombre_de_la_pieza_de_reserva_en_units_y_rewards_sin_pygame():
    """El nombre de la pieza de reserva sale de UNITS y el historial de premios no depende de pygame"""
    import src.mechanics.rewards as _rw
    from src.scenes.campaign_menu import reward_name as _rname
    assert _rname("AURA_PART_6") == U.REWARD_MENU_NAMES["AURA_PART_6"] == "Última pieza de AURA"
    assert _rname("AURA_PART_2") == "Pieza de AURA"
    assert not hasattr(_rw, "pygame")
    tr = _rw.RewardTracker()
    assert tr.add_reward("AURA_PART_1") and tr.add_reward("PLAYER_UPGRADE_1")
    stamps = [h_["timestamp"] for h_ in tr.reward_history]
    assert all(isinstance(s_, int) for s_ in stamps) and stamps == sorted(stamps)
