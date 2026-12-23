"""Modificadores de la partida en curso: premios del mapa, piezas del chasis de AURA y rama de Mando del árbol.

Cada escena con mapa los guarda en su `WorldRefs` (`world.mods`) y las entidades los leen de ahí: al entrar en otra escena
se crea un mundo nuevo, así que nada de un mapa se arrastra al siguiente. Sin mundo (pruebas, tarjetas sueltas) valen los
de base, sin ningún modificador."""
from dataclasses import dataclass


@dataclass
class Modifiers:
    reward_turret_damage: float = 0.0    # premio «Munición incendiaria»: +% de daño de las torretas (solo el mapa)
    aura_turret_damage: float = 0.0      # pieza 2/6 del chasis de AURA: +% de daño de las torretas
    command_turret_damage: float = 0.0   # rama de Mando, Artillería Pesada: +% de daño de las torretas
    turret_energy_mult: float = 1.0      # rama de Mando, Red Eficiente: consumo de energía de las torretas
    drone_speed: float = 0.0             # pieza 5/6 del chasis de AURA: +% de velocidad de los drones de Fábrica
    factory_time_mult: float = 1.0       # rama de Mando, Línea de Montaje: tiempos de la Fábrica
    extra_drones: int = 0                # rama de Mando, Hangar Ampliado: drones de más por Fábrica
    scrap_mult: float = 1.0              # rama de Mando, Reciclaje de Campo: chatarra de enemigos y extractores
    repair_cost_mult: float = 1.0        # pieza 4/6 del chasis de AURA: chatarra por HP que repara VULCANO

    @property
    def turret_damage_mult(self):
        """Multiplicador del daño de las torretas: premio del mapa + AURA + Mando."""
        return 1 + self.reward_turret_damage + self.aura_turret_damage + self.command_turret_damage


def of(world):
    """Los modificadores de `world`; sin mundo, los de base."""
    mods = getattr(world, "mods", None)
    return mods if mods is not None else Modifiers()
