"""Robot Renegado - Tower Defense activo + RTS táctico + ARPG ciberpunk (Python / Pygame).

Ejecutar:  python main.py
"""
import logging
import sys

import pygame

import config as C
from src.entities.building import Building
from src.managers.resource_manager import ResourceManager
from src.managers.state_machine import FIRST_STATE_OF, GameState, StateMachine, SubAct
from src.mechanics import save_manager as saves
from src.scenes.main_menu import MainMenuState
from src.scenes.campaign_menu import CampaignMenuState
from src.scenes.base_management import BaseManagementState
from src.scenes.campaign_victory import CampaignVictoryState
from src.scenes.incursion_scene import IncursionScene
from src.scenes.act1 import Sub11State, Sub12State, Sub13State, Sub14State, SubSubestacionState, SubViasState
from src.ui.hints import HintManager
from src.ui.tooltips import TooltipManager
from src.ui.hud import HUD
from src.scenes.endings import RetryState, VictoryState
from src.scenes.interlude import InterludeState
from src.scenes.act2 import Act2State


# =============================================================================
# Menu
# =============================================================================
# =============================================================================
# Base Central: terminal tactico (ACT_2_BASE)
# =============================================================================
# Sub-actos del Acto 1 que, al empezar, autoguardan el perfil y son su punto de reanudación
ACT1_RESUME = {SubAct.S1_1: GameState.SUB_ACT_1_1, SubAct.S1_2: GameState.SUB_ACT_1_2,
               SubAct.S1_VIAS: GameState.SUB_ACT_1_VIAS, SubAct.S1_SUB: GameState.SUB_ACT_1_SUBESTACION,
               SubAct.S1_3: GameState.SUB_ACT_1_3, SubAct.S1_4: GameState.SUB_ACT_1_4}

