"""Rama de Mando del árbol del Terminal Táctico (UNITS.OPERATOR_TREE, rama "command"): pasivas del modo Comandante.

Como las habilidades del chasis de AURA, se escriben en los modificadores de la escena (world.mods) y se recalculan desde
los recursos cada vez que entra una escena (aura_chassis.apply las llama). En las escenas del Operador (Acto 1 e incursiones) vuelven a su
valor base: la rama de Mando solo se nota donde manda el Comandante (mapas de campaña, asedio y la Base Central).
  M1 Línea de Montaje: Fábrica más rápida (factory_time_mult)
  M2 Reciclaje de Campo: +25% de chatarra de enemigos y extractores (scrap_mult)
  M3 Red Eficiente: torretas -20% de energía (turret_energy_mult)
  M4 elige una: Hangar Ampliado (+2 drones por Fábrica, extra_drones) o
                Artillería Pesada (torretas +15% de daño, command_turret_damage)"""
from src.config import UNITS as U
from src.mechanics.modifiers import Modifiers


def owns(res, node):
    return res is not None and node in getattr(res, "op_nodes", ())


def apply(res, commander=True, mods=None):
    """Ajusta las pasivas de la rama de Mando a los nodos comprados de `res` (commander=False: todo a su valor base). Las
    escribe en `mods` (los modificadores de la escena, world.mods) y los devuelve; sin `mods`, en unos nuevos."""
    mods = mods if mods is not None else Modifiers()
    X = U.COMMAND_EFFECTS
    on = (lambda node: commander and owns(res, node))
    mods.factory_time_mult = X["factory_time_mult"] if on("linea_montaje") else 1.0
    mods.scrap_mult = X["scrap_mult"] if on("reciclaje_campo") else 1.0
    mods.turret_energy_mult = X["turret_energy_mult"] if on("red_eficiente") else 1.0
    mods.extra_drones = X["hangar_drones"] if on("hangar_ampliado") else 0
    mods.command_turret_damage = X["turret_damage"] if on("artilleria_pesada") else 0.0
    return mods
