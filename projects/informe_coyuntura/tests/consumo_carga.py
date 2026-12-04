"""Carga los colectores de consumo (ADR-0447) sin tapar el `config` del proyecto.

`scripts/vida_cotidiana/` tiene su propio `config.py` y el paquete `collectors`
lo importa al cargarse (vía indec_series). Se pone esa carpeta al frente del path
sólo mientras se importa, y después se devuelve `config` a como estaba.
"""
import importlib
import sys
from pathlib import Path

VIDA = str(Path(__file__).resolve().parents[1] / "scripts" / "vida_cotidiana")
SCRIPTS = str(Path(__file__).resolve().parents[1] / "scripts")


def cargar(nombre: str):
    previo = sys.modules.pop("config", None)
    if SCRIPTS not in sys.path:
        sys.path.append(SCRIPTS)
    sys.path.insert(0, VIDA)
    try:
        return importlib.import_module(f"collectors.{nombre}")
    finally:
        sys.path.remove(VIDA)
        if previo is not None:
            sys.modules["config"] = previo
        else:
            sys.modules.pop("config", None)
