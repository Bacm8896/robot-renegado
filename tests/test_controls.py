"""Controles comunes: ESC en el árbol, el Terminal y la victoria."""
import pygame

from helpers import campaign_act2, new_act2, press, step
from src.config import UNITS as U
from src.managers.resource_manager import ResourceManager
from src.managers.state_machine import GameState
from src.mechanics import save_manager as saves


def _named(game, name="Esc"):
    run = game.resources.campaign_run
    run.player_name, run.named = name, True


def test_110_esc_cierra_el_arbol_del_acto_2_antes_que_nada(game):
    """ESC con el árbol del Operador abierto solo lo cierra: sigue la partida y no cancela nada más"""
    a2 = new_act2(game)
    a2.show_tree = True
    a2.build_choice = "tower"
    press(game, pygame.K_ESCAPE)
    assert a2.show_tree is False
    assert a2.build_choice == "tower"                   # el modo construcción sigue: ESC solo cerró el árbol
    assert game.machine.current_state is GameState.ACT_2_PLAY or game.machine.current_state is GameState.ACT_2_SETUP
    press(game, pygame.K_ESCAPE)                        # con el árbol cerrado, ESC vuelve a cancelar la construcción
    assert a2.build_choice is None


def test_111_esc_en_el_terminal_guarda_las_mejoras_y_vuelve_al_menu(game):
    """ESC en el Terminal guarda el perfil (con las mejoras recién compradas) y vuelve al menú principal"""
    game.new_campaign()
    _named(game, "EscTerm")
    game.resources.initial_done = True
    game.machine.transition(GameState.ACT_2_BASE)
    term = game.machine.screens[GameState.ACT_2_BASE]
    node = U.UPGRADES_TREE["offensive"][0]
    game.resources.add_cores(U.OPERATOR_TREE[node]["cores"] + 5)
    term._buy_node(node)
    assert game.resources.owns(node)
    press(game, pygame.K_ESCAPE)
    assert game.machine.current_state is GameState.MENU
    fresh = ResourceManager()
    state, _ = saves.apply_save(fresh, saves.read(game.last_save))
    assert state == "ACT_2_BASE" and fresh.owns(node)    # la compra hecha en el Terminal no se pierde


def test_112_esc_en_el_terminal_no_sale_si_el_guardado_falla(game, monkeypatch):
    """Si el perfil no se puede guardar, ESC se queda en el Terminal y lo avisa"""
    game.new_campaign()
    _named(game, "EscFallo")
    game.machine.transition(GameState.ACT_2_BASE)
    term = game.machine.screens[GameState.ACT_2_BASE]
    monkeypatch.setattr(game, "autosave", lambda *a, **k: None)
    press(game, pygame.K_ESCAPE)
    assert game.machine.current_state is GameState.ACT_2_BASE
    assert "No se pudo guardar" in term.board_msg


def test_113_esc_en_la_victoria_vuelve_al_menu_y_guarda_el_mapa(game):
    """ESC en la pantalla de victoria de un mapa de campaña guarda el mapa ganado y vuelve al menú (ya no cierra el juego)"""
    a2 = campaign_act2(game, 0)
    _named(game, "EscVict")
    key = game.campaign_run.current_map_key
    a2.victory = True
    a2._finish()
    assert game.machine.current_state is GameState.VICTORY
    press(game, pygame.K_ESCAPE)
    step(game, 2)
    assert game.running is True
    assert game.machine.current_state is GameState.MENU
    fresh = ResourceManager()
    saves.apply_save(fresh, saves.read(game.last_save))
    assert key in fresh.campaign_run.completed_maps
