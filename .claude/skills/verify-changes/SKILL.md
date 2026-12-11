---
name: verify-changes
description: Verifica los cambios de Robot Renegado antes de dar una tarea por buena. Ejecuta en orden smoke_test.py, src/verify_balance.py y tools/balance_sim.py, aísla los fallos y termina con la sección "Listo para probar en casa". Úsala al acabar cualquier cambio de código, arte o balance.
---

# verify-changes

Ejecuta desde la raíz del repo (`robot_renegado_game/`), en este orden. Cada paso se ejecuta aunque falle el anterior, para ver todos los fallos de una vez.

| # | Comando (rutas reales) | Éxito |
|---|---|---|
| 1 | `python smoke_test.py` | exit 0 y última línea `OK` |
| 2 | `python src/verify_balance.py` | exit 0 y línea `verify_balance: OK` |
| 3 | `python tools/balance_sim.py medium 1 0` | exit 0 y una línea JSON; leer `resultado` |

`verify_balance.py` está en `src/` y `balance_sim.py` en `tools/`, no en la raíz. Compruébalo con `ls` si dudas. `balance_sim.py` pide `<perfil> <alerta> <semilla>` (perfiles `none|small|medium|large`, alerta 1-5) y siempre sale con 0: el éxito se juzga por el JSON, no por el exit code.

## Ejecución y logs
- Un log por paso en el directorio temporal de la sesión (scratchpad), nunca dentro del repo: `LOG=<scratchpad>/verify`.
- Forma de cada paso, con timeout largo (el smoke test tarda varios minutos):
  `PYTHONIOENCODING=utf-8 SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python <script> > "$LOG/<n>.log" 2>&1; echo "exit=$?" >> "$LOG/<n>.log"`
- Registra el exit code de cada paso (`$?`) justo al terminar el comando, antes de cualquier otro.
- Nunca ocultes errores: no uses `| tail` sobre el comando en sí (enmascara el exit code) ni `|| true`. Primero guarda el log completo y después lo resumes.

## Aislar fallos
Si un paso termina con exit ≠ 0 o sin su línea de éxito:
1. `grep -nE "Traceback|AssertionError|Error|FAIL|discrepanc" "$LOG/<n>.log" | head -20`
2. Lee el traceback completo (últimas ~40 líneas) y la línea `== sección ==` del smoke test que lo precede.
3. Informa: paso, exit code, archivo:línea del fallo y mensaje. Nada de logs completos en la respuesta.
4. No corrijas ni relances en bucle: si el fallo parece de tu cambio, arréglalo y repite desde el paso 1; si no, dilo.

## Informe (compacto)
Una tabla `paso · exit · resultado`, más los errores relevantes de arriba. Un paso con el smoke test pasando pero sin `OK` final cuenta como fallido.

## Si los tres pasos salen bien
Termina con esta sección, rellenada para el cambio concreto (no genérica):

```
## Listo para probar en casa
Pull: git pull origin main (solo si ya está subido; compruébalo con git status / git log origin/main)
- [ ] 3-4 comprobaciones manuales específicas del cambio: qué hacer y qué debería verse
- [ ] ...
Balance (balance_sim medium 1 0): resultado=<…> · oleada=<…> · nucleo_min=<…> · perdidas=<…>
```

- Las comprobaciones deben ser observables jugando (ej.: «acércate a la chatarra: debe volar hacia ti con estela»), no «comprueba que funciona».
- Estado de balance: copia los campos del JSON. Si `resultado` ≠ `oleadas superadas`, di cuál es y avisa; no lo presentes como fallo del cambio sin comparar con una ejecución previa del mismo perfil/semilla.
- No subas (`git push`) sin que el usuario lo pida; pregunta al terminar una tarea grande.
