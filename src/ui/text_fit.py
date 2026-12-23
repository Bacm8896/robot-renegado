"""Ajuste de texto a un ancho: recortar con «…» o partir en líneas (Terminal, Acto 2 y pantallas finales)."""
import config as C


def fit_px(hud, text, width, size="s"):
    """`text` recortado con «…» para que quepa en `width` píxeles con la fuente `size` del HUD."""
    if hud._render(size, text, C.WHITE).get_width() <= width:
        return text
    while text and hud._render(size, text + "…", C.WHITE).get_width() > width:
        text = text[:-1]
    return text.rstrip() + "…"


def wrap_px(hud, text, width, size="s"):
    """Parte `text` en líneas que caben en `width` píxeles con la fuente `size` del HUD."""
    lines, cur = [], ""
    for word in text.split():
        cand = f"{cur} {word}".strip()
        if cur and hud._render(size, cand, C.WHITE).get_width() > width:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def clip(text, n):
    """`text` recortado a `n` caracteres con «…» al final."""
    return text if len(text) <= n else text[:n - 1] + "…"
