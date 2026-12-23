"""El Operador: movimiento, dash, munición, combate y su árbol de mejoras."""
import math
import random
import random as _rnd8
import random as _rnd_cmd

import pygame
from pygame.math import Vector2

import config as C
from src.config import UNITS as _U8, UNITS as U
from src.entities import enemy as _enemy_mod, factory as _factory_mod, WorldRefs
from src.entities.ammo import AmmoBox
from src.entities.building import Building, Building as _Bld, Compuerta
from src.entities.drones import ReconDrone
from src.entities.enemy import Enemy
from src.entities.factory import drone_stats as _ds3
from src.entities.obstacle import Obstacle, Obstacle as _Obs8
import src.entities.player as _pmod
from src.entities.player import Player
from src.entities.projectile import Projectile as _Proj
from src.entities.vulcano import Vulcano
from src.managers.resource_manager import CampaignRun as _CR8, CampaignRun as _CRm, ResourceManager
from src.managers.state_machine import GameState
from src.map.game_map import Camera
from src.mechanics import combat, command_tree as _cmd
from src.mechanics.upgrades import UpgradeManager
from src.scenes.interlude import TREE_BOTTOM, tree_layout
from src.ui import structure_art as gart
from src.ui.hud import HUD, OperatorTreeUI, reachable_rewards as _reach
from src.ui.tooltips import building_card as _bcard, structure_card as _scard

from helpers import build, dismiss, held, Keys, mouse, mpos, new_act2, new_op_arena, press, step, teleport


def test_002_dash_municion_juiciness():
    """Dash, munición, juiciness"""
    empty = pygame.sprite.Group()
    p = Player((500, 500), 2000, 1200)
    held.clear()
    held[pygame.K_d] = True
    held[pygame.K_LSHIFT] = True
    x0 = p.pos.x
    p.update(1 / 60, held, (900, 500), empty)
    assert p.is_invulnerable and abs(p.dash_cooldown_timer - C.DASH_COOLDOWN) < 0.05
    hp0 = p.hp
    p.take_damage(10)
    assert p.hp == hp0                                   # inmune durante el dash
    frames_dashing = 1
    while p.is_invulnerable and frames_dashing < 30:
        p.update(1 / 60, held, (900, 500), empty)
        frames_dashing += 1
    assert 9 <= frames_dashing <= 12, frames_dashing     # 0.15 s de dash
    assert 110 < p.pos.x - x0 < 175                      # ~ 300 * 2.8 * 0.15 = 126 px
    p.take_damage(10)
    assert p.hp == hp0 - 10                              # el dash termino
    held.clear()
    for _ in range(100):
        p.update(1 / 60, held, (900, 500), empty)        # pasa el cooldown de 1.4 s
    assert p.dash_cooldown_timer == 0
    held[pygame.K_SPACE] = True
    p.update(1 / 60, held, (900, 500), empty)
    assert not p.is_invulnerable                         # ESPACIO ya no es dash: es la pausa táctica
    held.clear()
    held[pygame.K_LSHIFT] = True
    p.update(1 / 60, held, (900, 500), empty)
    assert p.is_invulnerable                             # el dash solo va en SHIFT
    held.clear()
    # munición (Acto 2+): 3 cargadores de 50 (150 en total) y recarga automática de 0.8 s
    pa = Player((500, 500), 2000, 1200)
    pa.projectile_groups = (pygame.sprite.Group(),)
    assert (pa.ammo, pa.capacity, pa.mag_size, pa.mag_rounds, pa.reserve) == (150, 150, 50, 50, 100)
    for _ in range(50):
        pa.shoot()
    assert pa.mag_rounds == 0 and pa.reload_timer == C.PLAYER_RELOAD_TIME == 0.8 and pa.shots_fired == 50 and pa.ammo == 100
    assert not pa.can_fire()                             # recargando: no dispara
    for _ in range(60):
        pa.update(1 / 60, held, (900, 500), empty)
    assert pa.mag_rounds == 50 and pa.reserve == 50 and pa.ammo == 100 and pa.reload_timer <= 0
    bullet0 = next(iter(pa.projectile_groups[0]))
    assert bullet0.speed == 600 and abs(bullet0.lifetime - 270 / 600) < 1e-9        # alcance 270 px, 600 px/s
    # hit-flash, chispas, shake
    combat.FX.clear()
    p.take_damage(1, direct=True)
    assert combat.FX.consume_shake() and not combat.FX.consume_shake()
    cam = Camera(1280, 720)
    cam.shake()
    cam.tick(0.016)
    assert all(2 <= abs(v) <= 4 for v in cam.shake_offset), cam.shake_offset
    for _ in range(10):
        cam.tick(0.016)
    assert cam.shake_offset == (0, 0)
    grp = pygame.sprite.Group()
    e = Enemy("tank", (100, 100), (200, 100), grp)
    e.take_damage(1)
    assert e.flash_frames == C.HIT_FLASH_FRAMES == 1
    surf = pygame.Surface((300, 300))
    e.draw(surf)
    e.draw(surf)
    assert e.flash_frames == 0
    assert e._white_image().get_at((e.rect.w // 2, e.rect.h // 2))[:3] == (255, 255, 255)
    combat.FX.clear()
    combat.FX.spark((0, 0))
    assert 3 <= len(combat.FX.sparks) <= 5
    combat.FX.update(0.25)
    assert not combat.FX.sparks                          # viven 0.2 s


def test_024_operador_y_combate_1_3_con_energia_asistencia_de_apuntado(game):
    """Operador y combate: 1.3 con energía, asistencia de apuntado, evasión de muros, bloques de vida y botiquines"""
    screens = game.machine.screens

    # nerf a distancia: -20% de vida y -18% de alcance
    assert (_U8.ENEMIES["soldier"]["hp"], _U8.ENEMIES["soldier"]["range"]) == (144, 160)
    assert (_U8.ENEMIES["tank"]["hp"], _U8.ENEMIES["tank"]["range"]) == (1120, 312)
    # --- 1.3: arranca con la energía del Reactor (0/50, sin números rojos), aviso de Modo Construcción y su pausa
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_3)
    s8 = screens[GameState.SUB_ACT_1_3]
    dismiss(game)
    assert (game.resources.energy, game.resources.energy_cap) == (0, 50) and s8.energy_free() == 50
    assert "ESPACIO modo construcción" in s8.HINT and s8.PAUSE_TITLE == "MODO CONSTRUCCIÓN"
    step(game, 2)
    press(game, pygame.K_SPACE)
    assert s8.paused
    step(game, 2)                                                                     # dibuja el aviso y el banner en pausa
    press(game, pygame.K_SPACE)
    assert not s8.paused
    # --- bloques de vida y botiquín con [H]
    p8 = s8.player
    assert p8.health_blocks == 3 and p8.max_hp == 100
    p8.take_damage(40)                                                                # 60 HP: 2 bloques, uno dañado
    assert p8.lost_blocks == 1 and p8.blocks_left == 2
    game.resources.medkits = 0
    press(game, pygame.K_h)
    assert game.resources.medkits == 0 and p8.lost_blocks == 1                        # sin botiquines no pasa nada
    assert game.resources.add_medkits(9) == 5 and game.resources.medkits == 5         # bolsillo de 5
    press(game, pygame.K_h)
    assert game.resources.medkits == 4 and p8.lost_blocks == 0 and p8.hp == p8.max_hp
    press(game, pygame.K_h)
    assert game.resources.medkits == 4                                                # sin bloques perdidos no se gasta
    # --- recogida: un botiquín en el suelo va al bolsillo; con el bolsillo lleno se queda en el suelo
    kit8 = s8.drop_medkit(p8.pos + Vector2(10, 0))
    step(game, 3)
    assert not kit8.alive() and game.resources.medkits == 5
    kit8b = s8.drop_medkit(p8.pos + Vector2(10, 0))
    step(game, 3)
    assert kit8b.alive() and game.resources.medkits == 5
    kit8b.kill()
    # botín de enemigos: el tanque suelta botiquín con su probabilidad (20%)
    _r8 = _rnd8.Random(0)
    drops8 = sum(1 for _ in range(500) if s8.roll_medkit_drop(Vector2(100, 100), "tank", _r8) is not None)
    assert 70 <= drops8 <= 130, drops8
    for k_ in list(s8.world.medkits):
        k_.kill()
    # persiste en la campaña
    assert _CR8.from_dict(game.resources.campaign_run.to_dict()).medkits == 5 and _CR8.from_dict({}).medkits == 0
    # --- asistencia de apuntado: dentro del cono de 15° la bala va al enemigo; fuera, recta al cursor
    for e_ in list(s8.world.enemies):
        e_.kill()
    p8.aim_dir = Vector2(1, 0)
    foe8 = s8.spawn_enemy("scout", p8.pos + Vector2(200, 35))                         # a ~10° del cursor
    d8 = p8.assisted_aim()
    assert abs(d8.angle_to(foe8.pos - p8.pos)) < 1e-6
    grp8 = pygame.sprite.Group()
    p8.projectile_groups = (grp8,)
    p8.shoot()
    assert abs(next(iter(grp8)).vel.normalize().angle_to(foe8.pos - p8.pos)) < 0.01   # la bala sale corregida
    foe8.pos = p8.pos + Vector2(200, 90)                                              # a ~24°: fuera del cono
    assert p8.assisted_aim() == Vector2(1, 0)
    p8.aim_assist = False
    foe8.pos = p8.pos + Vector2(200, 35)
    assert p8.assisted_aim() == Vector2(1, 0)
    p8.aim_assist = True
    foe8.kill()
    game.machine.transition(GameState.MENU)
    # --- evasión de muros: el enemigo que empuja de frente contra una pared la rodea en vez de quedarse trabado
    solids8 = pygame.sprite.Group(_Obs8(pygame.Rect(480, 100, 40, 200)))
    grp_e8 = pygame.sprite.Group()
    ew8 = Enemy("soldier", (440, 200), (700, 205), grp_e8)
    ew8.straight = True                                                               # rumbo en línea recta contra la pared
    grp_e8.add(ew8)
    for _ in range(60 * 8):
        ew8.update(1 / 60, pygame.sprite.Group(), None, solids8)
    assert ew8.pos.x > 530, ew8.pos                                                   # pasó al otro lado
    assert not ew8.rect.colliderect(pygame.Rect(480, 100, 40, 200))
    # --- Celda Vital I y II (Supervivencia, niveles 3 y 4): cuarto y quinto bloque de vida
    rm8 = ResourceManager()
    rm8.cores = 14                                                                    # 1 + 3 + 4 + 6
    for n_ in ("impulso_doble", "blindaje_titanio"):
        assert rm8.buy_node(n_)
    assert rm8.node_state("celda_vital") == "available" and rm8.node_state("celda_vital_2") == "locked" and rm8.player_max_hp == 100
    assert rm8.buy_node("celda_vital") and rm8.cores == 6 and rm8.player_max_hp == 133
    pc8 = Player((0, 0), 100, 100)
    pc8.apply_upgrades(rm8)
    assert pc8.health_blocks == 4 and pc8.max_hp == 133 and abs(pc8.block_size - 33.25) < 1e-9
    assert rm8.buy_node("celda_vital_2") and rm8.cores == 0 and rm8.player_max_hp == 166
    pc8.apply_upgrades(rm8)
    assert pc8.health_blocks == 5 and pc8.max_hp == 166 and abs(pc8.block_size - 33.2) < 1e-9
    pc8.take_damage(74)                                                               # 74 - 4 de blindaje = 70: 96 HP, 2 bloques perdidos
    assert pc8.blocks_left == 3 and pc8.lost_blocks == 2
    assert pc8.use_medkit() and pc8.use_medkit() and pc8.lost_blocks == 0 and pc8.hp == pc8.max_hp   # 1 botiquín por bloque
    assert C.MEDKIT_MAX == 5
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.op_nodes.update({"impulso_doble", "blindaje_titanio", "celda_vital", "celda_vital_2"})
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_3)
    dismiss(game)
    assert screens[GameState.SUB_ACT_1_3].player.health_blocks == 5
    step(game, 2)                                                                     # el HUD dibuja los 5 bloques
    game.machine.transition(GameState.MENU)


