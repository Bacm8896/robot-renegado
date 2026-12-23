"""Perfiles de guardado: identidad, carga de guardados viejos y borrado."""
import json as _json9
import os
import tempfile

import pygame

from src.managers.resource_manager import CampaignRun as _CR9
from src.managers.state_machine import GameState
from src.mechanics import save_manager as _sm12, save_manager as _sm13, save_manager as _sm9
from src.scenes.main_menu import MainMenuState as _MM9

from helpers import press, SAVE_TMP


def test_025_identidad_del_operador_y_guardado_por_perfiles_saves_nombre(game):
    """Identidad del Operador y guardado por perfiles (saves/{nombre}.json)"""
    screens = game.machine.screens
    assert _sm9.SAVE_DIR == SAVE_TMP
    # nombres: limpios, máx. 12, sin nombres reservados ni caracteres prohibidos; vacío -> Operador
    assert _sm9.clean_name("") == "Operador" and _sm9.clean_name("  ") == "Operador" and _sm9.clean_name("Ana María!") == "AnaMaría"
    assert _sm9.clean_name("x" * 20) == "x" * 12 and _sm9.file_stem("CON") == "CON_" and _sm9.file_stem("a/b:c*?") == "abc"
    assert _CR9.from_dict({}).player_name == "Operador" and not _CR9.from_dict({}).named      # partidas heredadas
    # guardar / cargar ida y vuelta con conjuntos, bytes (niebla) y el RewardTracker
    folder9 = tempfile.mkdtemp(prefix="rr_prof_")
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r9 = game.resources
    r9.campaign_run.player_name, r9.campaign_run.named = "Trinity", True
    r9.metal, r9.cores, r9.medkits, r9.incursion_level, r9.initial_done = 1234, 7, 3, 4, True
    r9.op_nodes.update({"impulso_doble", "blindaje_titanio"})
    r9.reward_tracker.add_reward("PLAYER_UPGRADE_1")
    r9.act2_fog = bytes([1, 0, 1, 1])
    r9.history.append("prueba")
    path9 = _sm9.save_game(r9, "BASE_MANAGEMENT", {"next_state": "ACT_2_BASE"}, folder9)
    assert os.path.basename(path9) == "Trinity.json"
    data9 = _json9.load(open(path9, encoding="utf-8"))
    assert data9["player_name"] == "Trinity" and data9["resume"]["state"] == "BASE_MANAGEMENT" and "incursión nivel 4" in data9["progress"]
    game.new_campaign()
    assert game.resources.metal != 1234 and not game.resources.campaign_run.named
    st9, kw9 = _sm9.apply_save(game.resources, data9)
    r9 = game.resources
    assert (st9, kw9) == ("BASE_MANAGEMENT", {"next_state": "ACT_2_BASE"})
    assert (r9.metal, r9.cores, r9.medkits, r9.incursion_level, r9.initial_done) == (1234, 7, 3, 4, True)
    assert r9.owns("impulso_doble") and r9.owns("blindaje_titanio") and r9.reward_tracker.is_unlocked("PLAYER_UPGRADE_1")
    assert r9.act2_fog == bytes([1, 0, 1, 1]) and r9.history[-1] == "prueba" and r9.player_name == "Trinity"
    # migración: un archivo sin player_name pasa a Operador.json conservando el progreso (el original queda de respaldo)
    _json9.dump({"campaign_run": {"op_nodes": ["impulso_doble"], "completed_maps": ["map_1"]},
                 "resources": {"metal": 321, "aura_linked": True, "vulcano_online": True, "initial_done": True}},
                open(os.path.join(folder9, "partida_vieja.json"), "w", encoding="utf-8"))
    profs9 = _sm9.list_profiles(folder9)
    assert {p_["name"] for p_ in profs9} == {"Trinity", "Operador"}
    assert os.path.isfile(os.path.join(folder9, "Operador.json")) and os.path.isfile(os.path.join(folder9, "partida_vieja.json.migrado"))
    assert _sm9.find_profile("trin", folder9)["name"] == "Trinity" and _sm9.find_profile("nadie", folder9) is None
    # Continuar: reanuda exactamente en el punto guardado
    st_m9 = game.continue_profile(os.path.join(folder9, "Operador.json"))
    assert st_m9 is GameState.ACT_2_BASE and game.machine.current_state is GameState.ACT_2_BASE   # heredada: se deduce
    assert game.resources.metal == 321 and game.resources.owns("impulso_doble") and "map_1" in game.campaign_run.completed_maps
    assert game.resources.player_name == "Operador" and game.resources.campaign_run.named
    game.continue_profile(path9)
    assert game.machine.current_state is GameState.BASE_MANAGEMENT and screens[GameState.BASE_MANAGEMENT].next_state is GameState.ACT_2_BASE
    assert game.resources.metal == 1234
    # autoguardado: al entrar a la Base Central, al extraer de una incursión y al montar el Búnker; sin nombre no guarda
    before9 = _json9.load(open(os.path.join(SAVE_TMP, "Trinity.json"), encoding="utf-8"))["resume"]
    assert before9["state"] == "BASE_MANAGEMENT"                         # al reanudar ya volvió a guardar en la Base Central
    game.machine.transition(GameState.ACT_2_BASE)
    assert _json9.load(open(os.path.join(SAVE_TMP, "Trinity.json"), encoding="utf-8"))["resume"]["state"] == "ACT_2_BASE"
    game.new_campaign()
    assert game.autosave("ACT_2_BASE") is None                           # sin nombre: nada
    # Menú principal: [2] Continuar lista los perfiles; sin perfiles, aviso; flechas + ENTER y nombre escrito
    mm9 = screens[GameState.MENU]
    assert isinstance(mm9, _MM9)
    empty9 = tempfile.mkdtemp(prefix="rr_empty_")
    _sm9.SAVE_DIR = empty9
    game.machine.transition(GameState.MENU)
    press(game, pygame.K_2)
    assert mm9.mode == "main" and mm9.notice == "No hay registros guardados"
    game.machine.draw(game.screen)
    _sm9.SAVE_DIR = folder9
    press(game, pygame.K_2)
    assert mm9.mode == "continue" and len(mm9.profiles) == 2
    game.machine.draw(game.screen)
    names9 = [p_["name"] for p_ in mm9.profiles]
    press(game, pygame.K_DOWN)
    assert mm9.selected == 1
    press(game, pygame.K_RETURN)
    assert game.resources.player_name == names9[1]
    game.machine.transition(GameState.MENU)
    press(game, pygame.K_2)
    for ch_ in "trin":
        game.machine.handle_event(pygame.event.Event(pygame.KEYDOWN, key=0, unicode=ch_))
    game.machine.draw(game.screen)
    press(game, pygame.K_RETURN)
    assert game.resources.player_name == "Trinity" and game.machine.current_state is GameState.BASE_MANAGEMENT
    game.machine.transition(GameState.MENU)
    press(game, pygame.K_2)
    press(game, pygame.K_ESCAPE)
    assert mm9.mode == "main"
    press(game, pygame.K_1)                                              # [1] Nueva Partida: desde el prólogo
    assert game.machine.current_state is GameState.SUB_ACT_1_1 and not game.resources.campaign_run.named
    _sm9.SAVE_DIR = SAVE_TMP
    game.machine.transition(GameState.MENU)


