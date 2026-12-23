"""Base Central clásica: el Terminal táctico entre sub-actos (ACT_2_BASE).

Árbol de mejoras de AURA (ramas Ofensiva, Supervivencia y Mando), mejoras de los drones de la Fábrica, tecnología de las
torretas y tablero de incursiones."""
import pygame

import config as C
from src.config import UNITS as U
from src.core.audio_manager import audio
from src.managers.state_machine import GameState, State, SubAct
from src.mechanics import first_tips
from src.ui.fade import FadeTimer, blit_faded, layer
from src.ui.text_fit import clip, fit_px, wrap_px
from src.ui.tooltips import node_card


TREE_COLUMNS = {"offensive": (640, "OFENSIVA"), "survival": (854, "SUPERVIVENCIA"), "command": (1068, "MANDO")}
TREE_COLORS = {"offensive": C.MAGENTA, "survival": C.CYAN, "command": (255, 190, 90)}
NODE_W, NODE_H, NODE_STEP, NODE_TOP = 204, 52, 54, 244     # 3 ramas; la más larga (Supervivencia) tiene 6 filas
TREE_BOTTOM = NODE_TOP + 5 * NODE_STEP + NODE_H              # 566: debajo, los drones de la Fábrica
OPS_TOP, OPS_STEP, OPS_H = 244, 62, 58          # tablero de incursiones del Terminal: 5 tarjetas de operación
HISTORY_LINES, LINE_STEP = 3, 20                # historial de operaciones bajo el tablero: las 3 últimas entradas
REPORT_LINES, REPORT_STEP = 2, 18               # reporte de la última misión, debajo del historial (columna izquierda)
LEFT_W = 560                                    # ancho de la columna izquierda (x 60-620): el árbol empieza en 640


def tree_layout():
    """Posición de cada nodo del árbol de mejoras: una columna por rama (Ofensiva, Supervivencia y Mando), una fila por
    nodo en el orden de UNITS.UPGRADES_TREE. Las dos últimas filas de cada rama son su final: se elige una de las dos.
    Nodos de 52 px: nombre en una línea y el efecto en dos (el coste, al final del efecto; todo entero en la tarjeta)."""
    rects = {}
    for branch, (x, _) in TREE_COLUMNS.items():
        for i, node in enumerate(U.UPGRADES_TREE[branch]):
            rects[node] = pygame.Rect(x + 8, NODE_TOP + i * NODE_STEP, NODE_W - 8, NODE_H)
    return rects