def test_053_arbol_de_mejoras_del_operador_terminal_tactico_dos_ramas(game):
    """Árbol de mejoras del Operador (Terminal Táctico): dos ramas lineales, solo Núcleos de Plasma"""
    screens = game.machine.screens
    # economía separada: el árbol se paga SOLO con núcleos de plasma (la chatarra nunca se toca)
    rm = ResourceManager()
    rm.metal, rm.cores = 5000, 40
    assert set(U.OPERATOR_TREE) == {"gatillo_automatico", "calibre_perforante", "sobrecarga_balistica",
                                    "impulso_doble", "blindaje_titanio", "celda_vital", "celda_vital_2",   # Ofensiva 3 y Supervivencia 4
                                    "cargador_tambor", "culata_reforzada", "nanorreparadores", "servomotores",   # finales: elige una
                                    "linea_montaje", "reciclaje_campo", "red_eficiente",                     # rama de Mando
                                    "hangar_ampliado", "artilleria_pesada"}
    assert rm.node_state("gatillo_automatico") == "available" and rm.node_state("calibre_perforante") == "locked"
    m0, c0 = rm.metal, rm.cores
    assert not rm.buy_node("calibre_perforante") and rm.cores == c0       # bloqueado: falta el prerrequisito
    assert not rm.buy_node("sobrecarga_balistica") and rm.cores == c0
    assert rm.bullet_damage() == 12 and rm.bullet_pierce() == 1 and rm.fire_cooldown() == 0.15
    assert rm.buy_node("gatillo_automatico") and rm.cores == c0 - 1 and rm.node_state("gatillo_automatico") == "owned"
    assert not rm.buy_node("gatillo_automatico")                          # no se compra dos veces
    assert rm.node_state("calibre_perforante") == "available" and rm.node_state("sobrecarga_balistica") == "locked"
    assert rm.bullet_damage() == 12 and rm.fire_cooldown() == 0.15        # A1 solo da el fuego continuo
    assert rm.buy_node("calibre_perforante") and rm.cores == c0 - 4       # 3 núcleos
    assert rm.bullet_damage() == 16 and rm.bullet_pierce() == 2 and rm.fire_cooldown() == 0.15
    assert rm.buy_node("sobrecarga_balistica") and rm.cores == c0 - 9     # 5 núcleos
    assert rm.bullet_damage() == 20 and rm.bullet_pierce() == 2 and rm.fire_cooldown() == 0.12
    assert rm.metal == m0                                                 # ni un ⚙ en todo el árbol
    rm.cores = 0
    assert not rm.buy_node("impulso_doble") and not rm.owns("impulso_doble")      # sin núcleos no, aunque sobre chatarra
    rm.cores = 1
    assert rm.buy_node("impulso_doble") and rm.cores == 0
    assert rm.node_state("blindaje_titanio") == "available" and not rm.buy_node("blindaje_titanio")
    rm.cores = 7
    assert rm.buy_node("blindaje_titanio") and rm.cores == 4 and rm.buy_node("celda_vital") and rm.cores == 0
    assert len(rm.op_nodes) == 6 and rm.player_max_hp == 133 and rm.metal == m0 and rm.ammo_capacity() == 150   # sin bonus de munición
    # los costos coinciden con UNITS (chatarra siempre 0; núcleos 1/3/5+6, 1/3/4/6+7 y 1/3/5+7 = 52 con una opción por final);
    # cada nodo cuelga del anterior y las dos últimas de cada rama cuelgan del mismo nodo (elige una)
    assert sum(s_["cores"] for s_ in U.OPERATOR_TREE.values()) == 52 + 6 + 7 + 7 and "nanoregeneracion" not in U.OPERATOR_TREE
    for br, nodes in U.UPGRADES_TREE.items():
        assert [U.OPERATOR_TREE[n]["cores"] for n in nodes] == {"offensive": [1, 3, 5, 6, 6], "survival": [1, 3, 4, 6, 7, 7],
                                                               "command": [1, 3, 5, 7, 7]}[br]
        assert all(U.OPERATOR_TREE[n]["branch"] == br for n in nodes)
        chain, (end_a, end_b) = nodes[:-2], nodes[-2:]
        assert [U.OPERATOR_TREE[n]["requires"] for n in chain] == [None] + chain[:-1]
        assert U.OPERATOR_TREE[end_a]["requires"] == U.OPERATOR_TREE[end_b]["requires"] == chain[-1]
        assert rm.node_rival(end_a) == end_b and rm.node_rival(end_b) == end_a and rm.node_rival(chain[-1]) is None
    for node, spec in U.OPERATOR_TREE.items():
        assert rm.node_cost(node) == (0, spec["cores"]) and spec["cost"] == 0 and (spec["tier"] == 1) == (spec["requires"] is None)
    snap_u = rm.snapshot()
    rm.op_nodes.clear()
    rm.restore(snap_u)
    assert len(rm.op_nodes) == 6                                          # viaja en los checkpoints
    assert rm.op_nodes is rm.campaign_run.op_nodes                        # ...y vive en CampaignRun
    rm.reset()
    assert rm.op_nodes == set() and rm.cores == 0 and rm.metal == 150     # campaña nueva: sin mejoras ni núcleos
    rm.metal = 5000
    assert not rm.buy_node("gatillo_automatico")                          # sin núcleos, aunque sobre chatarra
    # Terminal Táctico: el árbol se ve completo, con bloqueos, y se compra con clic
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.initial_done = True
    game.resources.metal, game.resources.cores = 1000, 13
    game.machine.transition(GameState.ACT_2_BASE)
    term = screens[GameState.ACT_2_BASE]
    layout = tree_layout()
    assert set(layout) == set(U.OPERATOR_TREE) and len({(r_.x, r_.y) for r_ in layout.values()}) == len(U.OPERATOR_TREE)
    assert all(r_.right <= C.WINDOW_WIDTH and r_.bottom <= TREE_BOTTOM for r_ in layout.values())   # sobre los drones de la Fábrica
    assert all(d_.top > TREE_BOTTOM + 20 for d_ in term.drone_rects.values())
    assert not any(a_.colliderect(b_) for i_, a_ in enumerate(layout.values()) for b_ in list(layout.values())[i_ + 1:])
    assert term.node_rects == layout


    def click_node(node):
        game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=layout[node].center))


    click_node("sobrecarga_balistica")                                    # bloqueado
    assert not game.resources.owns("sobrecarga_balistica") and "Bloqueada" in term.upgrade_msg and game.resources.cores == 13
    click_node("gatillo_automatico")
    assert game.resources.owns("gatillo_automatico") and game.resources.cores == 12 and "comprada" in term.upgrade_msg
    click_node("calibre_perforante")
    click_node("sobrecarga_balistica")
    assert game.resources.owns("sobrecarga_balistica") and game.resources.cores == 4 and game.resources.metal == 1000
    click_node("impulso_doble")
    click_node("blindaje_titanio")
    assert game.resources.cores == 0
    click_node("celda_vital")
    assert not game.resources.owns("celda_vital") and "Faltan núcleos" in term.upgrade_msg
    game.machine.draw(game.screen)                                        # se dibuja con propios, bloqueados y disponibles
    pl = Player((0, 0), 2000, 1200)                                       # el Operador (incursiones) lleva el árbol puesto
    pl.apply_upgrades(game.resources)
    assert pl.automatic_fire and abs(pl.shoot_cooldown - 0.12) < 1e-9 and pl.bullet_damage == 20 and pl.bullet_pierce == 2
    assert pl.dash_charges_max == 2 and pl.flat_armor == 4 and pl.capacity == 150
    assert pl.regen_delay == C.PLAYER_REGEN_DELAY and pl.regen_mult == 1.0          # sin B3
    # final de rama (elige una): Cargador de Tambor o Culata Reforzada; comprar una descarta la otra
    game.resources.cores = 6
    click_node("culata_reforzada")
    assert game.resources.owns("culata_reforzada") and game.resources.cores == 0
    assert game.resources.node_state("cargador_tambor") == "excluded"
    game.resources.cores = 6
    click_node("cargador_tambor")
    assert not game.resources.owns("cargador_tambor") and game.resources.cores == 6 and "ya elegiste" in term.upgrade_msg
    game.machine.draw(game.screen)                                        # dibuja también la opción descartada
    pl.apply_upgrades(game.resources)
    assert pl.melee_damage == 50 and pl.melee_knockback == 90 and pl.capacity == 150
    game.machine.transition(GameState.MENU)
    game.resources.op_nodes.add("impulso_doble")
    game.machine.transition(GameState.SUB_ACT_1_2)
    assert screens[GameState.SUB_ACT_1_2].player.dash_charges_max == 2    # también en el Acto 1