def test_028_generador_retirado_los_guardados_con_generador_cargan_como(game):
    """Generador retirado: los guardados con Generador cargan como Pilón"""
    screens = game.machine.screens
    folder12 = tempfile.mkdtemp(prefix="rr_gen_")
    _json12 = __import__("json")
    old12 = {"player_name": "Tank", "saved_at": "2026-01-01T00:00:00", "progress": "", "resume": {"state": "ACT_2_BASE", "kwargs": {}},
             "campaign_run": {"layout_data": {"buildings": [{"type": "generator", "pos": [100, 0], "hp": 100}]}},
             "resources": {"metal": 77, "base_layout": [{"type": "generator", "pos": [480, 540], "hp": 100},
                                                        {"type": "tower", "pos": [500, 700], "hp": 300}]}}
    _json12.dump(old12, open(os.path.join(folder12, "Tank.json"), "w", encoding="utf-8"))
    game.new_campaign()
    st12, _ = _sm12.apply_save(game.resources, _sm12.read(os.path.join(folder12, "Tank.json")))
    r12 = game.resources
    assert st12 == "ACT_2_BASE" and r12.metal == 77
    assert [e_["type"] for e_ in r12.base_layout] == ["pylon", "tower"]
    assert r12.campaign_run.layout_data["buildings"][0]["type"] == "pylon"
    r12.vulcano_online = True
    game.machine.transition(GameState.BASE_MANAGEMENT, next_state=GameState.ACT_2_BASE)
    bm12 = screens[GameState.BASE_MANAGEMENT]
    assert {b_.building_type for b_ in bm12.world.structures} == {"core", "pylon", "tower"} and not hasattr(bm12.world, "generators")
    game.machine.transition(GameState.MENU)


