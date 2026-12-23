# Historial de pruebas en casa (versiones anteriores)

> **Archivo histórico.** Son las notas de prueba de cada entrega tal como se escribieron. Mucho ya cambió (no hay
> Generador, Extractor de Plasma ni escuadrón Viper/Magneto/Aegis; el árbol tiene 3 ramas; teclas y precios son
> otros). La guía al día es [PRUEBAS_EN_CASA.md](../PRUEBAS_EN_CASA.md).

## Preparar
1. `git pull origin main` y `pip install -r requirements.txt`.
2. `python main.py` (o `Jugar.bat`).
3. Antes de tocar nada: `python src/verify_balance.py` (debe decir OK) y `pytest` (todas en verde; `python smoke_test.py` hace lo mismo y termina en `OK`).

> El juego ya no es «poner torretas»: es **diseñar una estrategia energética bajo presión**. Cada estructura gasta o aporta energía y la red se ve en pantalla.

## Barra superior
`⚙ Chatarra | 🔷 Núcleos | ⚡ Energía usada/capacidad | Oleada N/5 | ❤ Vida | Munición` (los iconos están dibujados).
Se eliminó la flecha flotante del radar; queda el minimapa con la baliza cian parpadeante del objetivo.

## Catálogo (teclas 1-8, o clic en el panel de abajo)
| Tecla | Estructura | Costo | Energía | Notas |
|---|---|---|---|---|
| 1 | Muro | ⚙15 | 0 (2 si se electrifica) | 400 HP; mejorable |
| 2 | Torreta Ligera (Twin-Autocannon) | ⚙45 | 5 | rutas: Minigun / Lanzallamas |
| 3 | Torreta Pesada (Balista) | ⚙80 🔷1 | 12 | rutas: Perforante / Tesla |
| 4 | Pilón | ⚙30 | mantenimiento 1, aporta +5 | nodo de la red |
| 5 | Generador | ⚙60 | 0, aporta +10 | |
| 6 | Extractor de chatarra | ⚙60 | 8 | sobre un depósito |
| 7 | **Extractor de Plasma** | ⚙100 🔷2 | 8 | +1 núcleo cada 30 s con energía; 250 HP |
| 8 | Foco Vigía | ⚙50 🔷1 | 3 | radar: +30 px de alcance |

Eliminados: **Baluarte**, **Tesla** y **Lanzallamas** como edificios (ya no se puede subir a un baluarte; la Tesla y el Lanzallamas son rutas B).

## Especializaciones (clic derecho sobre la torreta; una sola por torreta)
| Torreta | Ruta A | Ruta B |
|---|---|---|
| Ligera | MINIGUN: cadencia 0,20 s, daño 10 (⚙60 🔷1) | LANZALLAMAS: cono continuo 50 dmg/s, alcance 120 (⚙60 🔷1, +3 ⚡ → 8) |
| Pesada | PERFORANTE: daño 200, atraviesa 4 (⚙80 🔷2) | TESLA: arco de 4 saltos, 45 dmg, aturde -40 % 0,3 s, alcance 160 (⚙100 🔷2, +15 ⚡ → 27) |

## Mejoras del muro (clic derecho → menú, o **E** con el cursor sobre el muro)
- **Nivel 2 REFORZADO**: ⚙30, 900 HP, -30 % al impacto del Ariete.
- **Nivel 3 ELECTRIFICADO**: ⚙50 🔷1, gasta 2 ⚡, 1400 HP, 20 de daño eléctrico a Scouts y Soldados que lo golpean cuerpo a cuerpo (chispas amarillas). Si pierde la energía o está fuera de la red, deja de contraatacar.
- Cada nivel tiene un aspecto distinto. Vender / desmantelar devuelve el 70 % de **todo** lo invertido.

