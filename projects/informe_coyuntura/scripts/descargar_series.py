"""
descargar_series.py — Descarga series históricas por cinturón a CSV
Salida: output/series/macro.csv | politica.csv | vida_cotidiana.csv | gestion.csv
Columnas: fecha, indicador, valor, fuente
"""
import importlib.util
import sys
import csv
import io
import json
import re
import os
import time
import signal
import calendar
import functools
from urllib.parse import urljoin
import requests

import datos_gob
import urllib3
from contextlib import contextmanager
from datetime import datetime, timedelta, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import comarb    # recaudación provincial (Convenio Multilateral) + el cálculo de la base imponible
import macro     # reutiliza el parser SDDS y las constantes del balance (reservas netas)
import gestion   # reutiliza el lector del sheet oficial del RIGI + fechas del BO
import politica  # reutiliza la reconstrucción histórica del Votómetro
import itvc      # fórmula única de asequibilidad tarifaria (ADR-0235)


_VIDA_DIR = Path(__file__).parent / "vida_cotidiana"
_CONFIG_VIDA = None


def _entrar_a_vida_cotidiana() -> None:
    """Pone `scripts/vida_cotidiana/` en sys.path. El `config` correcto lo
    garantiza `@_con_config_de_vida`, que envuelve a toda función que llama a
    ésta."""
    sys.path.insert(0, str(_VIDA_DIR))                  # mismo orden que antes:
    sys.path.insert(0, str(_VIDA_DIR / "collectors"))   # collectors queda primero


def _config_de_vida():
    global _CONFIG_VIDA
    if _CONFIG_VIDA is None:
        spec = importlib.util.spec_from_file_location("config", _VIDA_DIR / "config.py")
        assert spec is not None and spec.loader is not None
        _CONFIG_VIDA = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_CONFIG_VIDA)
    return _CONFIG_VIDA


def _con_config_de_vida(fn):
    """Durante la llamada, `config` es el de vida cotidiana; al salir, vuelve el
    que estaba.

    Vida cotidiana tiene su propio `config.py`, y la raíz del proyecto otro con
    el mismo nombre. Python los distingue sólo por el nombre: si el de la raíz
    ya está en `sys.modules["config"]` —lo cargan publicar.py, generar_informe.py
    o validacion_externa.py—, los `from config import ...` de los colectores de
    vida reciben ése y fallan con `cannot import name`. Como este script
    conserva las filas anteriores ante cualquier error, eso congela las series
    sin que la corrida falle: pasó el 21-sep-2026 con ~22 series.

    Se restaura al salir porque el mismo choque existe al revés: un proceso que
    después necesite el `config` de la raíz (pytest corre todo en uno) no puede
    quedarse con el de vida. tests/test_config_de_vida_no_se_pisa.py lo prueba
    en los dos sentidos."""
    @functools.wraps(fn)
    def envuelta(*args, **kwargs):
        previo = sys.modules.get("config")
        # también sys.path: `_entrar_a_vida_cotidiana` pone las carpetas de vida
        # primero, y si quedaran ahí el próximo `import config` sin módulo
        # cargado encontraría el de vida en vez del de la raíz
        ruta_previa = list(sys.path)
        sys.modules["config"] = _config_de_vida()
        try:
            return fn(*args, **kwargs)
        finally:
            sys.path[:] = ruta_previa
            if previo is None:
                sys.modules.pop("config", None)
            else:
                sys.modules["config"] = previo
    return envuelta

sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OUTPUT_DIR = Path("output/series")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

HTTP_TIMEOUT = 20
HTTP_HEADERS = {"User-Agent": "CIGOB-InformeCoyuntura/1.0"}
INDEC_BASE   = "https://apis.datos.gob.ar/series/api/series/"
BCRA_BASE    = "https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias"
INDICADORES_SUSTITUIDOS = {
    "desequilibrio_monetario": {"presion_dolarizacion", "dolarizacion_depositos"},
    # ADR-0249: el indicador se llamaba `pluriempleo` y medía otra cosa. Es un
    # cambio de nombre, no un indicador nuevo: la clave vieja se purga del CSV
    # para que no queden las dos como si fueran series distintas.
    "subocupacion_demandante": {"pluriempleo"},
}

# ── Presupuesto de tiempo por indicador (ADR-0173) ────────────────────────────
# El pipeline no tenía ninguna defensa contra una fuente LENTA. Las que fallan
# están cubiertas hace rato (exit codes como dato, ADR-0133, carry-forward);
# una que tarda se comía el presupuesto entero del job y dejaba sin correr al
# gate, a los tests y al commit. El 5-ago-2026 dos corridas murieron así, con
# Trends haciendo backoff: 30 y 45 minutos, cero publicado.
#
# El presupuesto va acá y no en el workflow a propósito. `write_csv` escribe UN
# CSV POR CINTURÓN a medida que los termina, así que matar el script desde
# afuera deja unos cinturones frescos y otros de ayer — cards nuevas contra
# series viejas, que es el falso G3 documentado en CLAUDE.md (2026-07-09). Por
# indicador, en cambio, el corte cae dentro del try/except que ya existe y sólo
# ese indicador conserva sus filas previas.
PRESUPUESTO_INDICADOR_DEFAULT = 300      # 5 min: holgado para una fuente sana
PRESUPUESTO_INDICADOR = {
    # Caminan actas de a una desde el id más reciente: son lentas por diseño,
    # no por estar colgadas.
    "cohesion_bloque": 900,
    "votos_sobre_bancas": 900,
    "alineamiento_senadores_prov": 900,
    "veto_quorum": 600,
    "comisiones_caidas": 600,
    # Arma la canasta de Trends por tandas, que es justo lo que rate-limitea.
    "sentimiento_digital": 600,
    # Lista todos los decretos mes a mes desde enero de 2023 (para encontrar
    # los DNU que no dicen «necesidad y urgencia») y lee el original de cada
    # candidato y la ficha de cada ley de tratado recortada (ADR-0415).
    "ratio_dnu": 900,
}


# ── Presupuesto TOTAL del script (18-nov-2026) ────────────────────────────────
# Los presupuestos por indicador suman más que lo que el workflow le da al paso
# (35 min): sólo los de Diputados y DNU llegan a 80. El 18-nov cohesion_bloque
# tardó 17 min, el `timeout` del workflow mató el script antes de llegar a vida
# cotidiana y brecha_salario_cbt quedó con la serie de ayer contra la card de
# hoy (G3, la noche entera sin publicar). Con un tope propio, un poco por debajo
# del de afuera, cada indicador recibe a lo sumo lo que queda: lo que no entra
# conserva sus filas previas y el script llega igual a escribir cada CSV.
# `PRESUPUESTO_SERIES_S` lo fija el workflow; sin él (corrida a mano) no hay tope.
_FIN_TOTAL: float | None = None
_MARGEN_FINAL_S = 60     # para escribir el último CSV antes del corte de afuera


def fijar_presupuesto_total(segundos: float | None) -> None:
    global _FIN_TOTAL
    _FIN_TOTAL = None if not segundos else time.monotonic() + float(segundos)


def orden_cinturones(cinturones: list) -> list:
    """Política va última: sus scrapers (Diputados, DNU) son los lentos, y si el
    tiempo no alcanza que se quede corta ella y no los cinturones de atrás."""
    return sorted(cinturones, key=lambda c: c == "politica")


def segundos_para(nombre: str) -> int:
    """El presupuesto de un indicador: el suyo, recortado a lo que queda del
    total. 0 o menos = no hay tiempo, no se arranca."""
    propio = PRESUPUESTO_INDICADOR.get(nombre, PRESUPUESTO_INDICADOR_DEFAULT)
    if _FIN_TOTAL is None:
        return propio
    return int(min(propio, _FIN_TOTAL - time.monotonic() - _MARGEN_FINAL_S))


class TiempoAgotado(Exception):
    """Un indicador agotó su presupuesto. Es una condición de FUENTE (lenta),
    no un error del script: se trata igual que una fuente caída."""


@contextmanager
def presupuesto(segundos: int):
    """Corta el bloque a los `segundos`. Usa SIGALRM, que interrumpe el código
    bloqueado de verdad; un timeout por hilo no puede matar al worker y lo
    dejaría corriendo, que es exactamente lo que se quiere evitar.

    Sin SIGALRM (Windows, donde se desarrolla) no hay presupuesto y el bloque
    corre entero: el pipeline corre en ubuntu-latest, que es donde importa."""
    if segundos <= 0 or not hasattr(signal, "SIGALRM"):
        yield
        return

    def _vencido(_signum, _frame):
        raise TiempoAgotado(f"presupuesto de {segundos}s agotado")

    previo = signal.signal(signal.SIGALRM, _vencido)
    signal.alarm(segundos)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previo)


def _filas_previas(cinturon: str, indicadores: set) -> list:
    """Filas que el CSV del cinturón ya tenía para `indicadores`.

    Sin esto, un fetcher caído no aporta filas y la escritura completa
    (merge=False) borra esa serie del CSV entero: el indicador desaparece del
    gráfico en silencio en vez de conservar su último valor bueno. Es la misma
    forma del bug de sentimiento_digital que documenta CLAUDE.md, del otro lado
    del pipeline."""
    path = OUTPUT_DIR / f"{cinturon}.csv"
    if not path.exists() or not indicadores:
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        filas = [r for r in list(csv.reader(f))[1:] if len(r) > 1 and r[1] in indicadores]
    # Una serie que cambió de cinturón trae su historia en el CSV viejo: si el
    # primer fetch después de la mudanza falla, se busca allá (icg_utdt pasó de
    # gestión a vida_cotidiana en ADR-0345).
    faltan = indicadores - {r[1] for r in filas}
    for viejo, claves in MUDANZAS_DE_CINTURON.get(cinturon, {}).items():
        buscar = faltan & claves
        vpath = OUTPUT_DIR / f"{viejo}.csv"
        if buscar and vpath.exists():
            with open(vpath, newline="", encoding="utf-8-sig") as f:
                filas += [r for r in list(csv.reader(f))[1:] if len(r) > 1 and r[1] in buscar]
    return filas


# Series que se mudaron de CSV: cinturón nuevo → {cinturón viejo: claves}.
MUDANZAS_DE_CINTURON = {"vida_cotidiana": {"gestion": {"icg_utdt"}}}


