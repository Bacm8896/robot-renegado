# Robot Renegado

Juego de acción y estrategia en **Python + Pygame** que mezcla *tower defense* activo, RTS táctico y ARPG en un mundo ciberpunk.
Controlas al Operador, recoges chatarra, construyes defensas, produces una flota de drones y resistes oleadas junto a dos aliados de IA (AURA y VULCANO) hasta asaltar la fortaleza enemiga.

> Proyecto personal en desarrollo. El arte es procedural (dibujado por código); los PNG de `assets/images/` (Operador, enemigos y retratos de AURA, VULCANO y el Operador) sustituyen al dibujo, y si faltan el juego dibuja el suyo.

![Menú principal](docs/menu.png)

| Prólogo y diálogos | Base Central (modo comandante) |
|---|---|
| ![Prólogo](docs/prologo.png) | ![Base Central](docs/base-central.png) |

## Características

- **Tres capas de juego:** combate en tiempo real (disparo, golpe y *dash*), construcción por rejilla (pilones, muros y torretas con mejoras y especializaciones) y gestión RTS de la base con selección de unidades.
- **Aliados con IA:** AURA combate y despliega drones; VULCANO construye y asesora según el estado de la partida.
- **Economía:** chatarra, aleaciones y fundición; red eléctrica de pilones que alimenta las defensas.
- **Oleadas y asedio:** reloj de amenaza, bases enemigas, arietes y tanques, incursiones y jefe final.
- **Niebla de guerra, *pathfinding* y guardado de campaña.**
- **Balance basado en datos:** todos los stats viven en un solo módulo (`src/config/UNITS.py`) y se validan automáticamente.

## Calidad y pruebas

El juego se verifica sin abrir ventana:

```
pytest                        # más de 100 pruebas sin ventana en tests/, hasta una partida completa (5 oleadas → asalto → victoria)
python src/verify_balance.py  # comprueba que los stats del diseño, UNITS.py y las clases coinciden
python tools/balance_sim.py   # simulador de balance
```

## Jugar

**Descarga para Windows (sin instalar Python):** [bacm8896.itch.io/robot-renegado](https://bacm8896.itch.io/robot-renegado)

Desde el código:

```
pip install -r requirements.txt
python main.py
```

En Windows, doble clic en `Jugar.bat`.

Atajos de desarrollo para probar sin jugar todo desde el principio (también en Windows, doble clic):

- `Jugar_BaseCentral.bat`: salta el Acto 1 y abre la Base Central, en el Terminal donde eliges qué hacer. Acepta
  `--nivel N` (nivel de incursión), `--inicial-hecha` (incursión inicial ya completada) y `--modulo` (con el Módulo de
  Mando y recursos para ensamblar el Búnker).
- `Jugar_Asedio.bat`: abre directamente la Guerra de Asedio (modo Comandante, mapa de 3000 x 2000).

Los dos usan `tools/start_base_central.py`, que también se puede lanzar con `python`.

Los controles cambian según el modo de juego. En todas las pantallas:

| Acción | Control |
|---|---|
| Silenciar o devolver el sonido (efectos y música) | M (no actúa mientras escribes tu nombre) |
| Pantalla completa o ventana | F11 |
| Volver al menú principal | Esc en el Terminal (guarda antes), en la victoria y en el reintento |

**Acto 1 · pilotas el Operador**

| Acción | Control |
|---|---|
| Mover | WASD |
| Disparar / golpe | Clic izquierdo / clic derecho |
| Dash | Shift |
| Interactuar | E |
| Modo construcción (desde el 1.5) | Espacio, luego 1 pilón · 2 muro · 3 torreta |
| Mejorar o vender | Clic derecho sobre la estructura |
| Reparar | R + clic |

**Acto 2 · modo Comandante (mapas de campaña y asedio)**

| Acción | Control |
|---|---|
| Mover la cámara | WASD o flechas · arrastrar con clic central |
| Pausa táctica | Espacio (se puede construir y dar órdenes en pausa) |
| Construir | 1-8 elige el edificio, clic izquierdo lo coloca · Esc o Q cancela |
| Fabricar drones | F1 explorador · F2 asalto · F3 bombardero · F4 soldado |
| Seleccionar drones | Clic izquierdo o arrastrar una caja |
| Ordenar / menú de estructura | Clic derecho |
| Reparar | R + clic izquierdo |
| Árbol de mejoras | T (T o Esc lo cierra) |
| Saltar la preparación o el respiro entre oleadas | N (el respiro solo en los mapas de campaña) |
| Elegir premio al destruir una base | 1-3 o clic en la tarjeta |

**Base Central · perspectiva de VULCANO**

| Acción | Control |
|---|---|
| Desplegar a la siguiente misión | Espacio |
| Construir | 1-8 elige el edificio, clic izquierdo lo coloca |
| Mejorar muro bajo el cursor | E |
| Reparar todo | F |
| Instalar componente de AURA | C |
| Cancelar una obra en cola | Clic derecho sobre ella |
| Vender directamente | X + clic derecho |
| Ver de nuevo el informe y la ayuda | H |

## Estructura

```
main.py                 punto de entrada y registro de estados
config.py               constantes globales
src/
  config/UNITS.py       fuente única de stats y balance
  core/                 assets y audio
  entities/             jugador, aliados, enemigos, edificios, drones, proyectiles
  mechanics/            combate, oleadas, construcción, pathing, niebla, guardado
  map/                  mapa y niveles
  scenes/               menús, actos, base central, asedio
  ui/                   HUD, diálogos y arte procedural
tools/                  simulador de balance
tests/                  pruebas sin ventana (pytest), una por subsistema
smoke_test.py           lanza las mismas pruebas (comando de siempre)
```

~35 000 líneas de Python (unas 25 000 del juego y 10 000 de pruebas).

## ¿Lo jugaste? ¡Cuéntame!

Busco opiniones de jugadores: qué te divirtió, qué te aburrió y qué le añadirías.
Abre un [*issue*](../../issues/new/choose) (🐞 algo falla o 💡 idea o mejora); no hace falta saber programar.
Si quieres programar algo, mira la [guía para contribuir](CONTRIBUTING.md).

## Licencia

[GPL-3.0](LICENSE): puedes jugarlo, estudiarlo y modificarlo; si publicas una versión basada en este juego, también debe ser libre y mencionar el original.

## Autor

**Byron Carvajal** · [LinkedIn](https://www.linkedin.com/in/byroncarvajalia) · [GitHub @Bacm8896](https://github.com/Bacm8896)