## Energía y red
- Capacidad = Centro de Control 50 + generadores 10 + pilones energizados 5. Consumo = torretas, extractores, focos, muros electrificados y 1 de mantenimiento por pilón.
- Sin energía libre **no se construye** (mensaje rojo central, no se cobra nada). El Pilón nunca se bloquea (suma +4 netos).
- Si cae un pilón o generador, todo lo que dependía de él se apaga en cascada. Las más nuevas se apagan primero.
- Estructura sin energía: **batería roja vacía** parpadeante (y chispas al apagarse). Con energía: **LED cian** parpadeante.
- Al elegir una estructura para construir: círculos cian translúcidos = zona energizada y líneas blancas/amarillas entre nodos; el fantasma es **verde** (construible y con energía), **ámbar** (construible pero quedará apagada, fuera de la red) o **rojo** (no se puede). Junto al fantasma verás el estado futuro «usada → nueva/capacidad».

## Cámara táctica (ESPACIO)
Congela al Operador y desacopla la cámara: **WASD**, cursor en el **borde de la pantalla** o **clic central arrastrado** para mover. En pausa se ven los radios de cobertura, las líneas de energía y el alcance de la torreta bajo el cursor. Al reanudar la cámara vuelve suave al Operador. (Sin zoom con la rueda: es opcional en la Biblia y no se implementó.)

## Resto de controles
| Acción | Control |
|---|---|
| Mover / dash | WASD / **SHIFT** |
| Disparar | Clic izquierdo, semiautomático |
| Construir | Elegir con 1-8 o clic en el panel, clic izquierdo en el mapa |
| Torreta → rutas · Muro → mejorar / desmantelar | Clic derecho (también teclas 1-3 del menú) |
| Escudo Aegis | Clic derecho en el aire |
| Recoger chatarra / núcleos / munición, o mejorar el muro bajo el cursor | E |
| Reparar | R + clic izquierdo |
| Sin munición | Clic izquierdo = golpe cuerpo a cuerpo |

## Otros cambios
- El **Carroñero Hostil** ahora también roba **núcleos de plasma** del suelo (si lo abates suelta lo que lleva; si escapa los pierdes).
- Árbol del Operador, munición, enemigos y tooltips sin cambios respecto a la 3.0. Los tooltips de las dos torretas añaden «RUTAS: Clic Der para especializar».

## Qué mirar (no pude comprobarlo viendo el juego)
- [ ] Barra superior legible y sin solaparse con el resto del HUD (se desplazó 30 px hacia abajo).
- [ ] Panel de 8 estructuras sin desbordar; tooltips (0,5 s).
- [ ] Verde/ámbar/rojo del fantasma y los círculos cian: ¿se entiende la red?
- [ ] Batería roja y LED cian visibles pero no ruidosos.
- [ ] Cámara táctica cómoda (velocidad, bordes) y regreso suave.
- [ ] Muros: ¿se distinguen los 3 niveles? ¿el Electrificado castiga lo suficiente a los Scouts?
- [ ] Balance de energía: ¿60 de capacidad inicial con generadores alcanza para una Tesla (27)?
- [ ] Extractor de Plasma: ¿+1 cada 30 s es una buena apuesta frente a defenderlo?

## Decisiones de diseño (revísalas)
- **Tesla y Lanzallamas** pasan a ser la **ruta B** de la Pesada y de la Ligera (el edificio base sigue siendo la Balista / el Twin); se construyen como tales y se especializan después. Los guardados antiguos con Baluarte/Tesla/Lanzallamas simplemente ignoran esas piezas.
- **Lanzallamas**: la Biblia dice «cadencia 1.0»; mantengo el daño **continuo** (50 por segundo, tick de 0,1 s) como en la versión 3.0. Consumo: 5 (Twin) + 3 = 8, el mismo que tenía.
- **Pilón**: no se bloquea por energía (aporta 5 y cuesta 1). **Generador** sin consumo.
- **Extractor de chatarra** gasta 8 ⚡ (la Biblia lista «extractor 8»); el de Plasma también 8.
- **Extractor de Plasma**: «zona peligrosa de captura» se traduce en que es una estructura de 250 HP que hay que defender (sin depósito especial); se construye en cualquier celda dentro de la red.
- **Nivel 3 del muro** necesita estar en la red: si no, no contraataca y muestra la batería vacía.
- **Zoom con la rueda**: no implementado (opcional).
- **Carroñero**: los núcleos que suelta un Ariete/Tanque también lo atraen (misma probabilidad que la chatarra).
- Los valores que la Biblia no fija están marcados `(derivado)` en `UNITS.py`.

