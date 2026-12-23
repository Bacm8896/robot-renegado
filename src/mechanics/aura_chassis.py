"""Habilidades del chasis de AURA (UNITS.AURA_CHASSIS): cada pieza INSTALADA en la Base Central suma una.

Las tres pasivas que tocan otras clases se guardan como valores de clase/módulo y se recalculan desde los recursos cada
vez que entra una escena (o se instala una pieza), así nunca viajan entre campañas:
  2/6 torretas +10% de daño (Building.aura_boost) · 4/6 VULCANO repara más barato (Vulcano.cost_mult) ·
  5/6 drones de la Fábrica más rápidos (factory.AURA_BOOST["speed"]).
El aviso de oleada (1/6) lo da Act2State, el escaneo (3/6) el radar y el dron AURA (6/6) las escenas de combate."""
from src.config import UNITS as U


def parts(res):
    return getattr(res, "chassis_installed", 0) if res is not None else 0


def has(res, key):
    """¿Está activa la habilidad cuyo umbral es AURA_CHASSIS[key]? (p. ej. has(res, "aim_parts"))."""
    return parts(res) >= U.AURA_CHASSIS[key]


def apply(res, commander=True, mods=None):
    """Ajusta las pasivas del chasis a las piezas instaladas de `res` (0 piezas = todo a su valor base). También ajusta
    las de la rama de Mando del árbol (command_tree), que solo cuentan con `commander` (modo Comandante). `mods`: los
    modificadores de la escena (world.mods) donde quedan escritas."""
    from src.mechanics import command_tree
    from src.entities.building import Building
    from src.entities.vulcano import Vulcano
    from src.entities import factory
    A = U.AURA_CHASSIS
    Building.aura_boost = A["turret_damage"] if has(res, "aim_parts") else 0.0
    Vulcano.cost_mult = A["repair_cost_mult"] if has(res, "repair_parts") else 1.0
    factory.AURA_BOOST["speed"] = A["drone_speed"] if has(res, "signal_parts") else 0.0
    if mods is not None:
        mods.aura_turret_damage = A["turret_damage"] if has(res, "aim_parts") else 0.0
        mods.repair_cost_mult = A["repair_cost_mult"] if has(res, "repair_parts") else 1.0
        mods.drone_speed = A["drone_speed"] if has(res, "signal_parts") else 0.0
    command_tree.apply(res, commander, mods)


def refresh_drones(drones):
    """Ajusta la velocidad de los drones de Fábrica YA desplegados a la pasiva 5/6 actual (al instalar la pieza en la base:
    los nuevos ya salen con ella desde drone_stats)."""
    from src.entities import factory
    mult = 1 + factory.AURA_BOOST["speed"]
    for d in drones:
        if getattr(d, "drone_type", None) not in U.DRONE_TYPES or "speed" not in d.stats:
            continue
        old = d.stats.get("aura_mult", 1.0)
        if old != mult:
            d.speed = d.stats["speed"] = round(d.stats["speed"] / old * mult)
            d.stats["aura_mult"] = mult