def test_054_rama_de_mando_del_arbol_fabrica_chatarra_energia_y_final_a(game):
    """Rama de Mando del árbol: Fábrica, chatarra, energía y final a elegir (solo en modo Comandante)"""
    _CR_migrate = _CRm.migrate_op_nodes
    assert U.COMMAND_EFFECTS == {"factory_time_mult": 0.75, "scrap_mult": 1.25, "turret_energy_mult": 0.80,
                                 "hangar_drones": 2, "turret_damage": 0.15}
    rmc = ResourceManager()
    assert rmc.node_state("linea_montaje") == "available" and rmc.node_state("reciclaje_campo") == "locked"
    rmc.cores = 16
    for node_ in ("linea_montaje", "reciclaje_campo", "red_eficiente", "artilleria_pesada"):
        assert rmc.buy_node(node_), node_
    assert rmc.cores == 0 and rmc.node_state("hangar_ampliado") == "excluded"
    _m0 = _cmd.apply(rmc, commander=False)                                # escenas del Operador: todo a su valor base
    assert (_m0.factory_time_mult, _m0.extra_drones, _m0.scrap_mult) == (1.0, 0, 1.0)
    assert _m0.turret_energy_mult == 1.0 and _m0.command_turret_damage == 0.0
    _cmd.apply(rmc, mods=_m0)
    assert (_m0.factory_time_mult, _m0.extra_drones, _m0.scrap_mult) == (0.75, 0, 1.25)
    assert _m0.turret_energy_mult == 0.80 and _m0.command_turret_damage == 0.15
    tw_, ba_ = _Bld("tower", (0, 0)), _Bld("balista", (0, 0))
    tw_.world = ba_.world = _wm = WorldRefs()                             # las torretas leen la Red Eficiente de su mundo
    _cmd.apply(rmc, mods=_wm.mods)
    assert (tw_.energy_cost, tw_.energy_draw(), ba_.energy_cost, ba_.energy_draw()) == (5, 4, 12, 10)   # el coste base no cambia
    assert _Bld("pylon", (0, 0)).energy_draw() == 1                       # solo las torretas
    fab_ = _factory_mod.Factory((0, 0), _wm.mods)
    assert fab_.build_total == 15.0 and fab_.build_left == 15.0 and fab_.production_total == 7.5
    _r1, _r2 = _rnd_cmd.Random(5), _rnd_cmd.Random(5)
    _cmd.apply(rmc, commander=False, mods=_wm.mods)
    base_drops = [_enemy_mod.roll_drop("tank", _r1, _wm.mods.scrap_mult) for _ in range(40)]
    _cmd.apply(rmc, mods=_wm.mods)
    more_drops = [_enemy_mod.roll_drop("tank", _r2, _wm.mods.scrap_mult) for _ in range(40)]
    assert [int(v_ * 1.25 + 0.5) for v_ in base_drops] == more_drops and sum(more_drops) > sum(base_drops)
    rmc.op_nodes.discard("artilleria_pesada"); rmc.op_nodes.add("hangar_ampliado")
    _cmd.apply(rmc, mods=_wm.mods)
    assert _factory_mod.drones_per_factory(_wm.mods) == 10 and _wm.mods.command_turret_damage == 0.0
    assert _CR_migrate(["linea_montaje", "reciclaje_campo", "red_eficiente", "hangar_ampliado", "artilleria_pesada"]) == (
        {"linea_montaje", "reciclaje_campo", "red_eficiente", "hangar_ampliado"}, 7)
    # en un mapa (modo Comandante) los efectos están puestos; en el Acto 1 vuelven a su valor base
    a2 = new_act2(game, metal=2000, before=lambda r_: r_.op_nodes.update({"linea_montaje", "reciclaje_campo", "red_eficiente",
                                                                           "hangar_ampliado"}))
    assert a2.world.mods.factory_time_mult == 0.75 and a2.world.mods.turret_energy_mult == 0.80
    assert _factory_mod.drones_per_factory(a2.world.mods) == 10
    assert build(a2, "pylon", (520, 600)) and build(a2, "tower", (600, 660))
    a2.grid.update()
    step(game, 2)
    tw2_ = next(iter(a2.world.towers))
    assert tw2_.energized and a2.res.energy == 1 + 4                        # pilón 1 + torreta 4 (antes 5)
    # al COLOCAR también cuenta la Red Eficiente: con 4 libres cabe una Ligera (pide 4, no 5); la tarjeta enseña 4
    _m2 = a2.world.mods
    assert _Bld.energy_need("tower", _m2) == 4 and _Bld.energy_need("balista", _m2) == 10 and _Bld.energy_need("pylon", _m2) == 1
    assert _Bld.energy_need("tower") == 5                                  # sin modificadores: el consumo base
    a2.energy_free = lambda: 4
    assert a2._energy_ok("tower") and not a2._energy_ok("balista")
    assert _bcard("tower", 0, a2.res, 4, a2.world.mods)["rows"][0][3] == 4
    del a2.energy_free
    game.machine.transition(GameState.MENU)
    game.machine.transition(GameState.SUB_ACT_1_2)
    _m12 = game.machine.screens[GameState.SUB_ACT_1_2].world.mods
    assert (_m12.factory_time_mult, _m12.turret_energy_mult, _m12.scrap_mult) == (1.0, 1.0, 1.0)
    _cmd.apply(None, mods=_wm.mods)                                        # sin recursos: todo a su valor base
    assert _factory_mod.drones_per_factory(_wm.mods) == U.DRONES_PER_FACTORY