def fetch_indec(series_id: str, limit: int = 48) -> list:
    import indec_actividad
    if series_id in indec_actividad.SERIES:
        return indec_actividad.filas(series_id, limit)
    r = datos_gob.get(INDEC_BASE, params={"ids": series_id, "format": "json",
                     "limit": limit, "sort": "desc"},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    import imig_hacienda   # resultado y gasto: la planilla de Economía llega antes (ADR-0443)
    import recaudacion_economia   # la recaudación del mes, también (ADR-0461)
    filas = imig_hacienda.con_planilla(series_id, r.json()["data"], limit)
    filas = recaudacion_economia.con_planilla(series_id, filas, limit)
    return [[row[0], row[1]] for row in filas if row[1] is not None]


def fetch_ocupacion_eph_serie(limit: int = 60) -> list:
    """Tasa de empleo EPH menos la del mismo trimestre de 2023 (pp), ascendente,
    desde el 4T-2023 (ADR-0383). Misma cuenta que la card."""
    por_fecha = {f: round(v * 100, 1) for f, v in fetch_indec("42.3_EPH_PUNTUATAL_0_M_24", limit)}
    out = []
    for f in sorted(por_fecha):
        base = f"2023{f[4:]}"
        if base in por_fecha and f >= "2023-10-01":
            out.append([f, round(por_fecha[f] - por_fecha[base], 1)])
    return out


def fetch_indec_var_mensual(series_id: str, limit: int = 48) -> list:
    """Serie histórica de la variación m/m % de una serie INDEC de índices:
    (idx_t / idx_{t-1} − 1)×100. Misma fórmula que indec_series._var_mensual, para
    todo el histórico. Devuelve [[YYYY-MM-DD, var_pct]] ascendente."""
    data = sorted(fetch_indec(series_id, limit), key=lambda x: x[0])
    return [[f1, round((v1 / v0 - 1) * 100, 2)]
            for (f0, v0), (f1, v1) in zip(data, data[1:]) if v0]


def fetch_indec_x100(series_id: str, limit: int = 40) -> list:
    """Serie INDEC multiplicada por 100 (tasas EPH que la API devuelve en proporción,
    p. ej. 0,368 → 36,8 %). Misma transformación que la card. [[fecha, %]] ascendente."""
    return [[f, round(v * 100, 1)]
            for f, v in sorted(fetch_indec(series_id, limit), key=lambda x: x[0])]


def _meses_desde_asuncion() -> int:
    """Meses entre dic-2023 (asunción del gobierno) y hoy: la ventana por
    defecto de las series macro (regla de backfill ADR-0012 — toda serie debe
    cubrir el mandato completo, no una ventana fija que envejece)."""
    hoy = date.today()
    return (hoy.year - 2023) * 12 + hoy.month - 11


def fetch_bcra(var_id: int, dias: int | None = None, desde: str = "2023-12-01") -> list:
    """Detalle diario de una variable del BCRA desde `desde` (por defecto, la
    asunción: regla de ADR-0012). Era una ventana fija de 960 días, que el
    20-oct-2026 ya había dejado afuera dic-2023 a feb-2024 del REM y seguía
    comiéndose un mes por mes. `dias` queda para quien pida una ventana móvil."""
    if dias is not None:
        desde = (datetime.today() - timedelta(days=dias)).strftime("%Y-%m-%d")
    r = requests.get(f"{BCRA_BASE}/{var_id}", params={"desde": desde, "limit": 3000},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT, verify=False)
    r.raise_for_status()
    detalle = r.json()["results"][0]["detalle"]
    return sorted([[d["fecha"], d["valor"]] for d in detalle],
                  key=lambda x: x[0], reverse=True)


def write_csv(
    nombre: str,
    rows: list,
    merge: bool = False,
    eliminar_indicadores: set[str] | None = None,
):
    """Escribe un cinturón y permite purgar claves sustituidas durante el merge."""
    path = OUTPUT_DIR / f"{nombre}.csv"
    if merge and path.exists():
        tocados = {r[1] for r in rows} | (eliminar_indicadores or set())
        with open(path, newline="", encoding="utf-8-sig") as f:
            existentes = list(csv.reader(f))[1:]   # sin encabezado
        rows = [r for r in existentes if r[1] not in tocados] + rows
        rows.sort(key=lambda x: (x[1], x[0]), reverse=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["fecha", "indicador", "valor", "unidad", "fuente"])
        writer.writerows(rows)
    print(f"[OK] {path}  ({len(rows)} filas)")


def fetch_saldo_ica(limit: int = 48) -> list:
    """Saldo comercial mensual derivado de las series ICA (expo − impo).
    Comparte con la tarjeta la API histórica completada por el cuadro original
    vigente de INDEC. No redondear los meses antes de acumular doce."""
    datos = macro._ica_mensual(limit)
    return [[fecha, ex - im] for fecha, ex, im in datos['puntos']]


def _ica_12m(limit: int = 60) -> list:
    """[(YYYY-MM-01, expo 12m, impo 12m)] de ventanas móviles de 12 meses sin
    huecos, sobre la misma serie ICA que la tarjeta."""
    mensual = {f: (ex, im) for f, ex, im in macro._ica_mensual(limit)['puntos']}
    fechas = sorted(mensual)
    out = []
    for i in range(11, len(fechas)):
        win = fechas[i - 11:i + 1]
        a0, m0 = int(win[0][:4]), int(win[0][5:7])
        af, mf = int(win[-1][:4]), int(win[-1][5:7])
        if (af * 12 + mf) - (a0 * 12 + m0) == 11:      # ventana sin huecos
            out.append((fechas[i], sum(mensual[f][0] for f in win),
                        sum(mensual[f][1] for f in win)))
    return out


def fetch_saldo_12m_serie(limit: int = 60) -> list:
    """Saldo comercial ACUMULADO MÓVIL de 12 meses como % del comercio
    (exportaciones + importaciones de la misma ventana) — la métrica del
    titular desde ADR-0404. La mensual en dólares sigue publicándose como
    saldo_comercial, y el acumulado en dólares como saldo_comercial_12m_usd
    (el gráfico lo compara con la cuenta corriente). [[YYYY-MM-01, %]]."""
    return [[f, round((ex - im) / (ex + im) * 100, 2)]
            for f, ex, im in _ica_12m(limit) if ex + im > 0]


def fetch_saldo_12m_usd_serie(limit: int = 60) -> list:
    """Saldo comercial acumulado de 12 meses en millones de USD: el monto que
    la tarjeta muestra en el detalle y que el gráfico pone junto a la cuenta
    corriente, en la misma unidad. [[YYYY-MM-01, M USD]]."""
    return [[f, round(ex - im, 1)] for f, ex, im in _ica_12m(limit)]


def fetch_expo_12m_serie(limit: int = 60) -> list:
    """Exportaciones acumuladas de 12 meses (millones de USD). Junto con las
    importaciones, es la composición que la regla automática del saldo
    comercial (ADR-0056) necesita para reconstruir la historia del ITCM con la
    misma regla que la tarjeta: el saldo en % del comercio no alcanza para
    saber si el superávit vino de exportar más o de importar menos.
    [[YYYY-MM-01, M USD]]. No puntúa ni se muestra."""
    return [[f, round(ex, 1)] for f, ex, im in _ica_12m(limit)]


def fetch_impo_12m_serie(limit: int = 60) -> list:
    """Importaciones acumuladas de 12 meses (millones de USD); ver
    `fetch_expo_12m_serie`. [[YYYY-MM-01, M USD]]."""
    return [[f, round(im, 1)] for f, ex, im in _ica_12m(limit)]


@functools.lru_cache(maxsize=None)
def _sdds_por_mes(meses: int) -> dict:
    """{YYYY-MM: componentes SDDS} de las últimas `meses` planillas (por el mes
    de cierre que declara cada una). Memoizada: la leen la serie de reservas
    netas y la de la meta del FMI, y son ~35 PDF. LÍMITE DE LA FUENTE: el BCRA
    borra las planillas viejas (404 antes de jun-2024) y no están en Wayback
    (verificado jul-2026 y otra vez el 13-nov-2026) → la serie arranca en
    jun-2024; los meses sin planilla parseable se saltean."""
    out = {}
    y, m = datetime.today().year, datetime.today().month
    for i in range(meses):
        nombre = f"temp{m:02d}{y % 100:02d}"
        # Dos intentos para las tres planillas más recientes: el 14-nov-2026 la
        # de septiembre no bajó en la serie y sí en la card, y el control
        # card = serie (G3) frenó la corrida. Las viejas no se reintentan para no
        # duplicar la espera si el BCRA no responde.
        for _intento in range(2 if i < 3 else 1):
            try:
                r = requests.get(macro.SDDS_URL_BASE.format(nombre), headers=HTTP_HEADERS,
                                 timeout=60, verify=False)
                if r.status_code == 200 and len(r.content) > 50000:
                    s = macro._parse_sdds_content(r.content)
                    if s and s["fecha"]:
                        _, mm, yy = s["fecha"].split("/")
                        out[f"20{yy}-{mm}"] = s
                break
            except Exception:
                continue
        m -= 1
        if m == 0: m = 12; y -= 1
    return out


MACRO_CACHE = Path(__file__).resolve().parents[1] / "output" / "cache" / "macro.json"


def _netas_de_la_card() -> tuple[str, float] | None:
    """(YYYY-MM, netas estrictas) de la card de reservas netas de esta corrida
    (`output/cache/macro.json`, que `macro.py` escribe antes). Si la serie no
    pudo bajar esa planilla, el mes se completa con el mismo número de la card
    en vez de que la serie termine un mes antes y el gate G3 frene la corrida
    (14-nov-2026). Es la misma planilla y el mismo parser."""
    try:
        card = json.loads(MACRO_CACHE.read_text(encoding="utf-8"))["indicadores"]["reservas_bcra"]
        if card.get("desactualizado") or card.get("metodo") != "sdds_estricto":
            return None
        return card["fecha_dato"][:7], float(card["netas_sdds_estricto"])
    except Exception:
        return None


POLITICA_CACHE = Path(__file__).resolve().parents[1] / "output" / "cache" / "politica.json"


def _cobertura_judicial_de_la_card() -> dict:
    """{YYYY-MM: %} de la card de cobertura judicial que `politica.py` escribió
    en esta corrida. Bajar de nuevo los CSV de Justicia acá dejaba card y serie
    desparejas cuando datos.jus respondía en un paso y no en el otro (G3,
    12-dic-2026). Sin la serie en la card (caché viejo), se calcula."""
    try:
        card = json.loads(POLITICA_CACHE.read_text(encoding="utf-8"))["indicadores"]["cobertura_judicial"]
        serie = card.get("serie_reconstruida")
        if serie:
            return {ym: float(v) for ym, v in serie.items()}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return politica.cobertura_judicial_serie()[0]


def _netas_por_mes(meses: int) -> dict:
    """{YYYY-MM: netas estrictas}: las planillas de la serie, más el mes de la
    card si la serie no lo trajo."""
    netas = {ym: float(s["netas"]) for ym, s in _sdds_por_mes(meses).items()}
    card = _netas_de_la_card()
    if card and card[0] not in netas and (not netas or card[0] > max(netas)):
        netas[card[0]] = card[1]
    return netas


def fetch_reservas_netas_serie(meses: int | None = None) -> list:
    """Serie mensual de reservas netas ESTRICTAS (I.A + II.1 + II.2 + II.3 de la
    planilla SDDS), la misma medición que la card desde ADR-0428 y la misma
    fórmula para todos los meses. Hasta ADR-0428 sumaba los depósitos del
    Tesoro y el tramo de II.1 de más de tres meses a un año (fórmula CIGOB)."""
    netas = _netas_por_mes(meses or _meses_desde_asuncion())
    return [[f"{ym}-01", round(v, 0)] for ym, v in sorted(netas.items(), reverse=True)]


def fetch_reservas_brutas_serie(meses: int | None = None) -> list:
    """Reservas internacionales brutas del BCRA (variable 1), último dato de
    cada mes (ADR-0428): el mes en curso lleva el último dato publicado, que es
    el valor de la card. Los últimos `meses` meses, ascendente."""
    meses = meses or _meses_desde_asuncion()
    por_mes = macro._bcra_fin_de_mes(macro.BCRA_RESERVAS_ID, meses + 1)
    return [[f"{ym}-01", round(v, 0)] for ym, v in sorted(por_mes.items())][-meses:]


def fetch_meta_reservas_fmi_serie(meses: int | None = None) -> list:
    """Avance contra la meta de reservas del FMI prorrateada, mes a mes
    (ADR-0428). Arranca en el primer mes con meta cargada (ene-2026): antes no
    hay meta en la tabla, no un dato faltante."""
    import meta_reservas_fmi as mrf
    netas = _netas_por_mes(meses or _meses_desde_asuncion())
    return [[f"{ym}-01", r["valor"]] for ym, r in mrf.serie(mrf.cargar_metas(), netas)]


def fetch_tcrm_serie(meses: int | None = None) -> list:
    """Serie mensual del ITCRM oficial del BCRA (base 17-dic-2015=100), de la
    planilla ITCRMSerie.xlsx. Reemplaza la serie INDEC 116.3_TCRMA, discontinuada
    en dic-2024. Devuelve los últimos `meses` como [[YYYY-MM-01, valor]]."""
    meses = meses or _meses_desde_asuncion()
    serie = macro.fetch_itcrm_serie()  # [(YYYY-MM-01, valor)] ascendente
    return [[ym, val] for ym, val in serie[-meses:]]


def fetch_idm_serie(meses: int | None = None) -> list:
    """Serie mensual de la brecha de crecimiento real M3–M2 privados, con la
    misma fórmula que el indicador en macro.py (ADR-0254). Devuelve
    los últimos `meses` como [[YYYY-MM-01, gap_pp]]."""
    meses = meses or _meses_desde_asuncion()
    serie = macro._idm_serie_mensual(meses_hist=meses + 4)  # [(YYYY-MM, gap, m3, m2)] asc.
    return [[f"{ym}-01", gap] for ym, gap, _m3, _m2 in serie[-meses:]]


def fetch_desequilibrio_monetario_serie(
    meses: int | None = None,
) -> list:
    """Serie de tensión 0–100 construida por el mismo helper que alimenta el titular.

    Arranca en abril de 2025 y no en diciembre de 2023 como el resto: el
    componente de fuga sólo tiene lectura interpretable desde la apertura del
    cepo a personas humanas (ver MES_INICIO en desequilibrio_monetario.py)."""
    meses = meses or _meses_desde_asuncion()
    serie = macro._desequilibrio_monetario_serie_mensual(
        meses_hist=meses + 4,
    )
    return [
        [f'{fila["mes"]}-01', fila["tension"]]
        for fila in serie
    ][-meses:]


def fetch_tcr_terminos_intercambio_serie(meses: int | None = None) -> list:
    """Serie del puntaje 0-100 del compuesto tipo de cambio real × términos del
    intercambio, construida por el mismo helper que alimenta el titular
    (ADR-0360). Arranca en diciembre de 2023."""
    meses = meses or _meses_desde_asuncion()
    serie = macro._tcr_terminos_intercambio_serie_mensual()
    return [[f'{fila["mes"]}-01', fila["puntaje"]] for fila in serie][-meses:]


def fetch_terminos_intercambio_serie(meses: int | None = None) -> list:
    """Términos del intercambio del INDEC (base 2004=100), un punto por
    trimestre fechado en su primer mes. Acompaña al compuesto en el modal
    (ADR-0360), no puntúa solo."""
    import terminos_intercambio
    serie = terminos_intercambio.fetch_terminos()
    return [[f"{q}-01", round(v, 2)] for q, v in serie.items() if q >= "2016-01"]


def fetch_idc_serie(meses: int | None = None) -> list:
    """Serie mensual del Índice de Capacidad Prestable, con la misma fórmula que el
    indicador en macro.py (_idc_componentes) sobre stocks de fin de mes. Devuelve
    los últimos `meses` como [[YYYY-MM-01, idc]]."""
    meses = meses or _meses_desde_asuncion()
    serie = macro._idc_serie_mensual(meses_hist=meses + 2)  # [(YYYY-MM, idc)] asc.
    return [[f"{ym}-01", idc] for ym, idc in serie[-meses:]]


def fetch_iai_serie(meses: int | None = None) -> list:
    """Serie histórica del IAI, con la composición de cada mes compartida con
    macro.py (incluidos patentamientos cuando corresponde). [[YYYY-MM-01, valor]]."""
    meses = meses or _meses_desde_asuncion()
    return [[f"{ym}-01", v] for ym, v in macro._iai_serie_mensual(meses=meses)]


def fetch_icip_serie(meses: int | None = None) -> list:
    """Serie histórica del ICIP (inversión digital: servicios tech + productividad),
    con la misma fórmula que macro.py. [[YYYY-MM-01, valor]]."""
    meses = meses or _meses_desde_asuncion()
    return [[f"{ym}-01", v] for ym, v in macro._icip_serie_mensual(meses=meses)]


def descargar(cinturon: str, indec_series: list, bcra_vars: list, derivadas: list = (), solo_indicador: str | None = None):
    """Arma el CSV de un cinturón. Con `solo_indicador`, corre SOLO ese
    indicador (buscado por nombre en las tres listas) y hace MERGE con el
    CSV existente (preserva las filas de los indicadores no tocados) en vez
    de sobreescribir el cinturón entero -- así se puede refrescar un
    indicador puntual sin arrastrar al resto de su cinturón a quedar
    desincronizado card↔serie por una corrida parcial (ver CLAUDE.md,
    sección "Publishing data 'now'", y el hallazgo de gate_calidad G3 del
    2026-07-09)."""
    rows = []
    fallidos = set()

    def _correr(nombre, unidad, fuente, fetch):
        """Corre un fetcher con su presupuesto y acumula filas. Devuelve True si
        aportó datos; si no, deja el nombre en `fallidos` para que sus filas
        previas se arrastren en vez de borrarse."""
        # Cada línea lleva lo que tardó y sale en el momento (flush): si el
        # presupuesto del job la corta, el log dice hasta dónde llegó y qué
        # indicador se comió el tiempo (16-oct-2026, 25 min sin una línea).
        t0 = time.monotonic()
        try:
            segundos = segundos_para(nombre)
            if _FIN_TOTAL is not None and segundos <= 0:
                raise TiempoAgotado("sin tiempo: se agotó el presupuesto total del script")
            with presupuesto(segundos):
                data = fetch()
            if not data:
                # Una serie vacía es un fallo (el fetcher la omitió), no un
                # «list index out of range» que no dice nada en el log.
                raise ValueError("el fetcher no devolvió puntos")
            for fecha, valor in data:
                rows.append([fecha, nombre, valor, unidad, fuente])
            print(f"  [OK] {nombre}: {len(data)} puntos  ({data[-1][0]} → {data[0][0]})"
                  f"  {time.monotonic() - t0:.0f}s", flush=True)
            return True
        except TiempoAgotado as e:
            fallidos.add(nombre)
            print(f"  [LENTO] {nombre}: {e} -- se conservan las filas anteriores", flush=True)
        except Exception as e:
            fallidos.add(nombre)
            print(f"  [ERR] {nombre}: {e} -- se conservan las filas anteriores"
                  f"  {time.monotonic() - t0:.0f}s", flush=True)
        return False

    for nombre, unidad, fuente, fetch_fn in derivadas:
        if solo_indicador and nombre != solo_indicador:
            continue
        _correr(nombre, unidad, fuente, fetch_fn)

    for sid, nombre, unidad, fuente in indec_series:
        if solo_indicador and nombre != solo_indicador:
            continue
        _correr(nombre, unidad, fuente, lambda sid=sid: fetch_indec(sid))

    for var_id, nombre, unidad, fuente in bcra_vars:
        if solo_indicador and nombre != solo_indicador:
            continue
        _correr(nombre, unidad, fuente, lambda var_id=var_id: fetch_bcra(var_id))

    # Un indicador que no pudo bajarse conserva lo que ya tenía. Antes no
    # aportaba filas y la escritura completa lo borraba del CSV: la serie
    # desaparecía del gráfico sin que nada avisara.
    if fallidos:
        previas = _filas_previas(cinturon, fallidos)
        rows += previas
        conservados = sorted({r[1] for r in previas})
        perdidos = sorted(fallidos - set(conservados))
        if conservados:
            print(f"  [CARRY] {len(previas)} filas conservadas de: {', '.join(conservados)}")
        if perdidos:
            # Ojo con lo que afirma este aviso: publicar.py arma series.json
            # juntando TODOS los CSV de output/series, así que un indicador sin
            # filas acá puede tener su serie igual desde otro archivo. Decir
            # "queda sin serie" a secas manda a buscar un problema que puede no
            # existir — pasó el 5-ago-2026 con icg_utdt, que se publicaba desde
            # un CSV huérfano mientras su fetcher venía roto (ADR-0175).
            print(f"  [AVISO] {', '.join(perdidos)}: falló y {cinturon}.csv no tenía filas "
                  f"suyas -- no aporta serie por esta vía. Si tampoco viene de otro CSV, "
                  f"el indicador queda sin serie")

    rows.sort(key=lambda x: (x[1], x[0]), reverse=True)
    eliminados = (
        INDICADORES_SUSTITUIDOS.get(solo_indicador, set())
        if rows
        else set()
    )
    write_csv(
        cinturon,
        rows,
        merge=solo_indicador is not None,
        eliminar_indicadores=eliminados,
    )


# ── Definición de series por cinturón ─────────────────────────────────────────

# Las tres series INDEC de macro se publican TRANSFORMADAS a la métrica del
# titular (barrido macro 04-jul-2026: la bajada cruda mostraba el NIVEL del
# IPC bajo un titular en % m/m, el EMAE en fracción y la recaudación nominal
# bajo un titular real — mismatch valor/serie en el modal).
MACRO_INDEC = []

IPC_NIVEL_ID = "148.3_INIVELNAL_DICI_M_26"


def _mes_previo(ym: str, n: int = 1) -> str:
    """'2026-03' → '2026-02'. Aritmética de CALENDARIO, no de posición."""
    anio, mes = int(ym[:4]), int(ym[5:7])
    total = anio * 12 + (mes - 1) - n
    return f"{total // 12}-{total % 12 + 1:02d}"


def _var_mensual(niveles: dict) -> dict:
    """{YYYY-MM: % m/m} exigiendo que los dos meses sean CONSECUTIVOS.

    La versión anterior dividía posiciones adyacentes de la lista ordenada. Con
    la serie completa da lo mismo, pero si la fuente saltea un mes —o si se
    acota la ventana descargada— el cociente entre dos observaciones separadas
    por dos meses se publicaba como variación mensual, sin que nada avisara.
    Detectado por auditoría de código (18-jul-2026)."""
    return {
        ym: round((v / niveles[_mes_previo(ym)] - 1) * 100, 2)
        for ym, v in niveles.items()
        if niveles.get(_mes_previo(ym))
    }


def fetch_ipc_mm_serie() -> list:
    """Inflación mensual (% m/m) derivada del nivel del IPC nacional — la
    métrica del titular. La curva de desinflación completa. [[YYYY-MM-01, %]]."""
    niveles = {f[:7]: v for f, v in fetch_indec(IPC_NIVEL_ID, limit=60) if v}
    return [[f"{ym}-01", v] for ym, v in sorted(_var_mensual(niveles).items())]


def fetch_emae_ia_serie() -> list:
    """EMAE variación i.a. en % (la serie INDEC viene en fracción). [[YYYY-MM-01, %]]."""
    return [[f, round(v * 100, 2)] for f, v in sorted(fetch_indec("143.3_ICE_SERVIA_2004_A_25", limit=60))]


def fetch_emae_difusion_serie() -> list:
    """Difusión sectorial del EMAE: % de los 15 sectores que crecen i.a.

    Misma construcción que puntúa en la ficha (macro._emae_difusion_por_mes),
    reconstruida desde dic-2023. La serie completa arranca en 2005 —los
    sectores publican desde 2004 y el interanual necesita 12 meses— así que el
    backfill del mandato está cubierto de punta a punta, sin huecos.
    [[YYYY-MM-01, %]]."""
    difusion, _ = macro._emae_difusion_por_mes(limit=5000)
    return [[f"{ym}-01", v] for ym, v in sorted(difusion.items()) if ym >= "2023-12"]


def fetch_ipi_serie() -> list:
    """IPI manufacturero: variación i.a. suavizada a 3 meses (ADR-0076), la
    misma construcción que puntúa en la ficha. [[YYYY-MM-01, %]]."""
    serie = macro._ipi_ia_por_mes()
    return [[f"{ym}-01", v] for ym, v in sorted(serie.items()) if ym >= "2023-12"]


def fetch_ipc_nucleo_serie() -> list:
    """IPC núcleo nacional, % m/m derivado del nivel — acompaña al IPC general
    en el gráfico comparado del modal (ADR-0077). No puntúa: sirve para que un
    mes de corrección tarifaria no se confunda con uno de núcleo alta.
    [[YYYY-MM-01, %]]."""
    niveles = {f[:7]: v for f, v in fetch_indec("148.3_INUCLEONAL_DICI_M_19", limit=60) if v}
    return [[f"{ym}-01", v] for ym, v in sorted(_var_mensual(niveles).items())
            if ym >= "2023-12"]


POBREZA_INDEC_ID = "64.2_POBLACION_NUA_0_0_34_74"   # INDEC EPH, % personas, TOTAL, semestral


def _una_sola_vez_por_corrida(fn):
    """Memoiza un fetcher sin argumentos: la corrida lo pide más de una vez y
    la fuente se lee una sola.

    Existe por un caso medido, no por prolijidad. `itvc_pobreza` se construye
    a partir de las OTRAS dos series de pobreza, así que `pobreza_nowcast` y
    `pobreza_indec` se pedían dos veces cada una por corrida. La del nowcast
    baja y parsea TODOS los informes PDF publicados de la UTDT —su propio
    docstring avisa que es caro y por eso no vive en el colector diario— y
    tarda más de seis minutos y medio por pasada. Se pagaba dos veces.

    Devuelve una copia: el llamador recibe una lista propia y no puede
    ensuciar la de los demás.
    """
    @functools.lru_cache(maxsize=1)
    def _cacheado():
        return fn()

    @functools.wraps(fn)
    def _wrapper():
        return [list(x) for x in _cacheado()]
    _wrapper.cache_clear = _cacheado.cache_clear
    return _wrapper


def _inicio_de_su_semestre(fecha_api: str) -> str:
    """La API de series de tiempo fecha cada semestre en el 1º del mes SIGUIENTE
    a su cierre (el 54,0 % del 1S-2003 viene como 2003-07-01; el 2S-2023, como
    2024-01-01), seis meses tarde (ADR-0394). Se devuelve el inicio del propio
    semestre: 1º semestre -> AAAA-01-01, 2º semestre -> AAAA-07-01."""
    anio, mes = int(fecha_api[:4]), int(fecha_api[5:7])
    if mes == 7:
        return f"{anio:04d}-01-01"
    if mes == 1:
        return f"{anio - 1:04d}-07-01"
    raise ValueError(f"pobreza INDEC: fecha semestral inesperada {fecha_api!r}")


@_una_sola_vez_por_corrida
def fetch_pobreza_indec_serie() -> list:
    """Tasa OFICIAL de pobreza (INDEC, EPH continua): % de personas bajo la
    línea, total de aglomerados urbanos, semestral desde 2003 (ADR-0114).

    Acompaña al nowcast de la UTDT en su gráfico. No puntúa: es la referencia
    autorizada y la que da la historia larga —el nowcast sólo publica informes
    desde 2025—, pero llega dos veces al año y con rezago.

    La API entrega la proporción (0,282); se publica en puntos porcentuales
    para que las dos curvas del gráfico compartan unidad. [[YYYY-MM-01, %]],
    fechado al INICIO de su semestre (ADR-0394)."""
    # la API devuelve del más nuevo al más viejo; el resto de las series del
    # proyecto van ascendentes y los gráficos lo asumen
    return sorted([[_inicio_de_su_semestre(f), round(v * 100.0, 1)]
                   for f, v in fetch_indec(POBREZA_INDEC_ID, limit=200) if v is not None])


def fetch_itvc_pobreza() -> list:
    """I_PO: la pobreza del nowcast mensual de la UTDT en la escala común del
    ITCIS, con los cortes fijos de ADR-0425 (verde hasta 20 %, amarillo hasta
    30 %, naranja hasta 40 %). Hasta el 4-nov-2026 se rebaseaba contra el 2º
    semestre de 2023 del INDEC (41,7 %), una base de crisis que pintaba de
    verde cualquier mejora y obligaba a empalmar dos fuentes.

    [[YYYY-MM-01, índice]]."""
    cortes = itvc.CORTES_FIJOS_ITVC["pobreza_nowcast"]
    return [[f, itvc.indice_por_cortes(v, cortes)]
            for f, v in fetch_pobreza_nowcast_serie() if v]


POBREZA_NOWCAST_SERIE_STORE = Path(__file__).resolve().parents[1] / "data" / "vida" / "pobreza_nowcast_serie.json"


@_con_config_de_vida
@_una_sola_vez_por_corrida
def fetch_pobreza_nowcast_serie() -> list:
    """Serie del Nowcast de Pobreza de la UTDT, un punto por informe mensual
    (ADR-0113). STORE persistente, mismo patrón que `fetch_ivi_serie` (misma
    editorial, UTDT): cada informe se lee una sola vez en su vida. Antes, esta
    serie bajaba y parseaba TODOS los PDF publicados EN CADA CORRIDA —medido:
    ~140s hoy, y en otra corrida superó los 400s sin terminar, según la red—
    porque no existía otro modo de reconstruir la serie completa. Memoizada
    además (ver `_una_sola_vez_por_corrida`): `itvc_pobreza` la vuelve a pedir
    dentro de la misma corrida.

    **El riesgo que un store URL-keyed corre, y por qué no es silencioso acá.**
    El `fname` de cada informe es un timestamp de subida, NO un hash de
    contenido (a diferencia del IVI, cuyo docstring llama "hash-based" a sus
    URLs) — así que nada impide, en principio, que la UTDT reemplace el PDF
    de una URL ya vista sin cambiar la URL. Si eso pasara con un store liso,
    el valor quedaría congelado y nadie se enteraría. El propio colector
    documenta que las revisiones del autor llegan como informe NUEVO ("si dos
    informes estiman el mismo semestre, gana el más nuevo"), nunca como un
    reemplazo del mismo archivo — así que la lectura de arriba es que el
    reemplazo silencioso no debería ocurrir. Pero "no debería" no es
    "detectado si ocurre", así que cada corrida hace un HEAD por URL YA
    CONOCIDA (barato: ~10s hoy para 23 informes vs. descargar y parsear los
    23 PDF) y compara el Content-Length contra el guardado. Si cambió, se
    re-lee ESE informe puntual y se avisa por consola — un reemplazo se
    vuelve una alerta, no un número mudo.

    Rechazado:
    - Hash de contenido propio: para calcularlo hay que bajar el PDF entero,
      que es exactamente el costo que se quiere evitar; el Content-Length del
      HEAD da una señal equivalente gratis.
    - Revalidar sólo los últimos K informes: deja al resto de la historia sin
      cobertura a cambio de un ahorro que la medición de arriba dice que no
      hace falta (~10s por los 23 informes completos).
    - Una bandera de re-lectura forzada: ya existe gratis y sin código nuevo
      — borrar este store.

    La regla "gana el más nuevo" (ADR-0153) sigue viva: la serie se
    reconstruye recorriendo TODOS los fname conocidos en orden cronológico
    (mismo criterio de `_listar_informes`) y pisando `serie[periodo]` en ese
    orden, así que un informe publicado después sigue ganando el semestre que
    comparte con uno anterior, venga o no del store.
    [[YYYY-MM-01, %]]."""
    _entrar_a_vida_cotidiana()
    from utdt_nowcast_pobreza import _listar_informes, _leer_informe, _huecos, NOWCAST_DESCARGA

    store = json.loads(POBREZA_NOWCAST_SERIE_STORE.read_text(encoding="utf-8-sig")) \
        if POBREZA_NOWCAST_SERIE_STORE.exists() else {"_meta": {}, "informes": {}}
    nuevos = cache = cambios = 0
    tocado = False   # backfill de content_length sin re-leer -- ver más abajo
    try:
        fnames = _listar_informes()   # ascendente, más viejo -> más nuevo
        for fname in fnames:
            previo = store["informes"].get(fname)
            try:
                head = requests.head(NOWCAST_DESCARGA + fname, headers=HTTP_HEADERS,
                                      timeout=HTTP_TIMEOUT, verify=False, allow_redirects=True)
                largo = int(head.headers["Content-Length"]) if "Content-Length" in head.headers else None
            except Exception:
                largo = None   # sin red para verificar: se trata como sin cambios (fail-open)
            if previo is not None:
                if largo is not None and previo.get("content_length") is None:
                    # el primer HEAD de este informe falló en su momento y quedó
                    # sin fingerprint -- se completa ahora sin gastar una relectura,
                    # así no queda ciego a cambios futuros para siempre.
                    previo["content_length"] = largo
                    tocado = True
                # Un informe que no se pudo leer (valor None) se reintenta en cada
                # corrida: si no, un arreglo del parser nunca llega a la serie
                # (12-nov-2026: el informe de octubre quedó None en el store y la
                # serie siguió en 31,3 aunque el parser ya leía 32,6).
                ilegible = previo.get("valor") is None
                if not ilegible and (largo is None or previo.get("content_length") is None
                                     or largo == previo["content_length"]):
                    cache += 1
                    continue
                if not ilegible:
                    print(f"  [ALERTA] Nowcast pobreza: {fname} cambió de tamaño "
                          f"({previo['content_length']} -> {largo} bytes) -- mismo URL, "
                          "contenido distinto; se vuelve a leer")
            try:
                d = _leer_informe(fname)
            except Exception as e:
                print(f"  [WARN] Nowcast pobreza: informe no procesado ({fname[-24:]}): {str(e)[:60]}")
                continue
            if previo is not None and previo.get("valor") is None and not d:
                cache += 1          # sigue ilegible: nada que guardar
                continue
            store["informes"][fname] = {
                "periodo": d["periodo"] if d else None,
                "valor": d["valor"] if d else None,
                "content_length": largo,
            }
            if previo is None:
                nuevos += 1
            else:
                cambios += 1
        store["_meta"] = {
            "fuente": "UTDT — Nowcast de Pobreza (González-Rozada), informes mensuales PDF",
            "actualizado": datetime.today().strftime("%Y-%m-%d"),
            "nota": ("Cada informe se lee una sola vez en su vida (ADR-0113); cada "
                     "corrida valida las URL ya conocidas con un HEAD (Content-Length) "
                     "y sólo re-lee la que cambió de tamaño — ver docstring de "
                     "fetch_pobreza_nowcast_serie en descargar_series.py."),
        }
        if nuevos or cambios or tocado:
            POBREZA_NOWCAST_SERIE_STORE.write_text(
                json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
        etiqueta = f", {cambios} cambios detectados" if cambios else ""
        print(f"  [OK] Nowcast pobreza: {nuevos} informes nuevos, {cache} del store{etiqueta} "
              f"(serie: {len(store['informes'])} informes)")
    except Exception as e:
        print(f"  [WARN] Nowcast pobreza: listado UTDT no disponible ({str(e)[:60]}); serie del store")

    serie = {}
    for fname in sorted(store["informes"]):
        info = store["informes"][fname]
        if info.get("valor") is not None:
            serie[info["periodo"]] = info["valor"]
    huecos = _huecos(serie)
    if huecos:
        print(f"  [WARN] Nowcast pobreza: huecos en la serie {huecos} -- probable "
              "informe mal fechado, no un mes sin publicar (ADR-0153)")
    return [[f"{ym}-01", v] for ym, v in sorted(serie.items())]


CUENTA_CORRIENTE_ID = "160.2_TL_CUENNTE_0_T_22"   # INDEC, balanza de pagos, trimestral


def fetch_cuenta_corriente_serie() -> list:
    """Cuenta corriente de la balanza de pagos, ACUMULADA 4 TRIMESTRES (ADR-0080).

    Acompaña al saldo comercial en su gráfico —no puntúa: es trimestral y llega
    con más rezago— y existe para mostrar lo que el saldo de bienes no ve.

    Se acumula a cuatro trimestres a propósito: el indicador que acompaña es el
    saldo comercial de DOCE MESES, y compararlo contra un trimestre suelto
    mezclaría escalas. Con las dos en base anual el contraste se lee directo.

    Fuente INDEC (devengado), no el balance cambiario del BCRA (flujos
    efectivos por el mercado de cambios): son conceptos distintos y bajo
    restricciones cambiarias divergen mucho. La cuenta corriente propiamente
    dicha es la del INDEC. [[YYYY-MM-01, M USD]]."""
    trim = sorted((f[:7], v) for f, v in fetch_indec(CUENTA_CORRIENTE_ID, limit=200)
                  if v is not None)
    return [[f"{trim[i][0]}-01", round(sum(x[1] for x in trim[i - 3:i + 1]), 1)]
            for i in range(3, len(trim))
            if trim[i][0] >= "2023-12"]


def fetch_recaudacion_real_serie() -> list:
    """Base imponible REAL desestacionalizada, 100 = 4T-2023 (nacional DGI +
    provincial COMARB).

    Reemplaza a la variación interanual con promedio móvil 3 meses que usaba el
    indicador hasta el 29-jul-2026. El cálculo vive en `comarb`, no acá, porque
    la card lo necesita idéntico: los factores estacionales dependen de la
    ventana, así que dos implementaciones —o dos ventanas— divergirían y G3
    fallaría. Misma disciplina que `apoyo_empresario_serie`.
    [[YYYY-MM-01, índice]]."""
    comarb.actualizar()
    nominal = {f[:7]: v for f, v in fetch_indec(macro.INDEC_RECAUDACION_ID,
                                                limit=comarb.LIMITE_MESES) if v}
    ipc = {f[:7]: v for f, v in fetch_indec(IPC_NIVEL_ID, limit=comarb.LIMITE_MESES) if v}
    serie = comarb.base_imponible_real_sa(nominal, ipc)
    if not serie:
        raise ValueError("recaudación: sin ventana suficiente para desestacionalizar")
    return [[f"{ym}-01", v] for ym, v in sorted(serie.items())]


def fetch_actividad_tributaria_serie() -> list:
    """Compuesto 0,6×IVA-DGI + 0,4×cheque, variación i.a. real (ADR-0329):
    misma construcción que puntúa en la ficha (`macro._actividad_tributaria_serie_mensual`).
    [[YYYY-MM-01, %]].

    Ventana propia (`macro.LIMITE_MESES_ACTIVIDAD_TRIBUTARIA`), NO
    `comarb.LIMITE_MESES`: ese límite es de `recaudacion`, donde card y serie
    tienen que compartir ventana porque desestacionaliza (ver el comentario de
    la constante en `macro.py`). Este indicador no desestacionaliza, así que
    no hereda esa restricción — y hasta el 2026-09-16 heredarla sin necesidad
    truncaba la serie publicada a 68 meses cuando las bandas de ADR-0329 se
    habían calibrado contra 105 (revisión adversarial: las bandas describían
    una historia que el tablero no publicaba)."""
    lim = macro.LIMITE_MESES_ACTIVIDAD_TRIBUTARIA
    iva = {f[:7]: v for f, v in fetch_indec(macro.INDEC_IVA_DGI_ID, limit=lim) if v}
    cheque = {f[:7]: v for f, v in fetch_indec(macro.INDEC_CHEQUE_ID, limit=lim) if v}
    ipc = {f[:7]: v for f, v in fetch_indec(IPC_NIVEL_ID, limit=lim) if v}
    serie = macro._actividad_tributaria_serie_mensual(iva, cheque, ipc)
    return [[f"{ym}-01", round(v, 2)] for ym, v in sorted(serie.items())]


def fetch_credito_privado_serie() -> list:
    """Serie mensual de la variación i.a. REAL de los préstamos al sector
    privado **en pesos** (BCRA var. 117 fin de mes, deflactada por el IPC
    nivel) — la misma métrica del indicador credito_privado (ADR-0022).

    La var. 26 que se usaba antes es `MEyML`: incluye la cartera en dólares
    valuada en pesos, así que una devaluación entraba como crecimiento real del
    crédito (ADR-0251). [[YYYY-MM-01, %]]."""
    fin_mes = {}
    # Desde dic-2022: el interanual de dic-2023 necesita el mismo mes del año
    # anterior. Con la ventana fija de 1350 días la serie empezaba en feb-2024.
    for f, v in sorted(fetch_bcra(macro.BCRA_PRESTAMOS_ID, desde="2022-12-01")):
        fin_mes[f[:7]] = v
    ipc = {f[:7]: v for f, v in fetch_indec("148.3_INIVELNAL_DICI_M_26", limit=60)}
    out = []
    for ym in sorted(fin_mes):
        if ym < "2023-12":
            continue
        prev = f"{int(ym[:4]) - 1}{ym[4:]}"
        if prev in fin_mes and ym in ipc and prev in ipc and fin_mes[prev] and ipc[prev]:
            nominal = fin_mes[ym] / fin_mes[prev] - 1.0
            infl = ipc[ym] / ipc[prev] - 1.0
            out.append([f"{ym}-01", round(((1 + nominal) / (1 + infl) - 1) * 100.0, 1)])
    return out


def fetch_costo_financiamiento_tesoro_serie() -> list:
    """Serie mensual de la tasa REAL que paga el Tesoro por colocar deuda en
    pesos (ADR-0071): TIREA promedio ponderada de las colocaciones del mes,
    deflactada por la inflación esperada a 12 meses del REM.

    Arranca en dic-2023 (primera licitación de la gestión, la LEDE S18E4 a TEM
    8,66%). Los meses sin colocaciones a tasa fija en pesos —enero y febrero de
    2024, cuando todo lo emitido fue CER— quedan fuera de la serie: no se
    inventa un dato que no existe."""
    import colocaciones_complementarias
    tirea = colocaciones_complementarias.completar(macro._tirea_mensual(anios=4))
    rem = macro._rem_12m_por_mes(dias=1400)
    out = []
    for ym in sorted(tirea):
        if ym < "2023-12" or ym not in rem:
            continue
        t = tirea[ym][0]
        real = ((1.0 + t) / (1.0 + rem[ym] / 100.0) - 1.0) * 100.0
        out.append([f"{ym}-01", round(real, 2)])
    return out


def fetch_resultado_primario_serie() -> list:
    """Serie mensual del superávit primario del SPN como porcentaje de la
    recaudación, ambos acumulados 12 meses (ADR-0072). Desde dic-2023."""
    serie = macro._superavit_sobre_recaudacion_12m()
    return [[f"{ym}-01", round(v, 2)] for ym, v in sorted(serie.items())
            if ym >= "2023-12"]


MACRO_DERIVADAS = [
    ("ipc_total", "% mensual", "INDEC (derivado del nivel del IPC)", fetch_ipc_mm_serie),
    ("emae_ia", "% i.a.", "INDEC (Catálogo API-INDEC)", fetch_emae_ia_serie),
    ("emae_difusion", "% de sectores en crecimiento i.a.",
     "INDEC — EMAE apertura sectorial (Catálogo API-INDEC)", fetch_emae_difusion_serie),
    ("ipi_manufacturero", "% i.a. (promedio 3 meses)", "INDEC — IPI manufacturero (Catálogo API-INDEC; respaldo: planilla original)", fetch_ipi_serie),
    ("actividad_tributaria", "% i.a. real (compuesto IVA-DGI/cheque)",
     "Sec. Hacienda — IVA-DGI y créditos/débitos bancarios (vía datos.gob.ar) + INDEC (IPC, deflactor)",
     fetch_actividad_tributaria_serie),
    # acompaña al IPC general en el modal, no puntúa (ADR-0077)
    ("ipc_nucleo", "% mensual", "INDEC — IPC núcleo nacional (vía datos.gob.ar)", fetch_ipc_nucleo_serie),
    # La unidad decía "% i.a. real" y la serie devuelve un ÍNDICE desde el
    # 29-jul-2026, cuando `fetch_recaudacion_real_serie` reemplazó la variación
    # interanual por la base imponible real desestacionalizada. El metadato
    # quedó tres semanas describiendo la métrica anterior; ningún gate lo veía
    # porque card y serie coinciden en el número (88,2 contra 88,2) y G3 sólo
    # compara números.
    ("recaudacion", "índice (100 = 4T-2023)", "Sec. Hacienda (recaudación DGI) + IPC (deflactor)", fetch_recaudacion_real_serie),
    ("credito_privado", "% i.a. real (crédito en pesos)",
     "BCRA (préstamos al sector privado en pesos, var. 117) + IPC INDEC",
     fetch_credito_privado_serie),
    ("costo_financiamiento_tesoro", "% real anual", "Sec. de Finanzas (colocaciones) + BCRA (REM)", fetch_costo_financiamiento_tesoro_serie),
    ("resultado_primario", "% de la recaudación (12m)", "Sec. de Hacienda — IMIG + recaudación", fetch_resultado_primario_serie),
    ("saldo_comercial", "M USD", "INDEC — cuadro original ICA + historia datos.gob.ar", fetch_saldo_ica),
    ("saldo_comercial_12m", "% del comercio (acum. 12 meses)", "INDEC — cuadro original ICA + historia datos.gob.ar", fetch_saldo_12m_serie),
    # el mismo saldo en dólares: acompaña a la cuenta corriente en el modal (ADR-0404)
    ("saldo_comercial_12m_usd", "M USD (acum. 12 meses)", "INDEC — cuadro original ICA + historia datos.gob.ar", fetch_saldo_12m_usd_serie),
    # composición del saldo para la regla automática en la historia del ITCM
    # (ADR-0056): validacion_externa._ajustes_itcm_por_mes las lee
    ("saldo_comercial_expo_12m", "M USD (acum. 12 meses)", "INDEC — cuadro original ICA + historia datos.gob.ar", fetch_expo_12m_serie),
    ("saldo_comercial_impo_12m", "M USD (acum. 12 meses)", "INDEC — cuadro original ICA + historia datos.gob.ar", fetch_impo_12m_serie),
    # acompaña al saldo comercial en el modal, no puntúa (ADR-0080)
    ("cuenta_corriente", "M USD (acum. 4 trimestres)", "INDEC — balanza de pagos (vía datos.gob.ar)", fetch_cuenta_corriente_serie),
    ("reservas_bcra", "millones de dólares netos", "BCRA Planilla SDDS (netas estrictas)", fetch_reservas_netas_serie),
    ("reservas_brutas", "millones de dólares", "BCRA — reservas internacionales (API, variable 1), fin de mes", fetch_reservas_brutas_serie),
    ("meta_reservas_fmi", "% de la meta prorrateada", "BCRA Planilla SDDS (netas estrictas) + metas del programa con el FMI", fetch_meta_reservas_fmi_serie),
    ("tcrm", "índice (base dic-2015)", "BCRA ITCRM", fetch_tcrm_serie),
    ("tcr_terminos_intercambio", "puntaje (0-100)",
     "BCRA ITCRM + INDEC términos del intercambio (vía datos.gob.ar)",
     fetch_tcr_terminos_intercambio_serie),
    # acompaña al compuesto en el modal, no puntúa solo (ADR-0360)
    ("terminos_intercambio", "índice (base 2004=100)",
     "INDEC — términos del intercambio (vía datos.gob.ar)",
     fetch_terminos_intercambio_serie),
    # bilaterales oficiales de la misma planilla (descarga memoizada): el
    # gráfico comparado del modal del TCRM, como lo presenta el propio BCRA
    ("tcrm_bilateral_brasil", "índice (base dic-2015)", "BCRA ITCRM",
     lambda: [[f, v] for f, v in macro.fetch_itcrm_bilateral("brasil")][-32:]),
    ("tcrm_bilateral_eeuu", "índice (base dic-2015)", "BCRA ITCRM",
     lambda: [[f, v] for f, v in macro.fetch_itcrm_bilateral("eeuu")][-32:]),
    ("idm", "pp (brecha i.a. real)", "BCRA (M3/M2 privado) + IPC INDEC", fetch_idm_serie),
    ("desequilibrio_monetario", "pts de tensión (0-100)",
     "BCRA (M2 transaccional privado, circulante, depósitos privados y Mercado de Cambios)",
     fetch_desequilibrio_monetario_serie),
    ("idc", "σ vs. su historia", "BCRA (BADLAR/depósitos/préstamos) + IPC INDEC", fetch_idc_serie),
    ("iai", "% i.a. ponderado", "INDEC (ISAC + bienes de capital importados)", fetch_iai_serie),
    ("icip", "% i.a. ponderado", "INDEC (servicios informática + productividad)", fetch_icip_serie),
]
MACRO_BCRA = [
    (7,  "badlar",             "% anual",  "BCRA"),
    (29, "rem_ipc_12m",        "% anual",  "BCRA"),
    (26, "prestamos_privados", "M ARS",    "BCRA"),
    (15, "base_monetaria",     "M ARS",    "BCRA"),
    (5,  "tc_mayorista",       "ARS/USD",  "BCRA"),
]

POLITICA_INDEC = []
# Cinturón político: sin series INDEC.


# fetch_votometro_serie salió con el Votómetro (ADR-0344).


def fetch_iaf_serie() -> list:
    """Serie MENSUAL de la variación real de las transferencias federales
    (RON Hacienda): el punto YYYY-MM-01 es la ventana de 12 meses que termina en
    ese mes contra los 12 anteriores (ADR-0353). Antes era un punto por año
    calendario cerrado, en diciembre.

    Misma función que la card (`_iaf_12m_moviles`) y misma fórmula (ADR-0239):
    cada flujo mensual a precios de su propio mes. Los puntos de diciembre
    coinciden con la serie anual anterior. Arranca en nov-2018, el primer mes con
    24 meses de planilla. [[YYYY-MM-01, %]]."""
    return [[f"{fin}-01", round(v[0] * 100.0, 1)]
            for fin, v in sorted(politica._iaf_12m_moviles().items())]


def fetch_transferencias_no_automaticas_serie() -> list:
    """Serie MENSUAL del nivel real de las transferencias no automáticas a
    provincias (Presupuesto Abierto; ADR-0378/0397): el punto YYYY-MM-01 es la
    ventana de 12 meses que termina en ese mes contra el total real de 2023.
    Misma función que la card (`politica._transf_na_nivel_vs_base`), así que no
    pueden divergir. Arranca en dic-2023, que es la base misma (0 %).
    [[YYYY-MM-01, %]]."""
    return [[f"{fin}-01", round(v[0] * 100.0, 1)]
            for fin, v in sorted(politica._transf_na_nivel_vs_base().items())]


def fetch_ratio_dnu_serie() -> list:
    """Serie MENSUAL del ratio DNUs/leyes (InfoLeg), ventana móvil de 365 días
    al fin de cada mes desde dic-2023 — misma fórmula que el indicador
    (ADR-0058). Los DNU se cuentan por tipo jurídico, no por coincidencia
    textual (ADR-0241/0410), y las leyes sin las que aprueban tratados
    internacionales (ADR-0415).

    Las mismas funciones que la card: `politica.ratio_dnu_insumos` baja UNA
    vez las leyes y los DNU del tramo que cubren todas las ventanas, y
    `politica.ratio_dnu_contar` cuenta cada una. Un error de lectura corta la
    serie entera (la anterior queda como está) en vez de saltar meses.
    [[YYYY-MM-01, ratio]]."""
    ventanas = [(ym, politica.inicio_ventana_365(date.fromisoformat(fin)), date.fromisoformat(fin))
                for ym, _cutoff, fin in _hcdn_ventanas_12m()]
    if not ventanas:
        return []
    s, au = politica._infoleg_abrir_sesion()
    insumos = politica.ratio_dnu_insumos(s, au, min(v[1] for v in ventanas),
                                         max(v[2] for v in ventanas))
    out = []
    for ym, desde, hasta in ventanas:
        c = politica.ratio_dnu_contar(insumos, desde, hasta)
        if not c["leyes"]:
            print(f"  [WARN] ratio_dnu serie {ym}: sin leyes en la ventana, se omite")
            continue
        out.append([f"{ym}-01", round(c["dnus"] / c["leyes"], 3)])
    return out


def _hcdn_ventanas_12m() -> list:
    """[(YYYY-MM, cutoff_iso, fin_iso)] con ventana móvil de 365 días al fin de
    cada mes, desde dic-2023 hasta hoy."""
    out = []
    y, m = 2023, 12
    hoy = date.today()
    while (y, m) <= (hoy.year, hoy.month):
        fin = min(date(y, m, calendar.monthrange(y, m)[1]), hoy)
        out.append((f"{y}-{m:02d}", (fin - timedelta(days=365)).isoformat(), fin.isoformat()))
        m += 1
        if m > 12:
            m = 1; y += 1
    return out


def fetch_eficacia_serie() -> list:
    """Serie mensual del % de proyectos de ley PE MADUROS (publicados 12-24
    meses antes de cada mes) que se convirtieron en ley, evaluado a fin de
    ese mes — misma fórmula que el indicador tras ADR-0061 (cohorte madura)
    y ADR-0062 (numerador desde el dataset leyes-sancionadas, que cubre las
    sanciones del Senado; denominador sin comunicaciones administrativas —
    ver fetch_eficacia_legislativa en politica.py). Reutiliza
    _hcdn_ventanas_12m() reinterpretando su `cutoff` como el LÍMITE SUPERIOR
    de la cohorte de publicación. Reproducible: la sanción se acota por
    SANCION_DEFINITIVA al CIERRE de ese mes histórico, no hasta hoy, para
    que un punto ya publicado no cambie retroactivamente solo porque el
    proyecto finalmente se sancionó más tarde. Las fechas salen de
    politica._leyes_sancionadas_fechadas (misma regla que la card: con
    correcciones documentadas aplicadas y todas canónicas, si no falla y el
    CSV conserva la serie anterior). [[YYYY-MM-01, %]].

    Si el CKAN no responde (caído desde el 4-nov-2026), la serie sale del
    buscador de proyectos de Diputados (ADR-0432)."""
    try:
        raw_pe = (politica._hcdn_paginate(politica.HCDN_PROYECTOS_RID, q="-PE-")
                  + politica._hcdn_paginate(politica.HCDN_PROYECTOS_RID, q="-JGM-"))
        # Dentro del try, igual que en la card: si el CKAN cae entre los dos
        # recursos, card y serie toman el mismo camino y G3 sigue cerrando.
        san = politica._leyes_sancionadas_fechadas()
    except requests.RequestException as e:
        print(f"  [WARN] eficacia_legislativa serie: CKAN de Diputados sin respuesta ({e}); "
              "se usa el buscador de proyectos")
        return _eficacia_serie_buscador()
    pe = [(r["PROYECTO_ID"], politica._fecha_publicacion_proyecto(r)) for r in raw_pe
          if r.get("PROYECTO_ID")
          and "PROYECTO DE LEY" in str(r.get("TIPO", "")).upper()
          and (politica._RE_PE_EXP.search(r.get("EXP_DIPUTADOS", "") or "")
               or politica._RE_PE_EXP.search(r.get("EXP_SENADO", "") or ""))]
    out = []
    for ym, cohorte_hasta, fin in _hcdn_ventanas_12m():
        cohorte_desde = (date.fromisoformat(cohorte_hasta) - timedelta(days=365)).isoformat()
        pe_ids = {pid for pid, f in pe if cohorte_desde <= f <= cohorte_hasta}
        san_ids = {pid for pid, f in san if f <= fin}
        if pe_ids:
            out.append([f"{ym}-01", round(len(pe_ids & san_ids) / len(pe_ids) * 100.0, 1)])
    return out


# Desde este mes la serie del buscador coincide punto por punto con la del
# CKAN (verificado el 16-nov-2026, enero a noviembre de 2026). Antes
# le faltan uno a tres mensajes por cohorte, así que los meses anteriores se
# conservan como los publicó el CKAN (ADR-0432).
EFICACIA_BUSCADOR_DESDE = "2026-01"


def _eficacia_serie_buscador() -> list:
    """La serie de eficacia con el buscador de Diputados: los meses desde
    EFICACIA_BUSCADOR_DESDE se recalculan con la misma regla; los anteriores
    quedan como estaban en el CSV."""
    previas = {r[0]: float(r[2]) for r in _filas_previas("politica", {"eficacia_legislativa"})
               if r[0][:7] < EFICACIA_BUSCADOR_DESDE}
    ventanas = [v for v in _hcdn_ventanas_12m() if v[0] >= EFICACIA_BUSCADOR_DESDE]
    desde = (date.fromisoformat(ventanas[0][1]) - timedelta(days=365 + 365)).isoformat()
    filas = politica._eficacia_filas_buscador(desde)
    pe = [(f["PROYECTO_ID"], politica._fecha_publicacion_proyecto(f)) for f in filas]
    san = [(f["PROYECTO_ID"], f["SANCION_DEFINITIVA"]) for f in filas if f["SANCION_DEFINITIVA"]]
    out = [[fecha, valor] for fecha, valor in sorted(previas.items())]
    for ym, cohorte_hasta, fin in ventanas:
        cohorte_desde = (date.fromisoformat(cohorte_hasta) - timedelta(days=365)).isoformat()
        pe_ids = {pid for pid, f in pe if cohorte_desde <= f <= cohorte_hasta}
        san_ids = {pid for pid, f in san if f <= fin}
        if pe_ids:
            out.append([f"{ym}-01", round(len(pe_ids & san_ids) / len(pe_ids) * 100.0, 1)])
    return out


def fetch_veto_quorum_serie() -> list:
    """Serie MENSUAL del % de sesiones legislativas de Diputados que quedaron en
    minoría, ventana móvil de 12 meses calendario (ADR-0091).

    Antes era ANUAL —un punto por período legislativo, tres puntos en total— y
    puntuaba una tasa cuyo denominador se reseteaba cada marzo. Ahora usa la
    misma ventana y la misma regla que la card (`politica._veto_quorum_tasa_12m`),
    con una sola descarga de sesiones para todos los meses.
    [[YYYY-MM-DD, %]]."""
    # Si la Cámara no responde, el error sube tal cual: así el aviso lo lee como
    # fuente caída (timeout, conexión) y no como «el fetcher no devolvió puntos»,
    # que parece un error de código (12-nov-2026: hcdn.gob.ar no responde a los
    # runners de GitHub desde el 5-nov y el aviso decía «casi seguro es del código»).
    sesiones = politica._hcdn_sesiones_legislativas()
    out = []
    for fin_mes in _fines_de_mes(date(2023, 12, 1), date.today(), incluir_hoy=True):
        tasa = politica._veto_quorum_tasa_12m(sesiones, fin_mes)
        if tasa is not None:
            out.append([fin_mes.strftime("%Y-%m-%d"), tasa[0]])
    return out


def fetch_comisiones_serie() -> list:
    """Serie mensual del % de proyectos con dictamen (Orden del Día) SIN
    sanción, ventana móvil de 12 meses — misma fórmula que el indicador.
    [[YYYY-MM-01, %]].

    Si el CKAN no responde, sale del buscador de proyectos de Diputados
    (ADR-0436)."""
    dictamenes = []
    caido = False
    for y in range(2023, date.today().year + 1):
        try:
            dictamenes += politica._hcdn_paginate(politica.HCDN_DICTAMENES_RID, q=str(y))
        except requests.RequestException as e:
            caido = True
            print(f"  [WARN] comisiones serie dictámenes {y}: {e}")
        except Exception as e:
            print(f"  [WARN] comisiones serie dictámenes {y}: {e}")
    try:
        if caido:
            raise requests.ConnectionError("CKAN de Diputados sin respuesta")
        raw_san = politica._hcdn_paginate(politica.HCDN_MOVIMIENTOS_RID, q="SANCION")
    except requests.RequestException as e:
        print(f"  [WARN] comisiones serie: {e}; se usa el buscador de proyectos")
        return _comisiones_serie_buscador()
    od = [(str(r["EXPEDIENTE"]).strip(), str(r.get("FECHA", ""))[:10]) for r in dictamenes
          if r.get("EXPEDIENTE") and "orden" in str(r.get("TIPO", "")).lower()]
    san = [(str(r.get("PROYECTO_ID", "")).strip(), str(r.get("FECHA", ""))[:10])
           for r in raw_san if r.get("PROYECTO_ID")]
    out = []
    for ym, cutoff, fin in _hcdn_ventanas_12m():
        od_ids = {e for e, f in od if cutoff <= f <= fin}
        san_ids = {p for p, f in san if cutoff <= f <= fin}
        if od_ids:
            pct = round((len(od_ids) - len(od_ids & san_ids)) / len(od_ids) * 100.0, 1)
            out.append([f"{ym}-01", pct])
    return out


# La caché del buscador cubre las Órdenes del Día del año anterior y el actual:
# desde este mes la ventana de 12 meses cae entera adentro (ADR-0436).
COMISIONES_BUSCADOR_DESDE = "2026-01"


def _comisiones_serie_buscador() -> list:
    import hcdn_buscador
    previas = {r[0]: float(r[2]) for r in _filas_previas("politica", {"comisiones_caidas"})
               if r[0][:7] < COMISIONES_BUSCADOR_DESDE}
    proyectos = politica._dictamenes_buscador()
    out = [[f, v] for f, v in sorted(previas.items())]
    for ym, cutoff, fin in _hcdn_ventanas_12m():
        if ym < COMISIONES_BUSCADOR_DESDE:
            continue
        conteo = hcdn_buscador.comisiones_caidas(proyectos, cutoff, fin)
        if conteo:
            total, aprobados = conteo
            out.append([f"{ym}-01", round((total - aprobados) / total * 100.0, 1)])
    return out


COHESION_BLOQUE_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "cohesion_bloque_serie.json"
COHESION_BLOQUE_SENADO_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "cohesion_bloque_senado_serie.json"
ALINEAMIENTO_SENADORES_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "alineamiento_senadores_serie.json"


def _serie_cohesion_cacheada(store_path: Path, fetch_fn, anio_inicio: int, nombre: str) -> list:
    """Serie ANUAL de cohesión de bloque (índice de Rice) con caché
    persistente por año -- hallazgo real 2026-07-08: cada año requiere
    scrapear TODAS sus actas divididas una por una (~80/año en Senado), y
    repetir esto para 2023..hoy en CADA corrida diaria es lento y expone la
    serie a la intermitencia del sitio fuente (un timeout tira abajo un año
    entero). Mismo patrón ya usado para motos/carne/snic/ivi/sentimiento en
    este archivo: los años CERRADOS (anteriores al actual) son inmutables
    una vez bajados -- no se vuelven a pedir. El año EN CURSO SIEMPRE se
    re-pide (pueden sumarse actas nuevas); si el pedido de hoy falla, se
    degrada al último valor cacheado de ese año en vez de perder el punto
    más nuevo de la serie (que es justo el que dispara el gate G3 si falta).
    `fetch_fn` sigue la firma de politica.fetch_cohesion_bloque[_senado]
    (anio, dias_ventana). [[YYYY-01-01, % cohesión]]."""
    try:
        cache = json.loads(store_path.read_text(encoding="utf-8-sig"))
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, json.JSONDecodeError):
        cache = {}

    hoy_anio = date.today().year
    for anio in range(anio_inicio, hoy_anio + 1):
        clave = str(anio)
        if anio < hoy_anio and clave in cache:
            continue   # año cerrado ya cacheado -- inmutable, no se vuelve a pedir
        try:
            resultado = fetch_fn(anio=anio, dias_ventana=366)
        except Exception as e:
            print(f"  [WARN] {nombre} {anio}: {e}")
            continue
        if resultado and resultado.get("valor") is not None:
            cache[clave] = resultado["valor"]
            store_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
        elif clave not in cache:
            print(f"  [WARN] {nombre} {anio}: sin dato y sin cache previo -- se omite")

    return [[f"{anio}-01-01", cache[str(anio)]]
            for anio in range(anio_inicio, hoy_anio + 1) if str(anio) in cache]


def fetch_cohesion_bloque_serie(anio_inicio: int = 2023) -> list:
    """Serie ANUAL de cohesión del bloque LLA en Diputados (índice de Rice
    promedio): un punto por año desde `anio_inicio`, con dias_ventana=366
    para cubrir TODAS las actas divididas del año sin depender de la fecha de
    corrida — mismo criterio que el indicador cohesion_bloque (Tarea 6).
    Caché persistente por año, ver _serie_cohesion_cacheada.
    [[YYYY-01-01, % cohesión]]."""
    return _serie_cohesion_cacheada(COHESION_BLOQUE_STORE, politica.fetch_cohesion_bloque,
                                     anio_inicio, "cohesion_bloque")


def fetch_cohesion_bloque_senado_serie(anio_inicio: int = 2023) -> list:
    """Serie ANUAL de cohesión del bloque LLA en el Senado (índice de Rice
    promedio): mismo patrón que fetch_cohesion_bloque_serie (Diputados) —
    un punto por año desde `anio_inicio`, con dias_ventana=366 para cubrir
    TODAS las actas divididas del año sin depender de la fecha de corrida.
    Indicador COMPLEMENTARIO (otra cámara), no reemplaza a cohesion_bloque.
    Caché persistente por año, ver _serie_cohesion_cacheada.
    [[YYYY-01-01, % cohesión]]."""
    return _serie_cohesion_cacheada(COHESION_BLOQUE_SENADO_STORE, politica.fetch_cohesion_bloque_senado,
                                     anio_inicio, "cohesion_bloque_senado")


COHESION_SENADO_ACTAS_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "cohesion_bloque_senado_actas.json"


def _detalle_vigente(detalle) -> bool:
    """¿El detalle por acta cacheado de un año cerrado sirve tal cual? Sólo si
    lo escribió la versión actual del cálculo (politica.VERSION_DETALLE_ACTAS:
    bloque del Senado a la fecha de cada votación, ADR-0400, y minoría de cada
    votación, ADR-0401). Un detalle de otra versión se vuelve a pedir: las
    cohesiones y alineamientos viejos contaban como LLA a senadores que ese día
    no lo eran, y sin minoría no se puede filtrar las votaciones divididas. Un
    año cacheado vacío (sin actas con señal) no tiene nada que corregir."""
    if detalle is None:
        return False
    return all(f.get("v") == politica.VERSION_DETALLE_ACTAS for f in detalle)


def _actas_cohesion_senado_cacheadas(anio_inicio: int) -> dict:
    """Cachea el detalle CRUDO por acta (politica.fetch_cohesion_bloque_senado_actas_anio)
    por año -- mismo criterio que _actas_alineamiento_cacheadas: años
    CERRADOS inmutables, el año en curso se re-pide siempre.
    {anio (str): [detalle de fetch_cohesion_bloque_senado_actas_anio]}."""
    try:
        cache = json.loads(COHESION_SENADO_ACTAS_STORE.read_text(encoding="utf-8-sig"))
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, json.JSONDecodeError):
        cache = {}

    hoy_anio = date.today().year
    for anio in range(anio_inicio, hoy_anio + 1):
        clave = str(anio)
        if anio < hoy_anio and _detalle_vigente(cache.get(clave)):
            continue   # año cerrado ya cacheado -- inmutable, no se vuelve a pedir
        try:
            detalle = politica.fetch_cohesion_bloque_senado_actas_anio(anio)
        except Exception as e:
            print(f"  [WARN] cohesion_bloque_senado_actas {anio}: {e}")
            continue
        if detalle is not None:
            cache[clave] = detalle
            COHESION_SENADO_ACTAS_STORE.write_text(
                json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  [OK] cohesion_bloque_senado_actas {anio}: {len(detalle)} actas con señal")
        elif clave not in cache:
            print(f"  [WARN] cohesion_bloque_senado_actas {anio}: sin dato y sin cache previo -- se omite")

    return cache


def fetch_cohesion_bloque_senado_mensual(anio_inicio: int = 2023, dias_ventana: int = 90) -> list:
    """Serie MENSUAL de cohesion_bloque_senado: un punto por fin de mes desde
    diciembre de `anio_inicio` hasta hoy, cada uno una ventana rolling de
    `dias_ventana` días (mismo criterio "Continua (90d)" que el valor live
    de la card) -- mismo patrón que fetch_alineamiento_senadores_prov_mensual
    (ver ese docstring y ADR-0038). Reusa el detalle crudo por acta cacheado
    por año (_actas_cohesion_senado_cacheadas) -- una sola pasada de
    scraping por año, no una por mes. [[YYYY-MM-DD, valor]]."""
    cache = _actas_cohesion_senado_cacheadas(anio_inicio)
    detalle = [fila for detalle_anio in cache.values() for fila in detalle_anio]
    if not detalle:
        return []

    puntos = []
    for fin_mes in _fines_de_mes(date(anio_inicio, 12, 1), date.today(), incluir_hoy=True):
        referencia = datetime(fin_mes.year, fin_mes.month, fin_mes.day)
        resultado = politica._agregar_cohesion_ventana(detalle, referencia, dias_ventana)
        if resultado:
            puntos.append([fin_mes.strftime("%Y-%m-%d"), resultado["valor"]])
    return puntos


COHESION_DIPUTADOS_ACTAS_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "cohesion_bloque_diputados_actas.json"


def _actas_cohesion_diputados_cacheadas(anio_inicio: int) -> dict:
    """Cachea el detalle CRUDO por acta de Diputados
    (politica.fetch_cohesion_bloque_diputados_actas_anio) por año -- mismo
    criterio que _actas_cohesion_senado_cacheadas: años CERRADOS inmutables,
    el año en curso se re-pide siempre. A diferencia de Senado, cada llamada
    a fetch_cohesion_bloque_diputados_actas_anio ya camina sobre la caché
    PERMANENTE por acta de politica.py (_acta_diputados_cacheada) -- este
    caché por año evita además volver a RECORRER (aunque sea solo lookups de
    diccionario) los años cerrados en cada corrida.
    {anio (str): [detalle de fetch_cohesion_bloque_diputados_actas_anio]}."""
    try:
        cache = json.loads(COHESION_DIPUTADOS_ACTAS_STORE.read_text(encoding="utf-8-sig"))
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, json.JSONDecodeError):
        cache = {}

    hoy_anio = date.today().year
    for anio in range(anio_inicio, hoy_anio + 1):
        clave = str(anio)
        if anio < hoy_anio and _detalle_vigente(cache.get(clave)):
            continue   # año cerrado ya cacheado -- inmutable, no se vuelve a pedir
        try:
            detalle = politica.fetch_cohesion_bloque_diputados_actas_anio(anio)
        except Exception as e:
            print(f"  [WARN] cohesion_bloque_diputados_actas {anio}: {e}")
            continue
        if detalle is not None:
            cache[clave] = detalle
            COHESION_DIPUTADOS_ACTAS_STORE.write_text(
                json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  [OK] cohesion_bloque_diputados_actas {anio}: {len(detalle)} actas con señal")
        elif clave not in cache:
            print(f"  [WARN] cohesion_bloque_diputados_actas {anio}: sin dato y sin cache previo -- se omite")

    return cache


def fetch_cohesion_bloque_diputados_mensual(anio_inicio: int = 2023, dias_ventana: int = 90) -> list:
    """Serie MENSUAL de cohesion_bloque (Diputados): un punto por fin de mes
    desde diciembre de `anio_inicio` hasta hoy, cada uno una ventana rolling
    de `dias_ventana` días (mismo criterio "Continua (90d)" que el valor live
    de la card) -- mismo patrón que fetch_cohesion_bloque_senado_mensual
    (ADR-0039) y fetch_alineamiento_senadores_prov_mensual (ADR-0038), ahora
    viable para Diputados gracias a la caché permanente por acta (ADR-0040
    follow-up, 2026-07-09): sin ella, reconstruir 2023..hoy caminaba TODA la
    historia desde el id más reciente en cada una de las 4 llamadas anuales
    (~53min extra medidos en el pipeline completo). Reusa el detalle crudo
    por acta cacheado por año (_actas_cohesion_diputados_cacheadas).
    [[YYYY-MM-DD, valor]]."""
    cache = _actas_cohesion_diputados_cacheadas(anio_inicio)
    detalle = [fila for detalle_anio in cache.values() for fila in detalle_anio]
    if not detalle:
        return []

    puntos = []
    for fin_mes in _fines_de_mes(date(anio_inicio, 12, 1), date.today(), incluir_hoy=True):
        referencia = datetime(fin_mes.year, fin_mes.month, fin_mes.day)
        resultado = politica._agregar_cohesion_ventana(detalle, referencia, dias_ventana)
        if resultado:
            puntos.append([fin_mes.strftime("%Y-%m-%d"), resultado["valor"]])
    return puntos


def fetch_cohesion_bloque_compuesta_mensual(anio_inicio: int = 2023, dias_ventana: int = 90) -> list:
    """Serie MENSUAL del compuesto bicameral de cohesión (ADR-0048): por cada
    fin de mes, Rice de Diputados 65% + Rice del Senado 35%
    (politica.COHESION_PESOS_CAMARAS — la misma fórmula que la card), sobre
    las dos series mensuales por cámara ya cacheadas. Si un mes tiene dato de
    una sola cámara (el Senado arranca en feb-2024), renormaliza igual que la
    card. [[YYYY-MM-DD, valor]]."""
    dip = dict(fetch_cohesion_bloque_diputados_mensual(anio_inicio, dias_ventana))
    sen = dict(fetch_cohesion_bloque_senado_mensual(anio_inicio, dias_ventana))
    pesos = politica.COHESION_PESOS_CAMARAS
    out = []
    for fecha in sorted(set(dip) | set(sen)):
        con_dato = {c: v for c, v in (("diputados", dip.get(fecha)),
                                       ("senado", sen.get(fecha))) if v is not None}
        peso_total = sum(pesos[c] for c in con_dato)
        valor = sum(v * pesos[c] for c, v in con_dato.items()) / peso_total
        out.append([fecha, round(valor, 1)])
    return out


def fetch_alineamiento_senadores_prov_serie(anio_inicio: int = 2023) -> list:
    """Serie ANUAL de alineamiento_senadores_prov (reemplaza a
    gobernadores_alineamiento). Caché persistente por año, ver
    _serie_cohesion_cacheada."""
    return _serie_cohesion_cacheada(ALINEAMIENTO_SENADORES_STORE, politica.fetch_alineamiento_senadores_prov,
                                     anio_inicio, "alineamiento_senadores_prov")


ALINEAMIENTO_SENADORES_ACTAS_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "alineamiento_senadores_actas.json"


def _actas_alineamiento_cacheadas(anio_inicio: int) -> dict:
    """Cachea el detalle CRUDO por acta (politica.fetch_alineamiento_senadores_actas_anio)
    por año -- mismo criterio que _serie_cohesion_cacheada: los años
    CERRADOS son inmutables una vez bajados, el año en curso se re-pide
    siempre. {anio (str): [detalle de fetch_alineamiento_senadores_actas_anio]}.
    Existe para poder derivar la serie MENSUAL (fetch_alineamiento_senadores_prov_mensual)
    sin volver a scrapear el Senado en cada corrida -- el año completo se
    pide una sola vez, la ventana de 90 días se recorta después en Python."""
    try:
        cache = json.loads(ALINEAMIENTO_SENADORES_ACTAS_STORE.read_text(encoding="utf-8-sig"))
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, json.JSONDecodeError):
        cache = {}

    hoy_anio = date.today().year
    for anio in range(anio_inicio, hoy_anio + 1):
        clave = str(anio)
        if anio < hoy_anio and _detalle_vigente(cache.get(clave)):
            continue   # año cerrado ya cacheado -- inmutable, no se vuelve a pedir
        try:
            detalle = politica.fetch_alineamiento_senadores_actas_anio(anio)
        except Exception as e:
            print(f"  [WARN] alineamiento_senadores_actas {anio}: {e}")
            detalle = None
        if detalle is None and clave in cache and not _detalle_vigente(cache[clave]):
            # ADR-0400: un año cacheado con el bloque viejo (de todo el mandato)
            # no se mezcla con los corregidos por fecha: queda afuera hasta
            # que se pueda volver a pedir.
            print(f"  [WARN] alineamiento_senadores_actas {anio}: caché de una versión vieja y sin refresco -- se omite")
            cache.pop(clave)
            continue
        if detalle is not None:
            cache[clave] = detalle
            ALINEAMIENTO_SENADORES_ACTAS_STORE.write_text(
                json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  [OK] alineamiento_senadores_actas {anio}: {len(detalle)} actas con señal")
        elif clave not in cache:
            print(f"  [WARN] alineamiento_senadores_actas {anio}: sin dato y sin cache previo -- se omite")

    return cache


def _fines_de_mes(desde: date, hasta: date, incluir_hoy: bool = False) -> list:
    """Lista de fechas de fin de mes (inclusive) entre `desde` y `hasta`,
    redondeando `desde` al fin de SU mes.

    Con `incluir_hoy=True` agrega `hasta` como punto final cuando no es ya un
    fin de mes. Eso es lo que alinea la serie con la card en los indicadores de
    ventana móvil: la card evalúa su ventana en `date.today()` y la serie, sin
    este punto, terminaba en el último mes CERRADO, mirando una ventana corrida
    un mes. Card y serie quedaban permanentemente desfasadas y sólo coincidían
    por casualidad los días en que las dos ventanas caían igual.

    El desfase no es cosmético: `desafios_legislativos` publicaba 3 en el
    titular (ventana sep-2025→ago-2026) contra 10 en el último punto del
    gráfico (ago-2025→jul-2026), porque los 7 desafíos de agosto de 2025 salen
    de la ventana todos juntos al rodar el mes. Puntúan 90 y 43,6: la página se
    contradecía a sí misma arriba y abajo del mismo indicador (ADR-0172)."""
    puntos = []
    anio, mes = desde.year, desde.month
    while True:
        fin_mes = date(anio, mes, calendar.monthrange(anio, mes)[1])
        if fin_mes > hasta:
            break
        puntos.append(fin_mes)
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    if incluir_hoy and (not puntos or puntos[-1] != hasta):
        puntos.append(hasta)
    return puntos


def fetch_alineamiento_senadores_prov_mensual(anio_inicio: int = 2023, dias_ventana: int = 90) -> list:
    """Serie MENSUAL de alineamiento_senadores_prov: un punto por fin de mes
    desde diciembre de `anio_inicio` hasta hoy, cada uno una ventana rolling
    de `dias_ventana` días (mismo criterio "Continua (90d)" que el valor
    live de la card) -- a diferencia de la serie ANUAL de arriba
    (fetch_alineamiento_senadores_prov_serie, un punto por año con ventana
    de 366 días), esta da resolución mensual real para poder evaluar si las
    anclas del ITCP (PROVISIONAL, ver itcp.BANDAS_ITCP) siguen siendo
    razonables con más recorrido de datos. Reusa el detalle crudo por acta
    cacheado por año (_actas_alineamiento_cacheadas) -- una sola pasada de
    scraping por año, no una por mes. [[YYYY-MM-DD, valor]]."""
    cache = _actas_alineamiento_cacheadas(anio_inicio)
    detalle = [fila for detalle_anio in cache.values() for fila in detalle_anio]
    if not detalle:
        return []

    puntos = []
    for fin_mes in _fines_de_mes(date(anio_inicio, 12, 1), date.today(), incluir_hoy=True):
        referencia = datetime(fin_mes.year, fin_mes.month, fin_mes.day)
        resultado = politica._agregar_alineamiento_ventana(detalle, referencia, dias_ventana)
        if resultado:
            puntos.append([fin_mes.strftime("%Y-%m-%d"), resultado["valor"]])
    return puntos


ADHESION_REFORMAS_FECHAS_PATH = Path(__file__).resolve().parents[1] / "data" / "politica" / "adhesion_reformas_provincial_fechas.json"


def fetch_adhesion_reformas_provincial_serie() -> list:
    """Serie MENSUAL de adhesion_reformas_provincial: % de provincias (sobre
    24) que ya habían adherido al RIGI a cada fin de mes, reconstruida desde
    ADHESION_REFORMAS_FECHAS_PATH (fechas investigadas A MANO, 2026-07-09,
    ADR-0044) -- a diferencia de Diputados/Senado, no existe un endpoint
    único con fecha de adhesión por provincia: cada provincia adhirió con su
    propia ley, publicada en su propio Boletín Oficial provincial, así que
    esta serie no se puede reconstruir con un scraper genérico. Reemplaza el
    punto único que existía antes (el dato SÍ era un STOCK sin historia
    reconstruible -- dejó de serlo el día que se investigaron las fuentes
    provinciales una por una).

    Se suman las leyes complementarias de ADR-0304, con las mismas fechas
    utilizadas por la tarjeta: Santa Fe desde la vigencia explícita de la
    ley, CABA desde su publicación. El catálogo MAGyP omite ambas.

    Las provincias que aparecen HOY en las fuentes pero no tienen fecha
    investigada (adhesiones nuevas posteriores a esta investigación) NO
    entran al histórico -- solo al valor live de la card
    (politica.fetch_adhesion_reformas_provincial, que sigue releyendo la
    tabla y las leyes complementarias en cada corrida). Por eso adhesion_reformas_provincial
    está en G3_EXCEPCIONES de gate_calidad.py: mientras todas las provincias
    adheridas tengan fecha conocida, card y serie
    coinciden exacto; el día que aparezca una provincia nueva sin fecha
    investigada, van a dejar de coincidir hasta que se la investigue a mano
    y se agregue a ADHESION_REFORMAS_FECHAS_PATH.
    [[YYYY-MM-DD, % de provincias]]."""
    provincias_actuales = politica._provincias_adheridas_rigi()
    if not provincias_actuales:
        return []
    try:
        crudo = json.loads(ADHESION_REFORMAS_FECHAS_PATH.read_text(encoding="utf-8-sig"))
        complementarias = json.loads(politica.ADHESION_COMPLEMENTARIAS_PATH.read_text(encoding="utf-8-sig"))
        crudo.update({k: v for k, v in complementarias.items() if not k.startswith("_")})
    except (OSError, json.JSONDecodeError):
        return []
    fechas = {k: v["fecha"] for k, v in crudo.items() if not k.startswith("_")}
    conocidas = {p: datetime.strptime(fechas[p], "%Y-%m-%d").date()
                 for p in provincias_actuales if p in fechas}
    desconocidas = provincias_actuales - set(fechas)
    if desconocidas:
        print(f"  [WARN] adhesion_reformas_provincial: sin fecha investigada para {sorted(desconocidas)} "
              "-- excluidas del histórico mensual, solo cuentan en el valor live de la card")
    if not conocidas:
        return []

    puntos = []
    desde = min(conocidas.values()).replace(day=1)
    for fin_mes in _fines_de_mes(desde, date.today()):
        cuenta = sum(1 for f in conocidas.values() if f <= fin_mes)
        puntos.append([fin_mes.strftime("%Y-%m-%d"), round(cuenta / 24.0 * 100.0, 1)])
    return puntos


def fetch_derrotas_legislativas_mensual() -> list:
    """Serie MENSUAL de derrotas_legislativas: para cada fin de mes desde
    dic-2023, cuántas derrotas legislativas consumadas (vetos insistidos por
    ambas cámaras + decretos rechazados en el recinto bajo la ley 26.122)
    acumulan los 12 meses calendario que terminan en ese mes — la MISMA
    ventana y conteo que la card (politica._derrotas_conteo_12m). Se deriva
    determinísticamente del registro versionado de eventos
    (data/politica/derrotas_legislativas_eventos.json, semilla verificada a
    mano + detección incremental de politica.fetch_derrotas_legislativas, que
    corre ANTES en el mismo pipeline nocturno): sin red, sin re-scrapear por
    mes. Backfill completo dic-2023→hoy disponible desde el día uno.
    [[YYYY-MM-DD, conteo]]."""
    registro = politica._cargar_derrotas_registro()
    if registro is None:
        print(f"  [WARN] derrotas_legislativas: registro de eventos ausente o ilegible "
              f"({politica.DERROTAS_EVENTOS_PATH}) -- serie omitida")
        return []
    eventos = politica._derrotas_eventos(registro)
    puntos = []
    for fin_mes in _fines_de_mes(date(2023, 12, 1), date.today(), incluir_hoy=True):
        total, _, _, _ = politica._derrotas_conteo_12m(eventos, fin_mes)
        puntos.append([fin_mes.strftime("%Y-%m-%d"), total])
    return puntos


def fetch_bloqueo_sostenido_mensual() -> list:
    """Serie MENSUAL de bloqueo_sostenido (ADR-0069): para cada fin de mes
    desde dic-2023, % de normas DESAFIADAS en el recinto (insistencias de
    veto votadas + decretos votados bajo la ley 26.122) en los 12 meses
    calendario que terminan en ese mes que seguían EN PIE al cierre — la
    MISMA ventana y regla que la card (politica._bloqueo_tasa_12m, que evalúa
    la caída al corte del mes histórico: un punto ya publicado no cambia
    retroactivamente porque la norma cayera después). Se deriva
    determinísticamente del registro versionado de eventos (el mismo de
    derrotas_legislativas, que fetch_bloqueo_sostenido actualiza ANTES en el
    pipeline nocturno): sin red, sin re-scrapear por mes. Los meses sin
    desafíos en ventana no generan punto (sin denominador no hay tasa: el
    primer desafío real es el DNU 70/2023 en mar-2024, así que la serie
    arranca ahí y el motor renormaliza antes — igual que veto_quorum entre
    períodos). Backfill completo dic-2023→hoy desde el día uno.
    [[YYYY-MM-DD, %]]."""
    registro = politica._cargar_derrotas_registro()
    if registro is None:
        print(f"  [WARN] bloqueo_sostenido: registro de eventos ausente o ilegible "
              f"({politica.DERROTAS_EVENTOS_PATH}) -- serie omitida")
        return []
    desafios = politica._bloqueo_desafios(registro)
    puntos = []
    for fin_mes in _fines_de_mes(date(2023, 12, 1), date.today(), incluir_hoy=True):
        tasa = politica._bloqueo_tasa_12m(desafios, fin_mes)
        if tasa is not None:
            puntos.append([fin_mes.strftime("%Y-%m-%d"), tasa[0]])
    return puntos


def fetch_desafios_legislativos_mensual() -> list:
    """Serie MENSUAL de desafios_legislativos (ADR-0089): conteo de normas del
    Ejecutivo DESAFIADAS en el recinto en los 12 meses calendario que terminan
    en cada mes, desde dic-2023.

    Sale del mismo `_bloqueo_tasa_12m` que la tasa de bloqueo —posición 1 de la
    tupla, donde la tasa es la 0— así que las dos series ven exactamente el
    mismo conjunto de eventos y la misma ventana. Que compartan la llamada no
    es economía de código: son el denominador y el numerador de la misma razón,
    y calcularlos por separado los dejaría inconsistentes entre sí.
    A diferencia de la tasa, acá el mes sin desafíos SÍ genera punto: cero
    desafíos es información (el Congreso no confrontó), no ausencia de dato.
    [[YYYY-MM-DD, conteo]]."""
    registro = politica._cargar_derrotas_registro()
    if registro is None:
        print(f"  [WARN] desafios_legislativos: registro de eventos ausente o ilegible "
              f"({politica.DERROTAS_EVENTOS_PATH}) -- serie omitida")
        return []
    desafios = politica._bloqueo_desafios(registro)
    puntos = []
    for fin_mes in _fines_de_mes(date(2023, 12, 1), date.today(), incluir_hoy=True):
        tasa = politica._bloqueo_tasa_12m(desafios, fin_mes)
        puntos.append([fin_mes.strftime("%Y-%m-%d"), float(tasa[1]) if tasa else 0.0])
    return puntos


def fetch_rotacion_gabinete_serie() -> list:
    """Serie MENSUAL de rotacion_gabinete: salidas de rango ministerial (JGM +
    ministros) acumuladas en la ventana móvil de 12 meses que termina en cada
    mes, desde dic-2023 (asunción) hasta el mes CORRIENTE inclusive —
    determinística desde el registro curado data/politica/gabinete_salidas.json
    (misma familia que adhesion_reformas_provincial_fechas.json: dataset
    curado y versionado, sin red). Los movimientos laterales dentro del
    gabinete y las reestructuraciones de la Ley de Ministerios no cuentan
    (viven en claves aparte del registro, ver su _meta).

    El mes corriente SÍ se incluye (fechado al día 1, como las series INDEC):
    la ventana de 12 meses calendario que termina en el mes en curso es
    exactamente la métrica del valor live de la card
    (politica.fetch_rotacion_gabinete), así que card y serie[-1] coinciden
    por construcción y el G3 del gate no necesita excepción — un no-evento en
    lo que va del mes es dato, no un parcial. [[YYYY-MM-01, salidas 12m]]."""
    registro = politica.cargar_gabinete_salidas()
    if registro is None or not isinstance(registro.get("salidas"), list):
        print("[WARN] rotacion_gabinete_serie: registro curado ausente o ilegible")
        return []
    salidas = registro["salidas"]
    puntos = []
    anio, mes = 2023, 12
    hoy = date.today()
    while (anio, mes) <= (hoy.year, hoy.month):
        ym = f"{anio}-{mes:02d}"
        puntos.append([f"{ym}-01", len(politica.salidas_gabinete_ventana_12m(salidas, ym))])
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return puntos


def fetch_cepa_movilizacion_serie(max_paginas: int = 40) -> list:
    """ADR-0433: cada punto es el promedio mensual de casos (0-100 sobre
    CEPA_MAX_CASOS_MES) del último tramo que cita un informe; lo de abajo
    sobre la rama m_tot es la historia del método anterior.

    Backfill histórico de movilizacion_cepa: escanea hasta `max_paginas`
    páginas de centrocepa.com.ar/documentos/informes (10 informes por
    página) buscando TODOS los links con "conflictividad"/"conflictos-laborales"
    en la URL -- no solo el más reciente, a diferencia de
    politica.fetch_cepa_movilizacion(). Verificado en vivo (2026-07-08): con
    40 páginas se cubren de sobra los ~4 informes de este tipo publicados
    hasta la fecha (CEPA recién empezó a publicarlos a fines de 2025 -- no
    hay nada más atrás que buscar). Reusa politica._extraer_cifra_cepa /
    politica._fecha_informe_cepa, pero NO se limita a saltear los informes
    donde _extraer_cifra_cepa devuelve None (ausencia de cualquier patrón
    conocido) -- también filtra por el campo "rama" que esa función expone
    (hallazgo en vivo 2026-07-08): el informe 748 ("2 años de Milei") acumula
    desde ene-2024, sin la frase-gatillo "desde inicios del año en curso" que
    usa el indicador vigente, PERO su cuerpo también trae una oración con un
    promedio mensual ("promediando 24 casos por mes") que sí matchea la rama
    m_mes de _extraer_cifra_cepa (rama anterior a esta tarea, no se modifica
    acá) -- por lo tanto NO devuelve None, devuelve {"rama": "m_mes", ...}.
    Esa cifra es una TASA mensual sobre una ventana ene24-sep25, mientras que
    el indicador vigente (rama m_tot, "acumulados desde inicios del año en
    curso") es un CONTEO acumulado -- dos escalas incompatibles
    (CEPA_MAX_CASOS_MES=80 vs. CEPA_MAX_CONFLICTOS_TOT=200) que no deben
    mezclarse en la misma serie. Por eso acá, a diferencia de
    fetch_cepa_movilizacion() (que no discrimina entre ramas porque solo ve
    UN informe a la vez y ese informe siempre viene de m_tot en la
    práctica), se descartan explícitamente las lecturas rama="m_mes": solo
    se conservan lecturas rama="m_tot" ("conflictos acumulados"), homogéneas
    con el valor vigente publicado hoy (50.5 = 101/200*100, informe 809).
    [[YYYY-MM-DD, índice 0-100]]."""
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        print("[WARN] movilizacion_cepa_serie: beautifulsoup4 no disponible")
        return []

    links = []
    for page in range(max_paginas):
        page_url = politica.CEPA_INFORMES_URL if page == 0 else f"{politica.CEPA_INFORMES_URL}?start={page * 10}"
        try:
            r = requests.get(page_url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
        except requests.RequestException:
            break
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href_lower = a["href"].lower()
            if any(kw in href_lower for kw in ("conflictividad", "conflictos-laborales")):
                links.append(a["href"])

    out = []
    vistos = set()
    for href in links:
        if href in vistos:
            continue
        vistos.add(href)
        informe_url = ("https://centrocepa.com.ar" + href) if href.startswith("/") else href
        try:
            r2 = requests.get(informe_url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r2.raise_for_status()
        except requests.RequestException as e:
            print(f"[WARN] movilizacion_cepa_serie: {informe_url}: {e}")
            continue
        # ADR-0433: desde el informe 893 (12-nov-2026) el indicador es el
        # promedio mensual de casos del último tramo citado; los informes que
        # sólo traen el acumulado del año no son comparables y quedan afuera.
        cifra_info = politica._promedio_mensual_cepa(r2.text)
        if cifra_info is None:
            continue
        fecha = politica._fecha_informe_cepa(r2.text)
        out.append([fecha, cifra_info["valor"]])

    out.sort(key=lambda x: x[0])
    return out


def fetch_conflictividad_nacional_mensual() -> list:
    """Serie mensual de conflictividad_nacional (ADR-0052): % de variación
    del acumulado 12 meses de eventos Protests+Riots de ACLED en TODO el
    país contra el total 2023, mes a mes desde dic-2023 (primera ventana
    12m íntegramente post-asunción, comparable con la base). Lee la serie
    "mensual_nacional" del store que llena gestion.actualizar_protestas_caba()
    (una sola descarga de ~8 MB por corrida, memo por proceso en gestion).
    El último grupo mensual se EXCLUYE si el viernes final cubierto no llega a fin de mes —
    misma regla que politica.fetch_conflictividad_nacional(), así el último
    punto de la serie coincide con la card (G3). No se emiten puntos
    pre-dic-2023: la cobertura ACLED pre-2020 no es confiable y 2023 es la
    base, no un punto de la curva. [[YYYY-MM-01, % vs 2023]]."""
    import json as _json
    if not gestion.PROTESTAS_STORE_PATH.exists():
        return []
    store = _json.loads(gestion.PROTESTAS_STORE_PATH.read_text(encoding="utf-8"))
    from acled_calendario import serie_12m
    calculo = serie_12m(store, "mensual_nacional")
    return [[p["fecha"], p["variacion"]] for p in calculo["puntos"]]


POLITICA_DERIVADAS = [
    ("iaf_transferencias", "% i.a. real (12m móviles)",
     "RON Hacienda (planilla mensual) + IPC INDEC deflactado mes a mes", fetch_iaf_serie),
    ("transferencias_no_automaticas", "% real vs 2023 (12m móviles)",
     "Presupuesto Abierto (devengado, transferencias a provincias sin las automáticas) + IPC INDEC deflactado mes a mes",
     fetch_transferencias_no_automaticas_serie),
    ("ratio_dnu", politica.UNIDAD_RATIO_DNU, "InfoLeg",
     fetch_ratio_dnu_serie),
    ("desafios_legislativos", "normas desafiadas en el recinto (12m)",
     "Actas de Diputados y Senado + InfoLeg — elaboración CIGOB",
     fetch_desafios_legislativos_mensual),
    # ADR-0377: salen del MISMO registro y la MISMA cuenta que la card
    # (politica.serie_eventos_12m), así que card y serie no pueden divergir.
    ("insistencias_vetos", "vetos insistidos por las dos cámaras (12m)",
     "Actas de Diputados y Senado + InfoLeg — elaboración CIGOB",
     lambda: [[f"{ym}-01", v] for ym, v in sorted(politica.serie_eventos_12m(
         politica._insistencias_completas(politica._cargar_derrotas_registro())).items())]),
    ("rechazos_decretos", "decretos derogados por las dos cámaras (12m)",
     "Actas de Diputados y Senado + InfoLeg — elaboración CIGOB",
     lambda: [[f"{ym}-01", v] for ym, v in sorted(politica.serie_eventos_12m(
         politica._decretos_derogados(politica._cargar_derrotas_registro())).items())]),
    # La serie sale del MISMO cálculo que la card (politica.cobertura_judicial_serie):
    # el padrón ancla el nivel y los registros de designaciones y renuncias lo
    # mueven mes a mes, así que card y serie no pueden divergir (ADR-0126).
    # ADR-0168. Las cuatro salen del MISMO origen que su card, así que card y
    # serie no pueden divergir (el patrón contrario causó ADR-0086 y ADR-0087).
    # produccion_legislativa la recalcula el colector contra HCDN; las otras
    # tres leen el relevamiento versionado, que es también lo que lee la card.
    ("produccion_legislativa", "leyes sancionadas (12m móviles)",
     "Cámara de Diputados — dataset de leyes sancionadas",
     lambda: [[f"{ym}-01", v]
              for ym, v in sorted(politica.produccion_legislativa_serie().items())]),
    ("paralisis_denuncias", "sesiones de las comisiones de control (12m móviles)",
     "Consejo de la Magistratura — archivo de notas de las comisiones",
     lambda: [[f"{ym}-01", v]
              for ym, v in sorted(politica.paralisis_denuncias_serie().items())]),
    # Las dos anuales se publican con el punto en enero del año que describen:
    # el rezago declarado en REZAGO_MESES_ITCP (9 y 12 meses) es el que avisa
    # que estas dos no son pulso de hoy (ADR-0092).
    ("judicializacion", "% de sumarios con medida cautelar (Federal + Nacional)",
     "SAIJ — buscador de jurisprudencia",
     lambda: [[f"{a}-01-01", v]
              for a, v in sorted(politica.judicializacion_serie().items())]),
    ("velocidad_resolucion", "% de expedientes resueltos sobre ingresados",
     "CSJN — anuario estadístico",
     lambda: [[f"{a}-12-31", v] for a, v in sorted(
         politica._leer_store(politica.CSJN_FUENTES_PATH)["velocidad_de_resolucion"]
         ["serie_historica_completa"]["tasa_resolucion_pct"].items())]),
    ("cobertura_judicial", "% estimado de cargos con juez designado",
     "Ministerio de Justicia, Boletín Oficial y Consejo de la Magistratura — movimientos netos",
     lambda: [[f"{ym}-01", v]
              for ym, v in sorted(_cobertura_judicial_de_la_card().items())]),
    # La serie la calcula el propio colector: la card de politica.py devuelve el
    # último punto de esta misma lista, así que no pueden divergir (ADR-0088;
    # el patrón contrario causó ADR-0086 y ADR-0087 el día anterior).
    ("brecha_obra_publica", "pp (obra pública − privada, 12m móviles)",
     "INDEC · Encuesta Cualitativa de la Construcción (ISAC, Cuadro 7.1)",
     politica.brecha_obra_publica_serie),
    # Mismo patrón: la card es el último punto de esta lista (ADR-0150). Desde
    # ADR-0391 promedia por cámara la UIA y AFAC.
    ("apoyo_empresario", "saldo de postura (−1 a +1, 12m móviles)",
     "Comunicados de la Unión Industrial Argentina (UIA) y la Asociación de Fábricas Argentinas de Componentes (AFAC) — codificación CIGOB",
     politica.apoyo_empresario_serie),
    # Mismo patrón, mismo cálculo, otro sector (ADR-0380).
    ("apoyo_comercio", "saldo de postura (−1 a +1, 12m móviles)",
     "Comunicados de la Cámara Argentina de Comercio y Servicios (CAC) — codificación CIGOB",
     politica.apoyo_comercio_serie),
    # Mismo patrón, tercer sector (ADR-0384), promediando el saldo de cada cámara.
    ("apoyo_campo", "saldo de postura (−1 a +1, 12m móviles)",
     "Comunicados de Coninagro, la Sociedad Rural Argentina (SRA) y las Confederaciones Rurales Argentinas (CRA) — codificación CIGOB",
     politica.apoyo_campo_serie),
    # Cuarto sector (ADR-0391): la construcción, con el mismo saldo.
    ("apoyo_construccion", "saldo de postura (−1 a +1, 12m móviles)",
     "Comunicados de la Cámara Argentina de la Construcción (CAMARCO) — codificación CIGOB",
     politica.apoyo_construccion_serie),
    ("eficacia_legislativa", "% proyectos PE aprobados (12m móviles)", "Cámara de Diputados (datos abiertos)", fetch_eficacia_serie),
    ("veto_quorum", "% sesiones en minoría (12m móviles)", "Cámara de Diputados — índice oficial de sesiones", fetch_veto_quorum_serie),
    ("comisiones_caidas", "% con dictamen sin sanción (12m móviles)", "Cámara de Diputados (datos abiertos)", fetch_comisiones_serie),
    ("derrotas_legislativas", "derrotas del Ejecutivo en el recinto (12m móviles)",
     "InfoLeg + actas del Senado — elaboración CIGOB",
     fetch_derrotas_legislativas_mensual),
    ("bloqueo_sostenido", "% normas desafiadas en el recinto que siguen en pie (12m móviles)",
     "Actas de Diputados y Senado + InfoLeg — elaboración CIGOB",
     fetch_bloqueo_sostenido_mensual),
    # cohesion_bloque es el COMPUESTO bicameral desde 2026-07-10 (ADR-0048):
    # las dos series mensuales por cámara (fetch_cohesion_bloque_diputados_mensual
    # y fetch_cohesion_bloque_senado_mensual, cada una con su caché permanente
    # por acta — ver ADR-0040/0041 para por qué eso importa, ~53min de
    # diferencia) siguen siendo los insumos, pero al CSV va una sola serie
    # 65/35 — la card del Senado dejó de existir como indicador propio, así
    # que su serie separada se purga del CSV en la primera corrida sin merge.
    ("cohesion_bloque", "% cohesión (índice de Rice bicameral 65/35, votaciones divididas)",
     "Votaciones nominales de Diputados y Senado — elaboración CIGOB",
     fetch_cohesion_bloque_compuesta_mensual),
    # La card es el último punto de esta lista (mismo cálculo): diputados a
    # favor, promedio del mes; un mes sin votaciones conserva el último (ADR-0423).
    ("votos_sobre_bancas", "diputados a favor (promedio del mes; sin votaciones, el último)",
     "Votaciones nominales de Diputados — elaboración CIGOB",
     politica.votos_sobre_bancas_serie),
    ("adhesion_reformas_provincial", "% de jurisdicciones (sobre 24) adheridas al RIGI",
     "Tabla de provincias adheridas — Ministerio de Agricultura, Ganadería y Pesca",
     fetch_adhesion_reformas_provincial_serie),
    ("rotacion_gabinete", "salidas de rango ministerial (acum. 12 meses)",
     "Decretos de designación y renuncia — Boletín Oficial (registro curado CIGOB)",
     fetch_rotacion_gabinete_serie),
    # conflictividad_nacional (ADR-0052): la pata puntuante de
    # conflicto_social — ACLED país entero, misma descarga que protestas.
    ("conflictividad_nacional", "% var. eventos de protesta y disturbios en el país vs 2023 (12m móviles)",
     "ACLED — agregado semanal por provincia (elaboración CIGOB)",
     fetch_conflictividad_nacional_mensual),
    ("jornadas_individuales_no_trabajadas_12m",
     "jornadas individuales no trabajadas (12m móviles)",
     "Secretaría de Trabajo — Estadísticas de conflictos laborales",
     politica.fetch_jornadas_individuales_no_trabajadas_serie),
    # movilizacion_cepa: seguimiento interno desde 2026-07-11 (ADR-0052) —
    # la serie se sigue guardando como contraste, igual que rotacion_gabinete.
    ("movilizacion_cepa", "Índice de conflictividad social (0-100)",
     "Centro CEPA — informes de conflictividad (elaboración CIGOB)",
     fetch_cepa_movilizacion_serie),
    ("alineamiento_senadores_prov", "% votos de senadores no-LLA alineados con LLA",
     "Votaciones nominales del Senado — elaboración CIGOB",
     fetch_alineamiento_senadores_prov_mensual),
    # protestas_caba NO se registra acá: ya está en GESTION_DERIVADAS
    # (fetch_protestas_serie) y build_series() en publicar.py fusiona TODOS
    # los CSV de output/series/ en un único dict keyed por indicador — la
    # clave "protestas_caba" ya queda disponible para el ITCP de política sin
    # duplicar la descarga (~8 MB de ACLED) ni la lógica de scraping.
]

VIDA_INDEC = [
    # NIVEL del IPC bajo clave propia: es un INSUMO (deflactor del crédito de
    # consumo en publicar), no la serie de la card ipc_total (que publica el
    # % m/m desde macro) — con la misma clave, la fusión de CSVs las mezclaba.
    ("148.3_INIVELNAL_DICI_M_26", "ipc_nivel",    "indice base dic-2016=100", "INDEC (Catálogo API-INDEC)"),
    ("42.3_EPH_PUNTUATAL_0_M_30", "desocupacion", "%",                        "INDEC/datos.gob.ar"),
]
# Derivadas: la variación m/m % de cada serie INDEC de índices (misma métrica que
# muestra la card del indicador), reconstruida para todo el histórico disponible.
VIDA_DERIVADAS = [
    ("ipc_alimentos",    "% frente al IPC general desde fines de 2023", "INDEC — IPC alimentos y nivel general (elab. CIGOB)", lambda: fetch_alimentos_sobre_ipc_serie()),
]


@_con_config_de_vida
def fetch_peso_tarifas_iiep_serie() -> list:
    _entrar_a_vida_cotidiana()
    from iiep_tarifas import fetch_iiep_tarifas_serie
    return fetch_iiep_tarifas_serie()


@_con_config_de_vida
def fetch_peso_tarifas_iiep_historia() -> list[dict]:
    _entrar_a_vida_cotidiana()
    from iiep_tarifas import fetch_iiep_tarifas_historia
    return fetch_iiep_tarifas_historia()


VIDA_DERIVADAS.append(
    ("peso_tarifas", "% del salario registrado promedio",
     "IIEP UBA-CONICET — Canasta de Servicios Públicos del AMBA",
     fetch_peso_tarifas_iiep_serie)
)
@_con_config_de_vida
def fetch_icc_serie(meses: int = 60) -> list:
    """Serie histórica del ICC UTDT: parsea TODAS las filas del XLS oficial, no
    sólo la última como el indicador. Reusa el scraper del colector de vida.
    Devuelve los últimos `meses` como [[YYYY-MM-01, icc]] ascendente.

    La columna es la del **total nacional**, ubicada por encabezado con la misma
    función que usa la card (ADR-0242). Antes leía la columna 1 por posición, que
    es `ICC Capital`: card y serie coincidían entre sí y las dos publicaban CABA
    con rótulo nacional, así que el gate G3 no tenía nada que marcar."""
    import xlrd
    _entrar_a_vida_cotidiana()
    from utdt_icc import _get_latest_xls_fname, columna_icc_nacional
    from config import UTDT_ICC_DOWNLOAD_BASE
    r = requests.get(UTDT_ICC_DOWNLOAD_BASE + _get_latest_xls_fname(),
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT, verify=False)
    r.raise_for_status()
    wb = xlrd.open_workbook(file_contents=r.content)
    ws = wb.sheets()[0]
    col = columna_icc_nacional(ws)
    out = []
    for i in range(ws.nrows):
        fc, vc = ws.cell(i, 0), ws.cell(i, col)
        if fc.ctype == xlrd.XL_CELL_DATE and vc.ctype == xlrd.XL_CELL_NUMBER:
            t = xlrd.xldate_as_tuple(fc.value, wb.datemode)
            out.append([f"{t[0]}-{t[1]:02d}-01", round(vc.value, 1)])
    return out[-meses:]


UTDT_PUBLICADO = Path(__file__).resolve().parents[1] / "data" / "vida" / "utdt_publicado.json"


def _con_lo_publicado(indicador: str, bajar, decimales: int) -> list:
    """La serie de la planilla de la UTDT o, si el sitio no la entrega, la guardada más los meses
    que la universidad ya difundió y están en `utdt_publicado.json` (ADR-0455).

    Sólo ante un error de red: un cambio de formato tiene que seguir fallando. Sin un mes nuevo
    en el registro también falla, y la serie se conserva como siempre."""
    try:
        return bajar()
    except requests.RequestException as e:
        previa = sorted([r[0], float(r[2])] for r in _filas_previas("vida_cotidiana", {indicador}))
        if not previa:
            raise
        registro = json.loads(UTDT_PUBLICADO.read_text(encoding="utf-8"))[indicador]
        nuevos = sorted([x["fecha"], round(float(x["valor"]), decimales)] for x in registro)
        if not nuevos or nuevos[-1][0] < previa[-1][0]:
            raise
        print(f"  [WARN] {indicador}: planilla UTDT no disponible ({e}); se suma lo publicado a la serie del store")
        return previa + [x for x in nuevos if x[0] > previa[-1][0]]


VIDA_DERIVADAS.append(
    ("icc_utdt", "índice", "UTDT (ICC, serie XLS)", lambda: _con_lo_publicado("icc_utdt", fetch_icc_serie, 1))
)


def _utdt_xls(listado_url):
    """Contenido del XLS más reciente de una página de serie histórica de la UTDT.

    Todas siguen el mismo patrón —el listado enlaza el archivo por `fname`— así
    que el scraper del ICC sirve para el resto con sólo cambiar la URL."""
    r = requests.get(listado_url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT, verify=False)
    r.raise_for_status()
    fnames = sorted(set(re.findall(r'download\.php\?fname=([^"\'&]+)', r.text)))
    if not fnames:
        raise ValueError(f"UTDT: sin link de descarga en {listado_url}")
    x = requests.get("https://www.utdt.edu/download.php?fname=" + fnames[0],
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 2, verify=False)
    x.raise_for_status()
    return x.content


def _utdt_niveles(listado_url) -> dict:
    """{YYYY-MM: nivel} del XLS de una serie histórica de la UTDT.

    Todas las planillas comparten el layout (col 0 fecha, col 1 valor), así que
    el parseo va una sola vez: había tres copias del mismo loop en este archivo
    y de ahí salían las divergencias entre la card y su serie."""
    import xlrd
    wb = xlrd.open_workbook(file_contents=_utdt_xls(listado_url))
    ws = wb.sheets()[0]
    out = {}
    for i in range(ws.nrows):
        fc, vc = ws.cell(i, 0), ws.cell(i, 1)
        if fc.ctype == xlrd.XL_CELL_DATE and vc.ctype == xlrd.XL_CELL_NUMBER:
            t = xlrd.xldate_as_tuple(fc.value, wb.datemode)
            out[f"{t[0]}-{t[1]:02d}"] = vc.value
    return out


@_con_config_de_vida
def fetch_indice_lider_serie(meses: int = 60) -> list:
    """NIVEL del Índice Líder de la UTDT — el mismo número que publica la card.

    Segundo caso del mismo defecto que `alquiler_real` (auditoría de UI
    29-jul-2026): la card puntúa —13% de la dimensión empleo del ITVC— y su
    serie tenía un solo punto porque nunca se registró acá. El componente
    rebaseado (`itvc_lider`) sí tenía historia, pero es otra escala: 100 =
    4T-2023, no el nivel que muestra la card.

    Redondeo a 1 decimal, igual que la card en publicar.py, para que G3 cierre.

    Acotada a `meses` como la del ICC: el XLS de la UTDT arranca en 1993 y son
    402 puntos. No es que sobre historia, es que la sparkline de la card
    comprime 33 años y el movimiento reciente —lo que la card informa— queda
    invisible. 60 meses quedan muy por encima del piso de dic-2023.
    [[YYYY-MM-01, índice]]."""
    _entrar_a_vida_cotidiana()
    from config import UTDT_IL_LISTADO
    niveles = sorted(_utdt_niveles(UTDT_IL_LISTADO).items())
    return [[f"{ym}-01", round(v, 1)] for ym, v in niveles][-meses:]


@_con_config_de_vida
def fetch_itvc_lider() -> list:
    """I_IL (ADR-0112): Índice Líder de la UTDT rebaseado a 4T-2023.

    Es el único componente PROSPECTIVO del cinturón: está construido para
    anticipar puntos de giro del ciclo, mientras el resto describe lo que ya
    pasó. Se rebasea igual que los demás (100 = 4T-2023) y NO se invierte:
    un líder más alto anticipa mejor actividad, que es mejora.
    [[YYYY-MM-01, índice]]."""
    _entrar_a_vida_cotidiana()
    from config import UTDT_IL_LISTADO
    return _itvc_rebase(_utdt_niveles(UTDT_IL_LISTADO))


VIDA_DERIVADAS.append(
    ("itvc_lider", "índice (100 = 4T-2023)", "UTDT — Índice Líder (serie XLS)", fetch_itvc_lider)
)
# Unidad y fuente COPIADAS de la card (publicar.py)
VIDA_DERIVADAS.append(
    ("indice_lider", "índice", "UTDT — Índice Líder (CIF)", fetch_indice_lider_serie)
)
VIDA_DERIVADAS.append(
    ("pobreza_nowcast", "% de personas", "UTDT — Nowcast de Pobreza (informes PDF)",
     fetch_pobreza_nowcast_serie)
)
VIDA_DERIVADAS.append(
    ("pobreza_indec", "% de personas", "INDEC — EPH continua (vía datos.gob.ar)",
     fetch_pobreza_indec_serie)
)
# Componente del ITVC: pobreza rebaseada a 4T-2023 e invertida. Va DESPUES de los
# dos fetchers de pobreza porque los usa a los dos (nivel del nowcast, base del INDEC).
VIDA_DERIVADAS.append(
    ("itvc_pobreza", "índice de la escala común (cortes fijos, ADR-0425)",
     "UTDT — Nowcast de Pobreza", fetch_itvc_pobreza)
)


SENTIMIENTO_SERIE_STORE = Path(__file__).resolve().parents[1] / "data" / "vida" / "sentimiento_serie.json"


@_con_config_de_vida
def fetch_sentimiento_serie() -> list:
    """Serie MENSUAL del sentimiento digital (ADR-0034 + ADR-0222): canasta de
    los 6 términos en VENTANA FIJA 2021→hoy, resolución mensual nativa.

    El cálculo vive en el colector (`vida_cotidiana/collectors/trends.py`) y no
    acá: la card y la serie salen del MISMO store, así que no pueden discrepar
    ni gastar dos rondas de pedidos contra una fuente con rate limit. Cada
    término se consulta solo y se rebasa contra su propio 4T-2023 dentro de esa
    consulta —el escalar de Trends se cancela en el cociente—, y la canasta es
    el promedio simple de los seis índices. El mes en curso se descarta.
    [[YYYY-MM-01, índice base 100 = 4T-2023]]."""
    _entrar_a_vida_cotidiana()
    import trends as _t
    store = _t.fetch_sentimiento_store(SENTIMIENTO_SERIE_STORE)
    mensual = store.get("mensual") or {}
    if not mensual:
        # Se levanta a propósito en vez de devolver []: `_correr` trata el error
        # como fuente caída y `_filas_previas` conserva las filas que el CSV ya
        # tenía. Devolviendo una lista vacía, la escritura completa borraría la
        # serie del gráfico sin que nada avisara — que es el modo de falla que
        # documenta `_filas_previas`, en este mismo archivo.
        raise ValueError("Trends sin datos y sin store utilizable "
                         f"(formato {_t.SENTIMIENTO_ESQUEMA})")
    viejos = [kw for kw, t in store.get("terminos", {}).items()
              if t.get("actualizado") != datetime.today().strftime("%Y-%m-%d")]
    if viejos:
        print(f"  [WARN] sentimiento: {len(viejos)} término(s) del store previo "
              f"({', '.join(viejos)}); la canasta llega hasta {max(mensual)}")
    return [[f"{ym}-01", v] for ym, v in sorted(mensual.items())]


VIDA_DERIVADAS.append(
    ("sentimiento_digital", "índice (100 = 4T-2023)",
     "Google Trends (6 términos, ventana fija 2021→, ADR-0222)", fetch_sentimiento_serie)
)


# La serie de indice_intencion_migratoria se descargaba acá hasta ADR-0205.
# El indicador se retiró con el cinturón de espíritu de época, así que el
# nocturno dejó de bajarla: lo ya recolectado queda congelado en
# data/vida/intencion_migratoria_serie.json.


def fetch_endeudamiento_serie() -> list:
    """Serie del stock nominal de crédito de consumo (personales 114 + tarjeta 115, BCRA)
    en billones de pesos — mismo valor que el headline del indicador (la variación real
    i.a. que puntúa se muestra aparte en el box de score). [[YYYY-MM-01, billones]]."""
    def mensual(vid):
        out = {}
        for f, v in sorted(fetch_bcra(vid, dias=1300)):
            out[f[:7]] = v
        return out
    per, tar = mensual(114), mensual(115)
    return [[f"{ym}-01", round((per[ym] + tar[ym]) / 1e6, 2)]
            for ym in sorted(per) if ym in tar]


VIDA_DERIVADAS.append(
    ("endeudamiento_familiar", "billones de pesos (consumo)", "BCRA API v4.0 (personales + tarjeta)", fetch_endeudamiento_serie)
)

VIDA_DERIVADAS += [
    # ADR-0413: asalariados informales SIN aportes propios (planillas del INDEC).
    ("informalidad", "%", "INDEC EPH (planillas de informalidad y de mercado de trabajo)",
     lambda: __import__("informalidad_eph").serie()),
    # ADR-0383: variación interanual de la tasa de empleo, en pp. La serie que
    # puntúa es ESTA (no la tasa): la EPH no está desestacionalizada y el
    # interanual compara siempre el mismo trimestre.
    ("ocupacion_eph", "pp vs. mismo trimestre de 2023",
     "INDEC — EPH, tasa de empleo, total aglomerados (42.3, trimestral)",
     lambda: fetch_ocupacion_eph_serie()),
    ("subocupacion_demandante", "% de la PEA",
     "INDEC — EPH, tasa de subocupación demandante (47.2, trimestral)",
     lambda: fetch_indec_x100("47.2_ECTSDT_0_T_47")),
    # Empleo registrado privado (ADR-0130): asalariados del sector privado
    # declarados al SIPA, miles de personas, mensual. El rebase B100 contra el
    # 4T-2023 lo hace publicar.py, igual que el resto de los componentes.
    ("empleo_registrado", "miles de puestos",
     "Min. de Capital Humano — SIPA (vía datos.gob.ar)",
     lambda: [[f, round(v, 1)] for f, v in
              sorted(fetch_indec("151.1_AARIADODAD_2012_M_31", limit=200))
              if f >= "2023-10"]),
]


# ── Series ITVC-B100 (vida cotidiana, doc 260702 — ADR-0018) ──────────────────
# Componentes del ITVC que requieren TRANSFORMACIÓN (nivel relativo al salario,
# nivel desestacionalizado rebaseado, deuda real): se emiten como series YA
# rebaseadas a 100 = promedio 4T-2023 (oct-nov-dic), la línea base del doc.
# La base se calcula DINÁMICAMENTE de la misma serie (nunca hardcodeada).

ITVC_RIPTE_ID      = "158.1_REPTE_0_0_5"                # RIPTE mensual ($)
ITVC_IPI_DESEST_ID = "453.1_SERIE_DESEADA_0_0_24_58"    # IPI nivel desestacionalizado
ITVC_ISAC_DESEST_ID = "33.2_ISAC_SIN_EDAD_0_M_23_56"    # ISAC nivel desestacionalizado
ITVC_BASE_MESES = ("2023-10", "2023-11", "2023-12")


def _nivel_mensual(sid: str, limit: int = 60) -> dict:
    """{YYYY-MM: valor} de una serie mensual de datos.gob.ar (vía fetch_indec)."""
    return {f[:7]: v for f, v in fetch_indec(sid, limit=limit)}


def _base_t423(serie: dict) -> float:
    """Promedio del 4T-2023 de {YYYY-MM: valor}; exige los tres meses."""
    faltan = [m for m in ITVC_BASE_MESES if m not in serie]
    if faltan:
        raise ValueError(f"base 4T-2023 incompleta (faltan {faltan})")
    return sum(serie[m] for m in ITVC_BASE_MESES) / 3.0


def _itvc_rebase(serie: dict, invertido: bool = False) -> list:
    """Serie {ym: valor} → [[YYYY-MM-01, índice]] con 100 = promedio 4T-2023.
    invertido=True para métricas 'más alto = peor' (I = base/valor)."""
    base = _base_t423(serie)
    out = []
    for ym in sorted(serie):
        if ym < "2023-10" or not serie[ym]:
            continue
        indice = (base / serie[ym] if invertido else serie[ym] / base) * 100.0
        out.append([f"{ym}-01", round(indice, 1)])
    return out


def _itvc_relativo_salario(sid_precio: str) -> list:
    """Componente de precios del ITVC: nivel del índice de precios RELATIVO al
    salario (RIPTE), rebaseado. I(t) = (P_base/P_t) × (RIPTE_t/RIPTE_base) × 100:
    >100 = los precios subieron MENOS que los salarios desde el 4T-2023."""
    precio = _nivel_mensual(sid_precio)
    ripte  = _nivel_mensual(ITVC_RIPTE_ID)
    p_base, r_base = _base_t423(precio), _base_t423(ripte)
    out = []
    for ym in sorted(set(precio) & set(ripte)):
        if ym < "2023-10" or not precio[ym] or not ripte[ym]:
            continue
        indice = (p_base / precio[ym]) * (ripte[ym] / r_base) * 100.0
        out.append([f"{ym}-01", round(indice, 1)])
    return out


@_con_config_de_vida
def fetch_itvc_alimentos() -> list:
    """I_IA REDISEÑADO (ADR-0033): encarecimiento RELATIVO de la comida —
    IPC alimentos contra el IPC general, rebaseado a 4T-2023. >100 = la comida
    sube MENOS que el resto de los precios (alivia la canasta de los hogares
    de menores ingresos); <100 = la comida encarece por encima del promedio.
    La versión anterior (IPC alimentos vs RIPTE) correlacionaba r=0,985 con la
    brecha salario/CBT: un tercio del ITVC contaba dos veces el mismo ratio
    salario/comida. Esta métrica es la pregunta de PRECIOS pura, independiente
    del salario. [[YYYY-MM-01, índice]]."""
    _entrar_a_vida_cotidiana()
    from config import INDEC_SERIES
    alim = _nivel_mensual(INDEC_SERIES["ipc_alimentos"])
    gen = _nivel_mensual("148.3_INIVELNAL_DICI_M_26")
    a_base, g_base = _base_t423(alim), _base_t423(gen)
    out = []
    for ym in sorted(set(alim) & set(gen)):
        if ym < "2023-10" or not alim[ym] or not gen[ym]:
            continue
        indice = (a_base / alim[ym]) * (gen[ym] / g_base) * 100.0
        out.append([f"{ym}-01", round(indice, 1)])
    return out


@_con_config_de_vida
def fetch_alimentos_sobre_ipc_serie() -> list:
    """Cuánto más subieron los alimentos que el IPC general desde el 4T-2023
    (Luis, 14-nov-2026): la misma cuenta que la card, de la misma función del
    colector, para que G3 cierre. [[YYYY-MM-01, %]]."""
    _entrar_a_vida_cotidiana()
    sys.path.insert(0, str(Path(__file__).parent / 'vida_cotidiana' / 'collectors'))
    from indec_series import alimentos_sobre_ipc_niveles
    return [[f"{ym}-01", v] for ym, v in alimentos_sobre_ipc_niveles().items()]


@_con_config_de_vida
def fetch_alquiler_real_serie() -> list:
    """Alquiler real del IPC-GBA contra el 4T-2023 — la misma cuenta que la card.

    Antes la card y esta serie mostraban la variación mensual nominal del
    alquiler; desde ADR-0411 muestran el alquiler real: 100 x (alquiler_t /
    alquiler_base) / (nivel general_t / nivel general_base), base = promedio
    oct-dic 2023, ambos del Gran Buenos Aires. Por encima de 100 = más caro en
    términos reales. El puntaje NO sale de acá sino de `itvc_alquiler`, que es
    la misma cuenta invertida (100 x base / real, >100 = alivio).

    La card y la serie comparten `ipc_alquiler.indice_real` y el mismo redondeo
    (dos decimales), para que G3 cierre. [[YYYY-MM-01, índice]]."""
    _entrar_a_vida_cotidiana()
    sys.path.insert(0, str(Path(__file__).parent / 'vida_cotidiana' / 'collectors'))
    from ipc_alquiler import niveles as niveles_originales, indice_real
    original = niveles_originales()
    return [[f"{ym}-01", v] for ym, v in indice_real(original['alquiler'], original['general']).items()]


@_con_config_de_vida
def fetch_itvc_alquiler() -> list:
    """I_AL (ADR-0111): encarecimiento RELATIVO del alquiler — IPC-GBA alquiler
    de la vivienda contra el nivel general de GBA, rebaseado a 4T-2023.
    >100 = el alquiler sube MENOS que el resto de los precios; <100 = encarece
    por encima del promedio.

    Misma construcción que `fetch_itvc_alimentos`: es la pregunta de precios
    pura, independiente del salario, para no repetir el ratio que ya mide la
    brecha salario/CBT.

    Deflactado con el nivel general de GBA y no con el nacional: se conserva
    la apertura de alquiler GBA elegida por el monitor, y dividir un precio de
    GBA por un índice nacional mezclaría dos plazas en el mismo cociente.
    [[YYYY-MM-01, índice]]."""
    _entrar_a_vida_cotidiana()
    from config import INDEC_SERIES
    sys.path.insert(0, str(Path(__file__).parent / 'vida_cotidiana' / 'collectors'))
    from ipc_alquiler import niveles as niveles_originales
    original = niveles_originales()
    alq, gen = original['alquiler'], original['general']
    a_base, g_base = _base_t423(alq), _base_t423(gen)
    out = []
    for ym in sorted(set(alq) & set(gen)):
        if ym < "2023-10" or not alq[ym] or not gen[ym]:
            continue
        indice = (a_base / alq[ym]) * (gen[ym] / g_base) * 100.0
        out.append([f"{ym}-01", round(indice, 1)])
    return out


@_con_config_de_vida
@_una_sola_vez_por_corrida
def _alquiler_udesa_puntos() -> list:
    """[[YYYY-MM-01, alquiler real (4T-2023 = 100), índice del componente]] (ADR-0411).

    UdeSA - Mercado Libre se carga A MANO una vez por mes en
    `data/vida/alquiler_udesa.json`; los niveles se reconstruyen con las
    variaciones publicadas y el IPC GBA sale de la planilla original del INDEC,
    la misma de `alquiler_real`. Memoizada: la card y el componente leen lo
    mismo y la planilla se baja una vez. Un mes sin nivel o sin IPC no tiene
    punto: no se interpola."""
    _entrar_a_vida_cotidiana()
    import alquiler_udesa
    from ipc_alquiler import niveles as niveles_originales
    pts = alquiler_udesa.serie(alquiler_udesa.leer_registro(), niveles_originales()["general"])
    return [[f"{p['mes']}-01", p["real"], alquiler_udesa.indice_componente(p["real"])] for p in pts]


def fetch_alquiler_udesa_real_serie() -> list:
    """Alquiler real de los avisos de UdeSA - Mercado Libre contra el 4T-2023
    (= 100) — la misma cuenta que la card. [[YYYY-MM-01, índice]]."""
    return [[f, real] for f, real, _ in _alquiler_udesa_puntos()]


def fetch_itvc_alquiler_udesa() -> list:
    """I_AU (ADR-0411): 100 x base / alquiler real, la misma construcción que
    `itvc_alquiler`: >100 = el alquiler pedido bajó en términos reales contra
    el 4T-2023. Sólo en los meses con nivel reconstruido. [[YYYY-MM-01, índice]]."""
    return [[f, indice] for f, _, indice in _alquiler_udesa_puntos()]


def fetch_itvc_tarifas() -> list:
    """I_PT: asequibilidad de la canasta IIEP sobre RIPTE (ADR-0235).

    Agua+energía se compara con el límite inferior de 10% del rango del Banco
    Mundial; transporte, con el 5% de ONU-Hábitat. En cada grupo, exceder el
    límite en 2,5 puntos da tensión 5 y en 5 puntos, tensión 10. Se toma la
    MAYOR tensión para que un servicio caro no quede compensado por otro barato.
    El índice común es 125 − 5 × tensión. No usa el 4T-2023 subsidiado.
    """
    out = []
    for dato in fetch_peso_tarifas_iiep_historia():
        peso_transporte = dato.get("transporte_pct_canasta")
        if peso_transporte is None:
            continue
        out.append([
            dato["fecha"],
            itvc.indice_asequibilidad_tarifas(dato["valor"], peso_transporte),
        ])
    if not out:
        raise ValueError("IIEP sin desglose de transporte para calcular asequibilidad")
    return out


@_con_config_de_vida
def fetch_trabajo_independiente_serie() -> list:
    """Participación del trabajo independiente en el empleo registrado, en %.
    Misma serie para la card y para el índice (ADR-0219)."""
    _entrar_a_vida_cotidiana()
    from collectors.trabajo_independiente import fetch_trabajo_independiente
    d = fetch_trabajo_independiente()
    return [[f"{ym}-01", v] for ym, v in sorted(d["serie"].items())
            if ym >= "2019-01"]


# El colector de motorización baja DOS CSV de la DNRPA y la serie de población
# del INDEC, y de ahí salen TRES series de este módulo. Sin esta caché de
# corrida, `descargar_series.py` los bajaría tres veces por corrida y el
# `main.py` del cinturón una cuarta.
_MOTORIZACION_CACHE = {}


@_con_config_de_vida
def _motorizacion() -> dict:
    if not _MOTORIZACION_CACHE:
        _entrar_a_vida_cotidiana()
        from collectors.motorizacion import fetch_motorizacion
        _MOTORIZACION_CACHE["d"] = fetch_motorizacion()
    return _MOTORIZACION_CACHE["d"]


def fetch_motorizacion_total_serie() -> list:
    """Motorización total: autos + motos 0km per cápita, acumulado móvil de 12
    meses, índice base 100 = promedio del 4T-2023.

    Es el componente que PUNTÚA en el ITCIS desde ADR-0224. Reemplaza a
    `patentamiento_motos` y `patentamiento_autos`, que dejan de puntuar y pasan
    a ser los Componentes A y B de la matriz A×B que explica el color.

    Llega YA rebaseada, igual que la de carnes: entra por `SERIES_REBASEADAS` y
    `itvc.py` toma su último punto sin volver a transformarla."""
    return [[f"{ym}-01", v] for ym, v in sorted(_motorizacion()["serie"].items())]


@_con_config_de_vida
def _consumo_indice_serie(ikey: str) -> list:
    """ADR-0459: nafta y luz por habitante, acumulado móvil de 12 meses, YA en
    base 100 = 4T-2023 (entran por `SERIES_REBASEADAS`, como la motorización).
    Salen de la misma función que arma la card (`consumo_indices.componente`),
    sobre la serie que guardó el colector de consumo (ADR-0447)."""
    _entrar_a_vida_cotidiana()
    from collectors.consumo_indices import componente
    return [[f"{ym}-01", v] for ym, v in sorted(componente(ikey)["serie"].items())]


def fetch_consumo_naftas_serie() -> list:
    return _consumo_indice_serie("consumo_naftas")


def fetch_consumo_electricidad_serie() -> list:
    return _consumo_indice_serie("consumo_electricidad")


def fetch_ratio_motos_autos_serie() -> list:
    """Motos patentadas por cada auto patentado, acumulado móvil de 12 meses
    (ADR-0328). Serie CRUDA (sin rebasear): `itvc.indices_desde_series` la
    rebasea contra el 4T-2023 con `invertido=True` —más motos por auto es
    DETERIORO, confirmado por Juan— igual que hace con `inseguridad` o
    `mora_familias`. NO es la misma serie que `ratio_motos` (motos sobre el
    TOTAL, que sólo cuelga de la card de `motorizacion_total`, ADR-0323):
    ésta es motos sobre AUTOS y puntúa por su cuenta."""
    return [[f"{ym}-01", v] for ym, v in sorted(_motorizacion()["serie_ratio_motos_autos"].items())]


def fetch_patentamiento_autos_serie() -> list:
    """Inscripciones iniciales de automotores por mes (DNRPA), sin Tierra del
    Fuego. Componente B de la matriz A×B (ADR-0224): ya no puntúa, pero se
    sigue publicando porque es la mitad de la explicación del color.

    Arranca en nov-2022 —11 meses antes de la base— para que las ventanas
    móviles de 12 meses que terminan en oct/nov/dic-2023 estén completas
    (ADR-0024). El archivo de la DNRPA llega hasta el año 2000; el recorte lo
    hace el colector."""
    return [[f"{ym}-01", v] for ym, v in sorted(_motorizacion()["serie_autos"].items())]


def fetch_patentamiento_motos_serie() -> list:
    """Inscripciones iniciales de motovehículos por mes (DNRPA), sin Tierra del
    Fuego. Componente A de la matriz A×B (ADR-0224).

    Cambió de fuente en ADR-0224: era CAFAM, que publica sólo el total país y
    obligaba a acumular la serie mes a mes en un store local. La DNRPA es el
    registro mismo, publica el histórico entero en cada corrida y —lo que
    decide— trae la apertura por jurisdicción sin la cual el artefacto de
    Tierra del Fuego no se puede sacar.

    Las dos fuentes miden lo mismo y está verificado: sobre los catorce meses
    a jul-2026, el cociente DNRPA/CAFAM está entre 1,000 y 1,006. CAFAM es la
    cámara y republica el dato del registro, con un redondeo de días de corte."""
    return [[f"{ym}-01", v] for ym, v in sorted(_motorizacion()["serie_motos"].items())]


@_con_config_de_vida
def fetch_consumo_supermercados_serie() -> list:
    """Ventas en supermercados a precios constantes, serie desestacionalizada
    del INDEC (ADR-0225). MISMA serie que la card y que el índice: el colector
    devuelve el histórico completo y la card es su último punto.

    Se guarda el índice CRUDO de la fuente (base 2017 = 100, la que declara el
    título del Cuadro 1 — ADR-0243) y no el rebase a
    4T-2023: el rebase lo hacen `itvc.indices_desde_series` y la reconstrucción
    de `validacion_externa`, cada uno con la misma función que usa para todos
    los demás componentes. Guardar acá una serie ya rebaseada crearía un
    segundo lugar donde la base puede quedar distinta."""
    _entrar_a_vida_cotidiana()
    from collectors.indec_supermercados import fetch_consumo_supermercados
    d = fetch_consumo_supermercados()
    return [[f"{ym}-01", v] for ym, v in sorted(d["serie"].items())]


@_con_config_de_vida
def fetch_empleadores_pyme_serie() -> list:
    """Cantidad mensual de empleadores de hasta 50 trabajadores con cobertura
    de ART (SRT). Es la MISMA serie que alimenta la card y el índice: el
    rebase a 100 = 4T-2023 lo hace `itvc.rebase_de_serie`, así que no hay dos
    números distintos para lo mismo (ADR-0218)."""
    _entrar_a_vida_cotidiana()
    from collectors.srt_empleadores import fetch_empleadores_pyme
    d = fetch_empleadores_pyme()
    return [[f"{ym}-01", v] for ym, v in sorted(d["serie_pyme"].items())
            if ym >= "2019-01"]


def fetch_itvc_ipi() -> list:
    """I_IPI: nivel del IPI manufacturero DESESTACIONALIZADO, 100 = 4T-2023."""
    return _itvc_rebase(_nivel_mensual(ITVC_IPI_DESEST_ID))


def fetch_itvc_isac() -> list:
    """I_ISC: nivel del ISAC DESESTACIONALIZADO, 100 = 4T-2023 (la serie
    original tiene un desplome estacional en dic-23 que contaminaría la base)."""
    return _itvc_rebase(_nivel_mensual(ITVC_ISAC_DESEST_ID))


BCRA_INF_BANCOS_ANEXO = ("https://www.bcra.gob.ar/archivos/Pdfs/"
                         "PublicacionesEstadisticas/informes/informe-bancos-anexo.xlsx")
# ADR-0272: el enlace anterior InfBanc_Anexo.xlsx sigue devolviendo HTTP 200
# pero quedó en mayo de 2026. El enlace de la edición de junio contiene junio.
# No usar el antiguo como fallback silencioso: escondería otra congelación.
BCRA_IEF_EDICION_URL = ("https://www.bcra.gob.ar/publicaciones/"
                        "informe-de-estabilidad-financiera-{semestre}-semestre-{anio}/")
BCRA_IEF_SEMESTRES = ("primer", "segundo")
BCRA_IEF_EDICIONES_A_PROBAR = 3
# Fallback: la planilla del 1er semestre de 2026, la edición vigente cuando se
# incorporó el indicador. El BCRA libera una planilla nueva por semestre con
# OTRO nombre de archivo (el actual arrastra además un error de tipeo,
# "finananciera"), así que clavarla sería congelar la serie sin ruido: el 404
# lo absorbe `descargar._correr` y la card se quedaría en su último mes. Por eso
# se descubre el XLSX desde la página de la edición —que sí trae el enlace en el
# HTML servido— y esta URL queda sólo como red de contención.
BCRA_IEF_CARGA_DEUDA = ("https://www.bcra.gob.ar/archivos/Pdfs/"
                        "PublicacionesEstadisticas/informes/"
                        "Informe-estabilidad-finananciera-2026-01-serie.xlsx")


def _bcra_ief_ediciones(hoy: date | None = None) -> list:
    """URLs de las páginas de las últimas ediciones del IEF, de nueva a vieja.

    El IEF es semestral y su página usa un slug regular
    (``…-primer-semestre-2026``), así que la edición vigente se deduce de la
    fecha en vez de fijarse. Se prueban también las anteriores porque la del
    semestre en curso todavía no existe durante los meses previos a su
    publicación.
    """
    hoy = hoy or date.today()
    anio, semestre = hoy.year, 1 if hoy.month <= 6 else 2
    out = []
    for _ in range(BCRA_IEF_EDICIONES_A_PROBAR):
        out.append(BCRA_IEF_EDICION_URL.format(
            semestre=BCRA_IEF_SEMESTRES[semestre - 1], anio=anio))
        semestre -= 1
        if semestre == 0:
            anio, semestre = anio - 1, 2
    return out


def _bcra_ief_planilla_vigente() -> str:
    """URL del XLSX de series de la edición más reciente del IEF publicada.

    Devuelve :data:`BCRA_IEF_CARGA_DEUDA` si ninguna página de edición
    contesta o ninguna publica un ``.xlsx``: perder el descubrimiento no debe
    costar el dato, sólo la actualización.
    """
    from urllib.parse import urljoin
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return BCRA_IEF_CARGA_DEUDA
    for edicion in _bcra_ief_ediciones():
        try:
            r = requests.get(edicion, headers=HTTP_HEADERS,
                             timeout=HTTP_TIMEOUT, verify=False)
            r.raise_for_status()
        except requests.RequestException:
            continue
        hrefs = [a.get("href", "")
                 for a in BeautifulSoup(r.text, "html.parser").find_all("a")
                 if a.get("href", "").lower().endswith(".xlsx")]
        # La planilla de series es el único XLSX que el IEF publica hoy, pero
        # el nombre se prefiere por "serie" para no confundirla si algún día
        # la edición sube otra: el resto del nombre no es estable (arrastra un
        # error de tipeo y cambia de formato entre ediciones).
        candidato = next((h for h in hrefs if "serie" in h.lower()),
                         hrefs[0] if hrefs else None)
        if candidato:
            return urljoin(edicion, candidato)
    return BCRA_IEF_CARGA_DEUDA


def _anexo_bancos_familias() -> tuple:
    """(deuda_consumo {ym: saldo M$}, mora {ym: % ponderado}) del corte FAMILIAS
    del anexo del Informe sobre Bancos (hoja 'Calidad de Cartera (por líneas)',
    personales + tarjetas: saldos e irregularidad, mensual 2010→). El layout se
    detecta por etiquetas (no por número de fila): cada bloque tiene una fila de
    fechas seguida de filas etiquetadas; el bloque de ratios tiene valores <100
    y el de saldos, millones."""
    import openpyxl
    r = requests.get(BCRA_INF_BANCOS_ANEXO, headers=HTTP_HEADERS,
                     timeout=HTTP_TIMEOUT * 3, verify=False)
    r.raise_for_status()
    wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
    hoja = next(s for s in wb.sheetnames if "por l" in s.lower())   # "(por líneas)"
    filas = list(wb[hoja].iter_rows(values_only=True))

    def _es_fecha(c):
        return hasattr(c, "year") and hasattr(c, "month")

    # Anclado en el título de sección: "2. Familias - Total" → los DOS bloques
    # de fechas siguientes son el ratio de irregularidad y el saldo (en ese
    # orden, cada uno con filas etiquetadas Personales / Tarjetas de crédito).
    inicio = next(i for i, f in enumerate(filas)
                  if str((f or [""])[0] or "").strip().lower().startswith("2. familias"))
    bloques = []
    i = inicio + 1
    while i < len(filas) and len(bloques) < 2:
        f = filas[i]
        if sum(1 for c in f if _es_fecha(c)) > 50:
            fechas = {j: f"{c.year}-{c.month:02d}" for j, c in enumerate(f) if _es_fecha(c)}
            etiquetas = {}
            for k in range(i + 1, min(i + 10, len(filas))):
                lbl = str(filas[k][0] or "").strip().lower()
                if not lbl or lbl.startswith("fuente"):
                    if lbl.startswith("fuente"):
                        break
                    continue
                etiquetas[lbl] = filas[k]
            bloques.append((fechas, etiquetas))
        i += 1
    if len(bloques) < 2:
        raise ValueError("anexo Informe sobre Bancos: bloques de familias no encontrados")
    ratios, saldos = bloques

    def _serie(bloque, contiene):
        fechas, etiquetas = bloque
        lbl = next(l for l in etiquetas if contiene in l)
        out = {}
        for j, ym in fechas.items():
            try:
                v = float(etiquetas[lbl][j])
            except (TypeError, ValueError, IndexError):
                continue
            out[ym] = v
        return out

    s_per, s_tar = _serie(saldos, "personales"), _serie(saldos, "tarjeta")
    r_per, r_tar = _serie(ratios, "personales"), _serie(ratios, "tarjeta")
    deuda, mora = {}, {}
    for ym in sorted(set(s_per) & set(s_tar) & set(r_per) & set(r_tar)):
        total = s_per[ym] + s_tar[ym]
        if total > 0:
            deuda[ym] = total
            mora[ym] = (r_per[ym] * s_per[ym] + r_tar[ym] * s_tar[ym]) / total
    return deuda, mora


def fetch_itvc_endeudamiento() -> list:
    """Crédito de consumo de FAMILIAS (personales + tarjetas, anexo del
    Informe sobre Bancos) en términos REALES — stock puro, base 4T-2023:

        I_EC(t) = 100 × (Deuda_real_t / Deuda_real_4T23)

    ADR-0067: el factor de mora que multiplicaba este índice (I_EC del doc
    260702) salió a un indicador propio (`mora_familias`) — mantenerlo acá
    la contaría dos veces (el mismo doble conteo que ADR-0033 eliminó entre
    brecha y alimentos). Deuda real creciendo = acceso al crédito; el estrés
    de pago lo mide la mora por separado, en la misma dimensión."""
    deuda, _mora = _anexo_bancos_familias()
    ipc = _nivel_mensual("148.3_INIVELNAL_DICI_M_26", limit=220)
    real = {ym: deuda[ym] / ipc[ym] for ym in sorted(set(deuda) & set(ipc))}
    base_real = _base_t423(real)
    out = []
    for ym in sorted(real):
        if ym < "2023-10":
            continue
        indice = 100.0 * (real[ym] / base_real)
        out.append([f"{ym}-01", round(indice, 1)])
    return out


def fetch_mora_serie() -> list:
    """Mora del crédito familiar (ADR-0067): % de la cartera de consumo de
    FAMILIAS (personales + tarjetas) en situación irregular, ponderado por el
    saldo de cada línea — anexo del Informe sobre Bancos, mismo corte que el
    endeudamiento. Serie desde 2021-07 (contexto pre-mandato, como la brecha);
    el rebase B100 invertido (más mora = peor) lo hace publicar._itvc_indices.
    [[YYYY-MM-01, %]]."""
    _deuda, mora = _anexo_bancos_familias()
    return [[f"{ym}-01", round(v, 2)] for ym, v in sorted(mora.items())
            if ym >= "2021-07" and v]


def fetch_carga_servicio_deuda_serie() -> list:
    """Carga mensual del servicio de deuda de las familias sobre la masa
    salarial registrada (CDF/MS), en porcentaje.

    El IEF del BCRA publica el histórico mensual completo en su planilla de
    series. La planilla se descubre desde la página de la edición vigente
    (:func:`_bcra_ief_planilla_vigente`) porque cada semestre cambia de nombre
    de archivo. Se busca la hoja y la columna por sus rótulos, no por el número
    ``17`` que tiene en la edición de julio de 2026: ese orden puede cambiar
    cuando el BCRA agregue gráficos. El rebase B100 invertido lo hace
    :func:`itvc.rebase_de_serie`, igual que para la mora.
    """
    import openpyxl
    r = requests.get(_bcra_ief_planilla_vigente(), headers=HTTP_HEADERS,
                     timeout=HTTP_TIMEOUT * 3, verify=False)
    r.raise_for_status()
    wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
    ws = next((wb[s] for s in wb.sheetnames
               if "carga mensual" in str(wb[s].cell(2, 1).value or "").lower()
               and "deuda" in str(wb[s].cell(2, 1).value or "").lower()), None)
    if ws is None:
        raise ValueError("IEF BCRA: hoja de carga del servicio de deuda no encontrada")

    encabezado = next((row for row in ws.iter_rows(values_only=True)
                       if row and str(row[0] or "").strip().lower().startswith("per")
                       and "CDF / MS" in row), None)
    if encabezado is None:
        raise ValueError("IEF BCRA: columna CDF / MS no encontrada")
    col = encabezado.index("CDF / MS")

    out = []
    for row in ws.iter_rows(values_only=True):
        fecha = row[0] if row else None
        valor = row[col] if len(row) > col else None
        if not hasattr(fecha, "year") or not isinstance(valor, (int, float)):
            continue
        out.append([f"{fecha.year:04d}-{fecha.month:02d}-01", round(float(valor), 3)])
    if not out:
        raise ValueError("IEF BCRA: serie CDF / MS vacía")
    return out


IVI_SERIE_STORE = Path(__file__).resolve().parents[1] / "data" / "vida" / "ivi_serie.json"
# Un PDF que no se deja interpretar se reintenta hasta acá y después sale de la
# cola con aviso: sin tope volvía a bajarse cada noche al frente de la cola.
IVI_MAX_INTENTOS = 3
IVI_ARCHIVO_URL = "https://www.utdt.edu/listado_contenidos.php?id_item_menu=23763"
IVI_ULTIMO_URL = "https://www.utdt.edu/ver_contenido.php?id_contenido=968&id_item_menu=2156"
IVI_MESES = {"ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6,
             "JULIO": 7, "AGOSTO": 8, "SEPTIEMBRE": 9, "SETIEMBRE": 9, "OCTUBRE": 10,
             "NOVIEMBRE": 11, "DICIEMBRE": 12}


def _ivi_parse_pdf(content: bytes) -> tuple | None:
    """(YYYY-MM, ivi_pct) desde la primera página del informe mensual del
    LICIP: encabezado 'MES AÑO' + 'XX.X % de los hogares'. Patrón verificado
    en informes de 2014 a 2026.

    En los informes de 2014-2016 pypdf parte las palabras y los números con
    espacios ('M AYO 201 5', '3 1 . 9 %'): el patrón admite un espacio entre
    cada carácter. Sin eso, once meses de 2014-2016 caían a cotejo manual."""
    import io as _io
    from pypdf import PdfReader
    t = " ".join(PdfReader(_io.BytesIO(content)).pages[0].extract_text().split())
    meses = "|".join(r"\s?".join(mes) for mes in sorted(IVI_MESES, key=len, reverse=True))
    # Los bordes a la izquierda evitan leer ENERO dentro de GENERO o 31,9 dentro
    # de 131,9. El viejo patrón no los tenía y guardó 2014-01 = 6,4.
    m = re.search(rf"(?<![A-ZÑ])({meses})\s*(2\s?0\s?\d\s?\d)(?!\d)", t)
    v = re.search(r"(?<![\d.,])(\d(?:\s?\d)?)\s?[.,]\s?(\d)\s*%\s*de los hogares", t)
    if not (m and v):
        return None
    mes = IVI_MESES[m.group(1).replace(" ", "")]
    anio = m.group(2).replace(" ", "")
    return f"{anio}-{mes:02d}", float(f"{v.group(1).replace(' ', '')}.{v.group(2)}")


def fetch_ivi_serie() -> list:
    """IVI — Índice de Victimización del LICIP (UTDT): % de hogares de 40
    centros urbanos que sufrieron al menos un delito en los últimos 12 meses
    (denunciado o no — captura la cifra negra), encuesta MENSUAL (ADR-0032:
    reemplaza al SNIC anual como métrica del ITVC; el SNIC queda de contraste).
    La ventana de 12 meses de la pregunta desestacionaliza por construcción.
    STORE persistente: cada corrida descubre los PDFs del archivo + el último
    informe, parsea solo los no procesados y acumula. [[YYYY-MM-01, %]]."""
    store = json.loads(IVI_SERIE_STORE.read_text(encoding="utf-8-sig")) \
        if IVI_SERIE_STORE.exists() else {"_meta": {}, "procesados": [], "mensual": {}}
    try:
        urls = set()
        for pagina in (IVI_ARCHIVO_URL, IVI_ULTIMO_URL):
            r = requests.get(pagina, headers=HTTP_HEADERS, timeout=60)
            r.raise_for_status()
            urls |= {urljoin(pagina, href) for href in re.findall(
                r'''(?:href\s*=\s*["'])([^"']*download\.php\?fname=[^"'&]+\.pdf)["']''',
                r.text, flags=re.I)}
        fallidos = store.setdefault("fallidos", {})
        pendientes = urls - set(store["procesados"])
        agotados = sorted(u for u in pendientes
                          if fallidos.get(u, {}).get("intentos", 0) >= IVI_MAX_INTENTOS)
        from cotejo_manual import registrar
        for url in agotados:
            registrar("inseguridad", url,
                      f"El PDF del IVI no se pudo interpretar en {IVI_MAX_INTENTOS} intentos y salió de "
                      "la cola. Cotejar el informe a mano: cargar el mes en data/vida/ivi_serie.json "
                      "(mensual) y la URL en procesados, o borrar su entrada de fallidos para reintentar.",
                      url)
        # Los fname contienen la fecha de carga: priorizar el informe reciente
        # antes de recorrer el archivo histórico bajo el presupuesto de tiempo.
        # Los que ya fallaron van al final, para que la cola avance igual.
        nuevos = sorted((u for u in pendientes if u not in agotados), reverse=True)
        nuevos.sort(key=lambda u: fallidos.get(u, {}).get("intentos", 0))
        for url in nuevos:
            motivo = ""
            try:
                rp = requests.get(url, headers=HTTP_HEADERS, timeout=90)
                rp.raise_for_status()
                parsed = _ivi_parse_pdf(rp.content)
                if parsed:
                    ym, v = parsed
                    store["mensual"][ym] = v
                    store["procesados"].append(url)
                    fallidos.pop(url, None)
                    continue
                motivo = "sin período/valor reconocible"
                print(f"  [WARN] IVI: PDF sin período/valor reconocible, se reintentará: {url}")
            except Exception as e:
                motivo = str(e)[:80]
                print(f"  [WARN] IVI: PDF no procesado ({url[-30:]}): {str(e)[:50]}")
            intento = fallidos.setdefault(url, {"intentos": 0})
            intento["intentos"] += 1
            intento["ultimo"] = datetime.today().strftime("%Y-%m-%d")
            intento["motivo"] = motivo
        if nuevos:
            store["_meta"] = {"fuente": "UTDT — LICIP, Índice de Victimización (informes mensuales PDF)",
                              "actualizado": datetime.today().strftime("%Y-%m-%d"),
                              "nota": ("Encuesta mensual, 40 centros urbanos, ventana 12 meses. "
                                       "PDFs con URL por hash: se descubren desde el listado y "
                                       "se procesan una sola vez (ADR-0032).")}
            IVI_SERIE_STORE.write_text(
                json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  [OK] IVI: {len(nuevos)} PDFs nuevos procesados "
                  f"(serie: {len(store['mensual'])} meses)")
    except Exception as e:
        print(f"  [WARN] IVI: listado UTDT no disponible ({str(e)[:60]}); serie del store")
    return [[f"{ym}-01", v] for ym, v in sorted(store["mensual"].items())]


SNIC_SERIE_STORE = Path(__file__).resolve().parents[1] / "data" / "vida" / "snic_serie.json"


@_con_config_de_vida
def fetch_inseguridad_serie() -> list:
    """Serie ANUAL de hechos delictivos del SNIC (total país), con el MISMO
    criterio de suma que el colector — VALIDADO contra los totales oficiales
    (2016: 1,59M · 2023: 2,4M · dinámica 2025 = informe 01-jun-2026). Con
    STORE PERSISTENTE (barrido vida 10/13): cloud-snic sufre caídas de días
    enteros; si el host responde se refresca el store, si no, la serie sale
    del store — la web nunca se queda sin serie (antes, el apagón hacía que
    el fallback del histórico inyectara totales anuales con fechas de
    corrida). El CSV oficial se revisa retroactivamente: cada refresco pisa
    la serie completa. [[YYYY-12-01, hechos]]."""
    import csv as _csv
    _entrar_a_vida_cotidiana()
    from config import SNIC_CSV
    store = json.loads(SNIC_SERIE_STORE.read_text(encoding="utf-8-sig"))
    try:
        r = requests.get(SNIC_CSV, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
        r.raise_for_status()
        texto = r.content.decode("utf-8", errors="replace")
        sep = ";" if ";" in texto.split("\n", 1)[0] else ","   # el CSV cambió a ';' en 2026
        por_anio = {}
        for row in _csv.DictReader(io.StringIO(texto), delimiter=sep):
            anio = (row.get("anio") or row.get("year") or row.get("Anio") or "").strip()
            if not anio.isdigit():
                continue
            try:
                hechos = int(float(row.get("cantidad_hechos") or row.get("hechos")
                                    or row.get("cantidad") or 0))
            except ValueError:
                continue
            por_anio[anio] = por_anio.get(anio, 0) + hechos
        por_anio = {a: v for a, v in por_anio.items() if int(a) >= 2014 and v > 0}
        if len(por_anio) >= 8:                       # descarga sana → refrescar store
            store["anual"] = {a: por_anio[a] for a in sorted(por_anio)}
            store["_meta"]["actualizado"] = datetime.today().strftime("%Y-%m-%d")
            SNIC_SERIE_STORE.write_text(
                json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"  [WARN] inseguridad: cloud-snic caído ({str(e)[:60]}); serie del store "
              f"(al {store['_meta'].get('actualizado')})")
    return [[f"{a}-12-01", v] for a, v in sorted(store["anual"].items())]


# ADR-0327: los dos tipos de delito que pasan a puntuar como indicador propio,
# por NOMBRE exacto en `codigo_delito_snic_nombre` — mismo criterio que
# `snic.TIPOS_RELEVANTES`. Se usa `tasa_hechos`, que el SNIC ya calcula cada
# 100.000 habitantes: no se reconstruye con población propia (duplicaría un
# cálculo que la fuente publica y que es el que se cita).
SNIC_TIPOS_TASA = {
    "tasa_homicidios": "Homicidios dolosos",
    "tasa_robos": "Robos (excluye los agravados por el resultado de lesiones y/o muertes)",
}


@_con_config_de_vida
def _snic_tasas() -> dict:
    """{tipo_snic: {anio: tasa_hechos}} de los dos tipos de SNIC_TIPOS_TASA,
    con el MISMO store persistente que `fetch_inseguridad_serie` (cloud-snic
    cae por días enteros) y el mismo criterio: si el host responde con un CSV
    sano, se pisa la serie completa (la fuente revisa retroactivamente); si
    no, sale del store."""
    import csv as _csv
    _entrar_a_vida_cotidiana()
    from config import SNIC_CSV
    store = json.loads(SNIC_SERIE_STORE.read_text(encoding="utf-8-sig"))
    store.setdefault("por_tipo", {})
    try:
        r = requests.get(SNIC_CSV, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
        r.raise_for_status()
        texto = r.content.decode("utf-8", errors="replace")
        sep = ";" if ";" in texto.split("\n", 1)[0] else ","
        tasas: dict = {tipo: {} for tipo in SNIC_TIPOS_TASA.values()}
        for row in _csv.DictReader(io.StringIO(texto), delimiter=sep):
            anio = (row.get("anio") or "").strip()
            tipo = row.get("codigo_delito_snic_nombre") or ""
            tasa = row.get("tasa_hechos")
            if not anio.isdigit() or tipo not in tasas or not tasa:
                continue
            tasas[tipo][anio] = round(float(tasa.replace(",", ".")), 4)
        if all(len(v) >= 20 for v in tasas.values()):    # descarga sana → refrescar store
            store["por_tipo"] = tasas
            store["_meta"]["actualizado"] = datetime.today().strftime("%Y-%m-%d")
            SNIC_SERIE_STORE.write_text(
                json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"  [WARN] tasas SNIC: cloud-snic caído ({str(e)[:60]}); serie del store "
              f"(al {store['_meta'].get('actualizado')})")
    return store["por_tipo"]


def fetch_tasa_homicidios_serie() -> list:
    """Homicidios dolosos, tasa cada 100.000 habitantes, YA CALCULADA por el
    SNIC (columna `tasa_hechos`) — no reconstruida con población propia
    (ADR-0327). Serie ANUAL 2000-2025: 26 años, la más larga del cinturón.
    Puntúa junto con `tasa_robos` en la dimensión de seguridad, sin promediar
    entre sí: el homicidio casi no tiene subregistro (hay un cuerpo) y el robo
    depende de que la víctima denuncie, así que son señales de calidad
    distinta y se agregan como dos componentes separados del índice, igual
    que hace `itvc.py` con cualquier par de indicadores de una dimensión."""
    tasas = _snic_tasas().get(SNIC_TIPOS_TASA["tasa_homicidios"], {})
    return [[f"{a}-12-01", v] for a, v in sorted(tasas.items())]


def fetch_tasa_robos_serie() -> list:
    """Robos (excluye agravados por lesiones/muertes), tasa cada 100.000
    habitantes, YA CALCULADA por el SNIC. Ver `fetch_tasa_homicidios_serie`.

    LIMITACIÓN DECLARADA (ADR-0327): la tasa cae de 1.002,8 (2024) a 778,1
    (2025), −22,4% en un año sin pandemia ni evento conocido que lo explique.
    Hurtos —el otro delito contra la propiedad de bajo subregistro relativo—
    cae en la misma proporción (805,2 → 665,1, −17,4%) mientras que Robos
    agravados por el resultado de lesiones/muertes SUBE 45,5% el mismo año
    (12,3 → 17,9): un patrón inconsistente con una baja real y pareja del
    delito violento, y compatible con reporte incompleto de algunas
    jurisdicciones al cierre de 2025. No se pudo confirmar ni descartar contra
    ningún informe metodológico del SNIC disponible públicamente. Se publica
    igual —es el dato oficial vigente— y la ficha declara la limitación."""
    tasas = _snic_tasas().get(SNIC_TIPOS_TASA["tasa_robos"], {})
    return [[f"{a}-12-01", v] for a, v in sorted(tasas.items())]


CARNE_SERIE_STORE = Path(__file__).resolve().parents[1] / "data" / "vida" / "carne_serie.json"


@_con_config_de_vida
def _fetch_consumo_indice(categorias) -> list:
    """Índice base 100 = 4T-2023 del consumo aparente por habitante (promedio
    móvil de 12 meses) de las carnes indicadas, sumadas.

    ADR-0392: sale de las series mensuales de la Secretaría de Agricultura por
    carne, las mismas que publica la card (`collectors/consumo_carnes.py`), así
    que el número que se ve y el que puntúa son el mismo dato. Hasta ADR-0392
    se reconstruía desde la faena del INDEC (ADR-0217), que es producción y no
    netea exportaciones: con la exportación vacuna en alza, la faena por
    habitante caía menos que el consumo.

    Lee lo acumulado en `data/vida/consumo_carnes_sagyp.json`, que el colector
    de vida actualiza en la misma corrida; si está vacío, lo baja."""
    _entrar_a_vida_cotidiana()
    import consumo_carnes
    store = consumo_carnes.cargar_store()
    if not all(store.get(c) for c in categorias):
        store = consumo_carnes.actualizar_store()
    series = consumo_carnes.series_por_carne(store)
    # Hasta el último mes con las TRES carnes, que es el mes de la tarjeta
    # (`registro_del_mes`): si bovinos publica antes que aves y porcinos, el
    # puntaje de la vacuna no se adelanta a lo que muestra la tarjeta.
    tope = max(set.intersection(*(set(series[c]) for c in consumo_carnes.CARNES)))
    meses = sorted(m for m in set.intersection(*(set(series[c]) for c in categorias))
                   if m <= tope)
    per_capita = {m: sum(series[c][m] for c in categorias) for m in meses}

    base_meses = [m for m in ("2023-10", "2023-11", "2023-12") if m in per_capita]
    if len(base_meses) < 3:
        raise RuntimeError(
            f"consumo {'+'.join(categorias)}: la serie no llega al 4T-2023, "
            f"que es la base del índice")
    base = sum(per_capita[m] for m in base_meses) / len(base_meses)

    return [[f"{m}-01", round(per_capita[m] / base * 100, 1)]
            for m in sorted(per_capita) if m >= "2023-10"]


def fetch_carne_vacuna_indice_serie() -> list:
    """Índice base 100 = 4T-2023 del consumo de carne VACUNA por habitante.

    Puntúa (ADR-0322): la carne vacuna, pedida por separado del compuesto
    porque es el corte aspiracional del consumo argentino, no un sustituto
    perfecto de "proteína cárnica en general" — cae 2 dígitos mientras el
    resto se sostiene, y esa caída específica es la que ADR-0217 dejó de
    puntuar al fusionarla en el total."""
    return _fetch_consumo_indice(("vacuna",))


def fetch_carnes_otras_indice_serie() -> list:
    """Índice base 100 = 4T-2023 del consumo de AVIAR + PORCINA por habitante.

    Puntuó de ADR-0322 a ADR-0339; hoy no puntúa (lo reemplaza el total de las
    tres carnes) y se conserva como serie de contexto de la composición."""
    return _fetch_consumo_indice(("aviar", "porcina"))


def fetch_carnes_total_serie() -> list:
    """Índice base 100 = 4T-2023 del consumo TOTAL (vacuna+aviar+porcina) por
    habitante. Puntúa (ADR-0339) junto con `consumo_carne_vacuna`, que se
    sigue aparte como indicador aspiracional."""
    return _fetch_consumo_indice(("vacuna", "aviar", "porcina"))


@_con_config_de_vida
def fetch_carne_serie() -> list:
    """Serie MENSUAL del consumo de carne per cápita (promedio móvil 12m,
    CICCRA) desde oct-2023 (línea base del ITVC). Los PDFs mensuales se bajan
    una sola vez y quedan cacheados por mes en data/vida/carne_serie.json
    (~33 PDFs solo la primera corrida). Los informes de 2023 usan sufijo 'b'
    (separata económica); 2024→ van sin sufijo. [[YYYY-MM-01, kg/hab/año]]."""
    _entrar_a_vida_cotidiana()
    from ciccra import _url_pdf, _extraer_per_capita
    try:
        cache = json.loads(CARNE_SERIE_STORE.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        cache = {}
    hoy = date.today()
    fin = hoy.replace(day=1) - timedelta(days=1)          # dato hasta ~2 meses atrás
    fin = fin.replace(day=1) - timedelta(days=1)
    y, m = 2023, 10
    while (y, m) <= (fin.year, fin.month):
        ym = f"{y}-{m:02d}"
        if ym not in cache:
            url = _url_pdf(y, m)
            valor = None
            for u in (url, url.replace(f"-{y}-", f"b-{y}-", 1)):
                try:
                    r = requests.get(u, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
                    if r.status_code == 200 and r.content[:4] == b"%PDF":
                        valor = _extraer_per_capita(r.content)
                        if valor is not None:
                            break
                except requests.RequestException:
                    continue
            # None también se cachea (mes sin informe parseable: no reintentar
            # cada corrida; borrar la clave del store para forzar reintento).
            cache[ym] = valor
            CARNE_SERIE_STORE.write_text(
                json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
        m += 1
        if m > 12:
            m = 1; y += 1
    # El informe del MES PASADO (M−1) sale en los primeros días del mes
    # corriente y la card (fetch_ciccra) lo levanta apenas existe: la serie
    # también debe intentarlo, pero SIN persistir None (el None permanente es
    # la razón por la que el bucle principal corta en M−2) — si el PDF todavía
    # no salió, se reintenta en la corrida siguiente. Sin esto, el titular
    # avanza un mes antes que la serie y el gate G3 corta el pipeline.
    ult = hoy.replace(day=1) - timedelta(days=1)
    ym_ult = f"{ult.year}-{ult.month:02d}"
    if cache.get(ym_ult) is None:
        url = _url_pdf(ult.year, ult.month)
        for u in (url, url.replace(f"-{ult.year}-", f"b-{ult.year}-", 1)):
            try:
                r = requests.get(u, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
                if r.status_code == 200 and r.content[:4] == b"%PDF":
                    valor = _extraer_per_capita(r.content)
                    if valor is not None:
                        cache[ym_ult] = valor
                        CARNE_SERIE_STORE.write_text(
                            json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
                        break
            except requests.RequestException:
                continue
    return [[f"{ym}-01", v] for ym, v in sorted(cache.items()) if v]


VIDA_DERIVADAS += [
    ("itvc_alimentos", "índice (100 = 4T-2023)", "INDEC IPC Alimentos + IPC general (elab. CIGOB)", fetch_itvc_alimentos),
    ("itvc_tarifas", "índice de asequibilidad por componente (100 = tensión 5)",
     "IIEP UBA-CONICET + anclas Banco Mundial/ONU-Hábitat (elab. CIGOB)",
     fetch_itvc_tarifas),
    ("itvc_alquiler", "índice (100 = 4T-2023)", "INDEC IPC-GBA alquiler + nivel general GBA (elab. CIGOB)", fetch_itvc_alquiler),
    # La card de alquiler, con historia. Va acá y no en el literal de
    # VIDA_DERIVADAS de más arriba porque ese se evalúa antes de que existan
    # estas funciones. Unidad y fuente COPIADAS de la card (publicar.py): si
    # divergen, la ficha pública dice una cosa y el CSV de la serie otra.
    ("alquiler_real", "índice (fines de 2023 = 100)",
     "INDEC — IPC-GBA alquiler de la vivienda y nivel general (Catálogo API-INDEC; respaldo: planilla original)", fetch_alquiler_real_serie),
    # ADR-0386 y ADR-0411: alquiler real de UdeSA - Mercado Libre. Carga manual mensual.
    ("itvc_alquiler_udesa", "índice (100 = 4T-2023)",
     "UdeSA - Mercado Libre Inmuebles + INDEC IPC GBA (elab. CIGOB)", fetch_itvc_alquiler_udesa),
    ("alquiler_udesa_real", "índice (fines de 2023 = 100)",
     "UdeSA - Mercado Libre Inmuebles (carga manual) + INDEC IPC GBA (elab. CIGOB)",
     fetch_alquiler_udesa_real_serie),
    # ADR-0218: `mortalidad_pymes` deja de ser el IPI industrial y pasa a medir
    # lo que su nombre promete — el cierre neto de PyMEs. Una sola serie para la
    # card y para el índice; `itvc_ipi` se retira.
    ("trabajo_independiente", "% del empleo registrado SIPA, sin monotributo social",
     "SIPA — autónomos y monotributo general sobre el empleo registrado total (asalariados privados, públicos y casas particulares)",
     fetch_trabajo_independiente_serie),
    ("mortalidad_pymes", "empleadores (hasta 50 trabajadores)",
     "SRT — serie histórica de partes empleadoras por tamaño de nómina",
     fetch_empleadores_pyme_serie),
    ("itvc_isac", "índice (100 = 4T-2023)", "INDEC ISAC desestacionalizado", fetch_itvc_isac),
    ("itvc_endeudamiento", "índice real (100 = 4T-2023)", "BCRA Informe sobre Bancos (familias) + IPC INDEC", fetch_itvc_endeudamiento),
    ("mora_familias", "% de cartera irregular (familias)", "BCRA — Informe sobre Bancos (personales + tarjetas)", fetch_mora_serie),
    ("carga_servicio_deuda_hogares", "% de la masa salarial registrada",
     "BCRA — IEF, carga del servicio de deuda de las familias (CDF/MS)",
     fetch_carga_servicio_deuda_serie),
    # ADR-0224: las tres salen del MISMO colector y de la misma descarga.
    # `motorizacion_total` es la que puntúa; autos y motos son los Componentes
    # A y B de la matriz que explica su color, y por eso se siguen publicando
    # aunque ya no armen índice.
    #
    # Las tres excluyen Tierra del Fuego, y va escrito en la línea de fuente
    # porque es lo que el lector ve: la provincia patentó 29.005 motos en 2025
    # contra 816 en 2023: un evento registral de su régimen de promoción, no
    # 29.000 hogares fueguinos comprando una moto.
    ("motorizacion_total", "índice base 100 = 4T-2023",
     "DNRPA — inscripciones iniciales de automotores y motovehículos, "
     "per cápita (INDEC), sin Tierra del Fuego",
     fetch_motorizacion_total_serie),
    # ADR-0328: entra a puntuar en la dimensión de ingresos y consumo, junto a
    # `motorizacion_total` (mismo colector, misma descarga).
    ("ratio_motos_autos", "motos por cada auto patentado (móvil 12m)",
     "DNRPA — inscripciones iniciales de automotores y motovehículos, "
     "sin Tierra del Fuego",
     fetch_ratio_motos_autos_serie),
    # ADR-0459: nafta y luz por habitante entran a «Consumo» junto a la
    # motorización, con la misma forma (móvil 12m per cápita, base 4T-2023).
    ("consumo_naftas", "índice base 100 = 4T-2023",
     "Secretaría de Energía — ventas al mercado interno de naftas, per cápita (INDEC)",
     fetch_consumo_naftas_serie),
    ("consumo_electricidad", "índice base 100 = 4T-2023",
     "CAMMESA — demanda eléctrica residencial, per cápita (INDEC)",
     fetch_consumo_electricidad_serie),
    ("patentamiento_motos", "unidades/mes",
     "DNRPA — inscripciones iniciales de motovehículos (CSV mensual por "
     "jurisdicción), sin Tierra del Fuego",
     fetch_patentamiento_motos_serie),
    ("patentamiento_autos", "unidades/mes",
     "DNRPA — inscripciones iniciales de automotores (CSV mensual por "
     "jurisdicción), sin Tierra del Fuego",
     fetch_patentamiento_autos_serie),
    # ADR-0225: el componente que mide volumen efectivamente comprado. Sin
    # cache y sin acumulación: la planilla trae el histórico entero en cada
    # corrida, igual que la DNRPA.
    ("consumo_supermercados", "índice (2017 = 100, desestacionalizado)",
     "INDEC — Encuesta de supermercados, ventas a precios constantes "
     "(Catálogo API-INDEC; respaldo: serie_supermercados.xlsx)",
     fetch_consumo_supermercados_serie),
    # inseguridad = IVI mensual (ADR-0032); el SNIC anual sigue como serie de
    # contraste bajo clave propia (sin card: alimenta la ficha y validaciones)
    ("inseguridad", "% de hogares víctimas (12 meses)", "UTDT — IVI (LICIP)", fetch_ivi_serie),
    ("inseguridad_snic", "hechos/año (total país)", "SNIC (CSV oficial, suma anual)", fetch_inseguridad_serie),
    # ADR-0327: entran a puntuar, junto con `inseguridad` (IVI), en la
    # dimensión de seguridad. `tasa_hechos` la calcula el SNIC, no este repo.
    ("tasa_homicidios", "homicidios dolosos cada 100.000 hab. (anual)",
     "SNIC — Ministerio de Seguridad (tasa oficial, serie 2000-2025)",
     fetch_tasa_homicidios_serie),
    ("tasa_robos", "robos (excl. agravados) cada 100.000 hab. (anual)",
     "SNIC — Ministerio de Seguridad (tasa oficial, serie 2000-2025)",
     fetch_tasa_robos_serie),
    ("consumo_carne", "kg/hab/año (PM 12m)", "CICCRA (informes mensuales, caché local)", fetch_carne_serie),
    # ADR-0322: reemplaza a `consumo_carnes_total` como lo que PUNTÚA. Se
    # separan porque fusionadas la caída de la vacuna quedaba diluida por el
    # sostén de pollo+cerdo (ADR-0217) y Juan pidió la vacuna "por separado".
    ("consumo_carne_vacuna", "índice base 100 = 4T-2023",
     "SAGYP — consumo aparente de carne vacuna por habitante (promedio móvil 12m)", fetch_carne_vacuna_indice_serie),
    ("consumo_carnes_otras", "índice base 100 = 4T-2023",
     "SAGYP — consumo aparente de carne aviar y porcina por habitante (promedio móvil 12m)",
     fetch_carnes_otras_indice_serie),
    # Puntúa junto con la vacuna (ADR-0339).
    ("consumo_carnes_total", "índice base 100 = 4T-2023",
     "SAGYP — consumo aparente de las tres carnes por habitante (promedio móvil 12m)",
     fetch_carnes_total_serie),
    # La MISMA métrica que muestra la card del indicador (ISAC general nivel
    # s.e., serie 33.2 desestacionalizada): card y modal comparten fuente.
    ("despacho_cemento", "índice ISAC (desest.)", "INDEC ISAC (33.2, s.e.)",
     lambda: [[f, round(v, 2)] for f, v in sorted(fetch_indec(ITVC_ISAC_DESEST_ID, limit=60))]),
]


@_con_config_de_vida
def fetch_brecha_salario_cbt_serie() -> list:
    """Serie de la brecha salario/CBT = RIPTE / Canasta Básica Total, ALINEADA por mes
    (mismo mes en ambas series; el indicador live toma el último de cada una, que a veces
    son meses distintos). Cuántas canastas cubre el salario imponible promedio.
    [[YYYY-MM-01, canastas]]."""
    _entrar_a_vida_cotidiana()
    from config import RIPTE_CSV, INDEC_SERIES
    r = requests.get(RIPTE_CSV, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    ripte = {}
    for line in r.text.strip().split("\n"):
        p = line.split(",")
        if len(p) >= 2 and p[0][:4].isdigit():
            ripte[p[0][:7]] = float(p[1])
    cbt = {f[:7]: v for f, v in fetch_indec(INDEC_SERIES["cbt"], limit=60)}
    comun = sorted(set(ripte) & set(cbt))
    return [[f"{ym}-01", round(ripte[ym] / cbt[ym], 2)] for ym in comun if cbt[ym]]


VIDA_DERIVADAS.append(
    ("brecha_salario_cbt", "canastas (RIPTE/CBT)", "INDEC (RIPTE + Canasta Básica Total)", fetch_brecha_salario_cbt_serie)
)

GESTION_INDEC = [
    ("149.1_SOR_PUBICO_OCTU_0_14",   "indice_salarios_publico", "indice base oct-2016=100", "INDEC (Catálogo API-INDEC)"),
    # (33.4 ISAC insumo cemento se retiró jul-2026: no lo consumía ningún
    #  indicador ni el front — la card de construcción usa el ISAC general
    #  33.2 s.e., ver despacho_cemento arriba.)
]


def fetch_rigi_serie() -> list:
    """Serie histórica del RIGI: inversión aprobada ACUMULADA (US$ M) por mes,
    reconstruida con la fecha de sanción (BO) de cada proyecto aprobado. La
    plataforma oficial solo publica la foto actual; esto arma la evolución."""
    proy = gestion.rigi_proyectos_aprobados()   # [(fecha_iso, nombre, inv)] ordenado
    cum, por_mes = 0.0, {}
    for fecha, _nombre, inv in proy:
        cum += inv
        por_mes[fecha[:7]] = round(cum)         # acumulado al último proyecto del mes
    # Antes del primer proyecto aprobado la inversión RIGI era 0 (el régimen
    # se reglamentó en ago-2024): la serie arranca en dic-2023 con ceros.
    y, m = 2023, 12
    primero = min(por_mes) if por_mes else None
    while primero and f"{y}-{m:02d}" < primero:
        por_mes[f"{y}-{m:02d}"] = 0
        m += 1
        if m > 12:
            m = 1; y += 1
    return [[f"{ym}-01", v] for ym, v in sorted(por_mes.items())]


def fetch_infoleg_serie(texto: str) -> list:
    """Serie mensual del conteo ACUMULADO de normas InfoLeg que contienen `texto`,
    desde dic-2023 hasta el fin de cada mes (mismo conteo que el indicador, evaluado
    a cada corte). [[YYYY-MM-01, count]]."""
    out = []
    y, mo = 2023, 12
    today = date.today()
    while (y, mo) <= (today.year, today.month):
        last = min(date(y, mo, calendar.monthrange(y, mo)[1]), today)
        try:
            c = gestion._infoleg_post(
                texto=texto, tipo_norma="",
                fecha_desde=("01", "12", "2023"),
                fecha_hasta=(last.strftime("%d"), last.strftime("%m"), last.strftime("%Y")),
            )
            out.append([f"{y}-{mo:02d}-01", c])
        except Exception:
            pass
        mo += 1
        if mo > 12:
            mo = 1; y += 1
    return out


def fetch_reduccion_serie() -> list:
    """Serie de la variación % de la dotación APN vs dic-2023 (misma fórmula y
    fuente que el indicador: XLSX mensual del INDEC). [[YYYY-MM-01, var%]]."""
    # dotacion_apn_series() devuelve también METADATOS bajo claves con guion
    # bajo (`_empresas`, `_total`, ADR-0097) cuyo valor es un dict, no un
    # número. El colector los saca con .pop(); acá hay que filtrarlos igual o
    # la resta revienta con "unsupported operand type(s) for -: 'dict'".
    serie = {ym: v for ym, v in gestion.dotacion_apn_series().items()
             if not ym.startswith("_")}
    base = serie["2023-12"]
    return [[f"{ym}-01", round((v - base) / base * 100, 2)]
            for ym, v in sorted(serie.items()) if ym >= "2023-12"]


def fetch_tdps_serie() -> list:
    """Serie mensual del TDPS (% del devengado clasificado en ayudas a personas,
    partida 5.1.4, sobre el total del inciso 5) del programa de ingreso social
    vigente en cada momento: Potenciar Trabajo (2023, jur. 85 prog. 38) y sus
    sucesores Volver al Trabajo + Acompañamiento Social (2024–). API
    Presupuesto Abierto; sin token devuelve [] (la serie queda en el último
    snapshot). Meses de transición con devengado ínfimo se omiten."""
    token = gestion._pa_token()
    if not token:
        return []
    cols = ["impacto_presupuestario_mes", "inciso_id", "principal_id",
            "parcial_id", "credito_devengado"]
    por_mes: dict = {}
    for anio in range(2023, date.today().year + 1):
        if anio == 2023:
            bloques = [[{"column": "jurisdiccion_id", "operator": "equal", "value": "85"},
                        {"column": "programa_id", "operator": "equal", "value": "38"}]]
        else:
            bloques = [[{"column": "actividad_desc", "operator": "like", "value": f"%{a}%"}]
                       for a in gestion.TDPS_ACTIVIDADES]
        for filtros in bloques:
            try:
                rows = gestion._pa_credito(token, anio, filtros, columns=cols)
            except Exception as e:
                print(f"  [WARN] tdps serie {anio}: {e}")
                continue
            for r in rows:
                try:
                    if int(r.get("inciso_id") or 0) != 5:
                        continue
                    ym = f"{anio}-{int(r.get('impacto_presupuestario_mes') or 0):02d}"
                    dev = float(r.get("credito_devengado") or 0)
                except (TypeError, ValueError):
                    continue
                d = por_mes.setdefault(ym, {"directo": 0.0, "total": 0.0})
                d["total"] += dev
                if int(r.get("principal_id") or 0) == 1 and int(r.get("parcial_id") or 0) == 4:
                    d["directo"] += dev
    return [[f"{ym}-01", round(100.0 * d["directo"] / d["total"], 1)]
            for ym, d in sorted(por_mes.items()) if d["total"] > 1000.0]


def _serie_var_real_vs_2023(nominal_ids: list) -> list:
    """Serie mensual de la variación % REAL vs el MISMO MES de 2023 (misma
    fórmula que el indicador: deflactada por IPC, mismo mes evita el sesgo
    del aguinaldo) para la suma de una o más series nominales de datos.gob.ar.
    [[YYYY-MM-01, var%]] desde 2024-01."""
    nominal: dict = {}
    for sid in nominal_ids:
        for ym, v in gestion._indec_nivel_mensual(sid, limit=48).items():
            nominal[ym] = nominal.get(ym, 0.0) + v
    ipc = gestion._indec_nivel_mensual(gestion.IPC_ID, limit=48)
    out = []
    for ym in sorted(nominal):
        if ym < "2024-01":
            continue
        base = f"2023-{ym[5:7]}"
        if base not in nominal or base not in ipc or ym not in ipc:
            continue
        real_t = nominal[ym] / ipc[ym]
        real_b = nominal[base] / ipc[base]
        out.append([f"{ym}-01", round((real_t / real_b - 1.0) * 100.0, 2)])
    return out


def _serie_var_real_12m_vs_2023(nominal_ids: list) -> list:
    """ADR-0414: para cada mes, la variación % real del promedio de los 12
    meses que terminan ahí contra el promedio de los 12 meses de 2023, con la
    misma función que la tarjeta. Arranca en ene-2024, la primera ventana que
    termina después de la base (todas incluyen meses de 2023; la base es el
    año anterior al mandato). [[YYYY-MM-01, var%]]."""
    # Sólo los meses en que están TODOS los componentes (la intersección, como
    # la tarjeta): sumar sobre la unión publicaría un total parcial.
    partes = [gestion._indec_nivel_mensual(sid, limit=gestion.GASTO_LIMITE_OBS)
              for sid in nominal_ids]
    comunes = set.intersection(*(set(p) for p in partes))
    nominal = {ym: sum(p[ym] for p in partes) for ym in comunes}
    ipc = gestion._indec_nivel_mensual(gestion.IPC_ID, limit=gestion.GASTO_LIMITE_OBS)
    out = []
    for ym in sorted(set(nominal) & set(ipc)):
        if ym < "2024-01":
            continue
        # un mes faltante en la ventana o en la base hace fallar la serie entera
        # (y el pipeline conserva la anterior) en vez de truncarla en silencio
        var, _, _ = gestion._var_real_12m_vs_2023(nominal, ipc, ym)
        out.append([f"{ym}-01", var])
    return out


def fetch_opcion_salud_serie() -> list:
    """ADR-0371: avance por hitos al cierre de cada mes, con el % de usuarios
    (`opcion_salud_pct_serie`) como insumo del hito de funcionamiento."""
    import calendar as _cal
    out = opcion_salud_pct_serie()
    hitos = json.loads(gestion.OPCION_SALUD_HITOS_PATH.read_text(encoding="utf-8-sig"))
    pct = {f[:7]: v for f, v in out}
    serie = []
    for f, _ in out:
        y, m = int(f[:4]), int(f[5:7])
        cierre = f"{y}-{m:02d}-{_cal.monthrange(y, m)[1]:02d}"
        idx, _ = gestion.salud_indice(hitos, cierre, {k: v for k, v in pct.items() if k <= f[:7]})
        serie.append([f, idx])
    return serie


def opcion_salud_pct_serie() -> list:
    """Serie mensual del % de usuarios de prepagas con aportes derivados
    directo (misma fórmula que el indicador): RNAS 90xxxx / total RNEMP, por
    año desde 2024 (descubre los XLSX referenciados en el portal; usa
    gestion._sss_tabla, que no depende de la fila de totales — falta en los
    archivos de algunos años). El denominador RNEMP se arrastra al último mes
    disponible (cambia lento y su archivo tiene más rezago que el RNAS)."""
    import openpyxl
    derivados, usuarios = {}, {}
    for anio in range(2024, date.today().year + 1):
        for url_tpl, destino, solo_prepagas in (
                (gestion.SSS_RNAS_URL, derivados, True),
                (gestion.SSS_RNEMP_URL, usuarios, False)):
            try:
                wb = gestion._sss_archivo(url_tpl, anio)
                ws = wb[wb.sheetnames[0]]
                cols, entidades = gestion._sss_tabla(ws)
                for col, mm in sorted(cols.items()):
                    total_mes, _ = gestion._sss_suma_mes(entidades, col)
                    if total_mes > 0:
                        suma, _ = gestion._sss_suma_mes(entidades, col, solo_prepagas=solo_prepagas)
                        destino[f"{anio}-{mm}"] = suma
            except Exception as e:
                registro = "RNAS" if url_tpl is gestion.SSS_RNAS_URL else "RNEMP"
                print(f"  [WARN] opcion salud serie {registro} {anio}: {e}")
    # Denominador: se arrastra el último RNEMP conocido; para los meses previos
    # al primer archivo mensual (el RNEMP 2024 agrupa por cuatrimestres y se
    # saltea) se usa el primero disponible — el canal era ínfimo en 2024.
    out, ult_u = [], None
    primera_u = usuarios[min(usuarios)] if usuarios else None
    for ym in sorted(derivados):
        if usuarios.get(ym):
            ult_u = usuarios[ym]
        denom = ult_u or primera_u
        if denom:
            out.append([f"{ym}-01", round(100.0 * derivados[ym] / denom, 1)])
    # dic-2023: el canal de derivación directa nace con el DNU 70/23 (dic-2023);
    # antes del primer XLSX (ene-2024) los derivados eran 0.
    if out and out[0][0] == "2024-01-01":
        out.insert(0, ["2023-12-01", 0.0])
    return out


def fetch_protestas_serie() -> list:
    """Serie mensual de eventos de protesta en CABA desde el store que llena
    gestion.actualizar_protestas_caba() (evita re-bajar los ~8 MB de ACLED:
    el colector corre antes en el pipeline). El último mes se EXCLUYE si el
    viernes final del archivo ACLED no llega a fin de mes (misma regla que el indicador: un mes
    parcial dibujaría un derrumbe falso al final de la curva).
    [[YYYY-MM-01, eventos]]."""
    import json as _json
    if not gestion.PROTESTAS_STORE_PATH.exists():
        return []
    store = _json.loads(gestion.PROTESTAS_STORE_PATH.read_text(encoding="utf-8"))
    mensual = store.get("mensual", {})
    from acled_calendario import meses_completos
    yms = meses_completos(store, "mensual")
    return [[f"{ym}-01", mensual[ym]] for ym in yms]


ARGENTINADATOS_CCL = "https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui"


def fetch_brecha_serie() -> list:
    """Serie mensual de la brecha CCL/mayorista (misma métrica que cepo_mulc):
    promedio mensual del CCL histórico de ArgentinaDatos (el proyecto hermano
    de dolarapi, la MISMA familia de fuente que usa el colector vivo) sobre el
    promedio mensual del A3500 oficial (BCRA var. 5). Desde dic-2023. El
    último punto es el promedio del mes corriente parcial (el live es el spot
    del día — difieren de forma inmaterial)."""
    hoy = date.today()
    r = requests.get(ARGENTINADATOS_CCL,
                     headers={"User-Agent": "Mozilla/5.0 (compatible; CIGOB-Monitor/1.0)"},
                     timeout=120)
    r.raise_for_status()
    ccl: dict = {}
    for fila in r.json():
        fecha = str(fila.get("fecha", ""))
        try:
            v = float(fila.get("venta") or 0)
        except (TypeError, ValueError):
            continue
        if fecha >= "2023-12" and v > 0:
            ccl.setdefault(fecha[:7], []).append(v)
    dias = (hoy - date(2023, 11, 25)).days
    a3500 = gestion._tc_mayorista_promedio_por_mes(dias=dias)   # {ym: promedio}
    out = []
    for ym in sorted(set(ccl) & set(a3500)):
        prom_ccl = sum(ccl[ym]) / len(ccl[ym])
        if a3500[ym] > 0:
            out.append([f"{ym}-01", round((prom_ccl / a3500[ym] - 1.0) * 100.0, 2)])
    return out


def fetch_litigiosidad_serie() -> list:
    """Serie mensual de la variación % de los juicios SRT (acumulado 12 meses
    vs los 12 previos, misma fórmula que el indicador). [[YYYY-MM-01, var%]]."""
    import io as _io, openpyxl
    content = gestion._http_get_resiliente(gestion.SRT_JUICIOS_URL)
    wb = openpyxl.load_workbook(_io.BytesIO(content), data_only=True)
    hoja = next(s for s in wb.sheetnames if "TOTAL" in s.upper())
    filas = list(wb[hoja].iter_rows(values_only=True))
    meses_es = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
                "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}
    patron = re.compile(r"^([A-Za-z]{3})-(\d{4})$")
    header = next(f for f in filas
                  if sum(1 for c in f if isinstance(c, str) and patron.match(c.strip())) > 20)
    fila_total = next(f for f in filas
                      if isinstance(f[0], str) and f[0].lower().startswith("total de juicios"))
    serie = {}
    for h, v in zip(header, fila_total):
        m = patron.match(h.strip()) if isinstance(h, str) else None
        if m and m.group(1).lower() in meses_es:
            try:
                serie[f"{m.group(2)}-{meses_es[m.group(1).lower()]:02d}"] = float(v)
            except (TypeError, ValueError):
                continue
    yms = sorted(serie)
    out = []
    for i in range(23, len(yms)):
        try:
            variacion, _, _ = gestion._juicios_variacion_24m(serie, yms[i])
        except ValueError:
            continue
        out.append([f"{yms[i]}-01", variacion])
    return out[-60:]   # últimos 5 años (la serie arranca en 2010)


def fetch_siniestralidad_serie() -> list:
    """ADR-0385. Variación % del índice de incidencia de AT y EP de la SRT, con
    los puntos del store `data/gestion/srt_siniestralidad.json` (anuales de la
    Serie histórica, fechados en diciembre, y acumulados de cada informe
    provisorio leído), desde 2020. Son pocos puntos por año, así que la serie es
    ESCALONADA mensual como la de los juicios de la Capital: cada punto vale
    hasta el mes anterior al siguiente y el último llega al mes en curso; con un
    punto cada tres o doce meses, la reconstrucción mensual del ITCG lo perdía
    casi todos los meses y renormalizaba los pesos. Sale de la MISMA cuenta que
    la card (`gestion.siniestralidad_puntos`). [[YYYY-MM-01, var%]]."""
    puntos = [(p["fecha"][:7], p["valor"])
              for p in gestion.siniestralidad_puntos(gestion.srt_cargar_store())]
    hoy = date.today().strftime("%Y-%m")
    out = []
    for i, (desde, valor) in enumerate(puntos):
        hasta = puntos[i + 1][0] if i + 1 < len(puntos) else None
        ym = desde
        while (ym < hasta) if hasta else (ym <= hoy):
            out.append([f"{ym}-01", valor])
            anio, mes = int(ym[:4]), int(ym[5:])
            ym = f"{anio + mes // 12}-{mes % 12 + 1:02d}"
    return out


def fetch_juicios_trabajo_serie() -> list:
    """ADR-0365. Juicios entrados en 1ª instancia de la Justicia Nacional del
    Trabajo, 12 meses vs los 12 previos. La fuente es semestral: la serie es
    ESCALONADA mensual, como la de concesiones —cada semestre vale desde su
    último mes hasta el mes anterior al cierre del siguiente, y el último
    llega al mes en curso—. Con un punto cada seis meses, la reconstrucción
    mensual del ITCG lo perdía diez meses por año y renormalizaba los pesos.
    Misma fórmula que la card. [[YYYY-MM-01, var%]]."""
    semestres = gestion._pjn_juicios_semestrales()
    escalones = []
    for s in sorted(semestres):
        try:
            variacion, _, _ = gestion._juicios_trabajo_variacion(semestres, s)
        except ValueError:
            continue
        escalones.append((gestion._fecha_semestre(s)[:7], variacion))
    hoy = date.today().strftime("%Y-%m")
    out = []
    for i, (desde, valor) in enumerate(escalones):
        hasta = escalones[i + 1][0] if i + 1 < len(escalones) else None
        ym = desde
        while (ym < hasta) if hasta else (ym <= hoy):
            out.append([f"{ym}-01", valor])
            anio, mes = int(ym[:4]), int(ym[5:])
            ym = f"{anio + mes // 12}-{mes % 12 + 1:02d}"
    return out


def fetch_alicuota_serie() -> list:
    """Serie mensual de la ALÍCUOTA EFECTIVA del comercio exterior
    (apertura_comercial desde el ADR-0021: la brecha salió del compuesto):
    recaudación DEX+DIM en USD por el A3500 promedio del mes, sobre el
    intercambio expo+impo del ICA. Desde dic-2023. [[YYYY-MM-01, %]]."""
    dias = (date.today() - date(2023, 11, 25)).days
    datos = gestion._alicuota_mensual(dias=dias)
    return [[f'{ym}-01', fila['valor']] for ym, fila in datos['mensual'].items()
            if ym >= '2023-12']


CONCESIONES_FECHAS_STORE = Path(__file__).resolve().parents[1] / "data" / "gestion" / "concesiones_fechas.json"


def fetch_concesiones_serie() -> list:
    """Serie mensual del % de km adjudicados de la RFC, reconstruida como
    función ESCALONADA por hitos fechados (las adjudicaciones son actos
    administrativos puntuales): cada etapa suma sus km desde su mes de
    adjudicación. El store concesiones_fechas.json trae las fechas oficiales
    verificadas (Etapa I: RESOL-2025-80-ST ene-2026 · II-A: Res. 706/2026
    may-2026) y se auto-actualiza con la MISMA regla que la card (ADR-0244):
    una etapa entra SÓLO cuando hay una resolución del Boletín que la adjudique
    (CONTRAT.AR es un aviso, no un hito), y el escalón se fecha con la
    publicación, no con el mes en que se detectó.
    Antes de la primera adjudicación el avance es 0. [[YYYY-MM-01, %]]."""
    store = json.loads(CONCESIONES_FECHAS_STORE.read_text(encoding="utf-8-sig"))
    etapas = store["etapas"]
    try:
        km = gestion._km_rfc_con_verificados(gestion._rfc_km_por_etapa(), etapas)
        store["km_totales"] = round(sum(km.values()))
        for proceso, nombre, estado in gestion._contratar_procesos_rfc():
            etapa = gestion._etapa_de_proceso(nombre)
            if not etapa or etapa not in km:
                continue
            # MISMA regla que la card (ADR-0244): una etapa entra al store SOLO
            # con la resolución del Boletín. Que CONTRAT.AR diga «Adjudicado»
            # es un aviso (lo imprime la card), no un hito: antes la serie
            # fechaba esa detección con el mes corriente y sin resolución.
            # La fecha del escalón es la de la publicación, no la de detección.
            if etapa not in etapas:
                try:
                    resolucion = gestion._adjudicacion_publicada(proceso)
                except Exception as e:                      # noqa: BLE001
                    print(f"  [WARN] concesiones serie {proceso}: InfoLeg no respondió ({e})")
                    continue
                if resolucion is None:
                    continue
                etapas[etapa] = {
                    "fecha": resolucion["fecha_pub"][:7], "km": km[etapa],
                    "fuente": (f"{resolucion['norma']}, BO {resolucion['fecha_pub']} "
                               f"— {proceso} (detectado por el Boletín; CONTRAT.AR "
                               f"informaba «{estado}»)"),
                    "proceso": proceso, "resolucion": resolucion["norma"],
                    "fecha_pub": resolucion["fecha_pub"]}
            else:
                etapas[etapa]["km"] = km[etapa]
        CONCESIONES_FECHAS_STORE.write_text(
            json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"  [WARN] concesiones serie: CONTRAT.AR/RFC no disponible ({e}); se usa el store")
    km_total = store.get("km_totales") or 0
    if not km_total:
        return []
    out = []
    y, m = 2023, 12
    hoy = date.today()
    while (y, m) <= (hoy.year, hoy.month):
        ym = f"{y}-{m:02d}"
        adj = sum(e["km"] for e in etapas.values() if e["fecha"] <= ym)
        out.append([f"{ym}-01", round(100.0 * adj / km_total, 1)])
        m += 1
        if m > 12:
            m = 1; y += 1
    return out


PRIVATIZACIONES_FECHAS_STORE = (Path(__file__).resolve().parents[1] / "data" / "gestion"
                                / "privatizaciones_fechas.json")


def fetch_privatizaciones_serie() -> list:
    """Serie mensual del avance de privatizaciones (promedio de etapas/4 × 100,
    la MISMA fórmula del indicador) reconstruida con las transiciones de etapa
    FECHADAS por norma del BO (privatizaciones_fechas.json, verificadas
    jul-2026). El mes corriente usa las etapas del store vivo
    (privatizaciones.json) y avisa si no reconcilia con las transiciones —
    señal de que falta fechar un hito nuevo. [[YYYY-MM-01, %]]."""
    fechas = json.loads(PRIVATIZACIONES_FECHAS_STORE.read_text(encoding="utf-8-sig"))["empresas"]
    live_path = Path(__file__).resolve().parents[1] / "data" / "gestion" / "privatizaciones.json"
    live = json.loads(live_path.read_text(encoding="utf-8-sig"))["empresas"]

    def etapa_en(emp: str, ym: str) -> float:
        vigente = 0.0
        for t in fechas.get(emp, []):
            if t["fecha"] <= ym:
                vigente = float(t["etapa"])
        return vigente

    empresas = sorted(live)
    hoy_ym = date.today().strftime("%Y-%m")
    for emp in empresas:
        if abs(etapa_en(emp, hoy_ym) - float(live[emp]["etapa"])) > 0.01:
            print(f"  [WARN] privatizaciones serie: {emp} etapa live "
                  f"{live[emp]['etapa']} != fechada {etapa_en(emp, hoy_ym)} — "
                  f"agregar la transición a privatizaciones_fechas.json")
    out = []
    y, m = 2023, 12
    while (y, m) <= (int(hoy_ym[:4]), int(hoy_ym[5:])):
        ym = f"{y}-{m:02d}"
        if ym == hoy_ym:
            etapas = [float(live[e]["etapa"]) for e in empresas]
        else:
            etapas = [etapa_en(e, ym) for e in empresas]
        out.append([f"{ym}-01", round(sum(etapas) / len(etapas) / 4.0 * 100.0, 1)])
        m += 1
        if m > 12:
            m = 1; y += 1
    return out


def fetch_fal_serie() -> list:
    """Serie mensual del avance del FAL, con la MISMA regla que la card.

    Desde ADR-0228 el índice mide lo que RIGE y no lo que se dictó, en tres
    etapas fechadas (`gestion.fal_indice`):

        Desde ADR-0370: cinco hitos de 0,18 (ley y decreto VIGENTES, RG CNV
        1167, RG ARCA 5907, oferta bancaria) + 0,10 por al menos un FAL
        registrado en la CNV (antes 0,50 actos / 0,20 vigencia / 0,30 CNV).

    El resultado ya no es monótono, y ésa es la corrección: entre el 30-mar y el
    23-abr-2026 la Ley 27.802 estuvo suspendida con efecto general por la
    cautelar de "CGTRA c/ Estado Nacional", que alcanzaba a los artículos del
    Fondo. La serie de ADR-0142 publicaba 50 ese mes porque contaba la ley como
    un acto cumplido; ésta publica 0, que es lo que regía.

    Cada mes se evalúa AL CIERRE, así que un hecho del 30 de marzo cuenta en
    marzo. No toca la red mientras el régimen no esté vigente: la adopción es
    cero por razón legal hasta el 1-nov-2026 y el resto sale del registro de
    hitos. Desde esa fecha consulta el registro de la CNV una sola vez.

    LIMITACIÓN DECLARADA: el registro de la CNV publica un stock al momento de
    la consulta, sin historia. Para los meses posteriores a la vigencia la
    adopción se aplica con el valor de hoy hacia atrás; hasta que exista un
    primer fondo eso no cambia nada, y cuando exista habrá que fechar el alta
    como se fecharon las normas.
    [[YYYY-MM-01, índice]]."""
    hitos = json.loads(gestion.FAL_HITOS_PATH.read_text(encoding="utf-8-sig"))
    fecha_vigencia = (hitos.get("vigencia") or {}).get("fecha", "9999-12-31")

    fondos_fal = None                       # se resuelve sólo si hace falta

    out = []
    hoy = date.today()
    fin = hoy.replace(day=1) - timedelta(days=1)          # último mes completo
    y, m = 2023, 12
    while (y, m) <= (fin.year, fin.month):
        ult_dia = calendar.monthrange(y, m)[1]
        cierre = f"{y}-{m:02d}-{ult_dia:02d}"
        if cierre < fecha_vigencia:
            n_fal = 0                        # imposible por norma antes de la vigencia
        else:
            if fondos_fal is None:
                fondos_fal = gestion._cnv_fondos_fal(gestion._cnv_registro_fci())
            n_fal = fondos_fal
        indice, _, _ = gestion.fal_indice(hitos, cierre, n_fal)
        out.append([f"{y}-{m:02d}-01", indice])
        m += 1
        if m > 12:
            m, y = 1, y + 1
    # El mes en curso, evaluado HOY, como la tarjeta: desde ADR-0370 hay hitos
    # que caen a mitad de mes (RG ARCA 5907 el 1-oct, oferta bancaria) y sin
    # este punto la serie se quedaba en el mes anterior y no coincidía con la
    # card (G3). El corte del mes publicado sigue tomando el cierre de su mes.
    hoy_iso = hoy.isoformat()
    if hoy_iso >= fecha_vigencia and fondos_fal is None:
        fondos_fal = gestion._cnv_fondos_fal(gestion._cnv_registro_fci())
    indice, _, _ = gestion.fal_indice(hitos, hoy_iso,
                                      fondos_fal if hoy_iso >= fecha_vigencia else 0)
    out.append([f"{hoy:%Y-%m}-01", indice])
    return out

# ── UTDT · ICG ───────────────────────────────────────────────────────────────
# El ICG no cuelga de `listado_contenidos.php` como el ICC (16458) o el Índice
# Líder (16461): su ficha vive en `ver_contenido.php` y la descarga en una
# página aparte. Por eso no aparece sondeando ids vecinos (ADR-0175).
#
# NO BORRAR AL EDITAR LAS FUNCIONES DE ACÁ ABAJO. Estas dos constantes ya se
# perdieron una vez, de arrastre, en un commit que tocaba `fetch_fal_serie`
# (d322ac2, 21-ago-2026): el arreglo del ADR-0175 vivió dos semanas y se
# deshizo solo. El síntoma no es un error de red sino un `NameError` que el
# try/except de `descargar()` traga como "fuente caída", así que la serie se
# congela y parece un problema de la UTDT.
UTDT_ICG_LISTADO = "https://www.utdt.edu/listado_contenidos.php?id_item_menu=28756"
UTDT_ICG_REFERER = "https://www.utdt.edu/ver_contenido.php?id_contenido=1439&id_item_menu=2964"

def fetch_icg_serie() -> list:
    """Serie mensual del ICG UTDT (Índice de Confianza en el Gobierno, 0-5) —
    insumo de la validación externa del ITCG (no es indicador del cinturón).
    El XLS oficial viene TRANSPUESTO (fechas en columnas): en cada hoja se
    busca la fila de fechas y la fila rotulada ICG. El listado de descargas
    exige Referer (sin él devuelve vacío). [[YYYY-MM-01, índice]]."""
    import xlrd
    h = dict(HTTP_HEADERS, Referer=UTDT_ICG_REFERER)
    r = requests.get(UTDT_ICG_LISTADO, headers=h, timeout=HTTP_TIMEOUT, verify=False)
    r.raise_for_status()
    m = re.search(r"download\.php\?fname=([^\"'\s>]+\.xls)\b", r.text, re.IGNORECASE)
    if not m:
        raise ValueError("listado ICG sin XLS (¿cambió la página o falta Referer?)")
    r = requests.get(f"https://www.utdt.edu/download.php?fname={m.group(1)}",
                     headers=h, timeout=60, verify=False)
    r.raise_for_status()
    wb = xlrd.open_workbook(file_contents=r.content)
    out = {}
    for ws in wb.sheets():
        fila_fechas = next((i for i in range(ws.nrows)
                            if sum(1 for j in range(ws.ncols)
                                   if ws.cell(i, j).ctype == xlrd.XL_CELL_DATE) >= 5), None)
        if fila_fechas is None:
            continue
        fila_icg = next((i for i in range(fila_fechas + 1, min(fila_fechas + 4, ws.nrows))
                         if "icg" in str(ws.cell(i, 1).value).lower()
                         or "icg" in str(ws.cell(i, 0).value).lower()), fila_fechas + 1)
        for j in range(ws.ncols):
            fc, vc = ws.cell(fila_fechas, j), ws.cell(fila_icg, j)
            if vc.ctype != xlrd.XL_CELL_NUMBER:
                continue
            fecha = None
            if fc.ctype == xlrd.XL_CELL_DATE:
                t = xlrd.xldate_as_tuple(fc.value, wb.datemode)
                fecha = f"{t[0]}-{t[1]:02d}-01"
            elif fc.ctype == xlrd.XL_CELL_TEXT:
                # El XLS oficial mezcla fechas Excel con rótulos como jul-26.
                meses = {m: n for n, m in enumerate(
                    ("ene", "feb", "mar", "abr", "may", "jun",
                     "jul", "ago", "sep", "oct", "nov", "dic"), 1)}
                rotulo = re.fullmatch(r"([a-z]{3})[- /](\d{2}|\d{4})",
                                      str(fc.value).strip().lower())
                if rotulo and rotulo[1] in meses:
                    anio = int(rotulo[2])
                    if len(rotulo[2]) == 2:
                        anio += 2000  # La serie ICG comienza en 2001.
                    fecha = f"{anio:04d}-{meses[rotulo[1]]:02d}-01"
            if fecha:
                out[fecha] = round(float(vc.value), 3)
    return sorted([f, v] for f, v in out.items())


def fetch_protocolo_serie() -> list:
    """Serie del IRPC (reducción de cortes en la Ciudad de Buenos Aires vs 2023,
    ADR-0408, que revierte el total nacional de ADR-0405) por escalones ANUALES
    de los anclajes públicos de Diagnóstico Político (ADR-0025): cada año
    cerrado aporta su IRPC y el valor se arrastra mes a mes hasta el siguiente
    (regla del último dato disponible). [[YYYY-MM-01, %]].

    El total de un año recién existe cuando el año cierra (ADR-0395): cada mes
    usa el último año CERRADO antes de él, no el año en curso. El dato de 2024
    entra en enero de 2025 y el de 2025 en enero de 2026. Antes de enero de 2025
    no hay ningún año cerrado posterior a la base (2023) y la serie no tiene
    punto: el único valor posible sería 0 %, la base contra sí misma, que
    puntuaría como «sin mejora» en una historia reconstruida que nadie midió."""
    dp = json.loads((Path(__file__).resolve().parents[1] / "data" / "gestion" /
                     "dp_piquetes.json").read_text(encoding="utf-8-sig"))
    caba = {int(k): int(v) for k, v in dp["caba"].items()}
    base = caba[2023]
    hoy = date.today()
    fin = hoy.replace(day=1) - timedelta(days=1)
    out = []
    y, m = min(a for a in caba if a > 2023) + 1, 1
    while (y, m) <= (fin.year, fin.month):
        anio_dato = max(a for a in caba if 2023 < a < y)
        irpc = round((1.0 - caba[anio_dato] / base) * 100.0, 1)
        out.append([f"{y}-{m:02d}-01", irpc])
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def fetch_desregulacion_serie() -> list:
    """Serie MENSUAL de ARTÍCULOS modificados o eliminados, acumulados desde
    dic-2023, según el Ministerio de Desregulación (ADR-0125 / ADR-0143).

    Misma construcción que puntúa en la ficha
    (`gestion.desregulacion_oficial_serie`): el backfill sale del gráfico del
    informe de abril-2026 y los meses posteriores del titular de cada informe.
    Todo cacheado en `data/gestion/desregulacion_oficial.json`.

    Desde ADR-0143 la unidad son ARTÍCULOS y no normas: el backfill sale de la
    Figura 5 del informe de abril-2026 ("evolución acumulada" de artículos), no
    de la Figura 1. Las dos series existen y no son empalmables — mezclarlas
    dejaría dos escalas en el mismo gráfico.
    [[YYYY-MM-01, artículos acumulados]]."""
    try:
        serie = gestion.desregulacion_oficial_serie("articulos")
    except Exception as e:
        print(f"  [WARN] desregulacion: fuente oficial ilegible ({e}) -- serie omitida")
        return []
    out = [[f"{ym}-01", float(v)] for ym, v in sorted(serie.items())]
    return out


# Confianza en el Gobierno (UTDT): componente del ITCIS desde ADR-0345, así que
# su serie vive en vida_cotidiana.csv. Antes estaba en gestión como insumo de
# validación (del ITCG primero, del ITCP después).
VIDA_DERIVADAS.append(
    ("icg_utdt", "índice 0-5 (confianza en el gobierno)", "UTDT (ICG, serie XLS)",
     lambda: _con_lo_publicado("icg_utdt", fetch_icg_serie, 3)))


GESTION_DERIVADAS = [
    ("protocolo_antipiquetes", "% reducción de cortes en la Ciudad de Buenos Aires vs 2023 (IRPC, anual)",
     "Diagnóstico Político (monitoreos públicos)", fetch_protocolo_serie),
    ("apertura_comercial", "% alícuota efectiva del comercio exterior", "ARCA (DEX+DIM) + INDEC ICA + BCRA A3500", fetch_alicuota_serie),
    ("concesiones_infraestructura", "% km adjudicados RFC", "Boletín Oficial + RFC (hitos fechados)", fetch_concesiones_serie),
    ("privatizaciones", "% avance (etapas 0-4, cartera Ley Bases)", "BO — hitos fechados (elab. CIGOB)", fetch_privatizaciones_serie),
    ("fal_modernizacion_laboral", "Índice 0–100 (FAL vigente)", "InfoLeg (Ley 27.802 y Decreto 408/2026) + estado judicial de la ley + CNV (registro FCI)", fetch_fal_serie),
    ("rigi_inversiones", "US$ M aprobados (acum.)", "Min. Economía RIGI + BO (fechas de sanción)", fetch_rigi_serie),
    ("desregulacion_normativa", "artículos modificados o eliminados, acumulados desde dic-2023",
     "Min. de Desregulación y Transformación del Estado — informe mensual",
     fetch_desregulacion_serie),
    # A % calibrado (45 actos = plan completo, misma escala que el titular):
    # a diferencia de desregulación (100 normas = 100%), acá conteo ≠ %.
    # El conteo sale de gestion.serie_reestructuracion_vigentes() y no de un
    # recuento propio: cuenta los cierres VIGENTES contra el registro curado,
    # el mismo filtro que la card (ADR-0188). El total del plan también se
    # toma de la constante, no se repite el 45 acá.
    ("reestructuracion_organismos", "% de avance (proxy InfoLeg, 45 actos = 100%)",
     "InfoLeg ('disolucion' desde dic-2023, cierres vigentes)",
     lambda: [[f, round(min(100.0, v * 100.0 / gestion.ORGANISMOS_PLAN_TOTAL), 1)]
              for f, v in gestion.serie_reestructuracion_vigentes()]),
    ("reduccion_estado", "% vs dic-2023", "INDEC (dotación APN mensual)", fetch_reduccion_serie),
    # ADR-0362: el hito del cese de las unidades de gestión, no la TDPS.
    ("asistencia_directa", "hito de desintermediación (0 = intermediarios vigentes · 100 = unidades de gestión dadas de baja)", "Boletín Oficial (Res. 84/2024)", gestion.serie_asistencia_directa),
    # ADR-0414: promedio de los últimos 12 meses contra el promedio de 2023, la misma
    # cuenta que la tarjeta (gestion._var_real_12m_vs_2023).
    ("gasto_funcionamiento", "% real: promedio de los últimos 12 meses frente al promedio de 2023", "Secretaría de Hacienda + índice de precios al consumidor del INDEC",
     lambda: _serie_var_real_12m_vs_2023([gestion.FUNC_SALARIOS_ID, gestion.FUNC_OTROS_ID])),
    ("masa_salarial", "% real vs mismo mes 2023", "Sec. Hacienda AIF + IPC INDEC",
     lambda: _serie_var_real_vs_2023([gestion.REMUNERACIONES_ID])),
    ("libertad_opcion_salud", "Avance de la libre elección de cobertura de salud (hitos 0–100)", "Boletín Oficial · ARCA · SSS — RNAS/RNEMP", fetch_opcion_salud_serie),
    ("litigiosidad_laboral", "% i.a. juicios SRT (12m vs 12m)", "SRT — serie de litigiosidad", fetch_litigiosidad_serie),
    ("siniestralidad_laboral", "% variación del índice de incidencia de AT y EP (mismo período, año contra año)", "SRT — Informe provisorio de accidentabilidad laboral y Serie histórica de indicadores de AT y EP", fetch_siniestralidad_serie),
    ("juicios_trabajo_capital", "% juicios entrados en 1ª instancia (12m vs 12m, semestral)", "Consejo de la Magistratura — Justicia Nacional del Trabajo", fetch_juicios_trabajo_serie),
    ("cepo_mulc", "% de brecha entre el contado con liquidación y el mayorista (promedio mensual)",
     "ArgentinaDatos (contado con liquidación) + Banco Central (referencia oficial del dólar mayorista)", fetch_brecha_serie),
    ("protestas_caba", "eventos de protesta/mes (CABA)", "ACLED — agregado semanal (acleddata.com)", fetch_protestas_serie),
]


# ── Componente B — datos duros de migración real (ADR-0035) ──────────────────
# Cruce de validación del Componente A (Google Trends, intención expresada):
# flujos reales de migración argentina hacia los principales destinos. NUNCA
# se puntúa (mezclaría proxies de naturaleza distinta sin una paramétrica que
# los pondere) -- se expone como contexto duro en la card de
# indice_intencion_migratoria (espiritu_epoca.py), nunca como indicador solo.

COMPONENTE_B_STORE = Path(__file__).resolve().parents[1] / "data" / "vida" / "componente_b_migracion.json"

MESES_EN = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY",
            "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]


def _fiscal_year_eeuu(anio: int, mes: int) -> int:
    """Año fiscal de EEUU (oct->sep): oct/nov/dic pertenecen al FY siguiente."""
    return anio + 1 if mes >= 10 else anio


def _meses_desde(anio_inicio: int, mes_inicio: int) -> list:
    """[(anio, mes), ...] desde (anio_inicio, mes_inicio) hasta el mes anterior
    al actual (el mes en curso todavía no está publicado)."""
    hoy = datetime.today()
    out = []
    y, m = anio_inicio, mes_inicio
    while (y, m) < (hoy.year, hoy.month):
        out.append((y, m))
        m = 1 if m == 12 else m + 1
        y = y + 1 if m == 1 else y
    return out


def _fetch_visa_mes_argentina(tipo: str, anio: int, mes: int) -> int | None:
    """Descarga el Excel mensual del State Dept (NIV o IV) de un mes puntual
    y devuelve el total de emisiones a Argentina (todas las clases de visa
    sumadas). None si el archivo todavía no está publicado o falla.
    Prueba dos variantes de nombre: el State Dept publicó marzo-septiembre
    2024 con DOBLE espacio antes del guión ("MARCH 2024  - NIV...", typo real
    del sitio, verificado 2026-07-10) en vez del espacio simple habitual."""
    fy = _fiscal_year_eeuu(anio, mes)
    nombre_mes = MESES_EN[mes - 1]
    if tipo == "niv":
        carpeta = "Non-Immigrant-Statistics/MonthlyNIVIssuances"
        sufijo = "NIV Issuances by Nationality and Visa Class.xlsx"
    else:
        carpeta = "Immigrant-Statistics/MonthlyIVIssuances"
        sufijo = "IV Issuances by FSC or Place of Birth and Visa Class.xlsx"
    base = f"https://travel.state.gov/content/dam/visas/Statistics/{carpeta}/Excel/FY{fy}/"
    for espacios in (" ", "  "):
        archivo = f"{nombre_mes} {anio}{espacios}- {sufijo}"
        url = base + archivo.replace(" ", "%20")
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            if r.status_code == 404:
                continue
            r.raise_for_status()
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
            ws = wb[wb.sheetnames[0]]
            total, encontrado = 0, False
            for row in ws.iter_rows(min_row=3, values_only=True):
                if row[0] == "Argentina":
                    total += int(row[2] or 0)
                    encontrado = True
            if encontrado:
                return total
        except Exception as e:
            print(f"  [WARN] componente_b {tipo} {anio}-{mes:02d}: {str(e)[:80]}")
    return None


def fetch_componente_b_eeuu_niv_mensual(store: dict) -> dict:
    """Serie MENSUAL de visas NIV (no-inmigrante, incluye turismo) emitidas a
    argentinos -- backfill incremental desde dic-2023, solo pide los meses
    que todavía no están en el store (no re-descarga los ya guardados)."""
    mensual = dict(store.get("eeuu_niv", {}).get("mensual", {}))
    for a, m in _meses_desde(2023, 12):
        clave = f"{a}-{m:02d}"
        if clave in mensual:
            continue
        total = _fetch_visa_mes_argentina("niv", a, m)
        if total is not None:
            mensual[clave] = total
        time.sleep(0.5)   # evitar el CAPTCHA blando de travel.state.gov ante ráfagas
    return {"mensual": mensual}


def fetch_componente_b_eeuu_iv_mensual(store: dict) -> dict:
    """Serie MENSUAL de visas IV (inmigrante permanente, green card) emitidas
    a argentinos -- backfill incremental desde dic-2023. Señal más directa de
    inmigración permanente real que el NIV (que incluye turismo/negocios)."""
    mensual = dict(store.get("eeuu_iv", {}).get("mensual", {}))
    for a, m in _meses_desde(2023, 12):
        clave = f"{a}-{m:02d}"
        if clave in mensual:
            continue
        total = _fetch_visa_mes_argentina("iv", a, m)
        if total is not None:
            mensual[clave] = total
        time.sleep(0.5)   # evitar el CAPTCHA blando de travel.state.gov ante ráfagas
    return {"mensual": mensual}


def fetch_componente_b_canada_mensual() -> dict:
    """Serie MENSUAL de residentes permanentes de Canadá por ciudadanía
    argentina (IRCC, datos abiertos, CSV completo 2015->hoy). Valores
    redondeados a 5 por privacidad -- no sumar como valor exacto, sirve para
    tendencia, no para totales precisos."""
    url = "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-PR-Citz.csv"
    r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 2)
    r.raise_for_status()
    meses_map = {m: i + 1 for i, m in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
    mensual = {}
    reader = csv.DictReader(io.StringIO(r.content.decode("utf-8-sig")), delimiter="\t")
    for row in reader:
        if row.get("EN_COUNTRY_OF_CITIZENSHIP") == "Argentina":
            mes = meses_map.get(row["EN_MONTH"])
            if mes:
                mensual[f"{row['EN_YEAR']}-{mes:02d}"] = int(row["TOTAL"])
    return {"mensual": mensual}


def fetch_componente_b_espana_anual() -> dict:
    """Serie ANUAL de argentinos que adquirieron la nacionalidad española
    (INE, Estadística de Adquisiciones de Nacionalidad Española de
    Residentes, tabla 15800 -- API pública, sin scraping)."""
    r = requests.get("https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/15800",
                      params={"nult": 15}, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 2)
    r.raise_for_status()
    anual = {}
    for serie in r.json():
        if serie["Nombre"].strip() == "Total Nacional. Dato base. Argentina. Total.":
            for punto in serie["Data"]:
                anual[str(punto["Anyo"])] = int(punto["Valor"])
            break
    return {"anual": anual}


def fetch_componente_b_italia_aire_anual() -> dict:
    """Serie ANUAL de argentinos que adquirieron la ciudadanía italiana
    (ISTAT, balance demográfico AIRE, columna 'Acquisizioni di cittadinanza',
    Paese=Argentina, Sesso=Totale -- ZIP/CSV descargable, sin scraping)."""
    import zipfile
    r = requests.get("https://demo.istat.it/data/aire/AIRE_it.zip",
                      headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 2)
    r.raise_for_status()
    anual = {}
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        with z.open("AIRE_it.csv") as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"), delimiter=";")
            for row in reader:
                if row["Paese"] == "Argentina" and row["Sesso"] == "Totale":
                    anual[row["Anno"]] = int(row["Acquisizioni di cittadinanza"])
    return {"anual": anual}


def fetch_componente_b_chile_anual() -> dict:
    """Serie ANUAL de residencias definitivas OTORGADAS a argentinos en Chile
    (SERMIG, ex-DEM, datos abiertos -- microdato RD-Resueltas, filtrado
    PAÍS=Argentina y TIPO_RESUELTO=Otorga, serie completa desde 2000)."""
    pagina = requests.get("https://serviciomigraciones.cl/estudios-migratorios/datos-abiertos",
                          headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    pagina.raise_for_status()
    m = re.search(r'href="(https://serviciomigraciones\.cl/[^"]*RD-Resueltas[^"]*\.xlsx)"',
                  pagina.text)
    if not m:
        raise ValueError("no se encontró el link de RD-Resueltas en datos-abiertos")
    r = requests.get(m.group(1), headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
    r.raise_for_status()
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    anual, header = {}, None
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            header = row
            continue
        d = dict(zip(header, row))
        if d.get("PAÍS") == "Argentina" and d.get("TIPO_RESUELTO") == "Otorga":
            anio = str(d["AÑO"])
            anual[anio] = anual.get(anio, 0) + int(d["Total"])
    return {"anual": anual}


def fetch_componente_b_store() -> dict:
    """Arma/actualiza data/vida/componente_b_migracion.json: datos duros de
    migración real (ADR-0035) para cruzar contra el Componente A (Trends).
    Ninguna de las 6 fuentes cambia más de una vez por mes -- gateado por
    frescura igual que el store de Trends: si ya se actualizó este mes
    calendario, no vuelve a pegarle a las 6 APIs/descargas. Cada fuente falla
    de forma independiente (try/except propio) -- si una cae, las demás
    igual se actualizan y esa mantiene su último valor sano."""
    store = json.loads(COMPONENTE_B_STORE.read_text(encoding="utf-8-sig")) \
        if COMPONENTE_B_STORE.exists() else {}

    mes_actual = datetime.today().strftime("%Y-%m")
    if store.get("_meta", {}).get("actualizado", "")[:7] == mes_actual:
        return store

    fetchers = {
        "eeuu_niv": lambda: fetch_componente_b_eeuu_niv_mensual(store),
        "eeuu_iv": lambda: fetch_componente_b_eeuu_iv_mensual(store),
        "canada_pr": fetch_componente_b_canada_mensual,
        "espana_nacionalidad": fetch_componente_b_espana_anual,
        "italia_aire": fetch_componente_b_italia_aire_anual,
        "chile_residencia": fetch_componente_b_chile_anual,
    }
    fuentes_meta = {
        "eeuu_niv": "US State Dept — NIV Issuances by Nationality (mensual)",
        "eeuu_iv": "US State Dept — IV Issuances by FSC or Place of Birth (mensual)",
        "canada_pr": "IRCC — Permanent Residents by Country of Citizenship (mensual, redondeado a 5)",
        "espana_nacionalidad": "INE — Adquisiciones de Nacionalidad Española de Residentes (anual)",
        "italia_aire": "ISTAT/AIRE — Acquisizioni di cittadinanza (anual)",
        "chile_residencia": "SERMIG (ex-DEM) — Residencias Definitivas Resueltas (anual)",
    }
    fallidas = 0
    for clave, fetcher in fetchers.items():
        try:
            store[clave] = fetcher()
        except Exception as e:
            fallidas += 1
            print(f"  [WARN] componente_b.{clave}: {str(e)[:100]} -- se mantiene el valor anterior")
    # El gate de frescura solo avanza si TODAS las fuentes respondieron: si
    # se sellara "actualizado" con fuentes caídas, el gate saltearía los
    # reintentos durante el resto del mes y los datos viejos quedarían
    # presentados bajo una fecha de actualización nueva.
    meta = {"fuentes": fuentes_meta}
    if fallidas == 0:
        meta["actualizado"] = datetime.today().strftime("%Y-%m-%d")
    else:
        anterior = store.get("_meta", {}).get("actualizado")
        if anterior:
            meta["actualizado"] = anterior
        print(f"  [WARN] componente_b: {fallidas} fuente(s) fallida(s) -- "
              f"el gate mensual no avanza, la próxima corrida reintenta")
    store["_meta"] = meta
    COMPONENTE_B_STORE.parent.mkdir(parents=True, exist_ok=True)
    COMPONENTE_B_STORE.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    return store


CINTURONES_SERIES = {
    "macro": (MACRO_INDEC, MACRO_BCRA, MACRO_DERIVADAS),
    "politica": (POLITICA_INDEC, [], POLITICA_DERIVADAS),
    "vida_cotidiana": (VIDA_INDEC, [], VIDA_DERIVADAS),
    "gestion": (GESTION_INDEC, [], GESTION_DERIVADAS),
}


def _nombres_de(indec: list, bcra: list, derivadas: list) -> set:
    return ({n for _, n, *_ in indec} | {n for _, n, *_ in bcra}
            | {n for n, *_ in derivadas})


def _cinturon_de_indicador(nombre: str) -> str | None:
    for cinturon, (indec, bcra, derivadas) in CINTURONES_SERIES.items():
        if nombre in _nombres_de(indec, bcra, derivadas):
            return cinturon
    return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Backfill de series históricas. Sin argumentos: los 4 "
                     "cinturones completos (comportamiento de siempre). Con "
                     "--cinturon o --indicador: corrida acotada -- NO toca "
                     "las series de los cinturones/indicadores no incluidos, "
                     "así no queda card↔serie desincronizado en el resto "
                     "(ver CLAUDE.md).")
    parser.add_argument("--cinturon", choices=sorted(CINTURONES_SERIES),
                         help="Solo este cinturón (los otros 3 quedan intactos).")
    parser.add_argument("--indicador",
                         help="Solo este indicador (el cinturón se detecta solo; "
                              "el resto del cinturón se preserva vía merge).")
    args = parser.parse_args()

    if args.indicador and not args.cinturon:
        args.cinturon = _cinturon_de_indicador(args.indicador)
        if args.cinturon is None:
            raise SystemExit(f"'{args.indicador}' no está en ningún cinturón "
                              f"(revisar INDEC/BCRA/DERIVADAS de cada uno)")

    cinturones = [args.cinturon] if args.cinturon else list(CINTURONES_SERIES)
    cinturones = orden_cinturones(cinturones)
    fijar_presupuesto_total(float(os.environ.get("PRESUPUESTO_SERIES_S") or 0))
    for c in cinturones:
        indec, bcra, derivadas = CINTURONES_SERIES[c]
        print(f"\n=== {c.upper()} ===")
        descargar(c, indec, bcra, derivadas, solo_indicador=args.indicador)

    print(f"\nCSVs en {OUTPUT_DIR.resolve()}")
