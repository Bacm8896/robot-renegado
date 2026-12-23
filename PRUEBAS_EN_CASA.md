# Guía de pruebas en casa

Qué hay hoy en el juego y qué mirar al probarlo. Las cifras salen de `src/config/UNITS.py`; si algo de aquí no coincide
con el juego, manda el código. Las notas de entregas anteriores están en [docs/historial-pruebas.md](docs/historial-pruebas.md).

## Preparar
1. `git pull origin main` y `pip install -r requirements.txt -r requirements-dev.txt`.
2. `python main.py` (o `Jugar.bat`).
3. Antes de tocar nada: `python src/verify_balance.py` (debe decir OK) y `pytest` (todas en verde; `python smoke_test.py`
   hace lo mismo y termina en `OK`).

## Recorrido de la campaña
- **Acto 1** (pilotas al Operador): 1.1 La Frecuencia Fantasma · 1.2 Infiltración en el Almacén 4 · 1.3 Las Vías
  Muertas · 1.4 La Subestación · 1.5 El Tránsito de la Plaza · 1.6 El Búnker Olvidado y VULCANO. Desde el 1.5 se construye
  con ESPACIO y luego 1 pilón · 2 muro · 3 torreta.
- **Terminal Táctico** (Base Central entre misiones): `[1-5]` lanza una operación del tablero de incursiones,
  `[6]` pasa al Acto 2 (exige superar la Op 1). Aquí se compran el árbol de mejoras, las mejoras de los drones y las
  especializaciones de torreta.
- **Acto 2** (modo Comandante): 5 mapas de campaña con desbloqueo en orden: Infiltración Inicial (fácil, 1 base),
  Empuje Defensivo (media, 2 bases), La Forja Exterior (difícil, 3 bases y la Fundición), Convergencia (EXTREMO, 4 bases) y
  El Nexo (EXTREMO, 5 bases y la Fundición). Al final de la lista está el Acto 2 clásico.

## Construcción (teclas 1-8 en el Acto 2 y la Base Central)
| Tecla | Estructura | Costo | Energía | Se desbloquea |
|---|---|---|---|---|
| 1 | Muro de Acero | ⚙30 | 0 | desde el inicio |
| 2 | Torreta Ligera | ⚙45 | 5 | desde el inicio |
| 3 | Balista (Torreta Pesada) | ⚙100 | 12 | al ganar el mapa 1 |
| 4 | Pilón Repetidor | ⚙30 | 1 de mantenimiento, aporta +5 | desde el inicio |
| 5 | Extractor (sobre un depósito) | ⚙60 | 8 | incursión nivel 3 |
| 6 | Foco Vigía | ⚙50 | 3 | al ganar el mapa 2 |
| 7 | Fábrica de Drones | ⚙220 | 3 | al superar la incursión inicial |
| 8 | Compuerta Blindada | ⚙45 | 1 | al ganar el mapa 3 |

- **Energía**: el Centro de Control da 50 y cada pilón energizado +5. Sin energía libre no se construye; si falta, las
  estructuras más nuevas se apagan primero.
- **Muro**: nivel 2 Reforzado (⚙30, 900 HP) y nivel 3 Electrificado (⚙60, 2 de energía, 1400 HP, contraataca). Clic
  derecho sobre el muro, o E con el cursor encima.
- **Vender** devuelve el 70% de lo invertido.

## Especializaciones de torreta (clic derecho; una ruta por torreta)
Se desbloquean en el Terminal con 2 de aleación cada una y se pagan en la base.

| Torreta | Ruta A | Ruta B |
|---|---|---|
| Ligera | Minigun (⚙60) | Lanzallamas (⚙60, +3 de energía: 8 en total) |
| Balista | Perforante (⚙90) | Tesla (⚙110, +15 de energía: 27 en total) |

Con la **Red Eficiente** las torretas gastan un 20% menos (Ligera 4, Balista 10, Tesla 22) y el menú de rutas pide la
energía de más que se gastará de verdad (Tesla +12 en vez de +15).

## Árbol de mejoras (Terminal Táctico, pagado con núcleos de plasma)
Tres ramas; cada nodo exige el anterior de su rama y las dos últimas filas de cada rama son un final a elegir (solo una).
- **Ofensiva**: Gatillo Automático (1) → Calibre Perforante I (3) → Sobrecarga Balística (5) → Cargador de Tambor (6)
  o Culata Reforzada (6).
- **Supervivencia**: Impulso Doble (1) → Blindaje de Titanio (3) → Celda Vital I (4) → Celda Vital II (6) →
  Nanorreparadores (7) o Servomotores (7).
- **Mando** (solo en modo Comandante): Línea de Montaje (1) → Reciclaje de Campo (3) → Red Eficiente (5) → Hangar
  Ampliado (7) o Artillería Pesada (7).

Las partidas guardadas con el árbol anterior se convierten solas: el Disparador Automático pasa a Gatillo Automático y
los nodos que ya no existen devuelven sus núcleos al pulsar Continuar (aviso en el Terminal, una sola vez).

## Drones (Fábrica de Drones)
F1 Explorador (⚙25) · F2 Asalto (⚙40) · F3 Bombardero (⚙75) · F4 Soldado (⚙50). Cada Fábrica operativa sostiene 8
drones (10 con Hangar Ampliado). Las mejoras permanentes de cada tipo se compran en el Terminal con 2 de aleación.

## Qué mirar al jugar
- [ ] Terminal Táctico tras una incursión: el reporte de la misión aparece bajo el historial y no pisa nada.
- [ ] Con Red Eficiente, la Tesla se puede elegir con 12 de energía libre (antes pedía 15).
- [ ] Al Continuar una partida antigua: aviso del reembolso de núcleos, y que no se repite al volver a entrar.
- [ ] Mapas 4 y 5: ¿la dificultad EXTREMO se siente justa?
