#!/usr/bin/env python3
"""El Monitor en Slack, sin ahogar el canal de discusión.

`#informe-de-coyuntura` tuvo **8 mensajes en 60 días**. Un resumen diario serían
~30 por mes contra ~4 humanos: el bot pasaría a ser el 88% del canal. Así que
hace dos cosas distintas:

1. **Un mensaje fijo que se actualiza en su lugar.** `chat.update` no notifica,
   así que la foto de hoy está siempre disponible y no genera un solo mensaje
   nuevo. Es el "quiero ver cómo está" sin costo.

2. **Un mensaje nuevo SÓLO cuando algo se movió de verdad**: cambió el riesgo
   dominante, cambió de cinturón, un cinturón cambió de estado, se prendió la
   alerta multicinturón, o el score global se movió más que el umbral. Son 2 a 5
   por mes, y cada uno merece interrumpir a seis personas.

3. **El vigía (ADR-0446)**: en ese mismo mensaje, las cards y dimensiones que
   cambiaron de color o cuya tensión se movió 1,5 o más (de 10). Decisión de Juan
   del 3-dic-2026: va al mismo canal.

Mismo criterio que el canario de `aviso_slack.py`: se habla cuando hay algo que
decir, no porque pasó un día.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SNAPSHOT = RAIZ / "web" / "src" / "data" / "informe.json"
ESTADO = RAIZ / "output" / "estado_slack.json"
URL_PUBLICA = "https://monitor.cigob.org/"
# Lo que resume este canal son los datos de CADA NOCHE, que desde el 7-oct-2026
# (ADR-0347) se ven en el seguimiento diario interno; informe.cigob.org es la
# foto congelada del mes. Los mensajes enlazan los dos.
URL_DIARIO = "https://cigob-seguimiento-a941210feb.vercel.app/"

TOKEN = os.environ.get("SLACK_BOT_TOKEN", "")
CANAL = os.environ.get("SLACK_CANAL_INFORME", "")

# Cuánto se tiene que mover el score global para merecer un mensaje. Los scores
# van de 0 a 10 con un decimal, así que 0,5 es un movimiento que se nota y no
# el ruido de un indicador que se actualizó.
UMBRAL_SCORE = 0.5

# El vigía (ADR-0446): además de los cinturones, cada card y cada dimensión. Avisa
# si cambia de color o si la tensión (0-10, la misma que pinta el color) se mueve
# 1,5 o más sin cambiar de color: el equivalente a 15 puntos en la escala 0-100.
UMBRAL_TENSION = 1.5
# Un mensaje por noche; si hay más cambios que esto, se nombran los primeros.
TOPE_CARDS = 12
DATOS_TS = RAIZ / "web" / "src" / "lib" / "datos.ts"
INDICES = {"macro": "itcm", "politica": "itcp", "gestion": "itcg", "vida_cotidiana": "itvc"}
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()

NOMBRES = {"macro": "Macro", "politica": "Política",
           "vida_cotidiana": "Vida Cotidiana", "gestion": "Gestión"}
ESTADOS = {"estable": "estable", "en_tension": "en tensión",
           "tensionado": "tensionado", "critico": "crítico"}


def slack(metodo: str, **datos) -> dict:
    req = urllib.request.Request(
        f"https://slack.com/api/{metodo}",
        data=json.dumps(datos).encode(),
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Content-Type": "application/json; charset=utf-8"},
    )
    try:
        return json.load(urllib.request.urlopen(req, timeout=15))
    except Exception as e:                                   # noqa: BLE001
        return {"ok": False, "error": str(e)}


def _sem(x: dict) -> dict:
    s = x.get("semaforo") if isinstance(x, dict) else None
    return s if isinstance(s, dict) else {}


def leer_cards(d: dict) -> dict:
    out = {}
    for b, c in (d.get("cinturones") or {}).items():
        for k, v in (c.get("indicadores") or {}).items():
            s = _sem(v)
            if not s.get("color") or not v.get("en_indice", True):
                continue
            out[k] = {"cinturon": b, "color": s["color"], "tension": s.get("tension"),
                      "valor": v.get("valor"), "unidad": v.get("unidad"),
                      "fecha_dato": v.get("fecha_dato")}
    return out


def leer_dimensiones(d: dict) -> dict:
    out = {}
    for b, c in (d.get("cinturones") or {}).items():
        dims = ((c.get(INDICES.get(b, "")) or {}).get("dimensiones") or {})
        for k, v in dims.items():
            s = _sem(v)
            if s.get("color"):
                out[f"{b}.{k}"] = {"cinturon": b, "nombre": v.get("nombre") or k,
                                   "color": s["color"], "tension": s.get("tension")}
    return out


def leer_estado(d: dict) -> dict:
    return {
        "cards": leer_cards(d),
        "dimensiones": leer_dimensiones(d),
        "score_global": d.get("score_global"),
        "cinturon_dominante": d.get("cinturon_dominante"),
        "riesgo": d.get("barbarismo_activo"),
        "multicinturon": bool(d.get("alerta_multicinturon")),
        "cinturones": {k: {"score": v.get("score"), "estado": v.get("estado")}
                       for k, v in (d.get("cinturones") or {}).items()},
    }


def num(x) -> str:
    return "?" if x is None else f"{x:.1f}".replace(".", ",")


def rotulo(indicador: str) -> str:
    """El nombre que ve la gente en la card (tabla LABELS de datos.ts)."""
    try:
        m = re.search(r"(?<![\w])" + re.escape(indicador) + r':\s*"([^"]+)"',
                      DATOS_TS.read_text(encoding="utf-8"))
    except OSError:
        m = None
    return m.group(1) if m else indicador.replace("_", " ")


def _dato(c: dict) -> str:
    v, u, f = c.get("valor"), c.get("unidad") or "", c.get("fecha_dato") or ""
    if isinstance(v, (int, float)):
        v = f"{v:,.2f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".")
    mes = f", {MESES[int(f[5:7]) - 1]}-{f[:4]}" if len(f) >= 7 and f[5:7].isdigit() else ""
    return f" ({v} {u}{mes})".replace(" )", ")") if v is not None else ""


def _movimiento(ant: dict, act: dict) -> str | None:
    """Qué cambió en una card o dimensión, o None si nada amerita aviso."""
    if ant.get("color") and ant["color"] != act["color"]:
        return f"pasó de {ant['color']} a *{act['color']}*"
    a, b = ant.get("tension"), act.get("tension")
    if a is not None and b is not None and abs(b - a) >= UMBRAL_TENSION - 1e-9:
        sentido = "subió" if b > a else "bajó"
        return f"{sentido} su tensión de {num(a)} a *{num(b)}*, sigue en {act['color']}"
    return None


def cambios_cards(ant: dict, act: dict) -> list[str]:
    """El vigía: cards y dimensiones que cambiaron de color o se movieron mucho.
    Sin estado anterior de cards (la primera corrida con el vigía) no dice nada."""
    out: list[str] = []
    prev_d = ant.get("dimensiones") or {}
    for k, v in (act.get("dimensiones") or {}).items():
        mov = _movimiento(prev_d.get(k) or {}, v)
        if mov:
            out.append(f"Dimensión *{NOMBRES.get(v['cinturon'], v['cinturon'])} · {v['nombre']}* {mov}.")
    prev_c = ant.get("cards") or {}
    cards = []
    for k, v in (act.get("cards") or {}).items():
        mov = _movimiento(prev_c.get(k) or {}, v)
        if mov:
            cards.append((0 if "pasó de" in mov else 1, NOMBRES.get(v["cinturon"], v["cinturon"]),
                          f"*{rotulo(k)}* ({NOMBRES.get(v['cinturon'], v['cinturon'])}) {mov}{_dato(v)}."))
    cards.sort(key=lambda x: (x[0], x[1]))
    out += [c[2] for c in cards[:TOPE_CARDS]]
    if len(cards) > TOPE_CARDS:
        out.append(f"Y {len(cards) - TOPE_CARDS} cards más se movieron (ver el seguimiento diario).")
    return out


def texto_fijo(d: dict, e: dict) -> str:
    fecha = (d.get("generated_at") or "")[:16].replace("T", " ")
    linea = " · ".join(
        f"{NOMBRES.get(k, k)} *{num(v['score'])}* {ESTADOS.get(v['estado'], v['estado'])}"
        for k, v in e["cinturones"].items()
    )
    alerta = "\n:warning: *Alerta multicinturón activa.*" if e["multicinturon"] else ""
    return (
        f":bar_chart: *Monitor del Plan de Gobierno* — estado de hoy\n"
        f"Score global *{num(e['score_global'])}* · riesgo dominante "
        f"*{e['riesgo']}*, desde *{NOMBRES.get(e['cinturon_dominante'], e['cinturon_dominante'])}*"
        f"{alerta}\n\n{linea}\n\n"
        f"<{URL_DIARIO}|Ver el seguimiento diario> · actualizado {fecha} · <{URL_PUBLICA}|Informe del mes>\n"
        f"_Este mensaje se actualiza solo. Cuando algo cambie de verdad, aviso aparte._"
    )


def cambios(ant: dict, act: dict) -> list[str]:
    """Sólo lo que amerita interrumpir a seis personas."""
    out: list[str] = []
    if ant.get("riesgo") != act["riesgo"]:
        out.append(f"El riesgo dominante pasó de *{ant.get('riesgo')}* a *{act['riesgo']}*.")
    if ant.get("cinturon_dominante") != act["cinturon_dominante"]:
        out.append(
            f"El riesgo dominante ahora sale de *"
            f"{NOMBRES.get(act['cinturon_dominante'], act['cinturon_dominante'])}* "
            f"(antes {NOMBRES.get(ant.get('cinturon_dominante'), ant.get('cinturon_dominante'))})."
        )
    if act["multicinturon"] and not ant.get("multicinturon"):
        out.append("Se prendió la *alerta multicinturón*.")
    elif ant.get("multicinturon") and not act["multicinturon"]:
        out.append("Se apagó la alerta multicinturón.")

    for k, v in act["cinturones"].items():
        prev = (ant.get("cinturones") or {}).get(k, {})
        if prev.get("estado") and prev["estado"] != v["estado"]:
            out.append(
                f"*{NOMBRES.get(k, k)}* pasó de {ESTADOS.get(prev['estado'], prev['estado'])} "
                f"a *{ESTADOS.get(v['estado'], v['estado'])}*."
            )

    a, b = ant.get("score_global"), act["score_global"]
    if a is not None and b is not None and abs(b - a) >= UMBRAL_SCORE:
        out.append(f"El score global se movió de *{num(a)}* a *{num(b)}*.")
    return out + cambios_cards(ant, act)


def main() -> int:
    if not TOKEN or not CANAL:
        print("[informe] sin SLACK_BOT_TOKEN/SLACK_CANAL_INFORME: no se avisa", file=sys.stderr)
        return 0
    if not SNAPSHOT.exists():
        print("[informe] no hay snapshot", file=sys.stderr)
        return 0

    d = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    act = leer_estado(d)
    guardado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    ant, ts = guardado.get("estado", {}), guardado.get("ts_fijo")

    # 1. El mensaje que se actualiza en su lugar.
    cuerpo = texto_fijo(d, act)
    r = slack("chat.update", channel=CANAL, ts=ts, text=cuerpo) if ts else {"ok": False}
    if not r.get("ok"):
        # No existía, o alguien lo borró: se crea de nuevo.
        r = slack("chat.postMessage", channel=CANAL, text=cuerpo, unfurl_links=False)
        if r.get("ok"):
            ts = r["ts"]
            pin = slack("pins.add", channel=CANAL, timestamp=ts)
            if not pin.get("ok"):
                print(f"[informe] no se pudo fijar ({pin.get('error')}): fijalo a mano una vez",
                      file=sys.stderr)
        else:
            print(f"[informe] no se pudo publicar: {r.get('error')}", file=sys.stderr)

    # 2. El mensaje nuevo, sólo si algo se movió.
    novedades = cambios(ant, act) if ant else []
    if novedades:
        slack("chat.postMessage", channel=CANAL, unfurl_links=False, text=(
            ":large_blue_circle: *El Monitor se movió.*\n"
            + "\n".join(f"• {n}" for n in novedades)
            + f"\n\n<{URL_DIARIO}|Ver el seguimiento diario> · <{URL_PUBLICA}|Informe del mes>"
        ))
        print(f"[informe] avisados {len(novedades)} cambio(s)")
    else:
        print("[informe] sin cambios que ameriten aviso")

    ESTADO.write_text(
        json.dumps({"ts_fijo": ts, "estado": act}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
