"""Economía: chatarra, Núcleos de Plasma, Aleación, depósitos, VULCANO y verify_balance."""
import json
import random

import pygame
from pygame.math import Vector2

import config as C
from src.config import UNITS as U
from src.entities import WorldRefs
from src.entities.ammo import AmmoBox
from src.entities.building import Building, create_building
from src.entities.core_item import CoreItem
from src.entities.enemy import ammo_drop_chance, Enemy, roll_core_drop
from src.entities.vulcano import Vulcano, Vulcano as _Vul
from src.managers.resource_manager import CampaignRun as _CRe, ResourceManager
from src.managers.state_machine import GameState
from src.verify_balance import verify

from helpers import build, campaign_act2, dismiss, new_act2, new_op_arena, press, step, teleport


def test_012_vulcano_umbral_del_50_gasto_de_metal_y_sin_reserva():
    """VULCANO: umbral del 50%, gasto de metal y sin reserva"""
    wref = WorldRefs()
    vw = Building("wall", (100, 100))
    wref.structures.add(vw)
    class _Res:
        metal = 50
        def spend_metal(self, n):
            self.metal -= n
            return True
    rr = _Res()
    vul = Vulcano((0, 0))
    vw.hp = 0.6 * vw.max_hp                                               # 60%: por encima del umbral
    vul.update(1.0, wref, rr)
    assert vw.hp == 0.6 * vw.max_hp and rr.metal == 50
    vw.hp = 0.4 * vw.max_hp                                               # 40%: repara y cobra metal
    vul.update(1.0, wref, rr)
    assert abs(vw.hp - (0.4 * vw.max_hp + C.VULCANO_REPAIR_RATE)) < 1e-6 and rr.metal == 50 - int(C.VULCANO_REPAIR_RATE * C.VULCANO_METAL_PER_HP)
    m_mid = rr.metal
    vul.update(10.0, wref, rr)
    assert vw.hp == vw.max_hp and rr.metal < m_mid                        # sigue hasta regenerarlo por completo
    vw.hp = 10
    rr.metal = 0
    vul2 = Vulcano((0, 0))
    vul2.update(1.0, wref, rr)
    assert vw.hp == 10                                                    # sin metal en la reserva no repara


def test_015_recursos_del_chasis_y_estado_de_la_base():
    """Recursos del chasis y estado de la base"""
    rm = ResourceManager()
    assert rm.chassis_available == 0 and not rm.install_chassis()         # sin componentes no se instala
    rm.chassis_found = 7
    rm.metal = 200
    for _ in range(C.CHASSIS_TOTAL_PARTS):
        assert rm.install_chassis()
    assert not rm.install_chassis() and rm.assembly_pct == 100 and rm.chassis_installed == 6
    assert rm.metal == 200 and rm.player_max_hp == 100 + 6 * C.CHASSIS_HP_BONUS      # montar el chasis es gratis
    rm2 = ResourceManager()
    rm2.chassis_found, rm2.metal, rm2.cores = 1, 0, 0
    assert rm2.install_chassis() and rm2.chassis_installed == 1 and (rm2.metal, rm2.cores, rm2.alloy) == (0, 0, 0)
    rm2.base_layout = [{"type": "wall", "pos": (10, 10), "hp": 50}]
    snap = rm2.snapshot()
    rm2.base_layout[0]["hp"] = 1
    rm2.base_layout.append({"type": "tower", "pos": (0, 0), "hp": 5})
    assert snap["base_layout"] == [{"type": "wall", "pos": (10, 10), "hp": 50}]     # copia profunda
    rm2.restore(snap)
    assert rm2.base_layout[0]["hp"] == 50 and len(rm2.base_layout) == 1


