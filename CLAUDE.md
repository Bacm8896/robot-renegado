# Robot Renegado

Juego en Pygame (repo PÚBLICO `Bacm8896/robot-renegado`, licencia GPL-3.0, rama `main`). El usuario escribe en español y pega especificaciones largas (Biblia del Juego, fases).

## Flujo de trabajo
- Se programa en el trabajo y se prueba jugando en casa tras `git pull`. No se puede probar visualmente mientras se programa, así que toda tarea se verifica antes de darla por buena con este pipeline manual, en este orden (no usar la skill `verify-changes` por defecto):
  1. `python -m pyflakes smoke_test.py main.py config.py src tools`: análisis estático y errores de sintaxis (exit 0).
  2. `python src/verify_balance.py`: consistencia de stats frente a `src/config/UNITS.py` (OK).
  3. `python smoke_test.py`: ejecución sin GUI, arranque sin excepciones (OK).
- Arte y render: sigue la skill `visual-style`.

## Estilo de respuesta
- Cortas y directas: conclusión primero, pocas líneas, sin repetir lo ya dicho. Detalle solo si se pide.

## Estructura
- `main.py`, `config.py` (constantes globales), `smoke_test.py` en la raíz.
- `src/`: `config/UNITS.py`, `core/`, `entities/`, `managers/`, `map/`, `mechanics/`, `scenes/`, `ui/`, `verify_balance.py`.
- `tools/balance_sim.py`: simulador de balance.

## Reglas
- Repo público y único (el privado se eliminó): `CLAUDE.md`, `.claude/` y `PRUEBAS_EN_CASA.md` también se versionan. Nada de datos personales (rutas con el usuario del PC, correos) en archivos versionados.
- Los stats viven en `src/config/UNITS.py` (fuente única). Lo que la Biblia no fija se marca `(derivado)`.
- git no está en el PATH: usar `$env:LOCALAPPDATA\Programs\Git\cmd\git.exe`.
- NUNCA `git commit` por cuenta propia: esperar siempre confirmación explícita.
- El mensaje del commit es EXACTAMENTE el texto que da el usuario: sin prefijos, tildes alteradas, parafraseos ni emojis. Sin línea `Co-Authored-By` ni ninguna otra atribución a IA.
- Solo `git push origin main` cuando el usuario lo pide; preguntar al terminar una tarea grande.
- Parchear archivos con scripts Python (UTF-8, LF). Evitar rutas PowerShell con acentos y `Set-Content`: corrompe las tildes.
- Si el usuario dice que algo "no funciona" en casa, comprobar primero con `git status` / `git log origin/main` si el cambio ya estaba subido.