## Balance Prioridad 1 (qué probar en movimiento)
- **Muro**: cuesta ⚙30 (antes 15); venderlo devuelve 21. Reconstruir sigue siendo algo más barato por HP (0,075) que reparar con VULCANO (0,095).
- **Minigun** perfora 4 de armadura (Soldados ~45 DPS, Tanques ~27). **Lanzallamas** ignora la armadura (~44 DPS a todo).
- **Balista / Perforante** apuntan: Tanque → Ariete de flanco/espalda → Soldado → resto. Un Ariete que solo enseña el frente es la última opción y, si es lo único en rango, la Balista **no dispara** (guarda el tiro).
- **Corrección de un error previo**: la bala de la Balista base golpeaba dos veces al mismo enemigo (DPS real 240, el doble del previsto). Ahora 120; la Perforante (150) por fin rinde más contra un objetivo solo.
- **Oleadas**: 12 s de respiro entre oleadas (antes 4). Oleada 5: el Tanque abre la oleada y los 2 Arietes llegan a los 15 s.
- **Pausa táctica en la preparación**: se puede construir, pero a precio completo; el -50% solo vale en tiempo real.

## Prioridad 2 (qué probar en movimiento)
- **Chasis de AURA 3/6** (instalado en la Base Central): escaneo táctico. En las incursiones el radar marca **todos** los depósitos (amarillo), el alijo de plasma (cian) y el extractor de plasma (icono ⚡). Sin él, solo el depósito más cercano y la baliza.
- **Chasis 6/6**: al empezar la primera oleada del Acto 2 (o al entrar al asalto 2.2) AURA sale como dron: 150 HP, pulso EMP cada 5 s de 100 px que aturde Scouts y Soldados (-40% 1,5 s). Cada pulso necesita 2 de energía **libre**; sin ella espera. Si cae, no vuelve en el acto.
- **Victoria**: con 6/6 "CHASIS DE AURA COMPLETADO. AURA ESTÁ LIBRE."; si no, "CHASIS INCOMPLETO. AURA PERMANECE ATRAPADA EN EL BÚNKER."
- **Diálogos**: con menos de 10 de energía libre, AURA y VULCANO comentan (cada 45 s como mucho). Si cae un muro Reforzado o Electrificado, VULCANO se lamenta.
- **1.4**: tras reactivar a VULCANO, la consola de la compuerta dice **INICIAR REPARACIÓN**. Al usarla, VULCANO suelda 25 s quieto (200 HP, barra encima) y llegan rezagados por el oeste: 4 Scouts si ningún muro del búnker está reparado; 6 Scouts + 1 Soldado con 1-2; 8 Scouts + 2 Soldados + Ariete Ligero con los 3. Si VULCANO cae: "VULCANO FUE DESTRUIDO. MISIÓN ABORTADA." y se reintenta el 1.4. Esperar a que VULCANO repare los muros da cobertura pero trae más enemigos.