def test_056_municion_semiautomatico_cargadores_cajas_advertencias_y(game):
    """Munición: semiautomático, cargadores, cajas, advertencias y combate cuerpo a cuerpo"""
    screens = game.machine.screens
    # Acto 1: munición infinita y disparo semiautomático (1 clic = 1 disparo)
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    dismiss(game)
    pl = s.player
    step(game, 3)                                           # suelta el clic que cerró el diálogo
    assert pl.infinite_ammo and not pl.automatic_fire
    n0 = pl.ammo
    mouse[0] = True
    step(game, 40)                                       # clic mantenido: UN solo disparo
    mouse[0] = False
    assert pl.shots_fired == 1
    for _ in range(120):                                 # 120 clics sueltos: nunca se agota
        mouse[0] = True
        step(game, 5)
        mouse[0] = False
        step(game, 5)
    assert pl.shots_fired >= 100 and pl.ammo == n0 and pl.mag_rounds == pl.mag_size and not pl.out_of_ammo
    assert "ammo_limited" not in game.hints.shown        # el aviso de munición limitada es del Acto 2
    game.machine.draw(game.screen)                       # HUD del Acto 1: "MUNICIÓN ∞"
    # Acto 2+: limitada, cargadores y recarga de 0.8 s; el fuego continuo es una mejora
    a2 = new_op_arena(game, metal=3000)
    w = a2.world
    for d_ in list(w.drones):
        d_.kill()
    pl = a2.player
    assert not pl.infinite_ammo and (pl.ammo, pl.capacity, pl.mag_rounds, pl.reserve) == (150, 150, 50, 100)
    teleport(a2, Vector2(900, 800))
    for _ in range(10):
        mouse[0] = True
        step(game, 5)
        mouse[0] = False
        step(game, 5)
    assert pl.ammo == 150 - pl.shots_fired and pl.shots_fired >= 8
    pl.full_ammo()
    pl.shots_fired = 0
    pl.automatic_fire = True
    mouse[0] = True
    step(game, 60)                                       # automático: mantener = fuego continuo a 0.15 s
    mouse[0] = False
    assert 5 <= pl.shots_fired <= 8, pl.shots_fired
    pl.automatic_fire = False
    # umbrales del HUD: blanco, AMARILLO (<30) y ROJO (<10)
    def with_ammo(n):
        pl.mag_rounds, pl.reserve, pl.reload_timer = min(n, 50), max(0, n - 50), 0.0
        return HUD.ammo_color(pl)
    assert with_ammo(120) == C.WHITE and with_ammo(30) == C.WHITE
    assert with_ammo(29) == C.YELLOW and with_ammo(10) == C.YELLOW
    assert with_ammo(9) == C.RED and with_ammo(0) == C.RED
    for n in (120, 29, 9, 0):                            # el HUD se dibuja en cada estado (con mensaje cuando toca)
        with_ammo(n)
        for tick in (0, 450):
            pygame.time.get_ticks = (lambda t=tick: t)
            game.machine.draw(game.screen)
    pygame.time.get_ticks = lambda: 1000
    # cajas de munición: +50 balas hasta la capacidad; no se desperdician si ya está llena
    with_ammo(60)
    box = AmmoBox(pl.pos + Vector2(10, 0))
    w.ammo_boxes.add(box); w.all_sprites.add(box)
    step(game, 3)
    assert not box.alive() and pl.ammo == 110
    with_ammo(150)
    box2 = AmmoBox(pl.pos + Vector2(10, 0))
    w.ammo_boxes.add(box2)
    step(game, 3)
    assert box2.alive() and pl.ammo == 150               # munición llena: la caja espera
    box2.kill()
    with_ammo(100)
    far_box = AmmoBox(pl.pos + Vector2(90, 0))
    w.ammo_boxes.add(far_box)
    press(game, pygame.K_e)                              # E recoge la caja cercana
    assert not far_box.alive() and pl.ammo == 150
    # drops: 30% en el Acto 2+ y ninguno en el Acto 1
    random.seed(11)
    n_boxes = 0
    for _ in range(1500):
        before = len(w.ammo_boxes)
        en = Enemy("scout", (1500, 300), a2.CC_POS, w.enemies)
        a2._on_enemy_death(en)
        n_boxes += len(w.ammo_boxes) - before
        for b_ in list(w.ammo_boxes):
            b_.kill()
        for sc_ in list(w.scraps):
            sc_.kill()
    assert abs(n_boxes / 1500 - 0.30) < 0.04, n_boxes / 1500
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.equipped = True
    game.machine.transition(GameState.SUB_ACT_1_2)
    s = screens[GameState.SUB_ACT_1_2]
    dismiss(game)
    for _ in range(400):
        s._on_enemy_death(Enemy("scout", (500, 300), s.player.pos, s.world.enemies))
    assert len(s.world.ammo_boxes) == 0                  # el tutorial no suelta munición
    # combate cuerpo a cuerpo: sin balas, el clic golpea (25 de daño, 50 px, 0.4 s, repulsión de 50 px)
    a2 = new_op_arena(game, metal=3000)
    w = a2.world
    for d_ in list(w.drones):
        d_.kill()
    pl = a2.player
    teleport(a2, Vector2(900, 800))
    aim = Vector2(1300, 800) - a2.camera.offset
    mpos[0], mpos[1] = int(aim.x), int(aim.y)
    front = Enemy("soldier", (942, 800), a2.CC_POS, w.enemies)
    behind = Enemy("soldier", (858, 800), a2.CC_POS, w.enemies)
    far_e = Enemy("soldier", (1010, 800), a2.CC_POS, w.enemies)
    for e_ in (front, behind, far_e):
        e_.speed = 0
        w.enemies.add(e_); w.all_sprites.add(e_); w.targets.add(e_)
    step(game, 2)
    pl.mag_rounds = pl.reserve = 0
    pl.reload_timer = 0.0
    assert pl.out_of_ammo
    x_front = front.pos.x
    shots0 = pl.shots_fired
    mouse[0] = True
    step(game, 2)
    assert pl.melee_swings == 1 and pl.shots_fired == shots0                          # golpea, no dispara
    assert front.max_hp - front.hp == 25 - 4                                          # 25 menos 4 de armadura plana
    assert front.pos.x - x_front > 40                                                 # repulsión de ~50 px
    assert behind.hp == behind.max_hp and far_e.hp == far_e.max_hp                    # ni el de atrás ni el lejano
    step(game, 12)                                                                    # 0.2 s: aún en enfriamiento
    assert pl.melee_swings == 1
    step(game, 20)                                                                    # pasó 0.4 s con el clic mantenido
    assert pl.melee_swings == 2
    mouse[0] = False
    # la repulsión no atraviesa muros
    build(a2, "wall", (1020, 800)) if False else None
    wall_k = Building("wall", (1000, 800))
    a2._register(wall_k)
    knock = Enemy("scout", (960, 800), a2.CC_POS, w.enemies)
    knock.speed = 0
    w.enemies.add(knock); w.all_sprites.add(knock)
    pl.melee_timer = 0.0
    teleport(a2, Vector2(920, 800))
    mouse[0] = True
    step(game, 2)
    mouse[0] = False
    assert not knock.rect.colliderect(wall_k.rect), (knock.pos, wall_k.rect)
    # con balas, el clic izquierdo dispara (no golpea)
    step(game, 2)                                                                       # el clic anterior ya se soltó
    for e_ in (front, behind, far_e, knock):
        e_.kill()
    pl.full_ammo()
    swings = pl.melee_swings
    mouse[0] = True
    step(game, 2)
    mouse[0] = False
    assert pl.melee_swings == swings and pl.shots_fired > shots0
    # hints de munición (munición limitada): limitada -> sin munición -> golpe defensivo
    a2 = new_op_arena(game, metal=3000)
    for d_ in list(a2.world.drones):
        d_.kill()
    pl = a2.player
    step(game, 3)
    mouse[0] = True
    step(game, 12)                                       # el clic espera el fin del enfriamiento inicial
    mouse[0] = False
    assert "ammo_limited" in game.hints.active and game.hints.active["ammo_limited"].text == "Munición limitada - busca suministros"
    pl.mag_rounds = pl.reserve = 0
    pl.reload_timer = 0.0
    step(game, 3)
    assert game.hints.active["no_ammo"].text == "SIN MUNICIÓN - Golpea cuerpo a cuerpo"
    mouse[0] = True
    step(game, 3)
    mouse[0] = False
    assert pl.melee_swings >= 1 and game.hints.active["melee"].text == "Click para golpe defensivo (25 daño)"
    assert "no_ammo" not in game.hints.active
    # mejora del Terminal Táctico: Gatillo Automático (1 núcleo); ya no hay mejoras de capacidad de munición
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.initial_done = True
    game.resources.metal, game.resources.cores = 1000, 1
    game.machine.transition(GameState.ACT_2_BASE)
    term = screens[GameState.ACT_2_BASE]
    for node in ("gatillo_automatico",):
        game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=term.node_rects[node].center))
    assert game.resources.metal == 1000 and game.resources.cores == 0
    game.machine.draw(game.screen)
    a2 = new_op_arena(game, metal=1000, fresh=False)
    pl = a2.player
    assert pl.automatic_fire and pl.capacity == 150 and pl.ammo == 150 and pl.mag_rounds == 50
    game.machine.draw(game.screen)                                                           # 3 cargadores en el HUD
    for d_ in list(a2.world.drones):
        d_.kill()
    teleport(a2, Vector2(900, 800))
    pl.shots_fired = 0
    step(game, 3)
    mouse[0] = True
    step(game, 60)
    mouse[0] = False
    assert 5 <= pl.shots_fired <= 8                                                          # fuego continuo comprado
    game.machine.transition(GameState.MENU)