def test_029_borrar_partidas_guardadas_delete_save_profile_y(game):
    """Borrar partidas guardadas: delete_save_profile y confirmación en el Menú Principal"""
    screens = game.machine.screens
    folder13 = tempfile.mkdtemp(prefix="rr_del_")
    _sm13.SAVE_DIR = folder13
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r13 = game.resources


    def _profile13(name_):
        r13.campaign_run.player_name, r13.campaign_run.named = name_, True
        return _sm13.save_game(r13, "ACT_2_BASE")


    p_uno = _profile13("Uno")
    open(p_uno + ".tmp", "w").close()                                                 # temporal huérfano de un guardado
    assert [p_["name"] for p_ in _sm13.list_profiles()] == ["Uno"]
    assert _sm13.delete_save_profile("Uno") and not os.path.exists(p_uno) and not os.path.exists(p_uno + ".tmp")
    assert _sm13.list_profiles() == [] and not _sm13.delete_save_profile("Uno")       # ya no existe: False
    outside13 = os.path.join(tempfile.mkdtemp(prefix="rr_out_"), "Ajeno.json")
    open(outside13, "w").close()
    assert not _sm13.delete_save_profile("Ajeno", path=outside13) and os.path.exists(outside13)   # fuera de saves/: nunca
    # menú: [SUPR / X], confirmación (ESC cancela, ENTER borra), cursor al adyacente y lista vacía
    p_uno, p_dos = _profile13("Uno"), _profile13("Dos")
    mm13 = screens[GameState.MENU]
    press(game, pygame.K_2)
    assert mm13.mode == "continue" and len(mm13.profiles) == 2
    game.machine.draw(game.screen)
    assert len(mm13.delete_rects) == 2                                                 # un botón «Borrar» por perfil
    press(game, pygame.K_DELETE)
    assert mm13.confirm is not None
    game.machine.draw(game.screen)                                                     # ventana modal de confirmación
    press(game, pygame.K_ESCAPE)
    assert mm13.confirm is None and mm13.mode == "continue" and os.path.exists(p_uno) and os.path.exists(p_dos)
    game.machine.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d, unicode="d"))
    press(game, pygame.K_x)                                                            # con texto escrito, la X es una letra
    assert mm13.confirm is None
    press(game, pygame.K_BACKSPACE)
    press(game, pygame.K_BACKSPACE)
    press(game, pygame.K_DOWN)
    gone13 = mm13.profiles[1]
    press(game, pygame.K_x)
    assert mm13.confirm is gone13
    press(game, pygame.K_RETURN)
    assert not os.path.exists(gone13["path"]) and len(mm13.profiles) == 1 and mm13.selected == 0 and mm13.mode == "continue"
    game.machine.draw(game.screen)
    last13 = mm13.profiles[0]
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=mm13.delete_rects[0].center))
    assert mm13.confirm is last13
    game.machine.draw(game.screen)
    game.machine.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=mm13.confirm_buttons["yes"].center))
    assert not os.path.exists(last13["path"]) and mm13.mode == "main" and mm13.notice == "No hay registros guardados"
    assert _sm13.list_profiles() == []
    _sm13.SAVE_DIR = SAVE_TMP
    game.machine.transition(GameState.MENU)