# =============================================================================
# Juego
# =============================================================================
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(C.TITLE)
        self.screen = pygame.display.set_mode((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()
        self.hud = HUD()
        self.hints = HintManager()        # tutorial intradiegético (una sola vez por campaña)
        self.tooltips = TooltipManager()  # tarjetas al pasar el ratón (0,5 s de retardo)
        self.resources = ResourceManager()
        self.report = []
        self.end_stats = []
        self.checkpoints = {}         # sub-acto -> snapshot de recursos al empezarlo
        self.retry_pending = False
        self.last_save = None         # ruta del último autoguardado del perfil
        self.running = True
        self.machine = StateMachine()
        act2 = Act2State(self)
        from src.scenes.siege_scene import make_siege_state           # import local: la escena hereda de Act2State (vive aquí)
        SiegeState = make_siege_state(Act2State)
        for gs, screen in ((GameState.MENU, MainMenuState(self)),
                           (GameState.SUB_ACT_1_1, Sub11State(self)),
                           (GameState.SUB_ACT_1_2, Sub12State(self)),
                           (GameState.SUB_ACT_1_VIAS, SubViasState(self)),
                           (GameState.SUB_ACT_1_SUBESTACION, SubSubestacionState(self)),
                           (GameState.SUB_ACT_1_3, Sub13State(self)),
                           (GameState.SUB_ACT_1_4, Sub14State(self)),
                           (GameState.ACT_2_BASE, InterludeState(self)),
                           (GameState.CAMPAIGN_MENU, CampaignMenuState(self)),
                           (GameState.INCURSION, IncursionScene(self)),
                           (GameState.ACT_2_SETUP, act2),
                           (GameState.ACT_2_PLAY, act2),
                           (GameState.ACT_2_ASSAULT, act2),
                           (GameState.BASE_MANAGEMENT, BaseManagementState(self)),
                           (GameState.SIEGE, SiegeState(self)),
                           (GameState.CAMPAIGN_VICTORY, CampaignVictoryState(self)),
                           (GameState.RETRY_SUB_ACT, RetryState(self)),
                           (GameState.VICTORY, VictoryState(self))):
            self.machine.register(gs, screen)
        self.machine.start()

    def new_campaign(self):
        Building.damage_boost = 0.0                        # ningún premio de mapa sobrevive a una campaña nueva
        self.resources.reset()
        self.hints.reset()
        self.report = []
        self.checkpoints.clear()
        self.retry_pending = False

    @property
    def campaign_run(self):
        """Estado de la campaña del Acto 2 (mapa en curso, mapas ganados, base y drones entre mapas)."""
        return self.resources.campaign_run

    def begin_sub_act(self, sub_act):
        """Guarda el checkpoint al empezar un sub-acto; si es un reintento, lo restaura.
        Devuelve True cuando se está reintentando. Al empezar un sub-acto del Acto 1 (misión anterior terminada) autoguarda
        el perfil para reanudarlo desde aquí."""
        if self.retry_pending and sub_act in self.checkpoints:
            self.resources.restore(self.checkpoints[sub_act])
            self.retry_pending = False
            return True
        self.checkpoints[sub_act] = self.resources.snapshot()
        if sub_act in ACT1_RESUME:
            self.autosave(ACT1_RESUME[sub_act].name)
        return False

    # --- perfiles de guardado (src/mechanics/save_manager.py) ---
    def autosave(self, resume_state, **resume_kwargs):
        """Guarda el perfil del Operador (saves/{nombre}.json) para reanudar en `resume_state`. Sin nombre todavía (antes
        de presentarse a AURA) no guarda. Nunca interrumpe la partida: un error de disco solo se registra."""
        if not self.resources.campaign_run.named:
            return None
        try:
            self.last_save = saves.save_game(self.resources, resume_state, resume_kwargs)
        except (OSError, TypeError, ValueError) as exc:
            logging.getLogger(__name__).warning("autoguardado fallido: %s", exc)
            self.last_save = None
        return self.last_save

    def autosave_here(self):
        """Autoguardado en mitad de la gestión de la base (p. ej. Búnker completado): se reanuda en esa misma pantalla."""
        if self.machine.current_state is GameState.BASE_MANAGEMENT:
            nxt = getattr(self.machine.active, "next_state", GameState.ACT_2_BASE)
            return self.autosave("BASE_MANAGEMENT", next_state=nxt.name)
        return self.autosave("ACT_2_BASE")

    def continue_profile(self, path):
        """Carga el perfil y reanuda la campaña en su punto de guardado. Devuelve el GameState de destino."""
        data = saves.read(path)
        self.new_campaign()
        state, kwargs = saves.apply_save(self.resources, data)
        target = GameState[state] if state in GameState.__members__ else self._infer_resume()
        if "next_state" in kwargs:
            kwargs["next_state"] = GameState[kwargs["next_state"]]
        self.machine.transition(target, **kwargs)
        return target

    def _infer_resume(self):
        """Partidas heredadas sin punto de reanudación: el último lugar seguro según el progreso."""
        r = self.resources
        if r.vulcano_online or r.initial_done:
            return GameState.ACT_2_BASE
        if r.aura_linked:
            return GameState.SUB_ACT_1_3
        return GameState.SUB_ACT_1_1

    def advance(self, next_state):
        """Pasa al siguiente sub-acto: con VULCANO en línea antes se entra en la Base Central (fase estratégica)."""
        if self.resources.vulcano_online:
            self.machine.transition(GameState.BASE_MANAGEMENT, next_state=next_state)
        else:
            self.machine.transition(next_state)

    def retry_sub_act(self):
        """R en la pantalla de reintento: reinicia únicamente el sub-acto actual."""
        self.retry_pending = True
        self.machine.transition(FIRST_STATE_OF[self.machine.sub_act])

    def run(self, max_frames=None):
        frames = 0
        while self.running:
            dt = self.clock.tick(C.FPS) / 1000.0
            dt = min(dt, 0.05)       # evita saltos enormes tras una pausa de ventana
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                else:
                    self.machine.handle_event(event)
            self.machine.update(dt)
            self.machine.draw(self.screen)
            pygame.display.flip()
            frames += 1
            if max_frames is not None and frames >= max_frames:
                break
        pygame.quit()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="[aviso] %(message)s")
    Game().run()
    sys.exit(0)
