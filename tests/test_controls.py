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


def test_114_m_silencia_y_devuelve_el_sonido_salvo_al_escribir_un_nombre(game):
    """M silencia efectos y música y otra M devuelve los volúmenes; en la caja de un nombre, M es una letra"""
    from src.core.audio_manager import audio
    sfx, music = audio.sfx_volume, audio.music_volume
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, unicode="m"))
    assert audio.muted and audio.sfx_volume == 0.0 and audio.music_volume == 0.0
    assert "silenciado" in game.notice_text
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, unicode="m"))
    assert not audio.muted and (audio.sfx_volume, audio.music_volume) == (sfx, music)
    menu = game.machine.active
    menu.mode = "continue"                                          # lista de perfiles: la caja para escribir un nombre
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, unicode="m"))
    assert not audio.muted and menu.typed.text.endswith("m")        # la M fue a la caja del nombre


def test_115_f11_sin_ventana_no_rompe_la_pantalla(game):
    """F11 sin ventana real (modo dummy) no cambia el tamaño de la pantalla ni el estado, y avisa"""
    import config as C
    state = game.machine.current_state
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11))
    step(game, 2)
    assert game.screen.get_size() == (C.WINDOW_WIDTH, C.WINDOW_HEIGHT)
    assert pygame.display.get_surface().get_size() == (C.WINDOW_WIDTH, C.WINDOW_HEIGHT)
    assert game.machine.current_state is state and game.fullscreen is False
    assert "no disponible" in game.notice_text
    game.draw_notice(game.screen)                                    # el aviso se dibuja sin errores


def test_116_n_salta_el_respiro_solo_en_los_mapas_de_campana():
    """N salta la preparación siempre; el respiro entre oleadas solo en los mapas de campaña, no en el Acto 2 clásico"""
    import config as C
    from src.mechanics.wave import WaveManager
    from src.entities import WorldRefs
    wm = WaveManager(WorldRefs(), 1, (0, 0), lambda e: None, pygame.Rect(1600, 330, 130, 540))
    assert wm.phase == "prep"
    wm.skip_prep()
    assert wm.timer == 0.0                                           # la preparación se salta siempre
    wm.phase, wm.timer = "break", C.BREAK_TIME
    wm.skip_prep()
    assert wm.timer == C.BREAK_TIME                                  # clásico: el respiro de 12 s se respeta
    wm.plan = [("small", 1.0, ["drone"])]
    wm.skip_prep()
    assert wm.timer == 0.0                                           # mapa de campaña: el jugador decide su ritmo


def test_117_superficies_fijas_se_crean_una_vez_y_se_ven_igual(game):
    """Los fondos de panel y los carteles fijos salen de la caché y se dibujan igual que la primera vez"""
    import config as C
    from src.ui import surface_cache
    surface_cache.clear()
    assert surface_cache.filled((300, 52), (1, 2, 3, 205)) is surface_cache.filled((300, 52), (1, 2, 3, 205))
    screen, hud = game.screen, game.hud
    shots = []
    for _ in range(2):
        screen.fill((40, 60, 80))
        hud.panel(screen, pygame.Rect(100, 100, 300, 52), C.YELLOW)
        hud.siege_banner(screen, {"timer": 1.5, "total": 3.0, "color": C.RED, "title": "NIVEL 2", "sub": "Crece"})
        shots.append(pygame.image.tostring(screen, "RGBA"))
    assert shots[0] == shots[1]
    assert len(surface_cache._cache) <= surface_cache.MAX_ITEMS


def test_118_una_sola_fuente_monoespaciada_con_respaldo(game):
    """La fuente sale de un solo helper: Consolas primero y respaldos libres; cada tamaño se carga una vez"""
    from src.ui import fonts
    assert fonts.MONO_FONTS.split(",")[0] == "consolas" and "dejavusansmono" in fonts.MONO_FONTS
    assert fonts.mono(15) is fonts.mono(15) and game.hud.fonts["s"] is fonts.mono(15)
    assert fonts.mono(22).render("FUNDICIÓN", True, (255, 255, 255)).get_width() > 0


def test_119_claves_de_escalado_iguales_con_cualquier_barra(tmp_path):
    """scaled() y fitted() usan la misma clave con \\ o /: la imagen no se escala dos veces"""
    from src.core.asset_manager import AssetManager
    (tmp_path / "ui").mkdir()
    pygame.image.save(pygame.Surface((8, 8)), str(tmp_path / "ui" / "x.png"))
    am = AssetManager(tmp_path)
    a = am.scaled("ui\\x.png", (4, 4))
    assert am.scaled("ui/x.png", (4, 4)) is a and len(am._scaled) == 1
    assert am.fitted("ui\\x.png", (4, 4)) is am.fitted("ui/x.png", (4, 4)) and len(am._scaled) == 2


def test_120_restaurar_la_base_no_cambia_la_lista_guardada(game):
    """restore_base convierte el Generador retirado en Pilón al construir, sin reescribir res.base_layout"""
    from src.entities.power import PowerPylon
    from src.mechanics.base_layout import restore_base
    a2 = new_act2(game)
    pos = (a2.CC_POS.x + 160, a2.CC_POS.y)
    game.resources.base_layout = [{"type": "generator", "pos": pos, "hp": 50, "level": 1}]
    before = [dict(e) for e in game.resources.base_layout]
    pylons = sum(isinstance(b, PowerPylon) for b in a2.world.structures)
    restore_base(a2, game.resources)
    assert game.resources.base_layout == before                       # la lista no se tocó al iterarla
    assert sum(isinstance(b, PowerPylon) for b in a2.world.structures) == pylons + 1   # pero se construyó como Pilón


def test_121_rutas_del_ejecutable_y_rr_save_dir_manda(monkeypatch, tmp_path):
    """Desde el código: assets/ y saves/ del proyecto. En PyInstaller: assets/ de sys._MEIPASS y perfiles junto al .exe
    (si hay saves/) o en APPDATA. RR_SAVE_DIR manda siempre"""
    import sys
    from src.core import paths
    monkeypatch.delenv("RR_SAVE_DIR", raising=False)
    assert paths.save_dir() == str(paths.PROJECT_ROOT / "saves")
    assert paths.assets_dir("images") == paths.PROJECT_ROOT / "assets" / "images"
    exe_dir, meipass = tmp_path / "juego", tmp_path / "_MEI123"
    exe_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "RobotRenegado.exe"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    assert paths.assets_dir("audio") == meipass / "assets" / "audio"
    assert paths.save_dir() == str(tmp_path / "AppData" / "RobotRenegado" / "saves")
    (exe_dir / "saves").mkdir()                                       # modo portátil: saves/ junto al .exe
    assert paths.save_dir() == str(exe_dir / "saves")
    monkeypatch.setenv("RR_SAVE_DIR", str(tmp_path / "pruebas"))
    assert paths.save_dir() == str(tmp_path / "pruebas")              # la variable manda sobre todo
