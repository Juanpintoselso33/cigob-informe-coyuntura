"""Registro de las series de consumo de los hogares que se guardan y NO se publican (ADR-0447).

Pedido de Juan, 4-dic-2026: «hacé todo menos mostrarlos, los dejamos prontos».
Cada indicador vive en su archivo, `data/vida/consumo/<clave>.json`:

    {
      "clave": "electricidad_residencial",
      "nombre": "Demanda eléctrica residencial",
      "fuente": "CAMMESA, vía datos.gob.ar",
      "url": "https://…",                 # de donde sale el dato (crudo, no una nota)
      "unidad": "GWh",
      "frecuencia": "mensual",            # mensual · trimestral · bimestral
      "hogares": true,                    # ¿separa el consumo de los hogares?
      "carga": "automatica",              # automatica · manual
      "nota": "…",                        # cuidados: clima, quiebres, perímetro
      "actualizado": "2026-12-04",        # último día en que la fuente respondió
      "serie": {"2026-09": 5045.0, …}     # período → valor, ordenado
    }

Los períodos son `AAAA-MM` (mensual y bimestral: el mes en que cierra el
bimestre) o `AAAA-Tn` (trimestral). Una serie automática se reemplaza entera en
cada corrida que responde, porque las fuentes corrigen meses viejos; una carga
manual sólo se agrega a mano. Si la fuente falla, queda lo guardado: estos datos
no puntúan, así que nunca tumban la corrida.
"""
from __future__ import annotations

import json
import logging
import math
import re
from datetime import date
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

DIR = Path(__file__).resolve().parents[3] / "data" / "vida" / "consumo"
RE_PERIODO = re.compile(r"^\d{4}-(0[1-9]|1[0-2]|T[1-4])$")
FRECUENCIAS = ("mensual", "trimestral", "bimestral")
CARGAS = ("automatica", "manual")
OBLIGATORIOS = ("clave", "nombre", "fuente", "url", "unidad", "frecuencia", "hogares", "carga", "serie")


def validar(reg: dict) -> dict:
    """Levanta ValueError si el registro no cumple el formato; si no, lo devuelve."""
    for c in OBLIGATORIOS:
        if c not in reg:
            raise ValueError(f"registro sin «{c}»")
    if not re.match(r"^[a-z0-9_]+$", str(reg["clave"])):
        raise ValueError(f"clave inválida: {reg['clave']!r}")
    if reg["frecuencia"] not in FRECUENCIAS:
        raise ValueError(f"{reg['clave']}: frecuencia {reg['frecuencia']!r}")
    if reg["carga"] not in CARGAS:
        raise ValueError(f"{reg['clave']}: carga {reg['carga']!r}")
    if not isinstance(reg["hogares"], bool):
        raise ValueError(f"{reg['clave']}: «hogares» no es booleano")
    if not str(reg["url"]).startswith("http"):
        raise ValueError(f"{reg['clave']}: url inválida")
    serie = reg["serie"]
    if not isinstance(serie, dict) or not serie:
        raise ValueError(f"{reg['clave']}: serie vacía")
    trimestral = reg["frecuencia"] == "trimestral"
    for p, v in serie.items():
        if not RE_PERIODO.match(str(p)) or ("T" in str(p)) != trimestral:
            raise ValueError(f"{reg['clave']}: período inválido {p!r}")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{reg['clave']}: {p} no es un número")
    if list(serie) != sorted(serie):
        raise ValueError(f"{reg['clave']}: serie desordenada")
    if reg.get("actualizado"):
        date.fromisoformat(reg["actualizado"])
    return reg


def ruta(clave: str, directorio: Path = DIR) -> Path:
    return Path(directorio) / f"{clave}.json"


def leer(clave: str, directorio: Path = DIR) -> dict | None:
    p = ruta(clave, directorio)
    if not p.exists():
        return None
    return validar(json.loads(p.read_text(encoding="utf-8")))


def guardar(reg: dict, directorio: Path = DIR) -> Path:
    reg = dict(reg)
    reg["serie"] = dict(sorted(reg["serie"].items()))
    validar(reg)
    p = ruta(reg["clave"], directorio)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return p


def actualizar(meta: dict, bajar: Callable[[], dict], directorio: Path = DIR,
               hoy: date | None = None) -> dict:
    """Corre `bajar()` (devuelve {período: valor}) y guarda la serie con `meta`.

    Si falla o devuelve vacío, sigue con lo guardado. Devuelve el resumen que va
    al JSON de la corrida: {ultimo, valor, fresco} — nunca la serie entera."""
    previo = leer(meta["clave"], directorio)
    try:
        serie = bajar()
        if not serie:
            raise ValueError("la fuente no devolvió datos")
        reg = {**meta, "carga": "automatica", "actualizado": (hoy or date.today()).isoformat(),
               "serie": {k: float(serie[k]) for k in sorted(serie)}}
        guardar(reg, directorio)
        fresco = True
    except Exception as e:  # noqa: BLE001 — red o formato: se sigue con lo guardado
        logger.error("consumo %s: no se pudo actualizar, sigo con lo guardado: %s", meta["clave"], e)
        reg, fresco = previo, False
    return resumen(reg, fresco)


def resumen(reg: dict | None, fresco: bool) -> dict:
    if not reg:
        return {"ultimo": None, "valor": None, "fresco": False}
    ultimo = list(reg["serie"])[-1]
    return {"ultimo": ultimo, "valor": reg["serie"][ultimo], "fresco": fresco}
