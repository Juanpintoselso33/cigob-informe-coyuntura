#!/usr/bin/env python3
"""Avisos del pipeline a Slack (#monitor-alertas, ex #alertas).

Convive con el aviso por issue de GitHub, no lo reemplaza: el issue es el
registro (se abre, acumula y se cierra solo), Slack es la notificación. Entre
el 22 y el 24-ago-2026 el pipeline falló tres noches seguidas, la web sirvió
datos del 21, y el issue se abrió y se cerró a las 3 de la mañana sin que nadie
lo viera. Eso es lo que este aviso resuelve.

**Regla de admisión de #monitor-alertas: sólo lo accionable.** Los deploys y el CI en
verde no entran a propósito — son los que matan estos canales.

Modos:
  fallo      la corrida falló y no publicó: abre o actualiza el hilo `corrida`
  reporte    el mismo diagnóstico en markdown, para el cuerpo del issue
  recuperado cierra el hilo `corrida` (lo hace también `degradado`)
  degradado  revisa el log de colectores y el del espejo en BigQuery, abre un
             hilo por lo inesperado y cierra los que ya no aparecen (ADR-0309)

`fallo` y `reporte` comparten el parser: un solo lugar que sabe leer un log de
corrida, dos formatos de salida. Duplicarlo en bash dentro del workflow es la
forma segura de que el issue y Slack terminen contando cosas distintas.

Sin SLACK_BOT_TOKEN no hace nada y sale con 0: el aviso nunca puede cambiar el
resultado del job ni tapar la falla real.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cotejo_manual import avisos as avisos_cotejo
from cotejo_manual import datos as datos_cotejo

CANAL = os.environ.get("SLACK_CANAL_ALERTAS", "")
TOKEN = os.environ.get("SLACK_BOT_TOKEN", "")

# El canal no tiene por qué ser sólo del Monitor: CiGob tiene más cosas que avisan
# (la landing, el bot). «El pipeline» o «la web» a secas no dicen de qué
# producto se habla, así que todo aviso lo nombra en la cabecera.
MONITOR = "Monitor del Plan de Gobierno"
MONITOR_URL = "https://monitor.cigob.org/"          # la misma que aviso_informe.URL_PUBLICA
# Desde el 7-oct-2026 (ADR-0347) informe.cigob.org es el INFORME DEL MES, con
# los datos congelados: una corrida nocturna no lo cambia. Lo de cada noche se
# ve en el seguimiento diario interno, y es lo que una corrida caída deja viejo.
DIARIO_URL = "https://cigob-seguimiento-a941210feb.vercel.app/"   # la misma que aviso_informe.URL_DIARIO


def _cabecera(glifo: str, texto: str) -> str:
    return f"{glifo} *{MONITOR} — {texto}*"


# Fuentes con degradación CONOCIDA y decidida: no gritan.
#
# SAIJ bloquea por IP a los runners de GitHub. Está investigado a fondo y la
# política acordada es refrescar a mano cada tanto, no montar infraestructura.
# `politica` devuelve exit=1 por esto CASI TODAS LAS NOCHES: alertarlo haría
# que el canal se vuelva ruido en una semana y deje de leerse.
DEGRADACION_ESPERADA = {"judicializacion"}

# Cotejos que se resuelven solos y ya están fuera del cálculo (ADR-0350).
#
# Es la misma idea que DEGRADACION_ESPERADA, pero para los `[COTEJO_MANUAL]`:
# una incidencia que nadie puede corregir a mano, porque su propio texto dice que
# se cierra sola y porque el dato ya no entra al índice. «AEA muda» llevaba
# abierta desde el 17-sep-2026 diciendo justamente eso (ADR-0334 la sacó del
# perímetro y decidió que la guarda la siga vigilando como señal de regreso).
#
# Se calla SÓLO en Slack: sigue en el log de la corrida y en el issue. Y hace
# falta que coincidan las tres cosas —indicador, registro y que el motivo diga
# «fuera del cálculo» y «se resuelve solo»—: si mañana AEA vuelve al perímetro,
# el colector escribe otro motivo («Verificar en la fuente…») y el aviso vuelve
# a sonar sin tocar esta lista. Antes de sumar una entrada, que esté decidida en
# un ADR: esta lista es para lo que ya se resolvió no mirar, no para silenciar
# lo que molesta.
COTEJO_SE_RESUELVE_SOLO = (
    # (indicador, patrón del registro, ADR que lo decidió)
    ("apoyo_empresario", re.compile(r"^AEA muda desde "), "0334"),
)
_DICE_QUE_SE_RESUELVE_SOLO = re.compile(r"se resuelve sol[oa]", re.I)
_DICE_QUE_ESTA_FUERA = re.compile(r"fuera del c[aá]lculo", re.I)


def cotejo_callado(d: dict) -> bool:
    """¿Este cotejo es de los que se resuelven solos y no van a Slack?"""
    return (any(d["indicador"] == ind and patron.search(d["registro"])
                for ind, patron, _ in COTEJO_SE_RESUELVE_SOLO)
            and bool(_DICE_QUE_SE_RESUELVE_SOLO.search(d["motivo"]))
            and bool(_DICE_QUE_ESTA_FUERA.search(d["motivo"])))


def avisos_cotejo_slack(log: str) -> list[str]:
    """Los cotejos del log que sí van a Slack (el issue usa `avisos_cotejo`)."""
    return [texto for d, texto in zip(datos_cotejo(log), avisos_cotejo(log))
            if not cotejo_callado(d)]


# Una fuente caída entera (exit=2) o un colector que agota su presupuesto de
# tiempo sólo llegan a Slack desde la TERCERA corrida seguida (ADR-0350). Del
# 25-ago al 8-oct-2026 los dos casos se arreglaron solos en una o dos noches y
# nadie podía hacer nada en el medio. Antes de la tercera quedan en el log de
# la corrida (y, si la corrida cae, en el issue). Los errores de código siguen
# avisando en la primera: ésos no se arreglan solos (ADR-0175).
UMBRAL_CORRIDAS_FUENTE = 3

# Si este número de indicadores o más falla en la misma corrida con el mismo
# error de código, es UN problema, no N (ADR-0350). El 22-sep-2026 un `config`
# roto tumbó 21 indicadores a la vez: 21 🟡 y, al arreglarse, 21 ✅.
UMBRAL_CAUSA_COMUN = 3
TOPE_ROTULOS = 8


def _sin_rutas(texto: str) -> str:
    texto = re.sub(r"https?://\S+", "<url>", texto)
    texto = re.sub(r"\s*\(\s*(?:[A-Za-z]:)?[/\\][^)]*\)?", "", texto)    # «(/home/runner/…/config.py)»
    return re.sub(r"(?:[A-Za-z]:)?(?:[/\\][\w.\-]+){2,}[/\\]?", "<ruta>", texto)


def firma_error(mensaje: str) -> str:
    """El error sin lo que cambia de un indicador a otro.

    Se borran las rutas absolutas, las URLs, los ids y los números, y el
    nombre concreto que falta en `name '…'` / `attribute '…'`: el 22-sep los 21
    indicadores fallaron con `cannot import name 'X' from 'config'` y once X
    distintas, y era un solo `config` roto. Si el mensaje trae el tipo de la
    excepción adelante (`KeyError: …`), forma parte de la firma; los colectores
    hoy escriben `str(e)`, sin tipo, y entonces la firma es el mensaje.
    """
    texto = (mensaje or "").strip()
    tipo = ""
    m = re.match(r"^([A-Z]\w*(?:Error|Exception|Exit|Interrupt)):\s*(.*)$", texto, re.S)
    if m:
        tipo, texto = m.group(1), m.group(2)
    texto = _sin_rutas(texto)
    texto = re.sub(r"\b(name|attribute) '[^']*'", r"\1 '…'", texto)
    texto = re.sub(r"\b[0-9a-f]{8,}\b", "<id>", texto)
    texto = re.sub(r"\d+(?:[.,]\d+)*", "N", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return f"{tipo}: {texto}" if tipo else texto

# Un error de fuente es de red. Todo lo demás que aparezca en un [ERR] es del
# código nuestro, y ésa es la clase que se disfraza de "fuente caída": pasó con
# `icg_utdt`, que levantaba NameError y el log culpaba a la UTDT (ADR-0175).
# `::notice::` es lo que el script ESCRIBE y lo que el `tee` guarda en el
# archivo; `##[notice]` es como GitHub lo RENDERIZA en el log que se descarga.
# Los parsers de acá leían sólo la segunda forma y el archivo trae la primera:
# los avisos de "fuente caída entera" y "presupuesto agotado" nunca se
# dispararon en producción, con los tests en verde porque los alimentaban con
# la forma renderizada. Se aceptan las dos, siempre.
def _cmd(nombre: str) -> str:
    """Las DOS formas del mismo comando de workflow, cada una entera.

    Definir apertura y cierre por separado matchea también `::error]` y
    `##[error::`, que no existen. Acá se alternan comandos completos.
    """
    return rf"(?:::{nombre}::|\#\#\[{nombre}\])"

RUIDO_DE_RED = re.compile(
    r"\b\d{3}\s+(client|server)\s+error|timeout|timed out|connection|"
    r"ssl|certificate|max retries|temporarily unavailable|read timed out|"
    r"name or service not known|getaddrinfo",
    re.I,
)


# ── Qué falló, en concreto ───────────────────────────────────────────────────
#
# Hasta septiembre de 2026 el aviso decía el PASO ("Tests de reconciliación y
# robustez") y nada más. Para saber qué pasó había que abrir el run igual, que
# es exactamente el trabajo que el aviso venía a evitar. Peor: tres noches
# seguidas con el mismo mensaje se leen como tres fallas distintas, cuando era
# una sola con un mes escrito a mano adentro de un test.

FALLA_PYTEST = re.compile(r"^FAILED\s+(\S+?)(?:\s+-\s+(.*))?$", re.M)
RESUMEN_PYTEST = re.compile(r"^(\d+) failed,\s*(\d+) passed", re.M)
# Un ModuleNotFoundError rompe pytest en la COLECCIÓN: no hay ni un `FAILED` ni
# un `N failed`, hay `ERROR tests/x.py` y `N errors`. Es la forma en que un
# crash de import se veía como un diagnóstico vacío.
ERROR_PYTEST = re.compile(r"^ERROR\s+(\S+?)(?:\s+-\s+(.*))?$", re.M)
RESUMEN_ERRORES = re.compile(r"^(\d+) errors?\b", re.M)
FALLA_GATE = re.compile(r"^\s*\[FALLA\]\s+(.+)$", re.M)
ERROR_WORKFLOW = re.compile(rf"^{_cmd('error')}(.+)$", re.M)
RUIDO_GENERICO = re.compile(r"Process completed with exit code|^No se pudo publicar|^causa queda", re.I)
EXIT_COLECTOR = re.compile(rf"^{_cmd('notice')}(\w+) exit=(\d+)$", re.M)


def _leer(ruta: str) -> str:
    if not ruta or not os.path.exists(ruta):
        return ""
    return open(ruta, encoding="utf-8", errors="replace").read()


def causas(log: str) -> list[str]:
    """Las razones concretas por las que el job se cortó, en orden de utilidad.

    Devuelve vacío si no reconoce nada: es mejor decir "no se pudo leer" que
    inventar una causa. El aviso nunca es la única fuente — siempre lleva el
    link al run.
    """
    fuera: list[str] = []

    # Sin deduplicar, una causa que aparezca en los dos logs se lista dos
    # veces. Un aviso que repite se lee como dos problemas, que es justo lo
    # que este parser vino a evitar.
    vistas: set[str] = set()

    def _sumar(texto: str) -> None:
        if texto not in vistas:
            vistas.add(texto)
            fuera.append(texto)

    for m in FALLA_GATE.finditer(log):
        _sumar(f"Gate de calidad · {m.group(1).strip()}")

    for patron in (FALLA_PYTEST, ERROR_PYTEST):
        for m in patron.finditer(log):
            prueba, motivo = m.group(1), (m.group(2) or "").strip()
            if not motivo:
                # En un error de colección el motivo va en una línea `E   ...`
                # aparte, no pegado al nombre del archivo.
                em = re.search(r"^E\s+(\w*Error.*)$", log, re.M)
                motivo = em.group(1).strip() if em else ""
            _sumar(f"{prueba}" + (f"\n    {motivo[:300]}" if motivo else ""))

    for m in ERROR_WORKFLOW.finditer(log):
        texto = m.group(1).strip()
        # "Process completed with exit code 1" es el epitafio genérico que
        # GitHub le pone a TODO paso que falla: repetirlo como causa es decir
        # "falló porque falló". La causa real ya la pusieron los parsers de
        # arriba, o no está en el log.
        if texto and not RUIDO_GENERICO.match(texto):
            _sumar(texto[:300])

    return fuera


def resumen_pytest(log: str) -> str:
    m = RESUMEN_PYTEST.search(log)
    if m:
        return f"{m.group(1)} de {int(m.group(1)) + int(m.group(2))} pruebas"
    e = RESUMEN_ERRORES.search(log)
    return f"{e.group(1)} módulo(s) ni siquiera se pudieron cargar" if e else ""


def cola(log: str, n: int = 6) -> list[str]:
    """Las últimas líneas con contenido, para cuando no se reconoce nada.

    Es peor decir «no se pudo leer la causa» y nada más: el final del log casi
    siempre tiene el traceback, aunque no tenga un formato conocido.
    """
    lineas = [l.strip() for l in log.splitlines() if l.strip()]
    return lineas[-n:]


def colectores(log: str) -> list[tuple[str, int]]:
    """(script, exit) de cada colector. 0 fresco · 1 mixto · 2 todo caché."""
    return [(m.group(1), int(m.group(2))) for m in EXIT_COLECTOR.finditer(log)]


def _linea_colectores(cols: list[tuple[str, int]]) -> str:
    if not cols:
        return ""
    glifo = {0: "fresco", 1: "mixto", 2: "todo caché"}
    return " · ".join(f"{n} {glifo.get(c, f'exit={c}')}" for n, c in cols)


CANCELADO = (
    "El job fue *cancelado*, no falló: o se comió el tope de 45 minutos, o lo "
    "cortó alguien. Suele no dejar causa en el log — mirá dónde se quedó."
)


def _slack(metodo: str, **datos) -> dict:
    if not TOKEN or not CANAL:
        print("[aviso] sin SLACK_BOT_TOKEN/SLACK_CANAL_ALERTAS: no se avisa", file=sys.stderr)
        return {}
    req = urllib.request.Request(
        f"https://slack.com/api/{metodo}",
        data=json.dumps({"channel": CANAL, "unfurl_links": False, **datos}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Content-Type": "application/json; charset=utf-8"},
    )
    try:
        r = json.load(urllib.request.urlopen(req, timeout=15))
    except Exception as e:                                  # noqa: BLE001
        print(f"[aviso] no se pudo avisar ({metodo}): {e}", file=sys.stderr)
        return {}
    if not r.get("ok"):
        print(f"[aviso] Slack rechazó {metodo}: {r.get('error')}", file=sys.stderr)
    return r


def publicar(texto: str, **extra) -> str:
    """Postea y devuelve el ts del mensaje ('' si no salió)."""
    r = _slack("chat.postMessage", text=texto, **extra)
    return r.get("ts", "") if r.get("ok") else ""


def editar(ts: str, texto: str) -> str:
    """Edita un mensaje en su lugar (`chat.update` no notifica a nadie).

    Devuelve '' si salió, o el error de Slack.
    """
    r = _slack("chat.update", ts=ts, text=texto)
    return "" if r.get("ok") else (r.get("error") or "sin_respuesta")


# La raíz ya no existe o no se puede editar (la borraron, cambió el canal, se
# rotó el bot): no tiene sentido reintentar sobre ese ts.
RAIZ_PERDIDA = {"message_not_found", "channel_not_found", "cant_update_message", "edit_window_closed"}


def _eventos(log: str):
    """(tipo, sujeto, detalle) de cada degradación inesperada del log.

    Lo leen `analizar` (texto plano, para el issue y los tests de siempre) y
    `problemas_degradado` (un problema con clave por evento, para Slack): un
    solo lugar que sabe qué cuenta como inesperado.
    """
    for m in re.finditer(rf"^{_cmd('notice')}(\w+) exit=(\d+)", log, re.M):
        if int(m.group(2)) == 2:
            yield "caida", m.group(1), ""
    for m in re.finditer(r"^\s*\[ERR\]\s+([\w.]+):\s*(.+?)(?:\s+--\s|$)", log, re.M):
        ind, msg = m.group(1), m.group(2).strip()
        if ind in DEGRADACION_ESPERADA or RUIDO_DE_RED.search(msg):
            continue
        yield "err", ind, msg
    for m in re.finditer(rf"^{_cmd('warning')}(\w+) agotó su presupuesto", log, re.M):
        yield "presupuesto", m.group(1), ""


def analizar(log: str) -> list[str]:
    """Devuelve los motivos por los que hay que avisar. Vacío = todo esperado."""
    motivos: list[str] = avisos_cotejo(log)
    for tipo, sujeto, detalle in _eventos(log):
        if tipo == "caida":
            motivos.append(f"`{sujeto}` no pudo traer *nada* fresco (exit=2): la fuente está caída entera.")
        elif tipo == "err":
            motivos.append(
                f"`{sujeto}` falló por algo que *no es la fuente*: `{detalle[:150]}`\n"
                f"    Eso se reporta como «fuente caída» y congela la serie. Casi seguro es del código."
            )
        else:
            motivos.append(f"`{sujeto}` agotó su presupuesto de tiempo y siguió con caché.")
    return motivos


# ── Fuentes que no se dejan leer (ADR-0454) ──────────────────────────────────
#
# Un error de red no avisaba nunca: se daba por pasajero. Pero la Rural rechazó al
# colector desde el 22-dic-2026 y Di Tella desde el 23, todas las noches y sin un
# solo aviso: se perdió un comunicado y cuatro indicadores quedaron en noviembre.
# Cuenta por SITIO y no por indicador (Di Tella son cuatro), y sale en la tercera
# corrida seguida. Las que tienen un reemplazo que trae el dato fresco («se usa el
# buscador de proyectos») no escriben ninguna de estas formas y no cuentan.
_FUENTE_CAIDA = (
    (re.compile(r"^\s*\[ERR\]\s+([\w.]+):\s*(.+)$", re.M), True),
    (re.compile(r"^\s*\[WARN\]\s+\w+\.(\w+):\s*(.+?)\.? Usando cache\.", re.M), True),
    (re.compile(r"^\s*\[WARN\]\s+([^:\n]+):\s*(.+(?:serie del|se usan los km del|se usa el) store.*)$", re.M), True),
    (re.compile(r"^\d\d:\d\d:\d\d ERROR\s+collectors\.\w+ — (?:consumo )?([^:\n]+?)(?: FAIL)?:\s*(.+)$", re.M), True),
    # Una cámara cuenta por cualquier error: si cambió el HTML, tampoco se ven sus comunicados.
    (re.compile(r"^\s*\[WARN\]\s+(apoyo/\w+):\s*(.+)$", re.M), False),
)
_SITIO = re.compile(r"https?://(?:www\.)?([\w.-]+)|host='(?:www\.)?([\w.-]+)'")
_VACIA = re.compile(r"respuesta vac[ií]a", re.I)
# Cómo nombra cada colector en el log a un indicador que en la web tiene otra clave.
_ALIAS = {"ICC UTDT": "icc_utdt", "Índice Líder UTDT": "indice_lider", "itvc_lider": "indice_lider",
          "Nowcast pobreza": "pobreza_nowcast", "IVI": "inseguridad", "concesiones": "concesiones_infraestructura"}


def fuentes_caidas(log: str) -> dict[str, dict]:
    """{sitio: {"sujetos": [...], "error": str}} de lo que no se pudo leer y quedó con el dato guardado."""
    vistos: list[tuple[str, str, str]] = []
    for patron, solo_red in _FUENTE_CAIDA:
        for m in patron.finditer(log):
            sujeto, msg = m.group(1).strip(), m.group(2).split(" -- se conservan")[0].strip()
            sujeto = sujeto.removesuffix(" serie")
            sujeto = _ALIAS.get(sujeto, sujeto)
            if sujeto in DEGRADACION_ESPERADA:
                continue
            if solo_red and not (RUIDO_DE_RED.search(msg) or _VACIA.search(msg)):
                continue
            s = _SITIO.search(msg)
            vistos.append(((s.group(1) or s.group(2)).lower() if s else "", sujeto, msg))
    con_sitio = {sujeto for sitio, sujeto, _ in vistos if sitio}
    salida: dict[str, dict] = {}
    for sitio, sujeto, msg in vistos:
        if not sitio and sujeto in con_sitio:
            continue                                # la misma falla, escrita sin la URL
        reg = salida.setdefault(sitio or sujeto, {"sujetos": [], "error": msg})
        if sujeto not in reg["sujetos"]:
            reg["sujetos"].append(sujeto)
    return salida


def problemas_fuentes(log: str) -> list[dict]:
    out = []
    for sitio, reg in sorted(fuentes_caidas(log).items()):
        camaras = [s.split("/", 1)[1] for s in reg["sujetos"] if s.startswith("apoyo/")]
        nombres = list(dict.fromkeys(f"«{rotulo(s)}»" for s in reg["sujetos"] if not s.startswith("apoyo/")))
        ve = []
        if nombres:
            ve.append(", ".join(nombres[:TOPE_ROTULOS]) + " con el último dato que se pudo leer")
        if camaras:
            ve.append("la postura de " + ", ".join(camaras) + " sin sus comunicados nuevos: no se detectan")
        error = _sin_rutas(reg["error"])[:150]
        out.append(_problema(
            f"fuente:{sitio}", "🟡", f"no se puede leer `{sitio}`", f"`{sitio}` se vuelve a leer", [
                f"*Qué ve la gente:* {'; '.join(ve)}.",
                f"*Por qué:* `{error}`.",
                "*Qué hacer:* abrir el sitio en un navegador. Si abre, está rechazando al colector y hay que "
                "leerlo por otra vía; si no abre, esperar. Ya no es un corte de una noche.",
            ], huella=sitio, umbral=UMBRAL_CORRIDAS_FUENTE))
    return out


_NO_COINCIDEN = re.compile(r"WARNING\s+collectors\.\w+ — (\w+): (.*no coinciden en .*)$", re.M)


def problemas_cotejo_fuentes(log: str) -> list[dict]:
    """Un dato que se lee por dos caminos y no da lo mismo (ADR-0457). Espera a la segunda corrida:
    mientras el organismo publica, un archivo puede salir antes que el otro."""
    return [_problema(
        f"cotejo-fuentes:{ind}", "🟡", f"«{rotulo(ind)}»: las dos fuentes no coinciden",
        f"«{rotulo(ind)}»: las dos fuentes vuelven a coincidir", [
            "*Qué ve la gente:* el dato de la API del INDEC.",
            f"*Por qué:* {msg[:200]}.",
            "*Qué hacer:* comparar las dos con el informe del INDEC y ver cuál está bien.",
        ], huella=ind, umbral=2) for ind, msg in dict(_NO_COINCIDEN.findall(log)).items()]


def midio_las_fuentes(log: str) -> bool:
    """¿Llegó la corrida al final de los colectores? Si se cortó antes, que una fuente no aparezca
    en el log no quiere decir que haya vuelto."""
    return bool(re.search(rf"^{_cmd('notice')}series exit=\d+", log, re.M))


# ── El espejo en BigQuery ────────────────────────────────────────────────────
#
# El paso de BigQuery corre con `continue-on-error`: publicar es el camino
# crítico y el archivo no puede frenarlo. El costo es que su falla no se ve en
# ningún lado — el workflow sale en verde. El 8-sep-2026 Google suspendió la
# cuenta de facturación por un pago rechazado; el export falló el 9 y el 10 con
# `billingNotEnabled` y nadie se enteró hasta que alguien preguntó. Las dos
# corridas quedaron fuera del archivo (se recuperan con bigquery_backfill.py
# porque el snapshot sí se commiteó, pero eso hay que saberlo para hacerlo).

ERROR_BIGQUERY = re.compile(r"^\s*(ERROR:.+|EXPORT A BIGQUERY: FALLÓ.*)$", re.M)
SIN_CLAVE_BIGQUERY = re.compile(rf"^{_cmd('warning')}Sin GCP_SA_KEY", re.M)

PISTAS_BIGQUERY = {
    "billingNotEnabled": ("La cuenta de facturación del proyecto está apagada o "
                          "suspendida (mirá el mail de Google Cloud). Sin facturación "
                          "BigQuery no acepta el DELETE que hace idempotente la carga."),
    "invalid_grant": "La clave de la service account (GCP_SA_KEY) venció o fue revocada.",
}


def analizar_bigquery(log: str, estado: str) -> list[str]:
    """Motivos para avisar del espejo en BigQuery. Vacío = quedó archivado.

    `estado` es `steps.<id>.outcome`: con continue-on-error, `outcome` guarda
    la falla real y `conclusion` la disfraza de success.
    """
    if SIN_CLAVE_BIGQUERY.search(log):
        return ["La corrida *no quedó archivada en BigQuery*: falta el secreto "
                "`GCP_SA_KEY`, el paso se saltea sin escribir nada."]
    if estado != "failure":
        return []

    m = ERROR_BIGQUERY.search(log)
    if m:
        detalle = m.group(1).strip()
        pista = ""
        for clave, texto in PISTAS_BIGQUERY.items():
            if clave in log:
                pista = texto
                break
        cabeza = f"La corrida *no quedó archivada en BigQuery*: `{detalle[:220]}`"
        return [cabeza + (f"\n    {pista}" if pista else "")
                + "\n    El snapshot sí se publicó y commiteó: cuando vuelva, se recupera con "
                  "`bigquery_backfill.py`."]

    fin = cola(log, 3)
    texto = ("La corrida *no quedó archivada en BigQuery* y el log no dice una causa "
             "conocida; el final dice:")
    return [texto + "".join(f"\n    > {l[:200]}" for l in fin)
            if fin else texto.replace("; el final dice:", ".")]


# Presupuesto de líneas del 🔴: las causas reales y los cotejos pendientes van
# en secciones separadas, cada una con su tope, para que muchos de una clase
# nunca escondan a la otra. La causa de la falla no se repite a la noche
# siguiente; el cotejo sí, así que es la causa la que no puede quedar afuera.
TOPE_CAUSAS = 5
TOPE_COTEJOS = 3


def _seccion(cuerpo: list[str], titulo: str, items: list[str], tope: int) -> None:
    if not items:
        return
    cuerpo.append(titulo)
    cuerpo += [f"• {m}" for m in items[:tope]]
    if len(items) > tope:
        cuerpo.append(f"  …y {len(items) - tope} más, en el run.")


def _reporte(a, pasos, motivos, cols, resumen, fin, cotejos=()) -> int:
    """El cuerpo del issue: el mismo diagnóstico, más largo y en markdown.

    Acá sí conviene ser verboso — el issue es el registro y se lee después,
    a veces semanas más tarde, cuando nadie se acuerda de qué pasaba esa noche.
    """
    from datetime import datetime, timezone
    out = [f"La corrida del {MONITOR} del {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} falló."]
    if a.estado == "cancelled":
        out.append("\n> **El job fue cancelado, no falló.** O se comió el tope de 45 "
                   "minutos, o lo cortó alguien. Un job cancelado suele no dejar causa "
                   "en el log: lo que importa es dónde se quedó.")
    if a.fallas > 1:
        out.append(f"\n> **Corrida caída nº {a.fallas}** desde que se abrió este aviso. "
                   f"Si el motivo de abajo es el mismo que el del comentario anterior, "
                   f"es UNA falla que sigue abierta, no {a.fallas} fallas distintas.")

    out.append("\n## Pasos que fallaron\n")
    out += [f"- {p_}" for p_ in pasos] or ["- (no se pudo determinar el paso)"]

    out.append("\n## Qué falló, en concreto\n")
    if motivos:
        for m in motivos:
            cabeza, _, cola = m.partition("\n")
            out.append(f"- `{cabeza}`")
            if cola.strip():
                out.append(f"  > {cola.strip()}")
    elif fin:
        out.append("No se reconoció una causa conocida. El final del log:\n")
        out.append("```\n" + "\n".join(fin) + "\n```")
    else:
        out.append("_No se pudo leer la causa del log. Está en el run._")
    if resumen:
        out.append(f"\nFalló **{resumen}**.")

    if cotejos:
        out.append("\n## Cotejo manual pendiente\n")
        for m in cotejos:
            cabeza, _, cola = m.partition("\n")
            out.append(f"- `{cabeza}`")
            if cola.strip():
                out.append(f"  > {cola.strip()}")

    out.append("\n## Qué sí anduvo\n")
    if cols:
        glifo = {0: "todo fresco", 1: "mixto fresco/caché", 2: "todo caché — fuente caída"}
        out += [f"- `{n}` → {glifo.get(c, f'exit={c}')}" for n, c in cols]
        out.append("\nLos colectores usan el exit code como dato, no como error: "
                   "un `1` es normal (SAIJ bloquea a los runners casi todas las noches).")
    else:
        out.append("_Sin log de colectores: la corrida se cortó antes o no se pudo leer._")

    out.append("\n## Qué está viendo la gente\n")
    out.append("El snapshot **no se publicó**: el seguimiento diario sigue mostrando el anterior"
               + (f", generado el {a.sirviendo}" if a.sirviendo else "") + f" ({DIARIO_URL}).")
    out.append(f"El informe del mes ({MONITOR_URL}) no cambia con esto: es la foto congelada del mes.")
    out.append("No hay un dato malo publicado — hay un dato viejo.")
    out.append(f"\n{a.url}\n\nEste issue se cierra solo cuando una corrida vuelva a "
               "terminar bien.")
    print("\n".join(out))
    return 0


# ── Un hilo por problema (ADR-0309) ──────────────────────────────────────────
#
# Hasta septiembre de 2026 cada corrida posteaba su aviso suelto: la misma falla
# de `produccion_legislativa` salió tres noches seguidas como tres mensajes
# idénticos, y cuando se arregló no dijo nada — el silencio de una corrida
# limpia no se distingue de un bot que no corrió. El 🟢 existía, pero sólo
# para el 🔴 y como mensaje suelto.
#
# Ahora cada problema tiene una clave estable y un mensaje raíz:
#   · aparece        → mensaje nuevo en el canal
#   · sigue abierto  → se EDITA la raíz ("lleva N corridas"); si cambia el
#                      diagnóstico, respuesta en el hilo. Nada nuevo en el canal,
#                      salvo el recordatorio de un 🔴 cada RECORDAR_CADA corridas.
#   · desaparece     → la raíz pasa a ✅ y se responde en el hilo («✅ se
#                      resolvió…»). La respuesta sale TAMBIÉN al canal sólo si
#                      el problema era 🔴 (ADR-0350): un 🟡 resuelto no le pide
#                      nada a nadie.
#
# Y tres reglas de ADR-0350 para que al canal llegue sólo lo accionable:
#   · ≥ UMBRAL_CAUSA_COMUN indicadores con el mismo error de código son UN
#     problema (`causa:<firma>`), no N;
#   · una fuente caída entera o un presupuesto agotado salen al canal recién
#     en la corrida UMBRAL_CORRIDAS_FUENTE seguida (antes: sólo log/issue);
#   · los cotejos de COTEJO_SE_RESUELVE_SOLO no van a Slack.
#
# El estado (clave → ts, desde, corridas, huella) vive en la cache de Actions y
# no en git: una corrida caída no llega a commitear y es justo la que avisa.

ART = ZoneInfo("America/Argentina/Buenos_Aires")
RAIZ = Path(__file__).resolve().parents[1]
DATOS_TS = RAIZ / "web" / "src" / "lib" / "datos.ts"
SNAPSHOT = RAIZ / "web" / "src" / "data" / "informe.json"
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()


def _fecha(d: datetime | None = None) -> str:
    d = d or datetime.now(ART)
    return f"{d.day}-{MESES[d.month - 1]}"


def rotulo(indicador: str) -> str:
    """El nombre que ve la gente en la card, de la tabla LABELS de datos.ts."""
    try:
        m = re.search(r"(?<![\w])" + re.escape(indicador) + r':\s*"([^"]+)"',
                      DATOS_TS.read_text(encoding="utf-8"))
    except OSError:
        m = None
    return m.group(1) if m else indicador


def _ultimo_dato(indicador: str) -> str:
    try:
        cints = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["cinturones"]
    except (OSError, ValueError, KeyError):
        return ""
    for c in cints.values():
        ind = (c.get("indicadores") or {}).get(indicador)
        if isinstance(ind, dict) and ind.get("fecha_dato"):
            try:
                d = datetime.strptime(str(ind["fecha_dato"])[:10], "%Y-%m-%d")
            except ValueError:
                return ""
            # Un dato mensual viene fechado el 1: «1-ago» sugeriría un día.
            return (f"{MESES[d.month - 1]}-{d.year}" if d.day == 1
                    else f"{d.day}-{MESES[d.month - 1]}-{d.year}")
    return ""


def _problema(clave, glifo, titulo, resuelto, cuerpo, huella=None, umbral=1) -> dict:
    """`titulo` dice el problema; `resuelto`, cómo se lee cuando se arregla.

    `umbral`: desde qué corrida seguida sale al canal (1 = en la primera).
    """
    return dict(clave=clave, glifo=glifo, titulo=titulo, resuelto=resuelto, cuerpo=list(cuerpo),
                huella=huella if huella is not None else "\n".join(cuerpo), umbral=umbral)


def _problema_causa_comun(firma: str, miembros: list[tuple[str, str]]) -> dict:
    """N indicadores frenados por el mismo error de código: un solo problema."""
    n = len(miembros)
    rotulos = [f"«{rotulo(s)}»" for s, _ in miembros]
    lista = ", ".join(rotulos[:TOPE_ROTULOS])
    if n > TOPE_ROTULOS:
        lista += f" y {n - TOPE_ROTULOS} más"
    sujeto, detalle = miembros[0]
    titulo = (f"{n} indicadores no se actualizan por el mismo error de código: `{firma[:120]}`"
              if n > 1 else
              f"1 indicador no se actualiza por un error de código: `{firma[:120]}`")
    return _problema(
        f"causa:{firma}", "🟡", titulo,
        "vuelven a actualizarse los indicadores frenados por un mismo error de código", [
            f"*Qué ve la gente:* {lista} {'siguen' if n > 1 else 'sigue'} mostrando su último dato bueno. "
            "No hay dato malo: hay dato viejo.",
            f"*Por qué:* {'todos fallaron' if n > 1 else 'falló'} con el mismo error, que no es de red: "
            f"es un solo problema del código, no {n} fuentes caídas. Por ejemplo, `{sujeto}`: `{_sin_rutas(detalle)[:150]}`.",
            "*Qué hacer:* arreglar ese error una vez, en el código. Las series quedan congeladas hasta entonces.",
        ], huella=f"causa:{firma}")


def problemas_degradado(log: str, log_bq: str = "", estado_bq: str = "",
                        abiertos=()) -> list[dict]:
    """Cada degradación inesperada como un problema con clave estable.

    `abiertos` son las claves con hilo abierto: un grupo por causa común que ya
    tiene hilo sigue agrupado aunque se achique por debajo del umbral, así se
    edita su raíz en vez de cerrarlo y abrir un hilo por indicador.
    """
    eventos = list(_eventos(log))
    por_firma: dict[str, list[tuple[str, str]]] = {}
    for tipo, sujeto, detalle in eventos:
        if tipo == "err":
            por_firma.setdefault(firma_error(detalle), []).append((sujeto, detalle))
    agrupadas = {f for f, ms in por_firma.items()
                 if len(ms) >= UMBRAL_CAUSA_COMUN or f"causa:{f}" in abiertos}
    # Un colector que agota el presupuesto se mapea a exit=2 en el workflow: es
    # el mismo evento, no una fuente caída aparte.
    sin_tiempo = {s for t, s, _ in eventos if t == "presupuesto"}

    out = []
    for tipo, sujeto, detalle in eventos:
        if tipo == "err" and firma_error(detalle) in agrupadas:
            firma = firma_error(detalle)
            if por_firma.get(firma) is not None:
                out.append(_problema_causa_comun(firma, por_firma.pop(firma)))
            continue
        if tipo == "err":
            dato = _ultimo_dato(sujeto)
            out.append(_problema(
                f"err:{sujeto}", "🟡", f"«{rotulo(sujeto)}» no se está actualizando",
                f"«{rotulo(sujeto)}» vuelve a actualizarse", [
                    f"*Qué ve la gente:* la card sigue mostrando su último dato bueno"
                    + (f" (dato de {dato})" if dato else "") + ". No hay dato malo: hay dato viejo.",
                    f"*Por qué:* `{sujeto}` falló con `{detalle[:150]}`, que no es un error de red: "
                    "casi seguro es del código, no de la fuente.",
                    "*Qué hacer:* revisar el colector en el run. La serie queda congelada hasta que se arregle.",
                ], huella=f"{sujeto}:{detalle[:150]}"))
        elif tipo == "caida":
            if sujeto in sin_tiempo:
                continue
            out.append(_problema(
                f"caida:{sujeto}", "🟡", f"el colector `{sujeto}` no trae nada fresco",
                f"el colector `{sujeto}` vuelve a traer datos", [
                    f"*Qué ve la gente:* las cards de `{sujeto}` muestran su último dato bueno.",
                    "*Por qué:* no pudo traer ningún dato nuevo (exit=2): la fuente está caída entera.",
                    "*Qué hacer:* mirar la fuente en el run: ya no es un corte de una noche.",
                ], huella=sujeto, umbral=UMBRAL_CORRIDAS_FUENTE))
        else:
            out.append(_problema(
                f"presupuesto:{sujeto}", "🟡", f"`{sujeto}` se queda sin tiempo y usa caché",
                f"`{sujeto}` vuelve a terminar a tiempo", [
                    "*Qué ve la gente:* lo que no llegó a traer queda con el dato anterior.",
                    f"*Por qué:* `{sujeto}` agotó su presupuesto de tiempo.",
                    "*Qué hacer:* ver en el run qué fuente se colgó: ya no es un corte de una noche.",
                ], huella=sujeto, umbral=UMBRAL_CORRIDAS_FUENTE))

    por_indicador: dict[str, list[dict]] = {}
    for d in datos_cotejo(log):
        if cotejo_callado(d):
            print(f"[aviso] cotejo que se resuelve solo, no va a Slack: {d['indicador']} · {d['registro']}")
            continue
        por_indicador.setdefault(d["indicador"], []).append(d)
    for ind, items in por_indicador.items():
        n = len(items)
        cuerpo = [
            "*Qué ve la gente:* nada todavía: estos registros no entran al cálculo hasta cotejarlos.",
            f"*Qué hacer:* {items[0]['motivo']}",
        ]
        cuerpo += [f"• `{d['registro']}` — {d['fuente']}" for d in items[:TOPE_COTEJOS]]
        if n > TOPE_COTEJOS:
            cuerpo.append(f"  …y {n - TOPE_COTEJOS} más, en el run.")
        out.append(_problema(
            f"cotejo:{ind}", "🟡",
            f"«{rotulo(ind)}» tiene {n} registro{'s' if n > 1 else ''} para cotejar a mano",
            f"«{rotulo(ind)}» ya no tiene registros para cotejar", cuerpo, huella="\n".join(sorted(d["registro"] for d in items))))

    out += problemas_fuentes(log)
    out += problemas_cotejo_fuentes(log)

    archivo = analizar_bigquery(log_bq, estado_bq)
    if archivo:
        out.append(_problema(
            "bigquery", "🟡", "la corrida no queda en el archivo histórico (BigQuery)",
            "la corrida vuelve a quedar en el archivo histórico", ["*Qué ve la gente:* nada: el seguimiento diario está al día y el informe del mes no depende de esta corrida."] + [f"*Por qué:* {m}" for m in archivo],
            huella="bigquery"))
    return out


def _cargar(ruta: str) -> dict:
    if ruta and os.path.exists(ruta):
        try:
            return json.loads(Path(ruta).read_text(encoding="utf-8"))
        except ValueError:
            print(f"[aviso] estado ilegible en {ruta}: se arranca de cero", file=sys.stderr)
    return {"problemas": {}}


def _pie(reg: dict, url: str) -> str:
    lleva = f" · lleva {reg['corridas']} corridas" if reg["corridas"] > 1 else ""
    run = f" · <{url}|ver la corrida>" if url else ""
    return f"_Desde el {reg['desde']}{lleva}._{run}"


def _texto_raiz(reg: dict, url: str) -> str:
    return "\n".join([_cabecera(reg["glifo"], reg["titulo"]), *reg["cuerpo"], _pie(reg, url)])


def _corridas(n: int) -> str:
    return f"{n} corrida{'s' if n > 1 else ''}"


def _texto_resuelto(reg: dict) -> str:
    """La raíz, una vez cerrada: qué se arregló, cuánto duró y qué había sido."""
    porque = [l for l in reg["cuerpo"] if l.startswith("*Por qué:*")] or reg["cuerpo"][:1]
    return "\n".join([
        _cabecera("✅", reg.get("resuelto") or f"se resolvió: {reg['titulo']}"),
        f"_Estuvo abierto del {reg['desde']} al {_fecha()} · {_corridas(reg['corridas'])} con el problema._",
        f"> _Era:_ {reg['titulo']}",
        *[f"> {l}" for l in porque],
    ])


# Una edición no notifica a nadie: del 12 al 15-oct-2026 la corrida nocturna
# cayó cuatro noches y el 🔴 se fue editando («lleva 4 corridas») sin que nadie
# se enterara (ADR-0357). Un 🔴 que sigue abierto responde en su hilo, también
# al canal, en la corrida RECORDAR_CADA y en cada múltiplo. Un 🟡 no: su raíz
# editada alcanza.
RECORDAR_CADA = 3


def _recordatorio(reg: dict, url: str) -> str | None:
    if reg.get("glifo") != "🔴" or reg["corridas"] % RECORDAR_CADA:
        return None
    gente = [l for l in reg["cuerpo"] if l.startswith("*Qué ve la gente:*")]
    return "\n".join([
        _cabecera("🔴", f"sigue: {reg['titulo']}"),
        f"_Lleva {_corridas(reg['corridas'])} seguidas, desde el {reg['desde']}._",
        *gente,
        *([f"<{url}|ver la corrida>"] if url else []),
    ])


def _destino_cierre(reg: dict) -> dict:
    """Dónde va el ✅ (ADR-0350). La raíz se edita siempre; la respuesta sale
    también al canal sólo si el problema era 🔴 (la corrida nocturna caída es
    🔴). Un 🟡 que se resuelve no le pide nada a nadie: su ✅ queda en el hilo,
    y la raíz editada alcanza para el que lo esté siguiendo."""
    return {"thread_ts": reg["ts"], **({"reply_broadcast": True} if reg.get("glifo") == "🔴" else {})}


def sincronizar(ruta: str, actuales: list[dict], alcance, url: str = "") -> int:
    """Lleva cada problema a su hilo. `alcance(clave)` dice qué claves pudo
    medir esta corrida: sólo esas se pueden dar por resueltas. Una corrida
    caída no mide las degradaciones, así que no las cierra."""
    estado = _cargar(ruta)
    abiertos = estado.setdefault("problemas", {})
    vistas = set()
    for p in actuales:
        clave = p["clave"]
        vistas.add(clave)
        reg = abiertos.get(clave)
        umbral = p.get("umbral", 1)
        if reg:
            reg["corridas"] += 1
            reg.pop("cierre_publicado", None)       # volvió antes de terminar de cerrarse
            cambio = p["huella"] != reg["huella"]
            reg.update(glifo=p["glifo"], titulo=p["titulo"], resuelto=p["resuelto"],
                       cuerpo=p["cuerpo"], huella=p["huella"], umbral=umbral)
            if not reg.get("ts"):
                # Todavía no salió al canal (ADR-0350): sale cuando llega al umbral.
                if reg["corridas"] >= umbral:
                    reg["ts"] = publicar(_texto_raiz(reg, url))
                else:
                    print(f"[aviso] {clave}: corrida {reg['corridas']} de {umbral}; todavía no va a Slack")
                continue
            if editar(reg["ts"], _texto_raiz(reg, url)) in RAIZ_PERDIDA:
                # Sin raíz el problema quedaría mudo: se abre otra con todo el cuerpo.
                ts = publicar(_texto_raiz(reg, url))
                if ts:
                    reg["ts"] = ts
                continue
            if cambio:
                publicar("\n".join(["*Cambió el diagnóstico:*", *p["cuerpo"]]
                                   + ([f"<{url}|ver la corrida>"] if url else [])),
                         thread_ts=reg["ts"])
            recordatorio = _recordatorio(reg, url)
            if recordatorio:
                publicar(recordatorio, thread_ts=reg["ts"], reply_broadcast=True)
            continue
        reg = dict(desde=_fecha(), corridas=1, glifo=p["glifo"], titulo=p["titulo"],
                   resuelto=p["resuelto"], cuerpo=p["cuerpo"], huella=p["huella"], umbral=umbral)
        if umbral > 1:
            abiertos[clave] = {**reg, "ts": ""}
            print(f"[aviso] {clave}: corrida 1 de {umbral}; todavía no va a Slack")
            continue
        ts = publicar(_texto_raiz(reg, url))
        if ts:                              # si Slack no respondió, se reintenta como nuevo
            abiertos[clave] = {**reg, "ts": ts}

    for clave in [c for c in abiertos if alcance(c) and c not in vistas]:
        reg = abiertos[clave]
        if not reg.get("ts"):
            # Se fue antes de llegar al canal: no hay nada que cerrar.
            print(f"[aviso] {clave}: se resolvió solo antes del umbral, sin aviso")
            del abiertos[clave]
            continue
        # Dos pasos, y cada uno se reintenta por separado: el aviso en el canal
        # no se repite si lo que falló fue sólo la edición de la raíz.
        if not reg.get("cierre_publicado"):
            if not publicar(
                _cabecera("✅", reg.get("resuelto") or f"se resolvió: {reg['titulo']}")
                + f"\nAnduvo en la corrida del {_fecha()}, después de {_corridas(reg['corridas'])} con el problema."
                + (f" <{url}|ver la corrida>" if url else ""),
                **_destino_cierre(reg)):
                continue                    # sin confirmación queda abierto y se reintenta
            reg["cierre_publicado"] = True
        error = editar(reg["ts"], _texto_resuelto(reg))
        if not error or error in RAIZ_PERDIDA:
            del abiertos[clave]

    if ruta:
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        Path(ruta).write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def _corte_despues_de_publicar(a, pasos: list[str]) -> dict:
    """El job se cortó con el snapshot ya en main (14-sep-2026: el tope de 45
    minutos lo cortó en el espejo a BigQuery). Decir «no publicó» sería falso:
    el Monitor está al día, lo que falta es lo que venía después del commit.
    Por eso es 🟡 y cierra el hilo `corrida` si había uno abierto."""
    pendientes = ", ".join(pasos) or "no se pudo determinar"
    cuerpo = [
        f"*Qué ve la gente:* <{DIARIO_URL}|el seguimiento diario> está al día"
        + (f" (corrida {a.sirviendo})" if a.sirviendo else "") + ": la corrida sí publicó.",
        f"*Qué quedó sin hacer:* {pendientes}.",
        "*Qué hacer:* si faltó BigQuery, la corrida se recupera con `bigquery_backfill.py`. "
        "Si se repite, la corrida está rozando el tope de 45 minutos: mirar qué paso se alargó.",
    ]
    if a.estado == "cancelled":
        cuerpo.insert(1, CANCELADO)
    return _problema("cierre", "🟡", "la corrida publicó, pero se cortó antes de terminar",
                     "la corrida vuelve a terminar completa", cuerpo, huella=pendientes)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("modo", choices=["fallo", "reporte", "recuperado", "degradado"])
    p.add_argument("--url", default=os.environ.get("RUN_URL", ""))
    p.add_argument("--pasos", default="")
    p.add_argument("--log", default="")
    p.add_argument("--gates", default="", help="log del gate y de pytest")
    p.add_argument("--bigquery", default="", help="log del espejo en BigQuery")
    p.add_argument("--bigquery-estado", default="",
                   help="steps.bigquery.outcome: success | failure | skipped")
    p.add_argument("--fallas", type=int, default=1,
                   help="cuántas corridas caídas seguidas lleva el aviso abierto")
    p.add_argument("--estado", default="failure", help="job.status: failure | cancelled")
    p.add_argument("--sirviendo", default="", help="generated_at de lo que está en producción")
    p.add_argument("--publico", action="store_true",
                   help="el job se cortó DESPUÉS de dejar el snapshot en main")
    p.add_argument("--archivo-estado", default="",
                   help="JSON con los hilos abiertos (ADR-0309); sin él, cada aviso sale suelto")
    a = p.parse_args()

    if a.modo in ("fallo", "reporte"):
        pasos = [l.lstrip("- ").strip() for l in a.pasos.splitlines() if l.strip()]
        texto_gates = _leer(a.gates)
        texto_cols = _leer(a.log)
        motivos = causas(texto_gates + "\n" + texto_cols)
        cotejos = avisos_cotejo(texto_gates + "\n" + texto_cols)
        cols = colectores(texto_cols)
        resumen = resumen_pytest(texto_gates)

        if a.modo == "reporte":
            # El issue es el registro: lleva todos los cotejos, también los que
            # se resuelven solos y no van a Slack.
            return _reporte(a, pasos, motivos, cols, resumen,
                            cola(texto_gates or texto_cols), cotejos)
        cotejos = avisos_cotejo_slack(texto_gates + "\n" + texto_cols)

        cancelado = a.estado == "cancelled"
        if a.publico:
            return sincronizar(a.archivo_estado, [_corte_despues_de_publicar(a, pasos)],
                               lambda c: c in ("corrida", "cierre"), a.url)
        cuerpo = []
        if cancelado:
            cuerpo.append(CANCELADO)
        cuerpo.append("*Paso:* " + (", ".join(pasos) or "no se pudo determinar"))
        if motivos:
            _seccion(cuerpo, "*Qué falló:*", motivos, TOPE_CAUSAS)
        else:
            fin = cola(texto_gates or texto_cols)
            if fin:
                cuerpo.append("*No se reconoció una causa; el final del log dice:*")
                cuerpo += [f"> {l[:200]}" for l in fin[-3:]]
            else:
                cuerpo.append("_No se pudo leer la causa del log; está en el run._")
        if resumen:
            cuerpo.append(f"*Pruebas:* falló {resumen}.")
        if cols:
            cuerpo.append(f"*Colectores:* {_linea_colectores(cols)}.")
        _seccion(cuerpo, "*Cotejo manual pendiente:*", cotejos, TOPE_COTEJOS)
        cuerpo.append(
            f"*Qué ve la gente:* <{DIARIO_URL}|el seguimiento diario> sigue mostrando la corrida anterior"
            + (f" ({a.sirviendo})" if a.sirviendo else "")
            + f". <{MONITOR_URL}|El informe del mes> no cambia: es la foto congelada del mes."
            + " No hay dato malo publicado: hay dato viejo."
        )
        cuerpo.append("*Qué hacer:* el diagnóstico completo está en el issue `pipeline-caido` y en el run.")
        titulo = ("la corrida nocturna se corta sin publicar" if cancelado
                  else "la corrida nocturna falla y no publica")
        corrida = _problema("corrida", "🔴", titulo, "la corrida nocturna vuelve a publicar", cuerpo,
                            huella="\n".join(pasos + motivos) or titulo)
        # Una corrida caída también cuenta las fuentes (ADR-0454): del 24 al 28-dic-2026 cinco noches
        # sin publicar habrían dejado el conteo quieto. Las demás degradaciones siguen sin medirse.
        midio = midio_las_fuentes(texto_cols)
        return sincronizar(a.archivo_estado, [corrida, *problemas_fuentes(texto_cols)],
                           lambda c: c == "corrida" or (midio and c.startswith("fuente:")), a.url)

    if a.modo == "recuperado":
        return sincronizar(a.archivo_estado, [], lambda c: c == "corrida", a.url)

    # Una corrida que publicó midió todo: lo que no aparece, incluida la
    # corrida caída de antes, se da por resuelto.
    return sincronizar(
        a.archivo_estado,
        problemas_degradado(_leer(a.log), _leer(a.bigquery), a.bigquery_estado,
                            abiertos=set(_cargar(a.archivo_estado).get("problemas", {}))),
        lambda c: True, a.url)


if __name__ == "__main__":
    raise SystemExit(main())
