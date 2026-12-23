"""Rama de Mando del árbol del Terminal Táctico (UNITS.OPERATOR_TREE, rama "command"): pasivas del modo Comandante.

Como las habilidades del chasis de AURA, se guardan como valores de clase/módulo y se recalculan desde los recursos cada
vez que entra una escena (aura_chassis.apply las llama). En las escenas del Operador (Acto 1 e incursiones) vuelven a su
valor base: la rama de Mando solo se nota donde manda el Comandante (mapas de campaña, asedio y la Base Central).
  M1 Línea de Montaje: Fábrica más rápida (factory.COMMAND["time_mult"])
  M2 Reciclaje de Campo: +25% de chatarra de enemigos y extractores (enemy.SCRAP_MULT)
  M3 Red Eficiente: torretas -20% de energía (Building.energy_mult)
  M4 elige una: Hangar Ampliado (+2 drones por Fábrica, factory.COMMAND["extra_drones"]) o
                Artillería Pesada (torretas +15% de daño, Building.command_boost)"""
from src.config import UNITS as U


def owns(res, node):
    return res is not None and node in getattr(res, "op_nodes", ())


def apply(res, commander=True, mods=None):
    """Ajusta las pasivas de la rama de Mando a los nodos comprados de `res` (commander=False: todo a su valor base).
    `mods`: los modificadores de la escena (world.mods) donde quedan escritas."""
    from src.entities.building import Building
    from src.entities import enemy, factory
    X = U.COMMAND_EFFECTS
    on = (lambda node: commander and owns(res, node))
    factory.COMMAND["time_mult"] = X["factory_time_mult"] if on("linea_montaje") else 1.0
    enemy.SCRAP_MULT["value"] = X["scrap_mult"] if on("reciclaje_campo") else 1.0
    Building.energy_mult = X["turret_energy_mult"] if on("red_eficiente") else 1.0
    factory.COMMAND["extra_drones"] = X["hangar_drones"] if on("hangar_ampliado") else 0
    Building.command_boost = X["turret_damage"] if on("artilleria_pesada") else 0.0
    if mods is not None:
        mods.factory_time_mult = X["factory_time_mult"] if on("linea_montaje") else 1.0
        mods.scrap_mult = X["scrap_mult"] if on("reciclaje_campo") else 1.0
        mods.turret_energy_mult = X["turret_energy_mult"] if on("red_eficiente") else 1.0
        mods.extra_drones = X["hangar_drones"] if on("hangar_ampliado") else 0
        mods.command_turret_damage = X["turret_damage"] if on("artilleria_pesada") else 0.0