class InterludeState(State):
    def enter(self):
        self.game.begin_sub_act(SubAct.S2_0)
        self.game.autosave("ACT_2_BASE")                   # autoguardado al entrar a la Base Central tras una misión
        r = self.game.resources
        self.op_rects = {op: pygame.Rect(60, OPS_TOP + i * OPS_STEP, 560, OPS_H) for i, op in enumerate(U.OPS_ORDER)}
        self.proceed_rect = pygame.Rect(60, OPS_TOP + len(U.OPS_ORDER) * OPS_STEP + 2, 560, 38)
        pending = [op for op in U.OPS_ORDER if r.op_unlocked(op) and not r.op_cleared(op)]
        self.selected = U.OPS_ORDER.index(pending[0]) if pending else len(U.OPS_ORDER) - 1   # la siguiente por superar
        self.board_msg = ""
        self.node_rects = tree_layout()
        self.drone_rects = {name: pygame.Rect(640 + i * 153, TREE_BOTTOM + 26, 148, 40)
                            for i, name in enumerate(U.DRONE_UPGRADES)}   # mejoras permanentes de la Fábrica
        self.tech_rects = {key: pygame.Rect(640 + i * 153, 684, 148, 32)
                           for i, key in enumerate(U.TURRET_TECH)}        # especializaciones de torreta (Tech-Tree)
        self.upgrade_msg = ""
        self.tip_fade = None                                   # tarjeta de AURA: dónde están sus piezas y qué es el árbol
        if not first_tips.seen(r, "terminal"):
            first_tips.take(r, "terminal")
            self.show_tip()

    # --- tarjeta de primera vez de AURA ([P] la vuelve a mostrar) ---
    def show_tip(self):
        self.tip_fade = FadeTimer(hold=U.TERMINAL_TIP["hold"])

    @property
    def tip_visible(self):
        return self.tip_fade is not None and self.tip_fade.visible

    def update(self, dt):
        if self.tip_fade is not None:
            self.tip_fade.update(dt)
            if not self.tip_fade.visible:
                self.tip_fade = None

    def _draw_tip(self, screen):
        hud, r, spec = self.game.hud, self.game.resources, U.TERMINAL_TIP
        rows = first_tips.terminal_rows(r)
        w = 780
        tree = [ln for text in spec["tree"] for ln in wrap_px(hud, text, w - 40)]
        h = 70 + 24 * (len(rows) + 1) + 14 + 20 * len(tree) + 34
        surf = layer((w, h))
        surf.fill((6, 14, 18, 250))                            # fondo opaco: lo de detrás no se lee a través
        hud.panel(surf, pygame.Rect(0, 0, w, h), C.CYAN)
        found = f"{min(r.chassis_found, C.CHASSIS_TOTAL_PARTS)}/{C.CHASSIS_TOTAL_PARTS}"
        hud.text(surf, f"{spec['title']} ({found})", (20, 14), "m", C.CYAN)
        y = 52
        for where, what, done in rows:
            hud.text(surf, fit_px(hud, where, 310), (24, y), "s", C.GREEN if done else C.WHITE, shadow=False)
            hud.text(surf, fit_px(hud, what, 290), (340, y), "s", (190, 195, 210), shadow=False)
            hud.text(surf, "RECUPERADA" if done else "FALTA", (w - 124, y), "s", C.GREEN if done else C.ORANGE, shadow=False)
            y += 24
        hud.text(surf, spec["refuge"], (24, y), "s", C.MAGENTA, shadow=False)
        y += 38
        for ln in tree:
            hud.text(surf, ln, (20, y), "s", C.YELLOW, shadow=False)
            y += 20
        hud.text(surf, "Cualquier tecla o clic la cierra · [P] la vuelve a mostrar", (20, h - 26), "s", C.DARK_GRAY,
                 shadow=False)
        blit_faded(screen, surf, (C.WINDOW_WIDTH // 2 - w // 2, 150), self.tip_fade.alpha)

    # --- árbol de mejoras del Operador (persistente entre actos) ---
    def _buy_node(self, node):
        res, spec = self.game.resources, U.OPERATOR_TREE[node]
        state = res.node_state(node)
        if state == "owned":
            self.upgrade_msg = f"{spec['label']}: ya la tienes."
        elif state == "excluded":
            rival = U.OPERATOR_TREE[res.node_rival(node)]["label"]
            self.upgrade_msg = f"Final de rama: ya elegiste {rival} (solo una de las dos)."
        elif state == "locked":
            self.upgrade_msg = f"Bloqueada: requiere {U.OPERATOR_TREE[spec['requires']]['label']}."
        elif res.buy_node(node):
            self.upgrade_msg = f"{spec['label']} comprada (-{spec['cores']} núcleos de plasma)."
        else:
            self.upgrade_msg = f"Faltan núcleos de plasma para {spec['label']} ({spec['cores']})."

    def _buy_drone_upgrade(self, name):
        res, spec = self.game.resources, U.DRONE_UPGRADES[name]
        dt = U.DRONE_TYPES[spec["type"]]
        if name in res.drone_upgrades:
            self.upgrade_msg = f"{dt['name']}: mejora ya instalada."
        elif res.buy_drone_upgrade(name):
            self.upgrade_msg = f"{dt['name']}: {dt['upgrade_description']} (permanente)."
        else:
            self.upgrade_msg = f"Falta aleación militar ({spec['alloy']}) para la mejora del {dt['name']}."

    def _buy_turret_tech(self, key):
        res, spec = self.game.resources, U.TURRET_TECH[key]
        kind = "Torreta Ligera" if spec["turret"] == "tower" else "Balista"
        if key in res.unlocked_tech:
            self.upgrade_msg = f"{spec['label']}: ya desbloqueada."
        elif res.unlock_route(key):
            self.upgrade_msg = f"{spec['label']} desbloqueada para la {kind} (permanente): especialízala con clic der."
        else:
            self.upgrade_msg = f"Falta aleación militar ({spec['alloy']}) para desbloquear {spec['label']}."

    def _draw_turret_tech(self, screen, mouse):
        hud, r = self.game.hud, self.game.resources
        self.text_rects["tech_header"] = [hud.text(
            screen, "ESPECIALIZACIONES DE TORRETA · se desbloquean aquí, se pagan en la base", (640, 664), "s", C.CYAN)]
        for key, rect in self.tech_rects.items():
            spec = U.TURRET_TECH[key]
            owned = key in r.unlocked_tech
            afford = r.alloy >= spec["alloy"]
            border = C.GREEN if owned else (C.YELLOW if afford else C.ORANGE)
            hud.panel(screen, rect, border)
            if rect.collidepoint(mouse) and not owned:
                pygame.draw.rect(screen, border, rect, 3)
            hud.text(screen, spec["label"], (rect.x + 6, rect.y + 7), "s", C.GREEN if owned else C.WHITE, shadow=False)
            if owned:
                hud.text(screen, "LISTA", (rect.right - 48, rect.y + 7), "s", C.GREEN, shadow=False)
            else:
                hud.cost_row(screen, (rect.right - 44, rect.y + 7), alloy=spec["alloy"],
                             afford=(True, True, True, afford))

    def _draw_drone_upgrades(self, screen, mouse):
        hud, r = self.game.hud, self.game.resources
        for name, rect in self.drone_rects.items():
            spec = U.DRONE_UPGRADES[name]
            dt = U.DRONE_TYPES[spec["type"]]
            owned = name in r.drone_upgrades
            afford = r.alloy >= spec["alloy"]
            border = C.GREEN if owned else (C.YELLOW if afford else C.ORANGE)
            hud.panel(screen, rect, border)
            if rect.collidepoint(mouse) and not owned:
                pygame.draw.rect(screen, border, rect, 3)
            hud.text(screen, clip(dt["name"].replace("Dron ", "Dron "), 18), (rect.x + 6, rect.y + 3), "s",
                     C.GREEN if owned else C.WHITE, shadow=False)
            if owned:
                hud.text(screen, clip(dt["upgrade_description"], 18), (rect.x + 6, rect.y + 21), "s", C.GREEN, shadow=False)
            else:
                hud.cost_row(screen, (rect.x + 6, rect.y + 21), alloy=spec["alloy"],
                             afford=(True, True, True, r.alloy >= spec["alloy"]))

    # --- acciones ---
    def launch_op(self, op):
        """Despliega al Operador en la operación `op` del tablero si está desbloqueada (las superadas se pueden repetir)."""
        r = self.game.resources
        i = U.OPS_ORDER.index(op)
        if not r.op_unlocked(op):
            prev = U.INCURSION_OPS[U.OPS_ORDER[i - 1]]
            self.board_msg = f"Bloqueada: supera antes la Op {prev['index']} ({prev['name']})."
            audio.play("error")
            return False
        self.selected = i
        self.game.machine.transition(GameState.INCURSION, op=op)
        return True

    def _proceed(self):
        if self.game.resources.initial_done:
            self.game.machine.transition(GameState.CAMPAIGN_MENU)     # elegir mapa de campaña antes del Acto 2
        else:
            self.board_msg = "Supera antes la Op 1 (Reconocimiento de Perímetro) para proceder al Acto 2."

    def back_to_menu(self):
        """[ESC] Vuelve al menú principal, pero antes guarda el perfil: así no se pierden las mejoras compradas en el
        Terminal desde que se entró (el autoguardado de `enter` es anterior a esas compras). Si el guardado falla, se queda
        aquí y lo avisa en el tablero. Devuelve True si volvió al menú."""
        if self.game.resources.campaign_run.named and self.game.autosave("ACT_2_BASE") is None:
            self.board_msg = "No se pudo guardar la partida: sigues en el Terminal para no perder tus mejoras."
            audio.play("error")
            return False
        self.game.machine.transition(GameState.MENU)
        return True

    def handle_event(self, event):
        if self.tip_visible and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self.tip_fade = None                               # la tarjeta se cierra y se come la pulsación
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
            self.show_tip()
            return
        if event.type == pygame.KEYDOWN:
            digits = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5)
            if event.key == pygame.K_ESCAPE:
                self.back_to_menu()
            elif event.key in digits[:len(U.OPS_ORDER)]:
                self.launch_op(U.OPS_ORDER[digits.index(event.key)])
            elif event.key in (pygame.K_UP, pygame.K_DOWN):
                step = -1 if event.key == pygame.K_UP else 1
                self.selected = (self.selected + step) % len(U.OPS_ORDER)
                self.board_msg = ""
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.launch_op(U.OPS_ORDER[self.selected])
            elif event.key == pygame.K_6:
                self._proceed()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for op, rect in self.op_rects.items():
                if rect.collidepoint(event.pos):
                    self.launch_op(op)
                    return
            if self.proceed_rect.collidepoint(event.pos):
                self._proceed()
                return
            for node, rect in self.node_rects.items():
                if rect.collidepoint(event.pos):
                    self._buy_node(node)
            for name, rect in self.drone_rects.items():
                if rect.collidepoint(event.pos):
                    self._buy_drone_upgrade(name)
            for key, rect in self.tech_rects.items():
                if rect.collidepoint(event.pos):
                    self._buy_turret_tech(key)

    def _draw_board(self, screen, mouse):
        """Tablero de incursiones: una tarjeta por operación (título, dificultad, objetivo y botín estimado) y el paso al
        Acto 2. Verde = superada (repetible), amarillo = disponible, gris = bloqueada; la seleccionada lleva marco grueso."""
        hud, r = self.game.hud, self.game.resources
        for i, (op, rect) in enumerate(self.op_rects.items()):
            spec = U.INCURSION_OPS[op]
            cleared, unlocked = r.op_cleared(op), r.op_unlocked(op)
            color = C.GREEN if cleared else (C.YELLOW if unlocked else C.DARK_GRAY)
            hud.panel(screen, rect, color)
            if i == self.selected or (unlocked and rect.collidepoint(mouse)):
                pygame.draw.rect(screen, color if unlocked else C.ORANGE, rect, 3)
            state = "SUPERADA" if cleared else ("DISPONIBLE" if unlocked else "BLOQUEADA")
            fg = C.WHITE if unlocked else C.DARK_GRAY
            hud.text(screen, f"[{spec['index']}] {spec['name'].upper()}", (rect.x + 10, rect.y + 4), "s", color)
            tag = f"Nivel {r.op_level(op)} · {state}"
            hud.text(screen, tag, (rect.right - 10 - hud._render("s", tag, color).get_width(), rect.y + 4), "s", color)
            hud.text(screen, clip(spec["summary"], 68), (rect.x + 10, rect.y + 22), "s", fg, shadow=False)
            first = "" if cleared else f" · +{spec['first_bonus']} 1ª vez"
            hud.text(screen, clip(spec["loot_text"] + first, 68), (rect.x + 10, rect.y + 39), "s",
                     C.YELLOW if unlocked else C.DARK_GRAY, shadow=False)
        rect, ready = self.proceed_rect, r.initial_done
        hud.panel(screen, rect, C.CYAN if ready else C.DARK_GRAY)
        if ready and rect.collidepoint(mouse):
            pygame.draw.rect(screen, C.CYAN, rect, 3)
        hud.text(screen, "[6] PROCEDER AL ACTO 2 · ELEGIR MAPA" if ready else "[6] ACTO 2: supera antes la Op 1",
                 (rect.x + 10, rect.y + 10), "s", C.CYAN if ready else C.DARK_GRAY)

    def _draw_node(self, screen, node, rect, mouse):
        hud, r = self.game.hud, self.game.resources
        spec, state = U.OPERATOR_TREE[node], r.node_state(node)
        scrap, cores = spec["cost"], spec["cores"]
        border = {"owned": C.GREEN, "available": C.YELLOW if r.can_pay(scrap, cores) else C.ORANGE,
                  "locked": C.DARK_GRAY, "excluded": C.DARK_GRAY}[state]
        hud.panel(screen, rect, border)
        if state == "available" and rect.collidepoint(mouse):
            pygame.draw.rect(screen, border, rect, 3)
        if spec["requires"] is not None:                                     # conector con su prerrequisito
            req = self.node_rects[spec["requires"]]
            x = rect.x - 5
            pygame.draw.line(screen, border, (x, req.centery), (x, rect.centery), 1)
            pygame.draw.line(screen, border, (x, rect.centery), (rect.x, rect.centery), 1)
        fg = C.GREEN if state == "owned" else (C.WHITE if state == "available" else C.DARK_GRAY)
        hud.text(screen, fit_px(hud, spec["label"], rect.w - 12), (rect.x + 6, rect.y + 3), "s", fg)
        if state == "excluded":
            sub, sub_color = f"Elegiste {U.OPERATOR_TREE[r.node_rival(node)]['label']}", C.DARK_GRAY
        elif state == "locked":
            sub, sub_color = f"Requiere {U.OPERATOR_TREE[spec['requires']]['label']}", C.DARK_GRAY
        elif spec.get("choice") and state == "available":
            sub, sub_color = "Elige 1 de 2: " + spec["effect"], (190, 195, 210)
        else:
            sub, sub_color = spec["effect"], C.GREEN if state == "owned" else (190, 195, 210)
        cost_w = {"owned": 30, "excluded": 0}.get(state, 12 + hud._render("s", str(cores), C.WHITE).get_width() + 9)
        lines = wrap_px(hud, sub, rect.w - 12)
        if len(lines) > 1:                                                   # 2.ª línea: lo que quepa junto al coste
            lines = [lines[0], fit_px(hud, " ".join(lines[1:]), rect.w - 12 - cost_w)]
        for i, line in enumerate(lines[:2]):
            hud.text(screen, line, (rect.x + 6, rect.y + 19 + i * 16), "s", sub_color, shadow=False)
        if state == "owned":                                                 # abajo a la derecha: OK o el coste
            hud.text(screen, "OK", (rect.right - 24, rect.y + 35), "s", C.GREEN, shadow=False)
        elif cost_w:
            hud.cost_row(screen, (rect.right - cost_w, rect.y + 35), scrap, cores, 0,
                         (r.can_afford(scrap), r.cores >= cores, True))

    def draw(self, screen):
        hud, r = self.game.hud, self.game.resources
        self.text_rects = {}          # rectángulo de cada texto de la columna de mensajes (para comprobar que no se pisan)
        screen.fill((4, 10, 12))
        for y in range(0, C.WINDOW_HEIGHT, 4):
            pygame.draw.line(screen, (6, 16, 18), (0, y), (C.WINDOW_WIDTH, y))
        hud.text(screen, "TERMINAL TÁCTICO // BASE CENTRAL", (60, 22), "l", C.CYAN)
        hud.text(screen, U.lore_title("AURA"), (62, 64), "s", (0, 150, 150), shadow=False)     # denominación oficial de AURA
        hud.resources_row(screen, (60, 90), r)
        hud.text(screen, f"Nivel de Alerta: {r.threat_level}  (asedio +{r.threat_bonus_pct}% enemigos)", (60, 120), "m",
                 C.RED if r.threat_bonus_pct else C.DARK_GRAY)
        hud.text(screen, f"Ensamblaje del chasis de AURA: {r.assembly_pct}% ({r.chassis_installed}/{C.CHASSIS_TOTAL_PARTS})", (60, 155), "s", C.WHITE)
        hud.bar(screen, (60, 178, 360, 12), r.assembly_pct / 100, C.CYAN)
        status = []
        if r.aura_linked:
            status.append("AURA: copiloto en el traje")
        if r.vulcano_online:
            status.append("VULCANO: en línea")
        if r.initial_done:
            status.append("BÚNKER: " + ("ensamblado" if r.bunker_built else
                                        "listo para montar" if r.command_module else "sin Módulo de Mando"))
        if status:
            hud.text(screen, " · ".join(status), (60, 205), "s", C.ORANGE)
        hint = self.board_msg or "[1-5] desplegar · ↑/↓ + ENTER · repetibles · ESC guarda y sale"
        hud.text(screen, fit_px(hud, hint, 560), (60, 222), "s", C.ORANGE if self.board_msg else C.YELLOW)   # sin pisar el árbol

        mouse = pygame.mouse.get_pos()
        self._draw_board(screen, mouse)

        hud.progress_bar.draw(hud, screen, (640, 166), r)
        hud.text(screen, "ÁRBOL · Operador: incursiones · Mando: mapas", (640, 190), "m", C.CYAN)
        hud.text(screen, "DRONES DE LA FÁBRICA · mejoras permanentes", (640, TREE_BOTTOM + 8), "s", C.CYAN)
        for branch, (x, title) in TREE_COLUMNS.items():
            hud.text(screen, title, (x + 8, 222), "s", TREE_COLORS[branch])
        for node, rect in self.node_rects.items():
            self._draw_node(screen, node, rect, mouse)
        self._draw_drone_upgrades(screen, mouse)
        self._draw_turret_tech(screen, mouse)
        if self.upgrade_msg:
            self.text_rects["upgrade_msg"] = [hud.text(screen, clip(self.upgrade_msg, 70), (640, 640), "s", C.MAGENTA)]
        elif not r.owns("gatillo_automatico"):
            self.text_rects["upgrade_msg"] = [hud.text(screen, "Mejora: Gatillo Automático para fuego continuo",
                                                       (640, 640), "s", C.CYAN)]
        hist_y = self.proceed_rect.bottom + 8
        hist = [hud.text(screen, "HISTORIAL DE OPERACIONES", (60, hist_y), "s", C.CYAN)]
        for i, entry in enumerate(r.history[-HISTORY_LINES:] or ["(sin registros)"]):    # las 3 últimas
            hist.append(hud.text(screen, fit_px(hud, "> " + entry, LEFT_W), (60, hist_y + LINE_STEP * (i + 1)), "s",
                                 C.WHITE))
        self.text_rects["history"] = hist
        # reporte de la última misión: bajo el historial, en la columna izquierda (a la derecha pisaba el mensaje de
        # compra, el título de las especializaciones y sus botones). Cabe entero en 720: 602 + 20 * 4 = 682, +18 = 700.
        # Historial y reporte se recortan al ancho de la columna para no invadir los botones de la derecha.
        report_y = hist_y + LINE_STEP * (HISTORY_LINES + 1)
        self.text_rects["report"] = [hud.text(screen, fit_px(hud, line, LEFT_W), (60, report_y + i * REPORT_STEP), "s", C.MAGENTA)
                                     for i, line in enumerate(self.game.report[:REPORT_LINES])]
        # tooltip de la mejora bajo el ratón (0,5 s de retardo)
        tt = self.game.tooltips
        hovered = next((n for n, rc in self.node_rects.items() if rc.collidepoint(mouse)), None)
        if hovered is None:
            tt.clear()
        elif tt.hover(("node", hovered)):
            hud.draw_card(screen, mouse, node_card(hovered, r))
        if self.tip_visible:
            self._draw_tip(screen)
