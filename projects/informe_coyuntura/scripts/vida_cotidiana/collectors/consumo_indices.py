"""Nafta y luz por habitante: los dos componentes de consumo de ADR-0448.

No baja nada de la fuente: lee las series que `consumo_api` ya guardó en
`data/vida/consumo/` (ADR-0447) y las lleva a la misma forma que la
motorización (ADR-0224): acumulado móvil de 12 meses por habitante, con la card
en el nivel y la serie en base 100 = promedio de las ventanas que terminan en
el 4T-2023.

- Nafta: ventas al mercado interno de naftas (Secretaría de Energía), miles de
  m³ → litros por habitante en 12 meses.
- Luz: demanda eléctrica residencial (CAMMESA), GWh → kWh por habitante en 12
  meses.

El acumulado de 12 meses saca la estación (la luz de enero y julio es casi el
doble que la de octubre) y amortigua un mes de calor o de frío, pero no un año
entero más caluroso: eso lo dice la ficha. La población es la misma serie del
INDEC que usa la motorización, que la pidió primero.

Falla ruidosa: una serie que no llega a la base o que tiene un hueco en el
último año levanta excepción y el componente queda en None, que repara el
carry-forward.
"""
from __future__ import annotations

from functools import lru_cache

try:  # como paquete (`collectors.consumo_indices`, desde main.py)
    from . import consumo_registro as reg
    from . import motorizacion as mo
except ImportError:  # cargado suelto, con collectors/ en sys.path
    import consumo_registro as reg
    import motorizacion as mo

BASE_4T_2023 = mo.BASE_4T_2023
DESDE_SERIE = "2023-01"

COMPONENTES = {
    "consumo_naftas": {
        "clave_registro": "naftas_mercado_interno",
        # miles de m³ → litros
        "factor": 1_000_000.0,
        "unidad": "litros de nafta por habitante (12 meses)",
        "fuente": ("Secretaría de Energía — ventas al mercado interno de naftas, "
                   "per cápita (INDEC)"),
    },
    "consumo_electricidad": {
        "clave_registro": "electricidad_residencial",
        # GWh → kWh
        "factor": 1_000_000.0,
        "unidad": "kWh residenciales por habitante (12 meses)",
        "fuente": ("CAMMESA — demanda eléctrica residencial, per cápita (INDEC)"),
    },
}


@lru_cache(maxsize=1)
def _poblacion():
    return mo._poblacion_mensual(mo._fetch_poblacion())


def calcular(serie_mensual: dict, factor: float, pob) -> tuple[dict, dict]:
    """(nivel per cápita 12m, índice base 100 = 4T-2023) por mes."""
    mov = mo._movil12({m: v for m, v in serie_mensual.items() if v is not None})
    per_capita = {m: mov[m] * factor / pob(m) for m in mov}
    faltan = [m for m in BASE_4T_2023 if m not in per_capita]
    if faltan:
        raise ValueError(f"la serie no llega al 4T-2023 con ventanas completas: falta {faltan}")
    base = sum(per_capita[m] for m in BASE_4T_2023) / len(BASE_4T_2023)
    ultimo_mes = max(serie_mensual)
    if max(per_capita) != ultimo_mes:
        raise ValueError(f"el último mes ({ultimo_mes}) no tiene doce meses consecutivos detrás")
    indice = {m: v / base * 100.0 for m, v in per_capita.items()}
    return per_capita, indice


def componente(ikey: str, directorio=reg.DIR, pob=None) -> dict:
    meta = COMPONENTES[ikey]
    guardado = reg.leer(meta["clave_registro"], directorio)
    if not guardado or not guardado.get("serie"):
        raise ValueError(f"{meta['clave_registro']}: no hay serie guardada en {directorio}")
    per_capita, indice = calcular(guardado["serie"], meta["factor"], pob or _poblacion())
    ultimo = max(per_capita)
    prev = f"{int(ultimo[:4]) - 1}-{ultimo[5:7]}"
    var = ((per_capita[ultimo] / per_capita[prev] - 1) * 100.0) if prev in per_capita else None
    return {
        "valor": round(per_capita[ultimo], 1),
        "fecha": ultimo,
        "unidad": meta["unidad"],
        "fuente": meta["fuente"],
        "variacion_ia": round(var, 1) if var is not None else None,
        "url": guardado.get("url"),
        # Día de la última descarga exitosa de la serie guardada (ADR-0447):
        # una card armada con datos viejos no se sella como fresca.
        "obtenido_en": f"{guardado['actualizado']}T00:00:00" if guardado.get("actualizado") else None,
        "serie": {m: round(v, 1) for m, v in sorted(indice.items()) if m >= DESDE_SERIE},
    }


def fetch_consumo_indices(directorio=reg.DIR) -> dict:
    """Las dos cards, cada una protegida: una que falla queda afuera y la otra
    sigue. Sin serie: la baja `descargar_series.py` con la misma función."""
    out = {}
    for ikey in COMPONENTES:
        try:
            d = componente(ikey, directorio)
        except Exception as e:  # noqa: BLE001 — cada componente falla suave
            out[ikey] = {"error": str(e)}
            continue
        out[ikey] = {k: v for k, v in d.items() if k != "serie"}
    return out
