"""Avisos de primera vez: cada clave de UNITS.FIRST_TIPS se muestra UNA vez por campaña y queda marcada en el perfil
(CampaignRun.tips_seen). Las escenas los dicen como líneas de diálogo no bloqueantes, que se desvanecen solas."""
from src.config import UNITS as U

ENABLED = True                     # las pruebas automáticas lo apagan (como el Mentor VULCANO) salvo en su propio bloque


def seen(res, key):
    return not ENABLED or key in res.campaign_run.tips_seen


def take(res, key):
    """Líneas [(quién, texto)] del aviso `key` si aún no se vio (y lo marca como visto); [] si ya se vio."""
    run = res.campaign_run
    if not ENABLED or key not in U.FIRST_TIPS or key in run.tips_seen:
        return []
    run.tips_seen.add(key)
    return list(U.FIRST_TIPS[key])


def terminal_rows(res):
    """Filas de la tarjeta del Terminal: [(dónde, qué, recuperada)] para cada pieza de AURA, en orden de la historia.
    Las del Acto 1 se cuentan con las piezas encontradas que no vienen de mapas ganados."""
    spec, run = U.TERMINAL_TIP, res.campaign_run
    maps_won = [k for k in spec["maps"] if k in run.completed_maps]
    act1 = max(0, res.chassis_found - len(maps_won))
    rows = [(where, what, act1 > i) for i, (where, what) in enumerate(spec["act1"])]
    for key in spec["maps"]:
        cfg = U.CAMPAIGN_MAPS[key]
        rows.append((f"Mapa {cfg['map_id']} · {cfg['name']}", "al cerrar su última etapa", key in run.completed_maps))
    return rows