def test_064_efectos_del_arbol_de_mejoras_sobre_el_operador():
    """Efectos del árbol de mejoras sobre el Operador"""
    empty = pygame.sprite.Group()
    pl = Player((500, 500), 2000, 1200)
    rm = ResourceManager()
    rm.metal, rm.cores = 9999, 99
    pl.apply_upgrades(rm)
    assert (pl.armor_reduction, pl.flat_armor, pl.dash_charges_max, pl.bullet_damage, pl.bullet_pierce) == (0.0, 0, 1, 12, 1)
    assert pl.repair_delay == C.REPAIR_DELAY and pl.capacity == 150 and not pl.automatic_fire
    assert pl.shoot_cooldown == 0.15 and pl.regen_delay == C.PLAYER_REGEN_DELAY == 3.0 and pl.regen_mult == 1.0
    # Ofensiva (Balística): A1 fuego continuo, A2 daño 16 + perforación, A3 daño 20 + cadencia 0,12 s
    assert rm.buy_node("gatillo_automatico")
    pl.apply_upgrades(rm)
    assert pl.automatic_fire and pl.bullet_damage == 12 and pl.bullet_pierce == 1 and pl.shoot_cooldown == 0.15
    assert rm.buy_node("calibre_perforante")
    pl.apply_upgrades(rm)
    assert pl.bullet_damage == 16 and pl.bullet_pierce == 2 and pl.shoot_cooldown == 0.15
    assert rm.buy_node("sobrecarga_balistica")
    pl.apply_upgrades(rm)
    assert pl.bullet_damage == 20 and pl.bullet_pierce == 2 and abs(pl.shoot_cooldown - 0.12) < 1e-9
    grp_b = pygame.sprite.Group()
    pl.projectile_groups = (grp_b,)
    pl.aim_dir = Vector2(1, 0)
    pl.shoot()
    bul = next(iter(grp_b))
    assert bul.damage == 20 and bul.pierce == 2                                           # la bala sale con el daño y la perforación
    # la bala perforante atraviesa a un enemigo y muere en el segundo; sin la mejora muere en el primero
    e_a = Enemy("tank", (600, 500), (0, 0), pygame.sprite.Group())
    e_b = Enemy("tank", (640, 500), (0, 0), pygame.sprite.Group())
    e_c = Enemy("tank", (680, 500), (0, 0), pygame.sprite.Group())
    grp_t = pygame.sprite.Group(e_a, e_b, e_c)
    for e_ in grp_t:
        e_.speed = 0
    bul.pos = Vector2(600, 500)
    bul.rect.center = (600, 500)
    hp_t = [e_.hp for e_ in (e_a, e_b, e_c)]
    for _ in range(40):
        bul.pos += Vector2(2, 0)
        bul.rect.center = (round(bul.pos.x), round(bul.pos.y))
        combat.resolve_projectiles(grp_b, grp_t, empty)
        if not bul.alive():
            break
    lost = [a_ - e_.hp for a_, e_ in zip(hp_t, (e_a, e_b, e_c))]
    assert lost[0] > 0 and lost[1] > 0 and lost[2] == 0 and not bul.alive(), lost       # golpeó a dos y se gastó
    # Supervivencia (Exotraje): B1 dos cargas de Dash, B2 armadura plana +4, B3/B4 Celda Vital I y II (4 y 5 bloques)
    assert rm.buy_node("impulso_doble")
    pl.apply_upgrades(rm)
    assert pl.dash_charges_max == 2 and pl.dash_charges == 2
    assert rm.buy_node("blindaje_titanio")
    pl.apply_upgrades(rm)
    pl.hp = pl.max_hp
    pl.take_damage(10)
    assert abs(pl.max_hp - pl.hp - 6) < 1e-9                                              # 10 - 4 de armadura plana
    pl.hp = pl.max_hp
    pl.take_damage(3)
    assert abs(pl.max_hp - pl.hp - 1) < 1e-9                                              # mínimo 1 por impacto
    rm.reward_tracker.add_reward("PLAYER_UPGRADE_1")                                      # -20% del reward y luego -4 planos
    pl.apply_upgrades(rm)
    pl.hp = pl.max_hp
    pl.take_damage(10)
    assert abs(pl.max_hp - pl.hp - 4) < 1e-9                                              # 10 * 0,8 - 4
    assert rm.buy_node("celda_vital")
    pl.apply_upgrades(rm)
    assert pl.health_blocks == 4 and pl.max_hp == 133 and pl.regen_delay == C.PLAYER_REGEN_DELAY and pl.regen_mult == 1.0
    assert rm.buy_node("celda_vital_2")
    pl.apply_upgrades(rm)
    assert pl.health_blocks == 5 and pl.max_hp == 166
    # el Operador sin árbol espera 3 s y regenera a la tasa base
    pb = Player((500, 500), 2000, 1200)
    pb.apply_upgrades(ResourceManager())
    pb.aura_regen = True
    pb.hp, pb.since_hit = 50.0, 2.9
    pb._regenerate(1.0)
    assert pb.hp == 50.0
    pb.since_hit = 3.0
    pb._regenerate(1.0)
    assert abs(pb.hp - 57.5) < 1e-9
    # Impulso Doble en juego: dos dashes seguidos con i-frames propios, recargas independientes y un dash por pulsación
    pd = Player((500, 500), 2000, 1200)
    pd.dash_charges_max = 2
    held.clear()


    def dash_frames(n, shift):
        held.clear()
        if shift:
            held[pygame.K_LSHIFT] = True
        for _ in range(n):
            pd.update(1 / 60, held, (900, 500), empty)


    dash_frames(1, True)
    assert pd.is_invulnerable and pd.dash_charges == 1
    dash_frames(12, False)
    assert not pd.is_invulnerable and pd.dash_charges == 1
    dash_frames(1, True)
    assert pd.is_invulnerable and pd.dash_charges == 0                                    # segundo dash, otra ventana de i-frames
    dash_frames(12, False)
    assert not pd.is_invulnerable
    dash_frames(1, True)
    assert not pd.is_invulnerable                                                         # sin cargas no hay dash
    dash_frames(60, False)
    assert pd.dash_charges == 1                                                          # la primera carga ya volvió
    dash_frames(15, False)
    assert pd.dash_charges == 2
    held.clear()
    held[pygame.K_LSHIFT] = True                                                          # SHIFT sostenido: UN dash por pulsación
    for _ in range(50):
        pd.update(1 / 60, held, (900, 500), empty)
    assert pd.dash_charges == 1
    held.clear()
    dash_frames(1, False)