## Fábrica de Drones (sustituye al escuadrón Viper/Magneto/Aegis)
- **Tecla 9**: Fábrica de Drones (⚙200 🔷2, 600 HP, 2x2 celdas, una por base). Tarda **20 s** en ensamblarse (andamio amarillo) y necesita estar dentro de la red.
- **F1 Explorador** (⚙50): patrulla y revela enemigos en el minimapa (400 px). **F2 Ataque** (⚙80 🔷1): dispara 15 cada 2 s a lo que se acerque a la Fábrica. **F3 Escudo** (⚙100 🔷1): escolta al Operador, -15% de daño dentro de 150 px, escudo de 50; **clic derecho en el aire = burbuja de 3 s** contra proyectiles (recarga 10 s), como el antiguo Aegis. **F4 Recolector** (⚙60): recoge chatarra y munición a 300 px del Operador (con el Módulo Imán: 400 px y 1,5x).
- Cada dron tarda 10 s; cola de 4; máximo **8** contando cola y producción. La Fábrica gasta **3 de energía solo mientras fabrica** (sin energía se detiene). Los drones caídos **no reaparecen**.
- **Mejoras permanentes** (Terminal Táctico, fila bajo el árbol, ⚙120 🔷1 cada una): Explorador +50 velocidad, Ataque +8 daño, Escudo +30, Recolector +50% velocidad de recogida.
- Las torretas se mantienen: la Fábrica complementa la defensa fija.

## Prioridad 3.A: niebla de guerra y bases enemigas con IA
- **Niebla**: el Acto 2 empieza oscuro salvo la zona de la base. Lo que descubren el Operador (300 px), los **Drones Exploradores** (400 px) y lo que construyes queda descubierto para siempre, en la vista principal y en el minimapa. Lo enemigo (bases, Fundición, enemigos) solo se dibuja en zonas descubiertas.
- **Bases enemigas** (mini-bases, aparte de la Fundición): Alerta 1-2 → 1 base easy; Alerta 3 → 2 medium; Alerta 4-5 → 3 hard. Cada una tiene núcleo de 1000 HP, 500 de chatarra, 3 núcleos y **dos depósitos propios**: lo primero que hace es poner extractores en ellos (estilo StarCraft) y vive de esa chatarra.
- **IA**: decide cada 45 s (la primera a los 10 s): construir lo siguiente de su cola (40%), reparar lo más dañado (30%) o esperar. Easy: muros y una torreta ligera; medium: torreta pesada y generador; hard: torretas pesadas, generador y pilón.
- **Contraataque**: si le destruyes un edificio, sube su escalada y envía 2+escalada Scouts (y un Soldado cada 2) contra tu Centro de Control.
- **Destruir una base** (su núcleo) da +100 chatarra y +1 núcleo; sus edificios se desmoronan.
- **Victoria del Acto 2**: Fundición **y** todas las bases. Si cae la Fundición antes, AURA avisa de cuántas quedan. HUD (arriba a la derecha): "Bases enemigas: en pie · vistas".
- Las bases y la niebla viajan de 2.1 a 2.2.

