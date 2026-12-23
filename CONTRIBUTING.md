# Cómo ayudar a Robot Renegado

¡Gracias por pasarte! El juego está en desarrollo y lo que más ayuda ahora es **que lo juegues y cuentes qué te pareció**.

## 🎮 Jugaste y quieres opinar

No hace falta saber programar. Abre un [*issue*](../../issues/new/choose) y elige:

- **🐞 Algo falla:** un error, un cierre inesperado o algo que no hace lo que debería.
- **💡 Idea o mejora:** algo que le añadirías, cambiarías o quitarías: armas, enemigos, niveles, controles, dificultad, historia…

Cuanto más concreto, mejor: en qué parte del juego estabas, qué esperabas y qué pasó. Una captura o un video corto ayudan muchísimo.

## 💻 Quieres programar algo

1. Haz un *fork* del repositorio y crea una rama para tu cambio.
2. Instala las dependencias: `pip install -r requirements.txt -r requirements-dev.txt` (la segunda trae pytest).
3. Antes de enviar, comprueba que todo sigue en verde:
   ```
   pytest                        # todas las pruebas de tests/ en verde (passed)
   python src/verify_balance.py  # debe decir OK
   ```
   `python smoke_test.py` lanza las mismas pruebas y termina en OK. Para una sola parte: `pytest tests/test_ui.py`.
   Cada prueba empieza con el mismo azar (`RR_TEST_SEED`, 4 por defecto): unas pocas dependen de él.
4. Abre un *pull request* explicando qué cambia y por qué.

Para cambios grandes (mecánicas nuevas, reestructurar código) abre antes un *issue* para comentarlo.

### Ejecutable para Windows (PyInstaller)

Desde la carpeta del proyecto, en Windows:

```
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name RobotRenegado --add-data "assets;assets" main.py
```

El juego queda en `dist\RobotRenegado.exe` (las carpetas `build/` y `dist/` y el `.spec` no se suben al repositorio).
Las rutas las resuelve `src/core/paths.py`:

- `assets/` se lee de dentro del ejecutable (`sys._MEIPASS`).
- Los perfiles se guardan en `%APPDATA%\RobotRenegado\saves`. Si junto al `.exe` hay una carpeta `saves`, se usa esa
  (modo portátil, por ejemplo en un USB).
- La variable `RR_SAVE_DIR` manda sobre todo lo anterior, también en el ejecutable.

`ruff check .` revisa errores reales (reglas F y B, configuradas en `pyproject.toml`); el CI también lo corre.

**Reglas del código:**
- Los stats y el balance viven solo en `src/config/UNITS.py`: no pongas números sueltos en las clases.
- Los efectos de la partida en curso (premios, piezas de AURA, rama de Mando) viven en `world.mods` (`src/mechanics/modifiers.py`): no los guardes en atributos de clase ni en variables de módulo.
- El arte se dibuja por código; los PNG en `assets/` son opcionales y deben funcionar si faltan.

## Licencia

Al contribuir aceptas que tu aporte se publique bajo la licencia [GPL-3.0](LICENSE) del proyecto.
