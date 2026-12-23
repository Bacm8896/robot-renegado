"""Historia y avisos de primera vez: el 1.1 como tutorial (llamada de AURA, convoy), las líneas nuevas del Acto 1, la tarjeta
de piezas del Terminal, los avisos de la Base Central y de los mapas por etapas, y que todo se guarde en el perfil."""
import pygame
import pytest
from pygame.math import Vector2

import config as C
from helpers import CM, campaign_act2, clear_stages, dismiss, press, step
from src.config import UNITS as U
from src.managers.resource_manager import CampaignRun
from src.managers.state_machine import GameState
from src.mechanics import first_tips as FT
from src.ui.dialogue_box import DialogueBox


@pytest.fixture
def tips():
    """Avisos de primera vez encendidos solo durante la prueba (helpers.py los apaga para el resto)."""
    FT.ENABLED = True
    yield
    FT.ENABLED = False


def test_200_avisos_de_primera_vez_una_vez_por_campana_y_guardados_en_el_perfil(game, tips):
    game.new_campaign()
    res, run = game.resources, game.campaign_run
    assert FT.take(res, "stages") == U.FIRST_TIPS["stages"] and "stages" in run.tips_seen
    assert FT.take(res, "stages") == []                                  # una sola vez
    assert FT.take(res, "no_existe") == []
    data = run.to_dict()
    assert data["tips_seen"] == ["stages"]
    assert CampaignRun.from_dict(data).tips_seen == {"stages"}
    data["tips_seen"] = ["stages", "clave_vieja"]
    assert CampaignRun.from_dict(data).tips_seen == {"stages"}           # claves desconocidas: se ignoran
    old = {k: v for k, v in data.items() if k != "tips_seen"}
    assert CampaignRun.from_dict(old).tips_seen == set()                 # guardado anterior sin mapas: los verá
    old["completed_maps"] = ["map_1_infiltration"]
    assert CampaignRun.from_dict(old).tips_seen == set(U.FIRST_TIPS)     # guardado anterior ya avanzado: no se repiten
    FT.ENABLED = False
    assert FT.take(res, "boon") == [] and FT.seen(res, "boon")             # apagados (pruebas): nada que decir


def test_201_textos_nuevos_del_acto_1_y_recuerdo_4(game):
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_2)
    s12 = game.machine.screens[GameState.SUB_ACT_1_2]
    assert "núcleo" in s12.dialogue.lines[0].text                        # de AURA solo queda el núcleo
    dismiss(game)
    s12._ram_dead(s12.ram)
    assert any("guardaré en tu traje" in ln.text for ln in s12.dialogue.lines if ln.sender == "AURA")
    game.machine.transition(GameState.SUB_ACT_1_4)
    s14 = game.machine.screens[GameState.SUB_ACT_1_4]
    dismiss(game)
    s14._reactivate(s14, s14.terminal)
    assert any("chasis de AURA" in ln.text for ln in s14.dialogue.lines if ln.sender == "VULCANO")
    for memories in (U.AURA_MEMORIES, U.AURA_MEMORIES_UNNAMED):
        assert "Me desarmó en el Almacén 4" in memories[3] and "bases" in memories[3]
    assert not any("FORJA" in m for m in U.AURA_MEMORIES_UNNAMED)       # en el Acto 1 AURA no la nombra
    panel_w = 1180 - 310 - 28                                              # las líneas nuevas caben en el recuadro
    for text in (s12.dialogue.lines[0].text, U.AURA_MEMORIES[3]):
        assert len(DialogueBox._wrap(text, game.hud.fonts["m"], panel_w)) <= 5