def test_042_depositos_y_extractores(game):
    """Depositos y extractores"""
    a2 = new_act2(game)
    w = a2.world
    res = game.resources
    deposit = sorted(a2.deposit_list, key=lambda d: d.pos.y)[1]                 # depósitos de la base propia
    assert deposit.total_metal == 300
    assert not a2._can_place("extractor", a2._ghost_rect("extractor", Vector2(900, 900)))
    assert build(a2, "pylon", (500, 540)) and build(a2, "pylon", (620, 460))
    assert build(a2, "extractor", deposit.pos)
    ext = next(iter(w.extractors))
    assert ext.is_powered and ext.deposit is deposit
    assert not a2._can_place("extractor", a2._ghost_rect("extractor", deposit.pos))
    m0 = res.metal
    step(game, 200)                                                             # 3,33 s: dos ciclos de 1,2 s (x2,5)
    assert res.metal == m0 + 2 * C.EXTRACTOR_INCOME, res.metal - m0
    deposit.total_metal = 10
    m1 = res.metal
    step(game, 60 * 10)
    assert res.metal == m1 + 10 and deposit.depleted and not ext.active
    step(game, 200)
    assert res.metal == m1 + 10

    # =============================================================================


def test_061_nucleos_de_plasma_drops_recogida_andando_con_e_con_iman_y(game):
    """Núcleos de Plasma: drops, recogida (andando, con E, con Imán) y costos"""
    screens = game.machine.screens
    rr_ = random.Random(5)
    for kind in ("scout", "soldier"):
        assert {roll_core_drop(kind, rr_) for _ in range(500)} == {0}                    # los comunes no sueltan núcleos
    for kind, n in (("ariete", 1), ("tank", 2)):
        vals = [roll_core_drop(kind, rr_) for _ in range(3000)]
        got = [v for v in vals if v]
        assert set(got) == {n} and abs(len(got) / 3000 - 0.5) < 0.04, (kind, len(got) / 3000)       # Ariete +1, Tanque +2 (50%)
    assert (ammo_drop_chance("scout"), ammo_drop_chance("soldier"), ammo_drop_chance("ariete"), ammo_drop_chance("tank")) == (0.3, 0.3, 0.4, 0.4)
    a2 = new_op_arena(game, metal=2000)                                  # recoger a pie: mecánica del Operador
    game.resources.cores = 0
    w = a2.world
    res = game.resources
    pl = a2.player
    teleport(a2, Vector2(900, 800))
    random.seed(21)
    n_items, total = 0, 0
    for _ in range(600):
        en = Enemy("tank", (1500, 300), a2.CC_POS, w.enemies)
        before = len(w.core_items)
        a2._on_enemy_death(en)
        for it in list(w.core_items):
            n_items += 1
            total += it.value
            it.kill()
        for grp_ in (w.scraps, w.ammo_boxes, w.medkits, w.parts):
            for s_ in list(grp_):
                s_.kill()
    assert abs(n_items / 600 - 0.5) < 0.07 and total == 2 * n_items                  # el Tanque suelta 2 núcleos el 50% de las veces
    # recoger andando por encima, con E (radio 120) y no sin acercarse
    it = CoreItem(pl.pos + Vector2(10, 0), 2)
    w.core_items.add(it); w.all_sprites.add(it)
    step(game, 3)
    assert res.cores == 2 and not it.alive()
    it2 = CoreItem(pl.pos + Vector2(100, 0), 1)
    w.core_items.add(it2); w.all_sprites.add(it2)
    step(game, 30)
    assert it2.alive() and res.cores == 2                                              # sin imán no se acerca
    press(game, pygame.K_e)
    assert not it2.alive() and res.cores == 3
    far_c = CoreItem(pl.pos + Vector2(300, 0), 1)
    w.core_items.add(far_c)
    press(game, pygame.K_e)
    assert far_c.alive()                                                               # fuera del radio de E
    far_c.kill()
    # sin Módulo Imán (eliminado del árbol): la chatarra de 100 px no se acerca sola; solo el magnetismo corto (48 px) y la E
    sc_i = a2._drop_scrap(pl.pos + Vector2(100, 0), 10)
    box_i = AmmoBox(pl.pos + Vector2(0, 100))
    w.ammo_boxes.add(box_i); w.all_sprites.add(box_i)
    step(game, 40)
    assert sc_i.alive() and box_i.alive()
    sc_i.kill(); box_i.kill()
    # un Núcleo de Plasma es un recurso aparte: costos de construcción en chatarra Y núcleos
    a2 = new_act2(game, metal=2000, cores=0)
    w = a2.world
    res = game.resources
    for d_ in list(w.drones):
        d_.kill()
    m0 = res.metal                                    # economía separada: con 0 núcleos se construye todo (solo chatarra)
    assert build(a2, "tower", (500, 700))
    assert build(a2, "balista", (340, 700)) and res.cores == 0 and res.metal == m0 - round(45 * 0.5) - round(100 * 0.5)
    build(a2, "foco", (540, 740))
    assert build(a2, "pylon", (460, 700)) and res.cores == 0
    m1, c1 = res.metal, res.cores
    gen_s = max(w.pylons, key=lambda b_: b_.build_order)
    sale_g = gen_s.sell_value
    assert sale_g == int(gen_s.invested_scrap * 0.70) and gen_s.core_refund == 0
    a2.sell(gen_s)                                                                     # 70% de la chatarra; núcleos: nada
    assert res.metal == m1 + sale_g and res.cores == c1
    # el Ariete Ligero del 1.2 suelta 1 Núcleo seguro
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    dismiss(game)
    s._ram_dead(s.ram)
    cores_drop = list(s.world.core_items)
    assert len(cores_drop) == 1 and cores_drop[0].value == 1
    teleport(s, cores_drop[0].pos)
    step(game, 3)
    assert game.resources.cores == 1