def test_087_prioridad_5_bloque_3_a_upgrademanager_arbol_del_operador_6(game):
    """Prioridad 5 + Bloque 3.A: UpgradeManager, árbol del Operador (6 nodos), Compuerta Blindada, escape del 1.4 y VULCANO pesado"""
    screens = game.machine.screens
    um = UpgradeManager()
    tree_ = um.upgrade_tree
    assert set(tree_) == {"OFENSIVA", "SUPERVIVENCIA", "MANDO", "RECOMPENSAS"} and len(tree_["OFENSIVA"]) == 5
    assert len(tree_["SUPERVIVENCIA"]) == 6 and len(tree_["MANDO"]) == 5
    assert len(tree_["RECOMPENSAS"]) == 10 and len(U.OPERATOR_TREE) == 16 and len(U.OPERATOR_BONUSES) == 16
    assert not tree_["OFENSIVA"]["Gatillo_Automatico"]["unlocked"] and tree_["OFENSIVA"]["Calibre_Perforante_I"]["parent"] == "Gatillo_Automatico"
    assert tree_["OFENSIVA"]["Gatillo_Automatico"]["children"] == ["Calibre_Perforante_I"]
    assert tree_["OFENSIVA"]["Sobrecarga_Balistica"]["children"] == ["Cargador_Tambor", "Culata_Reforzada"]
    assert tree_["MANDO"]["Red_Eficiente"]["children"] == ["Hangar_Ampliado", "Artilleria_Pesada"]
    assert tree_["SUPERVIVENCIA"]["Impulso_Doble"]["children"] == ["Blindaje_Titanio"] and tree_["SUPERVIVENCIA"]["Blindaje_Titanio"]["children"] == ["Celda_Vital_I"]
    assert tree_["SUPERVIVENCIA"]["Celda_Vital_I"]["children"] == ["Celda_Vital_II"]
    assert tree_["SUPERVIVENCIA"]["Celda_Vital_II"]["children"] == ["Nanorreparadores", "Servomotores"]
    assert {v_["reward"] for v_ in tree_["RECOMPENSAS"].values() if v_["reward"] in _reach()} == {
        "PLAYER_UPGRADE_1", "PLAYER_UPGRADE_2", "PLAYER_UPGRADE_3", "PLAYER_UPGRADE_4", "PLAYER_UPGRADE_5", "PLAYER_UPGRADE_6",
        "DRONE_UPGRADE_ATTACK", "DRONE_UPGRADE_BOMBER", "DRONE_UPGRADE_TROOPER", "DRONE_UPGRADE_RECON"}   # la vista [T]: las 10 de los mapas 1-5
    assert U.REWARD_DEFINITIONS["DRONE_UPGRADE_ATTACK"]["name"] == "Cañón Pesado de Asalto"
    assert um.unlock_node("Gatillo_Automatico") and um.upgrade_tree["OFENSIVA"]["Gatillo_Automatico"]["unlocked"]
    assert um.res.owns("gatillo_automatico")                                             # el gestor escribe en el estado real
    assert not um.unlock_node("Gatillo_Automatico") and not um.unlock_node("No_Existe")
    assert um.get_bonus("auto_fire") is True and um.apply_bonus("Gatillo_Automatico") and um.get_bonus("auto_fire") is True   # sin duplicar
    assert not um.apply_bonus("Sobrecarga_Balistica") and um.get_bonus("bullet_damage") == 0 and um.get_bonus("bullet_damage", 7) == 7
    um.unlock_node("Calibre_Perforante_I"); um.unlock_node("Sobrecarga_Balistica")
    assert um.get_bonus("bullet_damage") == 8 and um.get_bonus("bullet_pierce") == 1 and um.get_bonus("fire_cooldown") == 0.12
    um.unlock_node("Blindaje_Titanio")
    assert um.get_bonus("flat_armor") == 4
    assert um.unlock_node("Armor_Light") and um.is_unlocked("PLAYER_UPGRADE_1")           # reward con nodo propio
    assert abs(um.get_bonus("damage_reduction") - 0.20) < 1e-9
    um.unlock_node("Regen_Enhanced")
    assert um.get_bonus("regen_rate") == 3
    assert um.unlock_node("Speed_Boost") and um.get_bonus("move_speed") == 50
    disp = um.get_tree_display()
    assert disp["OFENSIVA"]["Gatillo_Automatico"]["unlocked"] and disp["OFENSIVA"]["Gatillo_Automatico"]["cost"] == {"scrap": 0, "plasma_core": 1}
    assert disp["RECOMPENSAS"]["Armor_Light"]["unlocked"] and not disp["RECOMPENSAS"]["Damage_Attack"]["unlocked"]
    # Terminal: la Celda Vital I (4 núcleos) exige antes el Impulso Doble y el Blindaje de Titanio
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.initial_done = True
    game.resources.metal, game.resources.cores = 1000, 8
    game.machine.transition(GameState.ACT_2_BASE)
    term = screens[GameState.ACT_2_BASE]
    lay = tree_layout()
    assert max(rc_.bottom for rc_ in lay.values()) <= 566 and len({(rc_.x, rc_.y) for rc_ in lay.values()}) == len(U.OPERATOR_TREE)
    for k_, rc_ in lay.items():                                                             # ningún nodo pisa a otro
        assert not any(rc_.colliderect(o_) for j_, o_ in lay.items() if j_ != k_), k_
    for node_ in ("celda_vital", "blindaje_titanio", "impulso_doble", "blindaje_titanio", "celda_vital"):
        game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=lay[node_].center))
        if node_ in ("celda_vital", "blindaje_titanio") and not game.resources.owns("impulso_doble"):
            assert not game.resources.owns(node_) and "Bloqueada" in term.upgrade_msg
    assert all(game.resources.owns(n_) for n_ in ("impulso_doble", "blindaje_titanio", "celda_vital"))
    assert game.resources.metal == 1000 and game.resources.cores == 8 - 1 - 3 - 4
    game.machine.draw(game.screen)
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000, before=lambda r_: r_.op_nodes.update({"impulso_doble", "blindaje_titanio", "celda_vital"}))
    pl = Player((0, 0), 2000, 1200)                                                         # el Operador con ese árbol
    pl.apply_upgrades(a2.res)
    assert pl.regen_rate == 0 and pl.regen_delay == C.PLAYER_REGEN_DELAY and pl.regen_mult == 1.0 and not pl.aura_regen
    assert pl.health_blocks == 4 and pl.max_hp == 133
    pl.aura_regen = True                                                                    # con AURA: 5 + 2,5 HP/s
    pl.take_damage(30, direct=True)                                                         # 30 - 4 de armadura plana
    hp_hit = pl.hp
    for _ in range(round((C.PLAYER_REGEN_DELAY - 0.5) * 60)):                               # aún dentro de la espera de 3 s
        pl.update(1 / 60, pygame.key.get_pressed(), (640, 360), pygame.sprite.Group())
    assert pl.hp == hp_hit
    for _ in range(30 + 120):                                                               # termina la espera y 2 s regenerando
        pl.update(1 / 60, pygame.key.get_pressed(), (640, 360), pygame.sprite.Group())
    assert abs(pl.hp - (hp_hit + 7.5 * 2)) < 0.2, pl.hp - hp_hit                            # 7,5 HP/s x 2 s
    # árbol en pantalla (T) con el estado real
    assert isinstance(a2.upgrade_manager, UpgradeManager) and a2.upgrade_manager.res is a2.res and not a2.show_tree
    press(game, pygame.K_t)
    assert a2.show_tree
    game.machine.draw(game.screen)
    OperatorTreeUI().draw(game.hud, game.screen, a2.upgrade_manager)
    press(game, pygame.K_t)
    assert not a2.show_tree
    a2._apply_reward({"type": "PLAYER_UPGRADE", "id": "PLAYER_UPGRADE_1"})
    assert a2.upgrade_manager.is_unlocked("Armor_Light") and a2.upgrade_manager.get_bonus("damage_reduction") == 0.2

    # --- Compuerta Blindada
    cs = U.BUILDINGS["compuerta"]
    assert (cs["cost"], cs["hp"], cs["energy"], cs["width"], cs["height"]) == (45, 500, 1, 40, 80) and cs["blocks_enemies"]
    gate0 = Compuerta(640, 360)
    assert gate0.health == 500 and gate0.max_health == 500 and not gate0.is_open and gate0.rect.size == (40, 80)
    assert gate0.building_type == "compuerta" and gate0.sell_value == int(45 * 0.7)
    class _Ally:
        is_ally = True
    class _Foe:
        enemy_type = "scout"
    assert gate0.requires_power and not gate0.is_powered and not gate0.active              # sin red: congelada
    assert gate0.check_collision(_Ally()) is False and not gate0.is_open and not gate0.ally_passable
    gate0.is_powered = True                                                                 # conectada a la red
    assert gate0.check_collision(_Ally()) is True and gate0.is_open and gate0.open_timer == 2.0
    assert gate0.check_collision(_Foe()) is False
    gate0.update(1.0)
    assert gate0.is_open
    gate0.update(1.1)
    assert not gate0.is_open                                                                # se cierra a los 2 s
    gate0.open()
    assert gate0.is_open
    gate0.is_powered = False                                                                # corte de energía: se cierra de golpe
    gate0.update(0.1)
    assert not gate0.is_open and gate0.open_timer == 0 and not gate0.ally_passable
    gate0.open()
    assert not gate0.is_open                                                                # y no se abre mientras no haya red
    gate0.is_powered, gate0.energized = True, False                                         # red saturada (sin energía neta)
    assert not gate0.active and gate0.check_collision(_Ally()) is False
    gate0.energized = True
    assert gart.render_gate((40, 80), True).get_size() == (40, 80)
    assert pygame.image.tostring(gart.render_gate((40, 80), True), "RGBA") != pygame.image.tostring(gart.render_gate((40, 80), False), "RGBA")
    game.machine.transition(GameState.MENU)
    a2 = new_act2(game, metal=2000)
    assert [bt for _, bt in a2.build_menu][-1] == "compuerta" and len(a2.build_menu) == 8
    slots_ = game.hud.build_slots(a2.build_menu)
    assert len(slots_) == 8 and max(r_.right for r_, _ in slots_) <= 1092 and all(
        not r1.colliderect(r2) for i_, (r1, _) in enumerate(slots_) for r2, _ in slots_[i_ + 1:])      # no pisa el minimapa
    press(game, pygame.K_8)                                                                   # la Compuerta: tecla 8
    assert a2.build_choice == "compuerta"
    press(game, pygame.K_6)
    assert a2.build_choice == "foco"
    a2.build_choice = None
    cc_ = a2.CC_POS
    assert build(a2, "pylon", (cc_.x + 120, cc_.y + 20))                                      # la Compuerta necesita red
    m0, e0 = a2.res.metal, a2.res.energy
    assert build(a2, "compuerta", (cc_.x + 200, cc_.y + 40))
    gate = next(iter(a2.world.gates))
    assert a2.res.metal == m0 - 22 and a2._cost("compuerta") == 22 and gate in a2.world.structures      # 45 con el -50% de la preparación
    assert gate in a2.world.structures and gate in a2.world.solids and gate.rect.size == (40, 80)
    a2._sync_energy()
    assert a2.res.energy == e0 + 1 and gate.energized                                         # gasta 1 de energía
    assert not build(a2, "compuerta", (cc_.x + 200, cc_.y + 40))                              # no se solapa
    # el Operador la franquea; un muro igual de grueso no (un Operador de prueba: el Acto 2 es de mando, sin piloto)
    pg_ = Player((0, 0), a2.map_w, a2.map_h)
    pg_.equipped = True
    pg_.pos = Vector2(gate.pos.x - 50, gate.pos.y); pg_.rect.center = (round(pg_.pos.x), round(pg_.pos.y))
    pg_.vel = Vector2(300, 0)
    for _ in range(6):
        pg_._move(1 / 20, a2.world.solids)
    assert pg_.pos.x > gate.pos.x + 20 and gate.is_open
    wall_t = Building("wall", (gate.pos.x + 300, gate.pos.y))
    a2.world.solids.add(wall_t)
    pg_.pos = Vector2(wall_t.pos.x - 50, wall_t.pos.y); pg_.rect.center = (round(pg_.pos.x), round(pg_.pos.y))
    for _ in range(6):
        pg_._move(1 / 20, a2.world.solids)
    assert pg_.pos.x < wall_t.pos.x                                                     # el muro sí bloquea
    a2.world.solids.remove(wall_t)
    # los drones aliados la abren; sin nadie cerca se cierra; los enemigos nunca pasan (es sólida y hay que romperla)
    gate.is_open = False
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert not gate.is_open or pg_.pos.distance_to(gate.pos) <= 70
    pg_.pos = gate.pos + Vector2(0, 600)
    rd = ReconDrone(Vector2(gate.pos) + Vector2(30, 0), _ds3("recon"), home=a2.CC_POS)
    a2.world.drones.add(rd)
    gate.update(0.1, pygame.sprite.Group(), pygame.sprite.Group())
    assert gate.is_open
    rd.kill()
    step(game, 150)
    assert not gate.is_open                                                                   # 2 s después de irse
    assert gate.hp == 500 and gate.take_damage(100) is False and gate.hp == 400
    assert gate.check_collision(_Foe()) is False
    assert game.hud.build_slots(a2.build_menu)[-1][1] == "compuerta"
    assert _bcard("compuerta", 45, a2.res, a2.energy_free()) is not None and _scard(gate) is not None
    game.machine.draw(game.screen)
    ghost = gart.ghost_image("compuerta", (40, 80), (0, 255, 0))
    assert ghost is not None and ghost.get_width() == 40

    # --- VULCANO: meca pesado (misma hitbox), brazo hacia su objetivo y orugas animadas
    vh = Vulcano((300, 300))
    assert vh.image.get_size() == (30, 30) and vh.rect.size == (30, 30)
    vh.tread = 0
    vh._draw()
    img0 = pygame.image.tostring(vh.image, "RGBA")
    vh.tread = 1
    vh._draw()
    assert pygame.image.tostring(vh.image, "RGBA") != img0                                    # los eslabones avanzan
    vh.start_welding(Vector2(300, 300), Vector2(300, 380), 200)
    assert abs(vh.arm_angle - math.pi / 2) < 1e-6                                             # apunta a la compuerta
    vh.weld(0.1)
    smoke_s = pygame.Surface((200, 200))
    smoke_s.fill((0, 0, 0))
    vh.rect.center = (100, 100)
    vh.draw_overlay(smoke_s, vh.rect, Vector2(0, 0))
    vh.stop_welding()
    assert vh.weld_target is None and vh.max_hp == 0 and vh.take_damage(10) is False
    vv2 = Vulcano((100, 100))
    vv2._glide(Vector2(160, 100), 0.1)
    assert vv2.tread > 0 and abs(vv2.arm_angle) < 1e-6                                        # avanza hacia la derecha
    # escape interactivo del 1.4: horda final, aviso de sobrecarga y evacuación (cubierto en el sub-acto 1.4)
    assert U.VULCANO_DEFENSE["final_horde"] == {"scout": 8, "soldier": 3} and U.VULCANO_DEFENSE["overload_line_at"] == 5.0
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_4)
    s = screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    teleport(s, s.terminal.pos + Vector2(0, 60)); step(game, 2); press(game, pygame.K_e); dismiss(game)
    teleport(s, s.exit_console.pos + Vector2(0, 60)); step(game, 2); press(game, pygame.K_e); dismiss(game)
    assert s.defense is not None and not s.defense["overload_said"]
    step(game, 60 * 4)
    assert not s.defense["overload_said"]                                                      # a los 4 s aún no
    step(game, 60 * 4)
    assert s.defense["overload_said"] and any("Circuitos sobrecargados" in ln_.text for ln_ in s.dialogue.lines)
    s.defense["groups"] = []
    s.defense["t"] = U.VULCANO_DEFENSE["cinematic"] + U.VULCANO_DEFENSE["duration"] - 0.01
    for e_ in list(s.world.enemies):
        e_.kill()
    step(game, 3)
    assert s.defense["done"] and s.gate.enabled and len(s.world.enemies) == 11
    assert any("Brecha sellada" in ln_.text for ln_ in s.dialogue.lines)
    assert s.radar_targets()[0][0] == s.gate.pos and "EVACÚA" in s.banner()
    teleport(s, s.gate.pos + Vector2(-50, 0)); step(game, 2)
    s.player.hp = s.player.max_hp
    press(game, pygame.K_e)
    assert s.pending_next is not None or s.dialogue.blocking_active                            # empieza el cierre del Acto 1
    game.machine.transition(GameState.MENU)