def test_202_portador_del_1_5_avisa_y_mapa_3_cuenta_la_huida_de_forja(game):
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_3)
    s = game.machine.screens[GameState.SUB_ACT_1_3]
    dismiss(game)
    s.elapsed = s.schedule[s.CARRIER][0] - 0.01
    s.spawned = s.CARRIER
    step(game, 3)
    assert any("lleva una de mis piezas" in ln.text for ln in s.dialogue.lines if ln.sender == "AURA")
    assert CM["map_3_siege"]["name"] == "La Forja Exterior" and "Asedio Final" not in str(CM)
    a2 = campaign_act2(game, 2)                                            # mapa 3
    a2.res.vulcano_online = False                                          # la Fundición se juega en la misma escena
    clear_stages(game, a2)
    assert a2.victory
    said = [(ln.sender, ln.text) for ln in a2.dialogue.lines]
    assert any(snd == "FORJA" and "El Nexo" in txt for snd, txt in said)


def test_203_terminal_tarjeta_de_piezas_una_vez_y_tecla_p(game, tips):
    game.new_campaign()
    res = game.resources
    res.chassis_found = 3
    game.campaign_run.completed_maps.add("map_1_infiltration")
    game.machine.transition(GameState.ACT_2_BASE)
    term = game.machine.screens[GameState.ACT_2_BASE]
    assert term.tip_visible and "terminal" in game.campaign_run.tips_seen
    rows = FT.terminal_rows(res)
    assert [done for _, _, done in rows] == [True, True, True, False, False, False]
    assert len(rows) == 2 + len(U.TERMINAL_TIP["maps"])
    game.machine.draw(game.screen)                                         # se dibuja sin errores
    sel = term.selected
    press(game, pygame.K_DOWN)                                             # la primera tecla solo cierra la tarjeta
    assert not term.tip_visible and term.selected == sel
    press(game, pygame.K_p)
    assert term.tip_visible
    for _ in range(int((U.TERMINAL_TIP["hold"] + C.HUD_FADE_TIME + 1) * 60)):
        step(game, 1)
    assert not term.tip_visible                                            # se desvanece sola
    game.machine.transition(GameState.MENU)
    game.machine.transition(GameState.ACT_2_BASE)
    assert not game.machine.screens[GameState.ACT_2_BASE].tip_visible     # no vuelve a salir sola


def test_204_base_central_aviso_c_y_mapas_por_etapas(game, tips):
    game.new_campaign()
    res = game.resources
    res.vulcano_online = True
    res.chassis_found = 2
    game.machine.transition(GameState.BASE_MANAGEMENT)
    bm = game.machine.screens[GameState.BASE_MANAGEMENT]
    assert any("Pulsa C" in ln.text for ln in bm.dialogue.lines if ln.sender == "VULCANO")
    assert "base_install" in game.campaign_run.tips_seen
    game.new_campaign()                                                    # mapa 1 desde el menú de campaña
    game.campaign_run.tips_seen.add("terminal")                            # (la tarjeta del Terminal ya se vio)
    game.resources.initial_done = True
    game.machine.transition(GameState.ACT_2_BASE)
    press(game, pygame.K_6)
    press(game, pygame.K_RETURN)
    a2 = game.machine.screens[GameState.ACT_2_SETUP]
    assert a2.stages and not any("por etapas" in ln.text for ln in a2.dialogue.lines)   # durante la historia, aún no
    dismiss(game)
    a2.wave.timer = 99999
    step(game, 2)
    assert any("por etapas" in ln.text for ln in a2.dialogue.lines)       # tras la historia, sin pausar
    assert not a2.dialogue.blocking_active
    a2.offer_boons()
    assert any("elige un premio" in ln.text for ln in a2.dialogue.lines)
    a2.take_boon(0)
    n = len(a2.dialogue.lines)
    a2.offer_boons()
    assert len(a2.dialogue.lines) == n                                     # el aviso del premio no se repite


def test_205_convoy_del_1_1_no_es_atacable(game):
    game.new_campaign()
    game.machine.transition(GameState.SUB_ACT_1_1)
    s = game.machine.screens[GameState.SUB_ACT_1_1]
    dismiss(game)
    s._start_convoy()
    cv = s.convoy
    w = s.world
    bullet_hits = [b for b in w.bullets]
    assert cv in s.dynamic and cv not in w.targets and cv not in w.enemies and not bullet_hits
    start = Vector2(cv.pos)
    step(game, 30)
    assert cv.pos != start                                                 # avanza por su ruta aunque nadie lo persiga
    game.machine.draw(game.screen)


