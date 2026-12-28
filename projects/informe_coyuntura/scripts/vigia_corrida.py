#!/usr/bin/env python3
"""Avisa en #monitor-alertas si la corrida nocturna lleva demasiado sin arrancar (ADR-0456).

Los demás avisos los manda la propia corrida: si no arranca, no hay quién avise. Esto corre
en otro workflow (`piquetes-poll.yml`, 12:00 y 18:00 de Argentina) y mira en la API de GitHub
cuándo empezó la última. Una corrida que arrancó y falló no es asunto de este aviso: ésa ya
avisa sola. No guarda estado: mientras siga parada vuelve a avisar en cada pasada.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

import aviso_slack

WORKFLOW = "data-pipeline.yml"
# Corre a las 00:00: a las 12:00 lleva 12 horas si anduvo y 36 si no arrancó.
TOPE_HORAS = 30


def _api(ruta: str) -> dict:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{WORKFLOW}{ruta}",
        headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def mensaje(estado: str, creada: str | None, ahora: datetime) -> str | None:
    """El aviso, o None si la corrida está al día. `estado` es el del workflow; `creada`, la última."""
    horas = None
    if creada:
        horas = (ahora - datetime.fromisoformat(creada.replace("Z", "+00:00"))).total_seconds() / 3600
        if horas <= TOPE_HORAS and estado == "active":
            return None
    desde = f"hace {horas:.0f} horas que no arranca" if horas is not None else "no figura ninguna corrida"
    porque = ("GitHub la tiene desactivada" if estado != "active"
              else "GitHub no la lanzó a su hora")
    return "\n".join([
        aviso_slack._cabecera("🔴", "la corrida nocturna no arrancó"),
        f"*Qué ve la gente:* <{aviso_slack.DIARIO_URL}|el seguimiento diario> quedó con los datos de la última "
        "corrida. El informe del mes no cambia.",
        f"*Por qué:* {desde}; {porque} (estado: `{estado}`).",
        f"*Qué hacer:* <https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/workflows/{WORKFLOW}"
        "|abrir la corrida en GitHub>" + (", activarla" if estado != "active" else "") + " y lanzarla con «Run workflow».",
    ])


def main() -> int:
    estado = _api("")["state"]
    corridas = _api("/runs?branch=main&per_page=1")["workflow_runs"]
    creada = corridas[0]["created_at"] if corridas else None
    texto = mensaje(estado, creada, datetime.now(timezone.utc))
    print(f"[vigia] última corrida: {creada} · workflow {estado} · {'AVISA' if texto else 'al día'}")
    if texto and not aviso_slack.publicar(texto):
        print("[vigia] el aviso no salió", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