## Prioridad 3.B: mapas de campaña (escalable a 1-3+ mapas)
- **Cómo se entra**: en el Terminal Táctico, `[3] PROCEDER AL ACTO 2` abre el menú **SELECCIONA CAMPAÑA** (↑/↓ + ENTER, o clic; ESC vuelve al Terminal). Hay 3 mapas y, al final, el **Acto 2 clásico** (Fundición, bases según Alerta, flujo 2.1→2.2 de siempre).
- **Mapa 1 · Infiltración** (fácil, 1600x1200, 1 base, 10 oleadas, 10 min) · **Mapa 2 · Avance** (media, 1800x1400, 2 bases, 11 oleadas, 15 min) · **Mapa 3 · Asedio** (difícil, 2000x1600, 3 bases **+ la Fundición**, 12 oleadas, 20 min).
- **Oleadas** (3.C, Stronghold Loop): tamaños de `UNITS.CAMPAIGN_MAPS`; **tras cada 5 pequeñas llega una grande** (6.ª, 12.ª, 18.ª…). Las listas de tamaños se repiten en bucle y la grande repite la última, así que las oleadas no se acaban. Los enemigos aparecen **de uno en uno cada 0,3 s** bajo las bases enemigas vivas. Descanso de 30 s cuando mueren todos (`N` lo salta). Mapas 1 y 2: oleadas sin fin hasta ganar o agotar el tiempo; mapa 3: tras la 1.ª vuelta (9 oleadas) empieza el asalto a la Fundición.
- **Panel de oleadas** (campaña, columna derecha del HUD): número, tipo (pequeña/GRANDE), enemigos pendientes y cuenta atrás del descanso con el tipo de la siguiente.
- **IA enemiga**: cada 3 edificios que le destruyas, la base decide 5 s antes (de 45 s hasta un mínimo de 20 s), además del contraataque de siempre.
- **Victoria**: destruir todas las bases (y la Fundición en el mapa 3). **Derrota** además si se acaba el tiempo (arriba a la derecha, `mm:ss`; con pausa el reloj se detiene).
- **Premios por base destruida** (se suman a +100 chatarra/+1 núcleo): AURA_PART = +1 componente del chasis; PLAYER_UPGRADE_1/2 = nodo gratis del árbol (1 = Disparador Automático, 2 = Velocidad de Reparación); DRONE_UPGRADE_ATTACK = mejora Damage_Attack. Si ya lo tenías → +2 núcleos.
- **Pantalla de victoria**: nombre del mapa, dificultad y partes de AURA x/6.
- **Prioridad 4 · Rewards** (`UNITS.REWARD_DEFINITIONS`, 16): cada base destruida da su reward y **persiste entre mapas** (se guarda en `res.reward_tracker`; campaña nueva = todo a cero). Cartel de 3 s "¡REWARD DESBLOQUEADO!" arriba al centro.
  - **AURA_PART_1..6**: +1 componente del chasis (se instala en la Base Central). Si ya tenías el reward (rejugar un mapa) o el chasis está completo → **+2 núcleos** en vez de otra pieza.
  - **PLAYER_UPGRADE_1..6** (se aplican al instante): 1 Armadura Ligera (-20% daño, se compone con el nodo comprable), 2 Velocidad +50 px/s, 3 Cargador +100 balas, 4 Regeneración +3 HP/s (empieza tras 3 s sin recibir daño), 5 Visión +100 px (niebla del Operador y radar), 6 Chasis Reforzado +50 HP. No salen en el árbol comprable: se ven en el progreso.
  - **DRONE_UPGRADE_RECON/ATTACK/DEFENSE/COLLECTOR**: bonus mejorado (+70 vel., +10 daño, +40 escudo, +40% succión). Cuenta como la mejora de la Fábrica ya instalada; si ya la habías comprado se aplica el mayor de los dos (no se suman). Afecta a los drones que fabriques **después**.
  - Los 3 mapas reparten 6 rewards (1+2+3): AURA 1-3, Operador 1-2 y Ataque. El resto está definido para mapas futuros.
  - **Progreso**: Terminal (encima de "Mejoras del Operador") y HUD del Acto 2: AURA x/6 · Mejoras x/6 · Drones x/4. La pantalla de victoria lista los rewards del mapa y el progreso; **ENTER = elegir siguiente mapa**.