def test_206_arco_de_la_campana_piezas_en_1_2_3_y_5_y_caida_de_forja(game):
    """Convergencia no guarda pieza; El Nexo da la 6.ª de verdad; FORJA huye a El Nexo y luego a su Fortaleza."""
    pieces = [U.map_reward_ids(CM[k])[-1] if U.map_reward_ids(CM[k]) else None for k in CM]
    assert ["AURA_PART" in str(p) for p in pieces] == [True, True, True, False, True]
    assert 2 + sum("AURA_PART" in str(p) for p in pieces) == C.CHASSIS_TOTAL_PARTS   # 2 del Acto 1 + 4 de mapas = 6
    assert "El Nexo" in str(CM["map_4_convergence"]["victory_lines"])
    assert any(s_ == "FORJA" and "Fortaleza" in t_ for s_, t_ in CM["map_5_nexus"]["victory_lines"])
    assert "Fortaleza" in U.AURA_MEMORIES[5] and "Fortaleza" in U.AURA_MEMORIES_UNNAMED[5]
    a2 = campaign_act2(game, 4)                                            # mapa 5: la pieza ya no sale "de reserva"
    a2.res.chassis_found = C.CHASSIS_TOTAL_PARTS - 1
    cores0 = a2.res.cores
    text = a2._apply_reward({"id": "AURA_PART_6"})
    assert "reserva" not in text and a2.res.cores == cores0
    from src.scenes.campaign_menu import reward_name
    assert reward_name("AURA_PART_6") == "Última pieza de AURA"


def test_207_asedio_y_finales_nombran_a_forja(game):
    from src.scenes.endings import victory_texts
    game.new_campaign()
    res = game.resources
    assert "SOLO EN TU TRAJE" in victory_texts(res)[0] and "BÚNKER" not in victory_texts(res)[0]
    assert "FORJA" in U.BUNKER["console_label"] and "FORJA" in U.CAMPAIGN_ENDING["fall"]
    game.machine.transition(GameState.CAMPAIGN_VICTORY, stats=[("Tiempo de asedio", "01:00")])
    game.machine.draw(game.screen)                                         # texto de AURA según su chasis
    res.chassis_installed = C.CHASSIS_TOTAL_PARTS
    game.machine.draw(game.screen)
    for text in U.CAMPAIGN_ENDING.values():
        assert game.hud.fonts["s"].size(text)[0] < C.WINDOW_WIDTH - 40
    game.new_campaign()
    game.machine.transition(GameState.SIEGE)
    sg = game.machine.active
    intro = [(ln.sender, ln.text) for ln in sg.dialogue.lines if ln.blocking]
    assert intro[0][0] == "AURA" and "Fortaleza de FORJA" in intro[0][1] and intro[1][0] == "FORJA"
    dismiss(game)
    sg._on_fortress_destroyed(None)
    assert any("FORJA se apaga" in ln.text for ln in sg.dialogue.lines)


def test_208_pantalla_de_victoria_cuenta_la_huida_de_forja(game):
    game.new_campaign()
    res = game.resources
    res.campaign_map = "map_3_siege"
    game.end_stats = ["Tiempo: 15:20"]
    game.machine.transition(GameState.VICTORY)
    game.machine.draw(game.screen)                                         # FORJA y AURA, sobre [ENTER]
    band = [game.screen.get_at((x_, y_))[:3] for x_ in range(200, 1080, 3) for y_ in range(570, 606)]
    assert any(c_[0] > 150 and c_[2] > 150 and c_[1] < 100 for c_ in band)  # magenta de FORJA
    for _, text in CM["map_3_siege"]["victory_lines"] + CM["map_5_nexus"]["victory_lines"]:
        assert game.hud.fonts["s"].size(text)[0] < C.WINDOW_WIDTH - 140