def test_066_verify_balance_la_biblia_coincide_con_units_y_con_las_clases():
    """verify_balance: la Biblia coincide con UNITS y con las clases"""
    assert verify() == [], verify()


def test_091_economia_separada_chatarra_nucleos_aleacion_y_prioridades(game):
    """Economía separada (Chatarra / Núcleos / Aleación) y prioridades de VULCANO"""
    # --- cada gasto toca UN solo pool; mezclar chatarra y núcleos se rechaza
    rm_e = ResourceManager()
    rm_e.metal, rm_e.cores, rm_e.alloy = 500, 10, 5
    try:
        rm_e.pay(10, 1)
        raise AssertionError("pay() no debe mezclar chatarra y núcleos")
    except ValueError:
        pass
    assert not rm_e.can_pay(10, 1) and (rm_e.metal, rm_e.cores, rm_e.alloy) == (500, 10, 5)
    assert rm_e.spend_scrap(30) and (rm_e.metal, rm_e.cores, rm_e.alloy) == (470, 10, 5)
    assert rm_e.spend_cores(4) and (rm_e.metal, rm_e.cores, rm_e.alloy) == (470, 6, 5)
    assert rm_e.spend_alloy(2) and (rm_e.metal, rm_e.cores, rm_e.alloy) == (470, 6, 3)
    assert not rm_e.spend_cores(99) and not rm_e.spend_alloy(99) and not rm_e.spend_scrap(9999) and not rm_e.spend_alloy(-1)
    assert (rm_e.metal, rm_e.cores, rm_e.alloy) == (470, 6, 3)
    assert rm_e.buy_node("gatillo_automatico") and (rm_e.metal, rm_e.cores, rm_e.alloy) == (470, 5, 3)      # árbol: núcleos
    assert rm_e.buy_drone_upgrade("Damage_Attack") and (rm_e.metal, rm_e.cores, rm_e.alloy) == (470, 5, 1)     # drones: aleación
    assert not rm_e.buy_drone_upgrade("Velocity_Recon") and rm_e.alloy == 1                                    # faltan 2
    # --- Aleación: estado global (res.alloy), checkpoints y guardado de CampaignRun (con 0 por defecto)
    snap_e = rm_e.snapshot()
    rm_e.alloy = 0
    rm_e.restore(snap_e)
    assert rm_e.alloy == 1 and snap_e["alloy"] == 1
    legacy_snap = dict(snap_e)
    legacy_snap.pop("alloy")
    rm_e.restore(legacy_snap)
    assert rm_e.alloy == 0                                                     # checkpoint antiguo sin aleación: 0
    rm_e.alloy = 4
    saved_e = rm_e.campaign_run.to_dict()
    assert saved_e["tech_alloy"] == 4 and json.dumps(saved_e)
    assert _CRe.from_dict(saved_e).tech_alloy == 4 and _CRe.from_dict(saved_e).to_dict() == saved_e
    legacy_e = dict(saved_e)
    legacy_e.pop("tech_alloy")
    assert _CRe.from_dict(legacy_e).tech_alloy == 0                           # partida guardada antes de la aleación
    assert _CRe.from_dict({"tech_alloy": -3}).tech_alloy == 0                  # nunca negativa
    run_e = _CRe()
    run_e.tech_alloy = 3
    run_e.start_map("map_1_infiltration", res=ResourceManager())
    assert run_e.tech_alloy == 3                                               # persiste al cambiar de mapa
    rm_e.reset()
    assert rm_e.alloy == 0                                                     # campaña nueva

    # --- VULCANO: cola de prioridad, 80 HP/s a una sola estructura y reserva de 25 de chatarra
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=500, vulcano=True)
    w, res, v6 = a2.world, game.resources, a2.vulcano
    assert v6 is not None
    cc6 = Vector2(a2.core.pos)
    wall6 = create_building("wall", cc6 + Vector2(220, -220))
    gate6 = create_building("compuerta", cc6 + Vector2(300, -220))
    pylon6 = create_building("pylon", cc6 + Vector2(220, 220))
    tower6 = create_building("tower", cc6 + Vector2(300, 220))
    gen6 = create_building("pylon", cc6 + Vector2(-220, 220))                 # segundo pilón (antes un generador)
    foco6 = create_building("foco", cc6 + Vector2(-300, 220))
    for b_ in (wall6, gate6, pylon6, tower6, gen6, foco6):
        a2._register(b_)
    assert [_Vul.priority_tier(x_) for x_ in (a2.core, pylon6, gen6, tower6, wall6, gate6, foco6)] == [0, 1, 1, 1, 2, 2, 3]
    for b_ in (a2.core, wall6, gate6, pylon6, tower6, gen6, foco6):
        b_.hp = b_.max_hp * 0.3
    v6.target = None
    assert v6.choose_target(w) is a2.core                                      # 1) el Centro de Control
    res.metal = 500
    hp_others = [b_.hp for b_ in (wall6, gate6, pylon6, tower6, gen6, foco6)]
    v6.update(1.0, w, res)
    assert C.VULCANO_REPAIR_RATE == 80
    assert abs(a2.core.hp - (a2.core.max_hp * 0.3 + 80)) < 1e-6                # 80 HP/s, a UNA sola estructura
    assert [b_.hp for b_ in (wall6, gate6, pylon6, tower6, gen6, foco6)] == hp_others
    assert res.metal == 500 - int(80 * C.VULCANO_METAL_PER_HP)                 # chatarra proporcional (7,6 -> 7 y 0,6 de deuda)
    a2.core.hp = a2.core.max_hp
    gen6.hp = gen6.max_hp
    pylon6.hp = pylon6.max_hp * 0.2
    assert v6.choose_target(w) is pylon6                                       # 2) red activa: el de menos vida
    v6.update(1 / 60, w, res)
    tower6.hp = tower6.max_hp * 0.1                                            # otra del mismo nivel con menos vida...
    wall6.hp = wall6.max_hp * 0.05                                             # ...y un muro (nivel inferior) casi roto
    assert v6.choose_target(w) is pylon6                                       # termina lo que empezó
    a2.core.hp = a2.core.max_hp * 0.4
    assert v6.choose_target(w) is a2.core                                      # pero el Centro de Control se adelanta
    a2.core.hp = a2.core.max_hp
    pylon6.hp = tower6.hp = pylon6.max_hp                                      # (red sana)
    tower6.hp = tower6.max_hp
    v6.target = None
    assert v6.choose_target(w) is wall6                                        # 3) bloqueo: muros y compuertas
    wall6.hp = gate6.hp = wall6.max_hp
    gate6.hp = gate6.max_hp
    v6.target = None
    assert v6.choose_target(w) is foco6                                        # 4) el resto
    gen6.hp = gen6.max_hp * 0.3
    assert v6.choose_target(w) is gen6                                         # el generador (red activa) se adelanta
    # reserva: con 25 o menos se detiene en seco; nunca negativa
    foco6.hp = foco6.max_hp
    res.metal = 30
    for _ in range(60 * 30):
        v6.update(1 / 60, w, res)
        assert res.metal >= C.VULCANO_SCRAP_RESERVE
    assert res.metal == C.VULCANO_SCRAP_RESERVE and gen6.hp < gen6.max_hp and not v6.repairing      # se paró en 25
    hp_g = gen6.hp
    res.metal = 25
    v6.update(1.0, w, res)
    assert gen6.hp == hp_g and res.metal == 25
    res.metal = 0
    v6.update(1.0, w, res)
    assert gen6.hp == hp_g and res.metal == 0                                  # sin chatarra: ni repara ni baja de 0
    game.machine.transition(GameState.MENU)


