"""Robot Renegado - Tower Defense activo + RTS táctico + ARPG ciberpunk (Python / Pygame).

Ejecutar:  python main.py

Punto de entrada: `Game` registra cada estado del juego en la máquina de estados y lleva los checkpoints y los
autoguardados. Las escenas viven en src/scenes/."""
import logging
import sys
import time

import pygame

import config as C
from src.core.audio_manager import audio
from src.managers.resource_manager import ResourceManager
from src.managers.state_machine import FIRST_STATE_OF, GameState, StateMachine, SubAct
from src.mechanics import save_manager as saves
from src.scenes.act1 import Sub11State, Sub12State, Sub13State, Sub14State, SubSubestacionState, SubViasState
from src.scenes.act2 import Act2State
from src.scenes.base_management import BaseManagementState
from src.scenes.campaign_menu import CampaignMenuState
from src.scenes.campaign_victory import CampaignVictoryState
from src.scenes.endings import RetryState, VictoryState
from src.scenes.incursion_scene import IncursionScene
from src.scenes.interlude import InterludeState
from src.scenes.main_menu import MainMenuState
from src.scenes.siege_scene import SiegeState
from src.ui.hints import HintManager
from src.ui.hud import HUD
from src.ui.tooltips import TooltipManager


# Sub-actos del Acto 1 que, al empezar, autoguardan el perfil y son su punto de reanudación
ACT1_RESUME = {SubAct.S1_1: GameState.SUB_ACT_1_1, SubAct.S1_2: GameState.SUB_ACT_1_2,
               SubAct.S1_VIAS: GameState.SUB_ACT_1_VIAS, SubAct.S1_SUB: GameState.SUB_ACT_1_SUBESTACION,
               SubAct.S1_3: GameState.SUB_ACT_1_3, SubAct.S1_4: GameState.SUB_ACT_1_4}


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
        self.fullscreen = False
        self.notice_text, self.notice_until = "", 0.0     # aviso breve de las teclas globales (F11, M)
        self.machine = StateMachine()
        act2 = Act2State(self)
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
        self._claim_legacy_refund(target, kwargs)
        if "next_state" in kwargs:
            kwargs["next_state"] = GameState[kwargs["next_state"]]
        self.machine.transition(target, **kwargs)
        return target

    def _claim_legacy_refund(self, target, kwargs):
        """Partidas guardadas con el árbol anterior: cobra una sola vez los Núcleos de los nodos que ya no existen, lo
        anuncia en el reporte del Terminal y vuelve a guardar el perfil al momento, así el archivo ya no los debe."""
        refund = self.resources.claim_core_refund()
        if refund:
            self.report = [f"Reembolso del árbol anterior: +{refund} núcleos de plasma por mejoras retiradas."]
            self.autosave(target.name, **kwargs)
        return refund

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

    # --- teclas globales: valen en todas las pantallas ---
    def handle_event(self, event):
        """Primero las teclas globales (F11 pantalla completa, M silencio); el resto va a la pantalla activa."""
        if event.type == pygame.KEYDOWN and self.global_key(event):
            return
        self.machine.handle_event(event)

    def global_key(self, event):
        if event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return True
        if event.key == pygame.K_m and not self.machine.active.text_input_active():   # escribiendo un nombre, M es letra
            self.toggle_mute()
            return True
        return False

    def notify(self, text, seconds=2.0):
        self.notice_text, self.notice_until = text, time.monotonic() + seconds

    def toggle_mute(self):
        self.notify("Sonido: silenciado (M lo devuelve)" if audio.toggle_mute() else "Sonido: activado")
        return audio.muted

    def toggle_fullscreen(self):
        """[F11] Pantalla completa o ventana. Sin ventana real (modo `dummy` de las pruebas) o si el sistema no lo admite,
        no cambia nada y lo avisa. No usa pygame.SCALED: en modo `dummy` no puede crear su renderer y deja la pantalla
        con otro tamaño."""
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error as exc:
            logging.getLogger(__name__).warning("pantalla completa no disponible: %s", exc)
            self.notify("Pantalla completa no disponible en este sistema")
            return self.fullscreen
        self.screen = pygame.display.get_surface() or self.screen
        self.fullscreen = not self.fullscreen
        self.notify("Pantalla completa (F11 vuelve a la ventana)" if self.fullscreen else "Modo ventana")
        return self.fullscreen

    def draw_notice(self, screen):
        """Aviso de las teclas globales, abajo a la derecha, unos 2 s."""
        if not self.notice_text or time.monotonic() >= self.notice_until:
            return
        img = self.hud._render("s", self.notice_text, C.CYAN)
        rect = img.get_rect(bottomright=(C.WINDOW_WIDTH - 12, C.WINDOW_HEIGHT - 10)).inflate(16, 8)
        self.hud.panel(screen, rect, C.CYAN)
        screen.blit(img, img.get_rect(center=rect.center))

    def run(self, max_frames=None):
        frames = 0
        while self.running:
            dt = self.clock.tick(C.FPS) / 1000.0
            dt = min(dt, 0.05)       # evita saltos enormes tras una pausa de ventana
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                else:
                    self.handle_event(event)
            self.machine.update(dt)
            self.machine.draw(self.screen)
            self.draw_notice(self.screen)
            pygame.display.flip()
            frames += 1
            if max_frames is not None and frames >= max_frames:
                break
        pygame.quit()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="[aviso] %(message)s")
    Game().run()
    sys.exit(0)