def test_104_reembolso_del_arbol_anterior_se_cobra_una_sola_vez_al_continuar(game):
    """Partida con nodos del árbol anterior: al Continuar se cobran sus Núcleos una vez, se avisa y el perfil lo recuerda"""
    game.machine.transition(GameState.MENU)
    game.new_campaign()
    r = game.resources
    r.campaign_run.player_name, r.campaign_run.named = "Veterano", True
    r.cores, r.initial_done, r.vulcano_online = 10, True, True
    data = _sm9.build_save(r, "ACT_2_BASE")
    old_tree = ["disparador_automatico", "modulo_iman", "cadencia_extrema"]                    # árbol anterior
    data["campaign_run"]["op_nodes"] = old_tree
    data["resources"]["op_nodes"] = _sm9.encode(set(old_tree))           # se guardan en los dos bloques
    path = _sm9.write(data)
    assert os.path.dirname(path) == SAVE_TMP
    assert game.continue_profile(path) is GameState.ACT_2_BASE
    r = game.resources
    assert r.cores == 10 + 6 and r.owns("gatillo_automatico") and r.campaign_run.legacy_core_refund == 0
    assert "+6 núcleos" in game.report[0]                                 # aviso en el reporte del Terminal
    game.machine.draw(game.screen)
    term = game.machine.active
    assert term.text_rects["report"] and "Reembolso" not in "".join(r.history)
    saved = _json9.load(open(path, encoding="utf-8"))                     # el perfil ya no debe nada
    run = _sm9.decode(saved["campaign_run"])
    assert run["legacy_core_refund"] == 0 and sorted(run["op_nodes"]) == ["gatillo_automatico"]
    res_saved = _sm9.decode(saved["resources"])
    assert res_saved["cores"] == 16 and res_saved["op_nodes"] == {"gatillo_automatico"}
    game.continue_profile(path)                                           # volver a entrar no paga otra vez
    assert game.resources.cores == 16 and game.report == []
    # aunque el autoguardado falle, nada se paga dos veces: en el disco siguen juntos los núcleos y lo que se debe
    game.machine.transition(GameState.MENU)
    _json9.dump(data, open(path, "w", encoding="utf-8"))
    game.autosave = lambda *a, **k: None
    game.continue_profile(path)
    assert game.resources.cores == 16
    del game.autosave
    game.continue_profile(path)
    assert game.resources.cores == 16 and game.resources.campaign_run.legacy_core_refund == 0
    os.remove(path)
    game.machine.transition(GameState.MENU)


def test_105_migracion_con_un_operador_json_danado_no_se_detiene(game):
    """migrate_legacy y list_profiles con un Operador.json dañado: la partida vieja se migra y el dañado se aparta"""
    for broken in ("{roto", "[1, 2]"):                                   # JSON ilegible y JSON que no es un perfil
        folder = tempfile.mkdtemp(prefix="rr_corrupto_")
        with open(os.path.join(folder, "Operador.json"), "w", encoding="utf-8") as fh:
            fh.write(broken)
        _json9.dump({"campaign_run": {"completed_maps": ["map_1"]}, "resources": {"metal": 77, "initial_done": True}},
                    open(os.path.join(folder, "partida_vieja.json"), "w", encoding="utf-8"))
        assert _sm9.migrate_legacy(folder) == 1
        assert os.path.isfile(os.path.join(folder, "Operador.json.corrupto"))     # el dañado no se pierde
        assert os.path.isfile(os.path.join(folder, "partida_vieja.json.migrado"))
        migrated = _sm9.read(os.path.join(folder, "Operador.json"))
        assert migrated["player_name"] == "Operador" and migrated["resources"]["metal"] == 77
        profs = _sm9.list_profiles(folder)
        assert [p_["name"] for p_ in profs] == ["Operador"]
    folder = tempfile.mkdtemp(prefix="rr_corrupto_")                      # sin partida vieja: el dañado no se toca
    with open(os.path.join(folder, "Operador.json"), "w", encoding="utf-8") as fh:
        fh.write("{roto")
    assert _sm9.list_profiles(folder) == [] and os.path.isfile(os.path.join(folder, "Operador.json"))