def test_099_aleacion_extra_tanque_de_oleada_avanzada_y_victoria_con_el(game):
    """Aleación extra: Tanque de oleada avanzada y victoria con el Centro de Control sano"""
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 0, metal=500)
    run_a = game.campaign_run
    al0 = game.resources.alloy
    tank_a = Enemy("tank", Vector2(a2.core.pos) + Vector2(300, 0), a2.CC_POS, a2.world.enemies)
    a2.wave.wave = 3
    a2._on_enemy_death(tank_a)
    assert game.resources.alloy == al0                                                 # antes de la oleada 4: nada
    a2.wave.wave = 4
    a2._on_enemy_death(tank_a)
    assert game.resources.alloy == al0 + U.ALLOY_BONUS["tank_drop"]                    # +1 garantizada
    a2._on_enemy_death(tank_a)
    assert game.resources.alloy == al0 + 1                                             # solo una vez por mapa
    sc_scout = Enemy("scout", Vector2(a2.core.pos) + Vector2(300, 0), a2.CC_POS, a2.world.enemies)
    a2._on_enemy_death(sc_scout)
    assert game.resources.alloy == al0 + 1
    # victoria: +2 si el Centro de Control supera el 75% de vida (solo la primera vez que se gana el mapa)
    al1 = game.resources.alloy
    a2.core.hp = a2.core.max_hp * 0.80
    run_a.on_map_complete(True, a2, game.resources)
    assert game.resources.alloy == al1 + U.CAMPAIGN_MAP_ALLOY["map_1_infiltration"] + U.ALLOY_BONUS["clear_reward"]
    al2 = game.resources.alloy
    run_a.on_map_complete(True, a2, game.resources)
    assert game.resources.alloy == al2                                                 # repetir el mapa no paga
    a2.wave.wave = 4
    a2._tank_alloy_given = False
    a2._on_enemy_death(tank_a)
    assert game.resources.alloy == al2                                                 # mapa ya ganado: tampoco el Tanque
    game.machine.transition(GameState.MENU)
    a2 = campaign_act2(game, 1, metal=500)
    al3 = game.resources.alloy
    a2.core.hp = a2.core.max_hp * 0.70
    game.campaign_run.on_map_complete(True, a2, game.resources)
    assert game.resources.alloy == al3 + U.CAMPAIGN_MAP_ALLOY["map_2_push"]            # con el Centro dañado: sin bonus
    game.machine.transition(GameState.MENU)

    # =============================================================================