## Prioridad 5 + Bloque 3.A: Compuerta, escape del 1.4 y VULCANO
- **Tecla T (Acto 2)**: abre/cierra el **Árbol del Operador** en pantalla con tres columnas: Ofensiva, Supervivencia y Recompensas (los nodos de rewards del P4). `UpgradeManager` es una vista de esos datos (no guarda estado propio): `unlock_node`, `apply_bonus`, `get_bonus`, `active_bonuses`, `get_tree_display`. Acepta los nombres públicos (Gatillo_Automatico, Impulso_Doble, Armor_Light...).
- **Compuerta Blindada** (tecla **0**, ⚙45, ⚡1, 500 HP, 1x2 celdas): se abre sola cuando el Operador o un dron aliado está a menos de 70 px y se cierra 2 s después; los enemigos no pasan y tienen que romperla. Piloto ámbar (cerrada) / verde (abierta). Se vende al 70% como el resto. El panel de construcción ahora tiene 10 casillas.
- **1.4 · Escape interactivo**: a los 5 s de soldar VULCANO avisa del sobrecalentamiento. Al terminar los 25 s, **entra una horda masiva (8 Scouts + 3 Soldados) que va a por ti**, la compuerta queda reparada y parpadea ("EVACUAR AL BÚNKER"): corre hasta ella y pulsa **E**. Si caes, se reintenta el 1.4 como siempre. VULCANO deja de ser vulnerable al terminar.
- **VULCANO rediseñado**: meca pesado sobre orugas (eslabones que avanzan al moverse), casco acorazado con franja de advertencia, cúpula con el núcleo, brazo de soldadura que apunta a su objetivo y humo/chispas. Misma hitbox (30x30).
- **Para añadir un mapa**: solo una entrada más en `CAMPAIGN_MAPS` (UNITS.py); el menú y el Acto 2 la leen. `verify_balance.py` valida la coherencia de los 3 actuales.

## Árbol del Operador (2 ramas, 6 nodos)
- **Solo 2 ramas de 3 nodos, pagadas únicamente con Núcleos de Plasma** (Terminal Táctico; cada nodo exige el anterior de su rama). El golpe cuerpo a cuerpo (clic derecho) queda fijo, sin mejoras. Desaparecen Módulo Imán, Cargadores Ampliados, Sobre-escudo, Blindaje Reactivo, Armadura Ligera (nodo), Regeneración Mejorada (nodo), Velocidad de Reparación, etc. Los rewards PLAYER_UPGRADE_1..6 siguen igual.
- **Ofensiva · Balística**: A1 **Gatillo Automático** (🔷1): mantener clic izquierdo = fuego continuo (0,15 s) · A2 **Calibre Perforante I** (🔷2): daño del rifle 12 → 16 y la bala atraviesa 1 enemigo más · A3 **Sobrecarga Balística** (🔷3): daño 20 y 1 disparo cada 0,12 s.
- **Supervivencia · Exotraje**: B1 **Impulso Doble** (🔷1): 2 cargas de Dash (SHIFT, una por pulsación), cada una con sus i-frames y su recarga de 1,4 s independiente (la barra de Dash muestra una por carga) · B2 **Blindaje de Titanio** (🔷2): +4 de armadura plana por impacto (mínimo 1; contra la mordida del Scout, -4 HP/s) · B3 **Nanoregeneración Acelerada** (🔷3): la regeneración empieza a los 1,8 s sin daño (antes 5 s) y su tasa se duplica (la tasa viene de AURA/reward: sin ellos no hay nada que duplicar).
- **Persistencia**: los nodos comprados viven ahora en `CampaignRun.op_nodes` (`to_dict`/`from_dict`). Una partida del árbol anterior se migra sola: Disparador Automático pasa a Gatillo Automático, los demás nodos desaparecen y **se devuelven sus Núcleos** (`legacy_core_refund`, que se cobra con `ResourceManager.claim_core_refund()`); claves desconocidas se ignoran y un nodo sin su prerrequisito se descarta.
- **Consecuencias**: sin Módulo Imán, la chatarra, la munición y los núcleos solo se recogen con E o por el magnetismo base, subido de 35 a 48 px para compensar; el Dron Explorador ya no tiene bonus de Imán (detecta a 450 px).

## Herramientas
- `python src/verify_balance.py`: compara la Biblia 4.0 con UNITS.py y con las clases (ejecútalo antes de cada commit).
- `python tools/balance_sim.py <perfil> <alerta> <semilla>`: simula el Acto 2 con un bot (perfiles `none`, `small`, `medium`, `large`).