def test_090_operador_hitbox_circular_invulnerabilidad_del_dash_y(game):
    """Operador: hitbox circular, invulnerabilidad del dash y regeneración de AURA"""
    screens = game.machine.screens
    empty = pygame.sprite.Group()
    keys_o = Keys()


    def run_op(p_, solids_, seconds_, dt_=1 / 60):
        for _ in range(round(seconds_ / dt_)):
            p_.update(dt_, keys_o, (0, 0), solids_)


    def inside_any(p_, solids_):
        return any(p_._push_out(b_.rect) is not None for b_ in solids_)


    # --- hitbox: círculo de radio 11 (13 x 0,83; caja de 22x22); sprite de 83 px (100 x 0,83), centrado en pos
    po = Player((60, 91), 800, 600)
    assert po.radius == U.PLAYER["hitbox_radius"] == 11 and po.rect.size == (22, 22)
    assert _pmod.SPRITE_SIZE_ARMED == 83 and _pmod.SPRITE_SIZE_UNARMED == 60
    assert po.rect.center == (60, 91)
    # esquina: con 4 px de solape vertical, el cuadrado de 28 px se clavaba en x = 86; el círculo la rodea y sigue
    corner = pygame.sprite.Group(Obstacle((100, 100, 40, 40)))
    keys_o.clear()
    keys_o[pygame.K_d] = True
    run_op(po, corner, 1.5)
    assert po.pos.x > 160 and not inside_any(po, corner), po.pos
    # pared en diagonal: desliza a lo largo de ella sin frenarse ni hundirse
    wall_o = pygame.sprite.Group(Obstacle((0, 200, 800, 40)))
    po = Player((100, 170), 800, 600)
    keys_o[pygame.K_s] = True
    run_op(po, wall_o, 1.0)
    assert po.pos.x > 280 and po.pos.y <= 200 - po.radius + 1e-6 and not inside_any(po, wall_o), po.pos
    # suelo de baldosas de 40 px: las juntas no lo enganchan
    tiles = pygame.sprite.Group(*[Obstacle((x_, 300, 40, 40)) for x_ in range(0, 800, 40)])
    po = Player((30, 280), 800, 600)
    run_op(po, tiles, 1.5)
    assert po.pos.x > 300 and not inside_any(po, tiles), po.pos
    # pasillo de 27 px (más estrecho que el cuadrado de 28): entra aunque llegue 3,5 px descentrado
    corridor = pygame.sprite.Group(Obstacle((0, 100, 100, 200)), Obstacle((127, 100, 113, 200)))
    po = Player((110, 50), 800, 600)
    keys_o.clear()
    keys_o[pygame.K_s] = True
    run_op(po, corridor, 1.5)
    assert po.pos.y > 320 and not inside_any(po, corridor), po.pos
    # el dash no atraviesa un muro de 40 px ni a 20 FPS (sub-pasos de medio radio)
    thick = pygame.sprite.Group(Obstacle((300, 0, 40, 600)))
    po = Player((270, 300), 800, 600)
    keys_o.clear()
    keys_o[pygame.K_d] = True
    keys_o[pygame.K_LSHIFT] = True
    run_op(po, thick, 0.3, dt_=0.05)
    assert po.pos.x < 300 and not inside_any(po, thick), po.pos

    # --- dash: 0,15 s de inmunidad total (balas, contacto de Scouts, obuses) sin reiniciar la regeneración
    pd = Player((400, 300), 800, 600)
    op_group = pygame.sprite.Group(pd)                    # como en escena: un Operador "vivo" (alive()) recibe las balas
    keys_o.clear()
    keys_o[pygame.K_d] = True
    keys_o[pygame.K_LSHIFT] = True
    pd.update(1 / 60, keys_o, (0, 0), empty)
    assert pd.is_dashing and pd.is_invulnerable
    hp_d = pd.hp
    pd.since_hit = 2.0
    pd.take_damage(30)
    bullets_o = pygame.sprite.Group(_Proj(pd.pos, Vector2(1, 0), 12, "enemy"))
    combat.resolve_enemy_bullets(bullets_o, pd, empty, empty)
    scout_o = Enemy("scout", Vector2(pd.pos), Vector2(pd.pos), pygame.sprite.Group())
    scout_o.attack_timer = 0
    combat.resolve_enemy_player(pd, pygame.sprite.Group(scout_o))
    assert pd.hp == hp_d and pd.since_hit == 2.0 and len(bullets_o) == 0          # bloqueado (la bala se deshace)
    assert pd.take_damage(5, direct=True) is None and pd.hp == hp_d - 5              # solo `direct` lo atraviesa
    hp_d = pd.hp
    keys_o[pygame.K_LSHIFT] = False
    frames_d = 0
    while pd.is_dashing:                                  # cuenta los fotogramas en los que el dash está activo
        frames_d += 1
        pd.update(1 / 60, keys_o, (0, 0), empty)
    assert frames_d == round(C.DASH_DURATION * 60) and not pd.is_invulnerable, frames_d   # 0,15 s justos (9 fotogramas)
    scout_o.pos = Vector2(pd.pos)
    scout_o.rect.center = (round(pd.pos.x), round(pd.pos.y))
    scout_o.attack_timer = 0
    combat.resolve_enemy_player(pd, pygame.sprite.Group(scout_o))
    assert pd.hp == hp_d - U.ENEMIES["scout"]["melee_dps"] and pd.since_hit == 0       # ya sin dash: el Scout muerde

    # --- regeneración del bloque: exactamente a los PLAYER_REGEN_DELAY (3,0 s) sin daño, (5 + 2,5 de AURA) HP/s * dt
    REGEN_FRAMES = round(C.PLAYER_REGEN_DELAY * 60)
    assert (C.PLAYER_REGEN_DELAY, C.PLAYER_REGEN_RATE, C.PLAYER_BLOCK_REGEN) == (3.0, 2.5, 5.0)
    RATE_A = C.PLAYER_BLOCK_REGEN + C.PLAYER_REGEN_RATE                               # con AURA en el traje
    keys_o.clear()
    pr = Player((400, 300), 800, 600)
    pr.aura_regen = True
    pr.hp = 60
    pr.take_damage(10)
    assert pr.hp == 50 and pr.since_hit == 0
    for _ in range(REGEN_FRAMES - 1):
        pr.update(1 / 60, keys_o, (0, 0), empty)
    assert pr.hp == 50 and pr.since_hit < C.PLAYER_REGEN_DELAY                         # 2,983 s: todavía no
    pr.update(1 / 60, keys_o, (0, 0), empty)                                           # fotograma 180 = 3,0 s
    assert abs(pr.hp - (50 + RATE_A / 60)) < 1e-9, pr.hp
    for _ in range(60):
        pr.update(1 / 60, keys_o, (0, 0), empty)
    assert abs(pr.hp - (50 + RATE_A * 61 / 60)) < 1e-6, pr.hp                          # fluido: 7,5 HP/s
    pr.hp = pr.max_hp - 0.01
    pr.update(1 / 60, keys_o, (0, 0), empty)
    assert pr.hp == pr.max_hp                                                           # tope en max_hp
    pr.hp = 50
    pr.take_damage(1)                                                                   # un golpe real reinicia el reloj
    pr.update(1 / 60, keys_o, (0, 0), empty)
    assert pr.hp == 49
    pr.since_hit, pr.regen_rate = C.PLAYER_REGEN_DELAY, 3                               # + reward de regeneración: 7,5 + 3
    pr.update(1 / 60, keys_o, (0, 0), empty)
    assert abs(pr.hp - (49 + (RATE_A + 3) / 60)) < 1e-9
    pn = Player((400, 300), 800, 600)                                                   # sin AURA en el traje: solo la del bloque
    pn.hp, pn.since_hit = 50, 10.0
    pn.update(1 / 60, keys_o, (0, 0), empty)
    assert abs(pn.hp - (50 + C.PLAYER_BLOCK_REGEN / 60)) < 1e-9
    # bloques: el dañado se rellena solo hasta su tope; uno vaciado del todo se pierde hasta usar un botiquín
    pk = Player((400, 300), 800, 600)
    assert pk.health_blocks == 3 and abs(pk.block_size - 100 / 3) < 1e-9 and pk.blocks_left == 3 and pk.lost_blocks == 0
    pk.take_damage(50)
    assert pk.blocks_left == 2 and pk.lost_blocks == 1 and abs(pk.block_ceiling() - 200 / 3) < 1e-9
    pk.since_hit = 3.0
    for _ in range(60 * 10):
        pk._regenerate(1 / 60)
    assert abs(pk.hp - 200 / 3) < 1e-9                                                  # 2 de 3: el bloque vaciado no vuelve
    assert pk.use_medkit() and abs(pk.hp - 100) < 1e-9 and pk.lost_blocks == 0          # botiquín: bloque devuelto
    assert not pk.use_medkit()                                                          # sin bloques perdidos no se gasta
    # en escena (campo del Operador): regenera con AURA enlazada
    a2 = new_op_arena(game, before=lambda r_: setattr(r_, "aura_linked", True))
    assert a2.player.aura_regen
    a2.player.hp, a2.player.since_hit = 50, 0.0
    step(game, REGEN_FRAMES + 60)
    assert abs(a2.player.hp - (50 + RATE_A * 1.0)) < 0.2, a2.player.hp                # 3 s de espera + 1 s a 7,5 HP/s
    a2 = new_op_arena(game)
    assert not a2.player.aura_regen                                                     # sin AURA enlazada: solo la del bloque
    game.machine.transition(GameState.MENU)
    # regeneración en escenas de nivel (Acto 1 e incursiones): quieto y sin recibir daño, a los 3 s empieza a curarse
    game.new_campaign()
    game.resources.equipped = True
    game.resources.aura_linked = True                                                   # AURA en el traje desde el 1.2
    game.machine.transition(GameState.SUB_ACT_1_3)
    s13 = screens[GameState.SUB_ACT_1_3]
    dismiss(game)
    assert s13.player.aura_regen
    s13.player.hp, s13.player.since_hit = 50, 0.0
    held.clear()
    step(game, REGEN_FRAMES + 60)                                                       # antes de que lleguen enemigos (8 s)
    assert abs(s13.player.hp - (50 + RATE_A)) < 0.2, s13.player.hp
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.resources.aura_linked = True
    game.resources.initial_done = True
    game.machine.transition(GameState.INCURSION, mode="raid")
    inc_s = screens[GameState.INCURSION]
    dismiss(game)
    assert inc_s.player.aura_regen
    for e_ in list(inc_s.world.enemies):
        e_.kill()                                                                       # nadie que le dispare
    inc_s.player.hp, inc_s.player.since_hit = 50, 0.0
    step(game, REGEN_FRAMES + 60)
    assert abs(inc_s.player.hp - (50 + RATE_A)) < 0.2, inc_s.player.hp
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_1)
    assert not screens[GameState.SUB_ACT_1_1].player.aura_regen                         # 1.1: AURA aún no está en el traje
    game.machine.transition(GameState.MENU)

    # --- todo el ataque en el clic izquierdo: con munición dispara; sin munición golpea (25, alcance 70, empuje 50)
    assert U.PLAYER["melee_range"] == C.PLAYER_MELEE_RANGE == 70 and "melee_key" not in U.PLAYER   # sin tecla aparte
    pm = Player((400, 300), 800, 600)
    pm.equipped, pm.infinite_ammo = True, False
    pm_grp = pygame.sprite.Group(pm)
    bul_m = pygame.sprite.Group()
    pm.projectile_groups = (bul_m,)
    foes_m = pygame.sprite.Group()
    pm.melee_targets = (foes_m,)
    near_m = Enemy("scout", Vector2(475, 300), Vector2(475, 300), foes_m)               # a 75 px (alcance 70 + 7,5)
    far_m = Enemy("scout", Vector2(490, 300), Vector2(490, 300), foes_m)                # a 90 px: fuera
    behind_m = Enemy("scout", Vector2(340, 300), Vector2(340, 300), foes_m)             # a la espalda: no
    foes_m.add(near_m, far_m, behind_m)
    keys_o.clear()
    held_m = [False]
    pygame.mouse.get_pressed = lambda *a, **k: (held_m[0], False, False)


    def tick_m(n=1, click=None):
        if click is not None:
            held_m[0] = click
        for _ in range(n):
            pm.update(1 / 60, keys_o, (600, 300), empty)


    # con munición, el clic izquierdo SIEMPRE dispara, aunque haya un enemigo a quemarropa (el golpe va en el derecho)
    assert near_m.pos.distance_to(pm.pos) < C.PLAYER_MELEE_RANGE + near_m.rect.w / 2
    ammo_m = pm.ammo
    tick_m(1, click=True)
    assert pm.shots_fired == 1 and pm.melee_swings == 0 and len(bul_m) == 1 and pm.ammo == ammo_m - 1
    tick_m(1, click=False)
    # sin munición: el clic golpea siempre; mantenerlo golpea cada 0,4 s, no más deprisa
    pm.mag_rounds = pm.reserve = 0
    pm.reload_timer = 0.0
    pm.melee_timer = 0.0
    assert pm.out_of_ammo
    pm.shoot_timer = C.PLAYER_SHOOT_RATE
    tick_m(1, click=True)
    assert pm.melee_swings == 1 and near_m.hp == near_m.max_hp - C.PLAYER_MELEE_DAMAGE
    assert far_m.hp == far_m.max_hp and behind_m.hp == behind_m.max_hp and near_m.pos.x > 475   # alcance, frente y empuje
    tick_m(60)                                                                         # 1 s pulsado
    assert pm.melee_swings == 1 + 2, pm.melee_swings                                   # a 0,4, 0,8 s: 2 más (nada de spam)
    tick_m(1, click=False)
    # transición disparo -> golpe: el último disparo y el primer golpe respetan la cadencia del rifle
    pm.melee_timer = 0.0
    pm.mag_rounds, pm.reserve = 1, 0
    swings0 = pm.melee_swings
    near_m.pos = Vector2(560, 300)                                                      # nadie a quemarropa: dispara
    near_m.rect.center = (560, 300)
    shots_l = pm.shots_fired
    tick_m(1, click=True)                                                              # última bala
    assert pm.shots_fired == shots_l + 1 and pm.out_of_ammo and pm.melee_swings == swings0
    near_m.pos = Vector2(475, 300)
    near_m.rect.center = (475, 300)
    tick_m(1)
    assert pm.melee_swings == swings0                                                  # 1/60 s después: todavía no golpea
    tick_m(round(C.PLAYER_SHOOT_RATE * 60))
    assert pm.melee_swings == swings0 + 1                                              # tras 0,15 s: ya golpea
    # transición golpe -> disparo: con munición nueva, el siguiente clic dispara (no espera al golpe)
    pm.mag_rounds = 50                                                                  # balas ya en el cargador
    assert not pm.out_of_ammo and pm.melee_timer > 0
    shots0, swings0 = pm.shots_fired, pm.melee_swings
    tick_m(1, click=False)
    tick_m(1, click=True)
    assert pm.shots_fired == shots0 + 1 and pm.melee_swings == swings0                  # dispara, ya no golpea
    # durante la recarga no golpea: espera a que termine (aún quedan balas en la reserva)
    tick_m(1, click=False)
    pm.mag_rounds, pm.reserve, pm.reload_timer = 0, 50, C.PLAYER_RELOAD_TIME
    pm.melee_timer, swings0 = 0.0, pm.melee_swings
    tick_m(10, click=True)
    assert pm.melee_swings == swings0 and not pm.out_of_ammo
    tick_m(round(C.PLAYER_RELOAD_TIME * 60), click=False)
    assert pm.mag_rounds > 0                                                            # la recarga sigue funcionando
    # sin exoesqueleto ni dispara ni golpea; la tecla F ya no hace nada
    pm.equipped = False
    pm.mag_rounds = pm.reserve = 0
    pm.melee_timer, swings0 = 0.0, pm.melee_swings
    tick_m(5, click=True)
    assert pm.melee_swings == swings0
    pm.equipped = True
    tick_m(1, click=False)
    keys_o[pygame.K_f] = True
    tick_m(5)
    assert pm.melee_swings == swings0
    keys_o.clear()
    held_m[0] = False
    pygame.mouse.get_pressed = lambda *a, **k: tuple(mouse)                             # vuelve el ratón de la suite
