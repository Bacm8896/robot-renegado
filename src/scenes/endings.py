"""Pantallas finales de un sub-acto: reintento tras perder (RETRY_SUB_ACT) y victoria (VICTORY)."""
import pygame

import config as C
from src.config import UNITS as U
from src.managers.state_machine import GameState, State, SubAct
from src.mechanics.scenario import scenario_of
from src.ui.text_fit import clip


class RetryState(State):
    def enter(self, reason="", stats=()):
        self.reason = reason
        self.stats = list(stats)
        self.sub_act = self.game.machine.sub_act

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.game.retry_sub_act()
            elif event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                self.game.machine.transition(GameState.MENU)

    def draw(self, screen):
        hud = self.game.hud
        screen.fill(C.BG_COLOR)
        hud.text(screen, "CONEXIÓN PERDIDA", (C.WINDOW_WIDTH // 2, 190), "xl", C.RED, center=True)
        hud.text(screen, f"SUB-ACTO {self.sub_act.value}", (C.WINDOW_WIDTH // 2, 262), "m", C.MAGENTA, center=True)
        lines = ([self.reason] if self.reason else []) + self.stats
        for i, ln in enumerate(lines):
            hud.text(screen, ln, (C.WINDOW_WIDTH // 2, 320 + i * 28), "m", C.WHITE, center=True)
        note = (f"  (presupuesto de rescate: {C.RESCUE_METAL} metal)" if self.sub_act in (SubAct.S2_1, SubAct.S2_2)
                else "  (reaparecerás al inicio con tus suministros)")
        hud.text(screen, "[R] Reintentar sub-acto" + note, (C.WINDOW_WIDTH // 2, 520), "l", C.YELLOW, center=True)
        hud.text(screen, "[ENTER/ESC] Menú principal", (C.WINDOW_WIDTH // 2, 570), "m", C.DARK_GRAY, center=True)


def victory_texts(res):
    """(título, subtítulo, color) de la pantalla de victoria según el chasis de AURA (6/6 o incompleto)."""
    sc = scenario_of(res)
    parts = f"{res.chassis_installed}/{C.CHASSIS_TOTAL_PARTS}"
    if sc.classic:
        fell = "La Fundición Renegada cayó"
    elif sc.has_foundry:
        fell = f"{sc.name}: bases y Fundición arrasadas"
    else:
        fell = f"{sc.name} ({sc.difficulty.upper()}): todas las bases enemigas cayeron"
    if res.chassis_installed >= C.CHASSIS_TOTAL_PARTS:
        return ("CHASIS DE AURA COMPLETADO. AURA ESTÁ LIBRE.",
                f"{fell} y AURA camina de nuevo con el Robot Renegado. Partes de AURA: {parts}", C.GREEN)
    return ("CHASIS INCOMPLETO. AURA SIGUE SIN CUERPO, SOLO EN TU TRAJE.",
            f"{fell}, pero solo se instalaron {parts} componentes del chasis.", C.ORANGE)


class VictoryState(State):
    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                if scenario_of(self.game.resources).classic:
                    self.game.machine.transition(GameState.MENU)
                else:                                              # mapas de campaña: elegir el siguiente
                    self.game.machine.transition(GameState.CAMPAIGN_MENU)
            elif event.key == pygame.K_ESCAPE:                   # como en el reintento: al menú, no cierra el juego
                if not scenario_of(self.game.resources).classic:
                    self.game.autosave("ACT_2_BASE")                  # el mapa ganado queda guardado: se reanuda en el Terminal
                self.game.machine.transition(GameState.MENU)

    def draw(self, screen):
        hud, res = self.game.hud, self.game.resources
        classic = scenario_of(res).classic
        screen.fill(C.BG_COLOR)
        title, line, color = victory_texts(res)
        hud.text(screen, "¡VICTORIA!", (C.WINDOW_WIDTH // 2, 120), "xl", C.CYAN, center=True)
        hud.text(screen, title, (C.WINDOW_WIDTH // 2, 190), "l", color, center=True)
        hud.text(screen, clip(line, 130), (C.WINDOW_WIDTH // 2, 232), "s", C.MAGENTA, center=True)
        result = self.game.campaign_run.last_result_message if not classic else ""
        if result:                                                             # premio del mapa (solo el primer viaje)
            hud.text(screen, result, (C.WINDOW_WIDTH // 2, 256), "m",
                     (0, 255, 150) if result.startswith("Primer") else C.DARK_GRAY, center=True)
        for i, ln in enumerate(self.game.end_stats):                          # columna izquierda: estadísticas
            hud.text(screen, clip(ln, 78), (50, 290 + i * 26), "s", C.WHITE)
        x, y = 790, 290                                                        # columna derecha: rewards y progreso
        hud.text(screen, "REWARDS OBTENIDOS" if not classic else "PROGRESO", (x, y), "m", (0, 255, 150))
        y += 32
        if not classic:
            for rid in res.campaign_rewards or []:
                spec = U.REWARD_DEFINITIONS[rid]
                hud.text(screen, clip("> " + spec["name"], 44), (x, y), "s", (100, 255, 150))
                hud.text(screen, clip(spec["description"], 50), (x + 14, y + 17), "s", (140, 180, 150), shadow=False)
                y += 40
            if not res.campaign_rewards:
                hud.text(screen, "(ninguno nuevo: ya los tenías)", (x, y), "s", C.DARK_GRAY)
                y += 30
        y += 8
        pr = res.reward_tracker.get_progress()
        hud.text(screen, "Progreso general", (x, y), "m", C.WHITE)
        for j, (txt, col) in enumerate(((f"AURA: {res.chassis_found}/{C.CHASSIS_TOTAL_PARTS}", (0, 255, 255)),
                                        (f"Mejoras Operador: {pr['player_upgrades']}", (100, 200, 255)),
                                        (f"Mejoras Drones: {pr['drone_upgrades']}/4", (100, 255, 150)))):
            hud.text(screen, txt, (x + 14, y + 28 + j * 22), "s", col)
        cfg = scenario_of(res).cfg or {}
        for i, (sender, text) in enumerate(cfg.get("victory_lines", ())):      # la historia sigue en el mapa siguiente
            hud.text(screen, clip(f"{sender}: {text}", 120), (C.WINDOW_WIDTH // 2, 574 + i * 24), "s",
                     C.MAGENTA if sender == "FORJA" else C.CYAN, center=True)
        hud.text(screen, "[ENTER] " + ("Menú" if classic else "Siguiente mapa") + "    [ESC] Menú principal",
                 (C.WINDOW_WIDTH // 2, 640), "l", C.YELLOW, center=True)
