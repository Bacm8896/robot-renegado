---
name: visual-style
description: Reglas visuales de Robot Renegado para sprites, suelo, muros y efectos: estética de ruinas postapocalípticas, paleta, sombra de muro de 16 px, superficies convertidas, caché de sprites y transformaciones, y rendimiento objetivo de 60 FPS. Úsala al crear o modificar cualquier arte o render.
---

# visual-style

## Fuentes canónicas (no dupliques valores)
- **`src/config/UNITS.py`**: dimensiones y propiedades ligadas a unidades (`ENTITY_SCALE = 0.83`, `scaled(px)`, hitboxes). Si una medida de unidad cambia, cambia ahí.
- **`config.py`**: constantes globales (`FPS = 60`, ventana 1280×720, `LEVEL_CELL = 40`, colores `CYAN`, `YELLOW`, `RED`, `ORANGE`, `GREEN`, `BLACK`, `WHITE`).
- Estilos de nivel (`floor`, `grid`, `wall`, `edge`, `accent`): `STYLES` en `src/map/levels.py`. Paletas de estructuras: `PALETTES` en `src/ui/structure_art.py`.
- Arte existente a imitar antes de inventar: `src/ui/terrain_art.py`, `structure_art.py`, `entity_art.py`, `src/entities/pickup_art.py`.

## Estética
- Ruinas postapocalípticas industriales: hormigón/acero oscuro desgastado, grietas, manchas de grasa y hollín, escombros, pintura saltada.
- Luz desde arriba-izquierda: bisel claro arriba/izquierda, oscuro abajo/derecha.
- Neón solo como acento y con significado: cian = jugador/aliado, rojo/naranja = Fundición hostil, verde = operativo/OK, amarillo = advertencia.
- Peligro: franjas diagonales amarillo/negro **desgastadas** (`paint_hazard_strip` / `paint_hazard_frame`).
- Estados: rojo → verde para bloqueado → operativo; el brillo (glow) se dibuja aditivo (`BLEND_ADD`), nunca como círculo opaco.
- Continuidad entre sub-actos: mismo sistema de suelo (`finish(..., ruined=True)`), mismos tonos y mismos pernos/biseles.

## Sombra de muro
- **Exactamente 16 px** (`paint_wall_shadows(..., depth=16)`), en el suelo, al pie de cada muro con suelo debajo. No la cambies por ajuste visual.
- Esos 16 px están en **coordenadas del mundo** del juego. Hoy la cámara solo traslada (sin zoom), así que en pantalla miden 16 px; si se añadiera escala de cámara, la sombra se escalaría con ella. Nunca la compenses en el código de dibujo.
- Se pinta una sola vez en el fondo del nivel.

## Superficies y caché
- Dibuja una vez, reutiliza: `functools.lru_cache` (o dict) con clave inmutable (tamaño, paleta, estado, variante, valores cuantizados).
- `convert_alpha()` (o `convert()` si es opaca) tras `set_mode`, y solo si hay display (`pygame.display.get_surface()`), como en `asset_manager.py`; los tests corren sin ventana.
- Separa capa **estática** (cacheada, es `image` y la máscara) de capa **dinámica** (por fotograma: glow, chispas, humo).
- No mutes una superficie cacheada (`fill`, `set_alpha`, `blit` encima): trabaja sobre `.copy()`, como hacen los `render_*`.
- Prohibido crear `Surface` nuevas o redibujar por fotograma lo que no cambia; precalcula variantes (parpadeo, pulso, destello) como frames cacheados.

## Transformaciones (rotar / escalar) sin congelarlas
- Cachea `rotate` / `scale` / `rotozoom` con clave **cuantizada** (rotación en pasos, `ROT_STEP = 6°` en `structure_art.py`; escala en pasos fijos) y acota el caché con `maxsize` si la clave es continua.
- La clave **incluye siempre** ángulo y escala. Cada fotograma calcula la clave y reconstruye solo cuando cambia respecto a la anterior: si la rotación o la escala cambian, la imagen debe actualizarse ese mismo fotograma.
- Nada de «transformar una vez y no volver a mirar»; tampoco cachear por identidad del objeto sin la clave de transformación.
- Tras rotar, recoloca `rect` con el mismo centro (`rect = image.get_rect(center=pos)`): hitboxes y `pos` no cambian por el arte.

## Rendimiento (60 FPS = 16,7 ms por fotograma)
- Un recogible/estructura debe costar ~un blit por fotograma más sus efectos cacheados.
- Mide en vacío (`SDL_VIDEODRIVER=dummy`): ≥300 fotogramas con `time.perf_counter()`, con la carga realista (p. ej. 100 recogibles) y todos los estados del efecto. Reporta ms/fotograma; el arte nuevo debe quedar muy por debajo del presupuesto (referencia actual: 100 recogibles ≈ 0,8 ms).
- El RNG de efectos visuales usa una instancia propia (`random.Random()`), para no alterar la secuencia aleatoria del juego ni de los tests.
- Tras cambiar arte, corre la skill `verify-changes`.
