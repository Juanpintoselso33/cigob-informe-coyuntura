"""
Colector Cinturón Político — CIGOB
Capital político según Carlos Matus: capacidad de gobernar (no popularidad).
Ejecutar desde projects/informe_coyuntura/: python scripts/politica.py

Indicadores:
  ratio_dnu                 — DNUs / leyes publicadas, ventana móvil 365 días (InfoLeg, auto;
                               ADR-0058 — antes acumulado del año calendario, resetaba en enero)
  conflictividad_nacional   — % var. eventos de protesta y disturbios en TODO el país vs. base
                               2023 (ACLED, 12m completos; ADR-0052 — reemplaza a
                               movilizacion_cepa en la dimensión conflicto_social)
  jornadas_individuales_no_trabajadas_12m — intensidad laboral oficial: huelguistas ×
                               duración del paro, acumulado móvil de 12 meses (ADR-0232)
  movilizacion_cepa         — Conflictividad social CEPA 0–100 (scrape centrocepa.com.ar, auto).
                               SEGUIMIENTO INTERNO desde 2026-07-11 (ADR-0052): sin backfill
                               posible (CEPA publica desde fines de 2025) y con fórmula de
                               acumulado YTD no comparable mes a mes — queda como contraste
                               oculto del snapshot
  iaf_transferencias        — Variación real 12 meses móviles de transferencias federales RON (Hacienda, auto; ADR-0353). Fuera del índice desde ADR-0378
  transferencias_no_automaticas — Nivel real 12m vs 2023 de lo que la Nación gira a las provincias por decisión (Presupuesto Abierto; ADR-0378/0397)
  eficacia_legislativa      — % proyectos PE aprobados, ventana 12m (datos.hcdn.gob.ar CKAN, auto)
  cohesion_bloque           — % cohesión (Rice) del bloque LLA, COMPUESTO bicameral desde
                               2026-07-10 (ADR-0048): Diputados 65% (scrape votaciones.hcdn.gob.ar)
                               + Senado 35% (scrape senado.gob.ar), renormalizado si falta una cámara
  votos_sobre_bancas        — diputados que votan a favor las leyes del Ejecutivo aprobadas con
                               el bloque LLA a favor, promedio del mes; sin votaciones, el último
                               (actas de Diputados, auto; ADR-0376/0423)
  rotacion_gabinete         — salidas de rango ministerial (JGM + ministros) acumuladas 12m
                               (registro curado data/politica/gabinete_salidas.json + detector
                               de alerta InfoLeg, semiauto — patrón privatizaciones del ITCG).
                               SEGUIMIENTO INTERNO desde 2026-07-10 (ADR-0048): no puntúa
                               y publicar.py lo oculta del snapshot; se sigue relevando
  alineamiento_senadores_prov — % votos de senadores no-LLA alineados con LLA, por provincia
                               (scrape senado.gob.ar, auto — reemplaza a gobernadores_alineamiento,
                               placeholder manual congelado desde 2026-04, ver manuales.json)
  veto_quorum               — % reuniones en minoría (índice oficial de sesiones HCDN, auto)
  comisiones_caidas         — % proyectos con dictamen que no llegan al recinto (datos.hcdn.gob.ar CKAN, auto)
  adhesion_reformas_provincial — % provincias adheridas al RIGI (MAGyP, auto)
  derrotas_legislativas     — derrotas del Ejecutivo en el recinto, 12m: vetos insistidos +
                               decretos rechazados bajo la ley 26.122 (InfoLeg + actas Senado, auto)
  bloqueo_sostenido         — % de normas desafiadas en el recinto que siguen en pie, 12m
                               (ADR-0069): la cara ganada del pulso que derrotas no acredita —
                               insistencias de veto votadas + decretos bajo la 26.122 (actas de
                               AMBAS cámaras + InfoLeg, auto; comparte el registro de eventos
                               con derrotas_legislativas)
  protestas_caba            — % var. eventos de protesta en CABA vs. base 2023 (ACLED, reutiliza
                               gestion.py). SEGUIMIENTO INTERNO desde 2026-07-10 (ADR-0048): no
                               puntúa y publicar.py lo oculta del snapshot de política (la card
                               de gestión sigue siendo su lectura pública)

Nota: ICG UTDT removido (mide confianza ciudadana, no capacidad de gobernar con actores
políticos). Reemplazado por ratio_dnu según framework Luis Babino / reunión 12-may-2026.
IAF (Índice de Armonía Federal): iaf_transferencias captura cumplimiento fiscal federal
(Babino: Agregados de Poder). alineamiento_senadores_prov captura la dimensión territorial
(reemplaza a gobernadores_alineamiento, ver docstring de fetch_alineamiento_senadores_prov).
veto_quorum y comisiones_caidas capturan la eficacia legislativa de la oposición y el
bloqueo en comisiones — candidatos a fusionarse en índice compuesto legislativo.

Ojo con el «auto» de esta lista: acá significa que el colector busca el dato solo,
sin entrada en manuales.json. NO significa que el valor avance sin una persona:
varios de estos indicadores dejan lo ambiguo en triage (`pendientes_de_codificar`,
`pendientes_triage`). Lo que la web declara sobre la procedencia de cada dato sale
de `METODO_OBTENCION_EXCEPCIONES` en publicar.py (ADR-0234), que es el único lugar
donde eso se define.
"""
import sys
import io
import collections
import difflib
import json
import re
import math
import calendar
import logging
import time
import unicodedata
import warnings
import requests

import datos_gob
import urllib3
import pdfplumber
import openpyxl
import gestion  # reutiliza el fetcher ACLED ya construido para protestas_caba (ADR-0017)
import itcp
from html import unescape
from bs4 import BeautifulSoup
from datetime import datetime, date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR     = Path(__file__).parent
PROJECT_DIR    = SCRIPT_DIR.parent
CACHE_PATH     = PROJECT_DIR / "output" / "cache" / "politica.json"
MANUALES_PATH  = PROJECT_DIR / "data" / "politica" / "manuales.json"
AJUSTES_ITCP_PATH = PROJECT_DIR / "data" / "politica" / "ajustes_itcp.json"
# Registro versionado de derrotas legislativas (semilla verificada a mano +
# detección incremental de fetch_derrotas_legislativas) — está en el git add
# del cron (data-pipeline.yml): un caché que no se commitea no sobrevive a la
# corrida nocturna (lección 2026-07-09, ver CLAUDE.md).
DERROTAS_EVENTOS_PATH = PROJECT_DIR / "data" / "politica" / "derrotas_legislativas_eventos.json"
GABINETE_SALIDAS_PATH = PROJECT_DIR / "data" / "politica" / "gabinete_salidas.json"
# Quién convocó cada sesión de Diputados que quedó en minoría (ADR-0358): el
# índice oficial no lo dice, así que se carga a mano con la fuente.
QUORUM_CONVOCANTE_PATH = PROJECT_DIR / "data" / "politica" / "sesiones_minoria_convocante.json"
GABINETE_DECRETOS_CACHE_PATH = PROJECT_DIR / "data" / "politica" / "gabinete_decretos_cache.json"
CSJN_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "csjn_novedades.json"
# El Votómetro salió del Monitor el 7-oct-2026 (ADR-0344): es otro producto.

CINTURON              = "politica"
INDICADORES_ESPERADOS = [
    "ratio_dnu",
    "brecha_obra_publica",
    "apoyo_empresario",
    "conflictividad_nacional",
    "jornadas_individuales_no_trabajadas_12m",
    "movilizacion_cepa",
    "iaf_transferencias",
    "transferencias_no_automaticas",
    "cohesion_bloque",
    "votos_sobre_bancas",
    "rotacion_gabinete",
    "eficacia_legislativa",
    "alineamiento_senadores_prov",
    "adhesion_reformas_provincial",
    "veto_quorum",
    "comisiones_caidas",
    "derrotas_legislativas",
    "bloqueo_sostenido",
    "desafios_legislativos",
    "protestas_caba",
    "cobertura_judicial",
]

# ── Poder judicial (ADR-0126) ────────────────────────────────────────────────
# Padrón de cargos de juez con marca de vacante + registros de designaciones y
# renuncias, los tres en datos.jus.gob.ar (Ministerio de Justicia), formato CSV.
#
# El aporte externo proponía scrapear el archivo de "Concursos" del Consejo de
# la Magistratura. No hace falta: estos datasets ya publican el padrón completo
# con `cargo_vacante` SI/NO, que es la magnitud que el indicador necesita, y en
# CSV estructurado en vez de HTML. El scraper del Consejo queda como opción para
# los OTROS indicadores del bloque, que sí requieren datos de concursos.
JUS_API           = "https://datos.jus.gob.ar/api/3/action/package_search"
JUS_PADRON_Q      = "Magistrados de la Justicia Federal y de la Justicia Nacional"
JUS_DESIGNACIONES_Q = "Designaciones de magistrados de la Justicia Federal"
JUS_RENUNCIAS_Q   = "Renuncias de magistrados de la Justicia Federal"

STALE_MANUAL_DAYS    = 45
STALE_DNU_DAYS       = 30
STALE_IAF_DAYS       = 365  # sin uso desde ADR-0353 (el dato dejó de ser anual); se conserva por compatibilidad

HTTP_TIMEOUT = 20
HTTP_HEADERS = {"User-Agent": "CIGOB-InformeCoyuntura/1.0"}

# ── Corte por sitio caído de la Cámara de Diputados ──────────────────────────
# Del 10 al 12-nov-2026 datos.hcdn.gob.ar y votaciones.hcdn.gob.ar no
# respondían a nadie (verificado desde la Mac y la torre, no sólo desde los
# runners). Desde GitHub cada pedido esperaba los 20 s del timeout; con decenas
# de pedidos (CKAN por año, catálogo, actas) politica.py se pasaba de su
# presupuesto de 10 min, el runner lo cortaba y el cinturón ENTERO salía de
# caché — también conflictividad, cohesión o cobertura judicial, que no
# dependen de la Cámara. Tras CORTE_HCDN_FALLAS fallas de red seguidas contra un
# mismo host *.hcdn.gob.ar, el resto de la corrida no le pide más: cada pedido
# falla al instante con ConnectionError y su indicador sigue por el camino de
# caché que ya tiene. Sólo en la corrida real (`__main__`), no en las pruebas.
CORTE_HCDN_FALLAS = 2
_hcdn_fallas: dict[str, int] = {}


def _instalar_corte_hcdn() -> None:
    original = requests.Session.request
    if getattr(original, "_corte_hcdn", False):
        return

    def request(self, method, url, *args, **kwargs):
        host = urlparse(str(url)).hostname or ""
        if not host.endswith("hcdn.gob.ar"):
            return original(self, method, url, *args, **kwargs)
        if _hcdn_fallas.get(host, 0) >= CORTE_HCDN_FALLAS:
            raise requests.ConnectionError(
                f"{host} cortado en esta corrida tras {CORTE_HCDN_FALLAS} fallas de red seguidas")
        try:
            r = original(self, method, url, *args, **kwargs)
        except (requests.ConnectionError, requests.Timeout):
            _hcdn_fallas[host] = _hcdn_fallas.get(host, 0) + 1
            if _hcdn_fallas[host] == CORTE_HCDN_FALLAS:
                print(f"[WARN] {CINTURON}: {host} no responde ({CORTE_HCDN_FALLAS} fallas de red "
                      f"seguidas) — se deja de consultar en esta corrida", file=sys.stderr, flush=True)
            raise
        _hcdn_fallas[host] = 0
        return r

    request._corte_hcdn = True
    requests.Session.request = request

CEPA_INFORMES_URL       = "https://centrocepa.com.ar/documentos/informes"
CEPA_MAX_CASOS_MES      = 80.0
CEPA_MAX_CONFLICTOS_TOT = 200.0

# InfoLeg — leyes y DNUs
# tipoNorma: 1=Ley, 2=Decreto. DNUs se identifican con texto="necesidad y urgencia"
INFOLEG_HOME    = "https://servicios.infoleg.gob.ar/infolegInternet/"
INFOLEG_BUSCAR  = "https://servicios.infoleg.gob.ar/infolegInternet/buscarNormas.do"

# Hacienda RON — transferencias federales históricas (serie anual 2003–año_actual)
RON_CSV_URL = "https://www.argentina.gob.ar/sites/default/files/serie_ron_2003_2025.csv"
# El CSV distribuye los recursos entre TODAS las jurisdicciones del régimen,
# no solo provincias: la porción del Tesoro Nacional (~35% del total) y de la
# Seguridad Social/ANSES no son transferencias a provincias, y el Fondo ATN es
# una retención que queda en la Nación hasta repartirse discrecionalmente
# (ADR-0066 — sin este filtro el nivel daba $104B cuando IARAF/DNAP reportan
# ~$60B, y la variación mezclaba la dinámica de la porción nacional). El
# fdo.compensador SÍ se gira a provincias y se conserva.
RON_NO_PROVINCIA = {"tesoro nacional", "seguridad social", "fondo a.t.n."}

# HCDN CKAN — datos.hcdn.gob.ar (open data portal de la Cámara de Diputados)
HCDN_CKAN            = "https://datos.hcdn.gob.ar/api/3/action/datastore_search"
HCDN_PROYECTOS_RID   = "22b2d52c-7a0e-426b-ac0a-a3326c388ba6"   # proyectos-parlamentarios
HCDN_MOVIMIENTOS_RID = "6108ea83-3f12-423c-a136-df1ae9cb2972"   # movimientos-de-proyectos
HCDN_LEYES_SANC_RID  = "68dfd7f8-91f3-4ecf-aebf-a860d1ca1a98"   # leyes-sancionadas (ADR-0062)
HCDN_SESIONES_RID    = "4ac70a51-a82d-428b-966a-0a203dd0a7e3"   # sesiones plenarias
HCDN_DICTAMENES_RID  = "59595a93-5a5e-4ba6-a3db-c1044e2f949e"   # dictámenes de comisión
# Expedientes del Poder Ejecutivo: -PE- (Presidencia) y -JGM- (Jefatura de
# Gabinete — el Presupuesto anual entra SIEMPRE por esta vía, art. 100 inc. 6
# CN; sin JGM el indicador de eficacia era ciego a la ley más importante del
# año, ADR-0063).
_RE_PE_EXP           = re.compile(r"\d+-(?:PE|JGM)-\d{4}")

# HCDN Votaciones — votaciones.hcdn.gob.ar (portal de votaciones nominales)
HCDN_VOTACIONES_BASE = "https://votaciones.hcdn.gob.ar"
_HCDN_VOTACIONES_DELAY = 0.3  # segundos entre requests — evita el WAF F5 BIG-IP
                              # (confirmado: Como_voto corre a diario con este patrón)

# Senado — senado.gob.ar (portal de votaciones nominales, sitio distinto de HCDN)
SENADO_BASE = "https://www.senado.gob.ar"

# MAGyP — tabla de provincias adheridas al RIGI (Título VII, Ley 27.742)
MAGYP_RIGI_URL = "https://www.magyp.gob.ar/desarrollo-foresto-industrial/provincias-adheridas.php"

# IPC interanual diciembre (INDEC). Actualizar en enero de cada año.
# 2024: 117.06% acumulado anual. 2025: 38.3% acumulado anual (estimado previo a cierre).

INDEC_SERIES_URL = "https://apis.datos.gob.ar/series/api/series/"
INDEC_IPC_INDICE = "148.3_INIVELNAL_DICI_M_26"   # IPC nivel general, índice (base dic-2016=100)


# ── RON mensual — transferencias federales a precios de cada mes (ADR-0239) ───
# El CSV anual sólo permite comparar dos sumas nominales contra un deflactor
# único, que puede sesgar la variación: las transferencias se giran mes a mes, con
# estacionalidad propia, así que el deflactor correcto está ponderado por el
# flujo de cada mes y no por el calendario. La misma planilla de Hacienda que
# publica el consolidado anual trae una hoja por mes; de ahí sale la serie.

RON_CONSOLIDADO_PAGINA = "https://www.argentina.gob.ar/economia/sechacienda/asuntosprovinciales/ron"

# Las tres filas del cuadro que SON transferencias a jurisdicciones. El resto
# —Tesoro Nacional, Seguridad Social, Fondo A.T.N.— queda en la Nación
# (ADR-0066). Los rótulos vienen espaciados letra por letra en los años viejos
# ("P R O V I N C I A S"), así que se comparan sin espacios.
RON_FILAS_JURISDICCION = ("provincias", "c.a.b.a", "fdo.compensador")

_MESES_RON = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
              "agosto", "septiembre", "octubre", "noviembre", "diciembre")

_RON_MENSUAL_MEMO: dict = {}      # {año: {YYYY-MM: monto}}
_RON_CSV_MEMO: dict = {}          # {año: total anual, en la unidad del CSV}
_RON_URLS_MEMO: dict = {}


def _norm_ron(s) -> str:
    """Sin acentos, sin espacios repetidos, en minúsculas."""
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def _rotulo_ron(s) -> str:
    """Como `_norm_ron` pero sin NINGÚN espacio: hasta 2023 los rótulos de fila
    venían espaciados letra por letra («P R O V I N C I A S»)."""
    return _norm_ron(s).replace(" ", "")


def _ron_consolidado_urls() -> dict:
    """{año: url} de las planillas «Información consolidada» de Hacienda.

    El nombre de archivo no es estable —`informacion_consolidada_2024.xlsx`,
    `informacion_consolidada2025_5.xlsx`, `informacion_consolidada_2026_4.xlsx`—
    así que el año se lee del nombre y la URL se resuelve desde la página."""
    if _RON_URLS_MEMO:
        return _RON_URLS_MEMO
    r = requests.get(RON_CONSOLIDADO_PAGINA, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    patron = (r'((?:https://www\.argentina\.gob\.ar)?'
              r'/sites/default/files/informacion_consolidada[^"]*?\.xlsx?)')
    for href in re.findall(patron, r.text):
        m = re.search(r"(20\d{2})", href.rsplit("/", 1)[-1])
        if not m:
            continue
        _RON_URLS_MEMO[int(m.group(1))] = (
            href if href.startswith("http")
            else f"https://www.argentina.gob.ar{href}")
    if not _RON_URLS_MEMO:
        raise ValueError("no se encontraron planillas consolidadas de RON")
    return _RON_URLS_MEMO


def _hojas_de_planilla(contenido: bytes, es_xlsx: bool) -> dict:
    """{hoja: filas}. Hacienda pasó a .xlsx recién en 2024; todo lo anterior
    sigue en el .xls OLE2, que openpyxl no abre."""
    if es_xlsx:
        import io
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
        return {_norm_ron(h): [list(f) for f in wb[h].iter_rows(values_only=True)]
                for h in wb.sheetnames}
    import xlrd
    wb = xlrd.open_workbook(file_contents=contenido)
    hojas = {}
    for h in wb.sheet_names():
        sh = wb.sheet_by_name(h)
        hojas[_norm_ron(h)] = [
            [sh.cell_value(i, j) if sh.cell_value(i, j) != "" else None
             for j in range(sh.ncols)]
            for i in range(sh.nrows)
        ]
    return hojas


def _columnas_ron(filas: list) -> tuple:
    """(columna del total RON, columna de la compensación del Consenso Fiscal).

    Se buscan por encabezado, no por posición: el cuadro fue ganando columnas
    con los años y una posición fija se desplaza sin que nada falle. El
    encabezado está partido en varias filas, así que se concatena en vertical."""
    ancho = max((len(f) for f in filas[:16]), default=0)
    encabezados = {}
    for j in range(ancho):
        # sólo las celdas de TEXTO: en las planillas viejas el encabezado y los
        # datos comparten las primeras filas, y arrastrar los números haría que
        # ningún encabezado "termine" donde se lo espera
        encabezados[j] = " ".join(
            _norm_ron(filas[i][j])
            for i in range(min(16, len(filas)))
            if j < len(filas[i]) and isinstance(filas[i][j], str) and filas[i][j].strip()
        )
    total = consenso = None
    for j, txt in encabezados.items():
        if total is None and "total" in txt and "origen nacional" in txt:
            total = j
        if consenso is None and "consenso fiscal" in txt:
            consenso = j
    if total is None:
        # Hasta 2017 la columna se llamaba sólo «T O T A L», sin decir de qué.
        # Se toma la última que TERMINA en total y no es un subtotal: hay dos
        # columnas «Sub-total» antes, y quedarse con una de ellas dejaría afuera
        # media planilla sin que nada fallara.
        candidatas = [j for j, txt in encabezados.items()
                      if txt.replace(" ", "").endswith("total")
                      and "subtotal" not in txt.replace(" ", "")
                      and "sub-total" not in txt.replace(" ", "")]
        total = candidatas[-1] if candidatas else None
    if total is None:
        raise ValueError("no está la columna de total de recursos de origen nacional")
    return total, consenso


def _total_jurisdicciones(filas: list) -> float:
    """Suma del cuadro para las filas que son transferencias a jurisdicciones.

    «Provincias» aparece dos veces —encabezado y subtotal—; se toma la que trae
    números. La compensación del Consenso Fiscal va aparte en su propia columna
    y sí forma parte de lo girado: sin ella el total no cierra contra el CSV
    anual (2024: 41,13 B contra 42,13 B)."""
    total_col, consenso_col = _columnas_ron(filas)
    suma = 0.0
    vistas = set()
    for f in filas:
        if not f or f[0] is None:
            continue
        rot = _rotulo_ron(f[0])
        if rot not in RON_FILAS_JURISDICCION or rot in vistas:
            continue
        val = f[total_col] if total_col < len(f) else None
        if not isinstance(val, (int, float)):
            continue                       # el encabezado homónimo, sin números
        vistas.add(rot)
        suma += float(val)
        if consenso_col is not None and consenso_col < len(f):
            c = f[consenso_col]
            if isinstance(c, (int, float)):
                suma += float(c)
    if "provincias" not in vistas:
        raise ValueError("el cuadro no trae la fila de subtotal de provincias")
    return suma


def _ron_mensual(desde: int) -> dict:
    """{YYYY-MM: monto girado a jurisdicciones}, desde el año `desde`.

    Mismo universo que el CSV anual —lo reconcilia peso por peso— pero abierto
    por mes, que es lo que hace falta para deflactar cada flujo a los precios en
    los que se giró. Un mes sin hoja (el año en curso) simplemente no está."""
    urls = _ron_consolidado_urls()
    for y in sorted(y for y in urls if y >= desde):
        if y in _RON_MENSUAL_MEMO:
            continue
        r = requests.get(urls[y], headers=HTTP_HEADERS, timeout=120)
        r.raise_for_status()
        hojas = _hojas_de_planilla(r.content, urls[y].endswith(".xlsx"))
        del_anio = {}
        for k, mes in enumerate(_MESES_RON, 1):
            if mes not in hojas:
                continue
            try:
                del_anio[f"{y}-{k:02d}"] = _total_jurisdicciones(hojas[mes])
            except ValueError:
                continue
        _RON_MENSUAL_MEMO[y] = del_anio
    out = {}
    for y, meses in _RON_MENSUAL_MEMO.items():
        if y >= desde:
            out.update(meses)
    return out


def _ipc_indice_mensual() -> dict:
    """{YYYY-MM: índice IPC nivel general} de INDEC, base dic-2016=100."""
    r = datos_gob.get(INDEC_SERIES_URL,
                     params={"ids": INDEC_IPC_INDICE, "format": "json",
                             "limit": 1000, "sort": "desc"},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return {str(f)[:7]: float(v) for f, v in r.json()["data"] if v is not None}


def _ron_total_anual_csv() -> dict:
    """{año: total girado a jurisdicciones} del CSV anual de Hacienda.

    Es el mismo universo que las hojas mensuales y cubre 2003-2025 en UNA sola
    unidad, así que hace de ancla: las planillas mensuales cambiaron de miles a
    millones de pesos entre 2022 y 2023 y no declaran su unidad en ningún lado
    (sin el ancla, 2023 daba −99,9% real)."""
    import csv
    import io
    if _RON_CSV_MEMO:
        return _RON_CSV_MEMO
    r = requests.get(RON_CSV_URL, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    rd = csv.reader(io.StringIO(r.text), delimiter=";")
    next(rd)
    for row in rd:
        if len(row) < 5:
            continue
        if row[1].strip().lower() in RON_NO_PROVINCIA:      # ADR-0066
            continue
        try:
            y, v = int(row[0]), float(row[4].replace(",", "."))
        except ValueError:
            continue
        _RON_CSV_MEMO[y] = _RON_CSV_MEMO.get(y, 0.0) + v
    if not _RON_CSV_MEMO:
        raise ValueError("el CSV anual de RON no trajo ningún año")
    return _RON_CSV_MEMO


def _factor_unidad(suma_mensual: float, total_csv: float) -> float:
    """Potencia de 1000 que lleva las hojas del año a la unidad del CSV.

    No se "ajusta" nada: el factor tiene que ser exactamente una potencia de mil
    y el residuo, menor al 1%. Si no lo es, algo cambió en el cuadro —una fila
    nueva, una columna corrida— y es preferible que el colector falle a que
    publique una variación real construida sobre dos unidades distintas."""
    import math
    if suma_mensual <= 0 or total_csv <= 0:
        raise ValueError("suma mensual o total anual no positivos")
    factor = 1000.0 ** round(math.log(total_csv / suma_mensual, 1000.0))
    residuo = abs(suma_mensual * factor / total_csv - 1.0)
    if residuo > 0.01:
        raise ValueError(
            f"las hojas mensuales no reconcilian con el CSV anual: "
            f"factor {factor:g}, residuo {residuo:.3%}")
    return factor


def _mes_siguiente(ym: str, n: int) -> str:
    """`ym` desplazado `n` meses (n puede ser negativo)."""
    t = int(ym[:4]) * 12 + int(ym[5:7]) - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def _anio_corriente() -> int:
    return date.today().year


def _factores_unidad(mensual: dict, anual_csv: dict) -> dict:
    """{año: factor} que lleva las hojas mensuales de cada año a la unidad del CSV.

    Un año con los doce meses y presente en el CSV se ancla contra él
    (`_factor_unidad`). El año en curso no está en el CSV, y el que acaba de
    cerrar tampoco hasta que Hacienda lo publica; la unidad de la planilla no
    cambia dentro de su formato, así que esos dos años (sólo el corriente y el
    inmediato anterior) heredan el factor del año previo. Esa herencia se controla: si el promedio
    mensual del año se aleja más de 5 veces del del anterior, es un cambio de
    unidad (mil veces) y no inflación, y el cálculo falla antes que publicar."""
    factores = {}
    anios = sorted({int(ym[:4]) for ym in mensual})
    for y in anios:
        meses = [f"{y}-{k:02d}" for k in range(1, 13)]
        if y in anual_csv and all(m in mensual for m in meses):
            factores[y] = _factor_unidad(sum(mensual[m] for m in meses), anual_csv[y])
        elif y - 1 in factores and _anio_corriente() - 1 <= y <= _anio_corriente():
            prop = [mensual[m] for m in mensual if m[:4] == str(y)]
            prev = [mensual[m] for m in mensual if m[:4] == str(y - 1)]
            media = sum(prop) / len(prop) * factores[y - 1]
            media_ant = sum(prev) / len(prev) * factores[y - 1]
            if not (0.2 <= media / media_ant <= 5.0):
                raise ValueError(
                    f"{y} no tiene ancla en el CSV anual y su nivel mensual no es "
                    f"compatible con el de {y - 1}: ¿cambió la unidad de la planilla?")
            factores[y] = factores[y - 1]
        # Un año cerrado hace MÁS de un año y sin ancla no hereda: queda fuera y las
        # ventanas que lo necesitan no se calculan, en vez de apoyarse en una
        # unidad supuesta.
    return factores


def _iaf_12m_moviles(desde: int = 2016) -> dict:
    """{YYYY-MM: (var_real, var_nominal, deflactor, total_ref, total_ant)}.

    Variación real de los 12 meses que terminan en YYYY-MM contra los 12
    anteriores (ADR-0353). Cada flujo mensual se lleva a precios de SU mes
    dividiéndolo por el IPC de ese mes y recién ahí se suman los doce (ADR-0239).

    Sólo hay ventana para los meses que tienen sus 24 meses de planilla Y de IPC:
    el último es el último mes con IPC publicado, no el último con planilla."""
    mensual = _ron_mensual(desde)
    ipc = _ipc_indice_mensual()
    factores = _factores_unidad(mensual, _ron_total_anual_csv())
    out = {}
    for fin in sorted(mensual):
        meses_ref = [_mes_siguiente(fin, -k) for k in range(11, -1, -1)]
        meses_ant = [_mes_siguiente(fin, -k) for k in range(23, 11, -1)]
        todos = meses_ref + meses_ant
        if not all(m in mensual and m in ipc and int(m[:4]) in factores for m in todos):
            continue
        f = lambda m: mensual[m] * factores[int(m[:4])]
        nom_ref, nom_ant = sum(f(m) for m in meses_ref), sum(f(m) for m in meses_ant)
        real_ref = sum(f(m) / ipc[m] for m in meses_ref)
        real_ant = sum(f(m) / ipc[m] for m in meses_ant)
        if not nom_ant or not real_ant:
            continue
        var_real = real_ref / real_ant - 1.0
        var_nom = nom_ref / nom_ant - 1.0
        out[fin] = (var_real, var_nom, (1.0 + var_nom) / (1.0 + var_real) - 1.0,
                    nom_ref, nom_ant)
    return out


def _iaf_real_por_anio(desde: int = 2016) -> dict:
    """{año: (var_real, var_nom, deflactor, total_ref, total_ant)} del año calendario.

    Es la ventana de 12 meses que termina en diciembre: el año completo contra el
    anterior. Un año a medias no entra. Conserva el contrato histórico (ADR-0239)
    para los tests y los cotejos contra IARAF/Politikon, que informan años cerrados."""
    return {int(fin[:4]): v for fin, v in _iaf_12m_moviles(desde).items()
            if fin.endswith("-12")}


logging.basicConfig(level=logging.WARNING, format="%(message)s")


# ── HCDN Votaciones session helpers ──────────────────────────────────────────────

def _hcdn_votaciones_session() -> requests.Session:
    """Sesión persistente con headers estables. El WAF del sitio devuelve 403
    ante ráfagas o headers que varían entre requests — reusar la misma sesión
    y no variar el UA es lo que lo evita."""
    s = requests.Session()
    s.headers.update(HTTP_HEADERS)
    return s


# Último motivo de fallo de un GET pausado. Hasta 2026-10 `_paced_get` devolvía
# None sin dejar rastro, y el recorrido de actas de Diputados fallaba desde CI
# (anda desde la Mac) sin una sola línea en el log: el bloqueo por IP era
# hipótesis, no dato. Ahora cada fallo deja URL y código/excepción.
_ULTIMO_FALLO_HTTP: dict = {"url": None, "motivo": None}


def _registrar_fallo_http(url: str, motivo: str) -> None:
    _ULTIMO_FALLO_HTTP["url"] = url
    _ULTIMO_FALLO_HTTP["motivo"] = motivo


def _paced_get(session: requests.Session, base_url: str, path: str, aceptar_404: bool = False, **kwargs):
    """GET con pacing fijo y retry/backoff ante 403 (hasta 3 intentos).
    Generaliza el helper de HCDN para reusar sesión/pacing contra Senado.
    None si se agotan los reintentos o hay un error de red. Con
    `aceptar_404=True` un 404 devuelve la Response (para que el caller pueda
    distinguir "no existe" de un fallo transitorio -- lo necesita el walk de
    actas de Diputados, donde un hueco de id es normal pero un fallo de red
    no debe congelarse como hueco)."""
    url = f"{base_url}{path}"
    for intento in range(3):
        time.sleep(_HCDN_VOTACIONES_DELAY)
        try:
            r = session.get(url, timeout=HTTP_TIMEOUT, **kwargs)
        except requests.RequestException as e:
            _registrar_fallo_http(url, f"excepción {type(e).__name__}: {e}")
            return None
        if r.status_code == 200:
            return r
        if r.status_code == 403:
            _registrar_fallo_http(url, f"HTTP 403 (intento {intento + 1} de 3)")
            continue
        if r.status_code == 404 and aceptar_404:
            return r
        _registrar_fallo_http(url, f"HTTP {r.status_code}")
        return None
    return None


def _paced_post(session: requests.Session, base_url: str, path: str, data: dict, **kwargs):
    """POST con el mismo pacing/retry que _paced_get (backoff ante 403, hasta
    3 intentos). Usado por _descubrir_actas_senado: el listado de actas de
    Senado requiere POST con busqueda_actas[anio] en el form -- un GET plano
    siempre devuelve el año en curso (bug encontrado en auditoría 2026-07-08,
    ver commit)."""
    url = f"{base_url}{path}"
    for intento in range(3):
        time.sleep(_HCDN_VOTACIONES_DELAY)
        try:
            r = session.post(url, data=data, timeout=HTTP_TIMEOUT, **kwargs)
        except requests.RequestException:
            return None
        if r.status_code == 200:
            return r
        if r.status_code == 403:
            continue
        return None
    return None


def _hcdn_votaciones_get(session: requests.Session, path: str, **kwargs):
    return _paced_get(session, HCDN_VOTACIONES_BASE, path, **kwargs)


# ── Cache helpers ─────────────────────────────────────────────────────────────

def load_cache() -> dict:
    if CACHE_PATH.exists():
        with open(CACHE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(data: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def _warn(indicador: str, msg: str) -> None:
    print(f"[WARN] {CINTURON}.{indicador}: {msg}. Usando cache.")


def _sellar(resultado: dict) -> dict:
    """Sella el momento en que este valor se obtuvo de la fuente en vivo (ADR-0191).

    Se aplica SOLO a resultados frescos. El carry-forward hace
    `{**anterior, "desactualizado": True}`, asi que arrastra el sello viejo
    intacto: es esa fecha que deja de moverse la que mide hace cuanto que la
    fuente no contesta. `fecha_dato` no sirve para eso — en las series anuales
    no se mueve aunque el fetch ande perfecto.
    """
    return {**resultado, "obtenido_en": datetime.now().isoformat(timespec="seconds")}


def _days_old(fecha_str: str) -> int:
    try:
        fecha = date.fromisoformat(str(fecha_str)[:10])
        return (date.today() - fecha).days
    except Exception:
        return 999


# ── Ratio DNU ─────────────────────────────────────────────────────────────────

def _infoleg_session_count(session: requests.Session, action_url: str,
                            tipo: str, desde: date, hasta: date, texto: str = "") -> int:
    """
    POST a InfoLeg buscarNormas.do dentro de una sesión activa.
    tipo: "1"=Ley, "2"=Decreto. DNUs se identifican con texto="necesidad y urgencia".
    Ventana [desde, hasta] explícita (ADR-0058): antes tomaba un año calendario
    completo (o el año corriente hasta hoy); ahora cualquier rango, para poder
    pedir ventanas móviles de 365 días además del corte anual.
    """
    post_data = {
        "tipoNorma": tipo,
        "numero": "",
        "anioSancion": "",
        "dependencia": "",
        "diaPubDesde": f"{desde.day:02d}",
        "mesPubDesde": f"{desde.month:02d}",
        "anioPubDesde": str(desde.year),
        "diaPubHasta": f"{hasta.day:02d}",
        "mesPubHasta": f"{hasta.month:02d}",
        "anioPubHasta": str(hasta.year),
        "texto": texto,
    }
    r = session.post(action_url, data=post_data, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()

    m = re.search(r"Encontradas?[:\s]+(\d+)", r.text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    raise ValueError(f"Conteo no encontrado en InfoLeg (tipo={tipo}, texto={texto!r})")


# ── DNU: el tipo jurídico, no la coincidencia textual (ADR-0241) ─────────────

_RE_INFOLEG_DNU = re.compile(r"^decreto\s+dnu\b", re.IGNORECASE)
_INFOLEG_FILAS_POR_PAGINA = 50


def _infoleg_sin_listado(html: str, detalle: str) -> Exception:
    """Error de una búsqueda de InfoLeg que no trajo listado. Si es la página
    de mantenimiento («El sistema no se encuentra disponible», toda la última
    semana de octubre de 2026), el texto lo dice en términos de red para que
    aviso_slack lo trate como fuente caída y no como error de código."""
    if "no se encuentra disponible" in html:
        return ConnectionError(f"InfoLeg fuera de servicio, temporarily unavailable ({detalle})")
    return ValueError(f"respuesta InfoLeg sin listado ({detalle})")


def _infoleg_listado_completo(session: requests.Session, action_url: str, tipo: str,
                              desde: date, hasta: date, texto: str = "",
                              invisibles_tolerados: int = 0) -> list[dict]:
    """Todas las filas del listado de InfoLeg, paginando.

    La grilla devuelve 50 por página y el resto queda detrás de un submit del
    mismo formulario con `desplazamiento=AP` e `irAPagina`. Contar sólo la
    primera página daría 50 y no fallaría: la ventana de 365 días trae 48, o
    sea que el techo estaba a dos normas de distancia.

    `invisibles_tolerados` (ADR-0415): InfoLeg a veces declara un registro que
    no muestra en ninguna fila —en septiembre de 2026 declara 8 leyes y lista 7,
    con todos los números de ley consecutivos presentes—. Si se recorrieron
    TODAS las páginas que el propio InfoLeg declara y faltan como mucho esa
    cantidad de filas, se devuelve lo listado con un aviso en el log; un
    listado al que le faltan páginas sigue cortando."""
    vistos, items, total, paginas_decl, ultima, estancado = set(), [], None, None, 0, False
    for pagina in range(1, 60):
        data = {
            "tipoNorma": tipo, "numero": "", "anioSancion": "", "dependencia": "",
            "diaPubDesde": f"{desde.day:02d}", "mesPubDesde": f"{desde.month:02d}",
            "anioPubDesde": str(desde.year),
            "diaPubHasta": f"{hasta.day:02d}", "mesPubHasta": f"{hasta.month:02d}",
            "anioPubHasta": str(hasta.year),
            "texto": texto,
        }
        if pagina > 1:
            data["desplazamiento"] = "AP"
            data["irAPagina"] = str(pagina)
        r = None
        for intento in range(2):
            # un 5xx suelto de InfoLeg (visto el 29-oct-2026) se reintenta una
            # vez; si persiste, corta como cualquier otro error
            time.sleep(_DERROTAS_PAUSA_INFOLEG * (1 + 3 * intento))
            r = session.post(action_url, data=data, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            if getattr(r, "status_code", 200) < 500:
                break
        r.raise_for_status()
        if "Encontradas" not in r.text and "No se encontraron normas" not in r.text:
            raise _infoleg_sin_listado(r.text, f"tipo={tipo}, texto={texto!r}")
        m = re.search(r"Encontradas?[:\s]+(\d+)", r.text, re.IGNORECASE)
        if total is None:
            total = int(m.group(1)) if m else 0
            mp = re.search(r"Encontradas?[:\s]+\d+\s+en\s+(\d+)\s+p", r.text, re.IGNORECASE)
            paginas_decl = int(mp.group(1)) if mp else None
        ultima = pagina
        antes = len(items)
        for it in _parsear_listado_infoleg(r.text):
            if it["infoleg_id"] not in vistos:
                vistos.add(it["infoleg_id"])
                items.append(it)
        estancado = len(items) == antes
        if len(items) >= total or estancado or (paginas_decl and pagina >= paginas_decl):
            # una página que no aporta filas nuevas no va a aportarlas en la
            # siguiente: se corta acá y decide el control de total de abajo.
            # Tampoco se pide una página más allá de las que declara InfoLeg.
            break
    if (len(items) != total and invisibles_tolerados and paginas_decl and not estancado
            and ultima >= paginas_decl and 0 < total - len(items) <= invisibles_tolerados):
        print(f"[WARN] {CINTURON}.ratio_dnu: InfoLeg declara {total} normas (tipo={tipo}) "
              f"entre el {desde.isoformat()} y el {hasta.isoformat()} y lista {len(items)} "
              f"en todas sus páginas; se cuentan las listadas")
        return items
    if len(items) != total:
        raise ValueError(
            f"InfoLeg devolvió {len(items)} filas de {total} declaradas "
            f"(tipo={tipo}, texto={texto!r}): el listado quedó truncado")
    return items


def _infoleg_contar_dnus(session: requests.Session, action_url: str,
                         desde: date, hasta: date) -> tuple[int, list[dict]]:
    """(cantidad de DNU publicados en la ventana, inventario).

    El conteo anterior era el de la búsqueda de texto completo `necesidad y
    urgencia` sobre los decretos, y esa frase aparece también en decretos que
    **no** son DNU: los que prorrogan una intervención dispuesta por un DNU,
    los reglamentarios de una ley sancionada por DNU, los vetos que la citan.
    En la ventana auditada eso daba 48 donde había 37 (ADR-0241).

    El tipo jurídico está en la propia grilla: InfoLeg rotula `Decreto DNU 771 /
    2026` frente a `Decreto 710 / 2026` o `Decreto Reglamentario 58 / 2026`. La
    búsqueda de texto se conserva porque acota la grilla —sin ella habría que
    traer todos los decretos del año— pero ya no decide.

    Y el rótulo tampoco alcanza (ADR-0410): InfoLeg rotula «Decreto 867 /
    2026», «Decreto 521 / 2025» y «Decreto 493 / 2025» como decretos simples
    cuando el original del Boletín los identifica `DNU-AAAA-N-APN-PTE`, y
    rotula «Decreto DNU 44 / 2026» siendo `DECTO-2026-44-APN-PTE`
    (ADR-0307). Decide el identificador del original; el rótulo queda como
    respaldo sólo si el texto se leyó y no trae identificador; si no se pudo
    bajar, el conteo se corta.

    Y la frase tampoco alcanza para ENCONTRARLOS (ADR-0415): hay DNU cuyo
    texto no dice «necesidad y urgencia» —el 609/2019 del cepo, el 1043/2018
    de la asignación no remunerativa, las modificaciones a la Ley de
    Ministerios de 2018 y 2019— y que la búsqueda de texto no trae. Por eso
    los candidatos son la unión de esa búsqueda y de los decretos que la
    grilla rotula `Decreto DNU`, sacados del listado completo de decretos mes
    a mes; la decisión sigue siendo la misma para los dos.

    Un decreto con número anterior a 1994 no es un DNU del artículo 99 inc. 3
    de la Constitución, que nace con la reforma de ese año: son decretos
    secretos de la dictadura que InfoLeg publica décadas después rotulados
    como DNU (el 179/1979 publicado en 2013). No cuentan."""
    candidatos = {it["infoleg_id"]: it for it in _infoleg_listado_completo(
        session, action_url, "2", desde, hasta, texto="necesidad y urgencia")}
    for it in _infoleg_decretos_rotulados_dnu(session, action_url, desde, hasta):
        candidatos.setdefault(it["infoleg_id"], it)
    dnus = []
    for it in sorted(candidatos.values(), key=lambda x: (x["fecha_pub"], x["infoleg_id"])):
        num = _RE_NUMERO_NORMA.search(it.get("norma", ""))
        if num and int(num.group(2)) < 1994:
            continue
        if _es_dnu_infoleg(session, it):
            dnus.append(it)
    return len(dnus), dnus


def _tramos_mensuales(desde: date, hasta: date) -> list[tuple[date, date]]:
    """[desde, hasta] partido en meses calendario (el primero y el último,
    recortados). El listado completo de decretos de un año pasa las 59
    páginas que admite `_infoleg_listado_completo`; uno de un mes, no."""
    out, a = [], desde
    while a <= hasta:
        b = min(date(a.year, a.month, calendar.monthrange(a.year, a.month)[1]), hasta)
        out.append((a, b))
        a = b + timedelta(days=1)
    return out


def _infoleg_decretos_rotulados_dnu(session: requests.Session, action_url: str,
                                    desde: date, hasta: date) -> list[dict]:
    """Los decretos que la grilla de InfoLeg rotula `Decreto DNU`, del
    listado completo de decretos (sin búsqueda de texto), mes a mes. Un mes
    que no se pudo listar entero corta el conteo, como cualquier otro."""
    out = []
    for a, b in _tramos_mensuales(desde, hasta):
        out.extend(it for it in _infoleg_listado_completo(session, action_url, "2", a, b,
                                                         invisibles_tolerados=2)
                   if _RE_INFOLEG_DNU.match(it["norma"]))
    return out


# ── Leyes que aprueban tratados internacionales (ADR-0415) ──────────────────
# Un tratado con otro país o con un organismo internacional sólo lo puede
# aprobar el Congreso (arts. 75 inc. 22 y 99 inc. 11 de la Constitución): el
# Poder Ejecutivo no tiene la alternativa de hacerlo por decreto. Contar esas
# leyes en el denominador mide cuántos tratados llegaron al Congreso, no
# cuánto legisla el Ejecutivo por decreto en lugar de por ley; por eso dejan
# de contarse. La regla es de texto sobre el sumario de InfoLeg y se aplica en
# un solo lugar: `_es_ley_de_tratado`, que usan la card y la serie.

def _normalizar(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", s)


# Encabezados de materia con que InfoLeg abre el sumario de una ley de tratado
_TRAT_ENCABEZADO = re.compile(
    r"^(TRATADOS?|CONVENIOS?|ACUERDOS?|CONVENCION(ES)?|PROTOCOLOS?|MERCOSUR|"
    r"ORGANISMOS INTERNACIONALES|ENMIENDAS?|MEMORANDOS?|ORGANIZACION|NACIONES UNIDAS)\b")
# Los que por sí solos ya nombran un instrumento internacional
_TRAT_ENCABEZADO_FUERTE = re.compile(
    r"^(TRATADOS?|CONVENCION(ES)?|PROTOCOLOS?|MERCOSUR|ORGANISMOS INTERNACIONALES|"
    r"ENMIENDAS?|NACIONES UNIDAS)\b")
_TRAT_INSTRUMENTO = (r"(TRATADO|CONVENIO|CONVENCION|ACUERDO|PROTOCOLO|ENMIENDA|MEMORANDO|"
                     r"MEMORANDUM|ESTATUTO|PACTO|CARTA|ENTENDIMIENTO|DECLARACION CONJUNTA|"
                     r"CONSTITUCION DE LA ORGANIZACION|REGLAMENTO SANITARIO)")
_TRAT_APRUEBA = re.compile(
    r"(APRUEBA|RATIFICA|ADHIER|ADHESION|APROBACION|DENUNCIA).{0,80}" + _TRAT_INSTRUMENTO
    + r"|APRUEBA(N)?SE (EL|LA|LOS|LAS) (\w+ )?" + _TRAT_INSTRUMENTO)
# El acto que sólo puede hacer el Congreso es aprobar (o ratificar, adherir,
# denunciar): un encabezado «CONVENCIONES» sin ese verbo no alcanza (27.700 y
# 27.044 sólo otorgan jerarquía constitucional a convenciones ya aprobadas).
_TRAT_VERBO = re.compile(r"APRUEB|APROBACION|RATIFIC|ADHIER|ADHESION|DENUNCIA")
_TRAT_MENCIONA_INSTRUMENTO = re.compile(r"\b" + _TRAT_INSTRUMENTO)
# La otra parte es un Estado extranjero o un organismo internacional
_TRAT_INTERNACIONAL = re.compile(
    r"ENTRE (LA REPUBLICA ARGENTINA|EL GOBIERNO DE LA REPUBLICA ARGENTINA|LOS GOBIERNOS|"
    r"EL MERCOSUR|EL MERCADO COMUN|LOS ESTADOS)|"
    r"MERCOSUR|MERCADO COMUN DEL SUR|INTERNACIONAL|NACIONES UNIDAS|"
    r"ORGANIZACION (DE|MUNDIAL|PANAMERICANA|INTERNACIONAL|PARA|DEL)|"
    r"ESTADOS AMERICANOS|UNION EUROPEA|UNION POSTAL|UNESCO|\bOEA\b|\bOIT\b|\bOMC\b|"
    r"REPUBLICA (DE|DEL|FEDERAL|FEDERATIVA|POPULAR|ISLAMICA|ORIENTAL|BOLIVARIANA|ARABE|CHECA|"
    r"ESLOVACA|DOMINICANA|SOCIALISTA|HELENICA|ITALIANA|FRANCESA|PORTUGUESA|TUNECINA)|"
    r"REINO|CONFEDERACION|FEDERACION DE RUSIA|SANTA SEDE|ESTADO PLURINACIONAL|"
    r"ESTADO DE (ISRAEL|QATAR|KUWAIT|PALESTINA|LOS EMIRATOS)|EMIRATOS|JAPON|CANADA|"
    r"AUSTRALIA|NUEVA ZELANDA|COMMONWEALTH|MANCOMUNIDAD|GRAN DUCADO|"
    r"GOBIERNO DE (LA|EL|LOS|JAPON|CANADA|AUSTRALIA|NUEVA|MALASIA|RUMANIA|HUNGRIA|UCRANIA|"
    r"IRLANDA|GEORGIA|MONGOLIA|SINGAPUR|TURQUIA|BELICE)|"
    r"(HECHO|ADOPTAD[OA]S?|SUSCRIPT[OA]S?|FIRMAD[OA]S?|CELEBRAD[OA]S?) EN (LA CIUDAD DE )?"
    r"(?!BUENOS AIRES\b)[A-Z]|"
    r"BANCO (INTERAMERICANO|MUNDIAL|INTERNACIONAL|DE DESARROLLO DE AMERICA|ASIATICO|"
    r"CENTROAMERICANO)|CORPORACION ANDINA|FONDO (MONETARIO|INTERNACIONAL|FINANCIERO PARA EL "
    r"DESARROLLO|MULTILATERAL|COMUN PARA)|"
    r"ASOCIACION LATINOAMERICANA|ALADI|UNASUR|CELAC|OCDE|ORGANISMO INTERNACIONAL|"
    r"AGENCIA INTERNACIONAL|CONSEJO DE EUROPA|SECRETARIA DEL CONVENIO|"
    r"MULTILATERAL|IBEROAMERICAN|LATINOAMERICAN|INTERAMERICAN|ADOPTAD[OA] POR LA CONFERENCIA|"
    r"ISLAS MALVINAS|ESTADOS UNIDOS|CHILE|URUGUAY|PARAGUAY|BOLIVIA|BRASIL|CHINA|INDIA|"
    r"COREA|ALEMANIA|ESPANA|FRANCIA|ITALIA|SUIZA|AUSTRIA|SINGAPUR|SAN MARINO|POLONIA|"
    r"COSTA RICA|SERBIA|CUBA|RUMANIA|ECUADOR|BINACIONAL|TRINACIONAL|INTERGUBERNAMENTAL|"
    # materias que sólo se acuerdan con otro Estado
    r"EXTRADICION|ASISTENCIA (JURIDICA|JUDICIAL|LEGAL) (MUTUA|RECIPROCA)|"
    r"TRASLADO DE (NACIONALES |PERSONAS )?CONDENAD|DOBLE IMPOSICION|CANJE DE NOTAS|"
    r"USOS PACIFICOS DE LA ENERGIA NUCLEAR|PREFERENCIAS COMERCIALES|RECONOCIMIENTO MUTUO|"
    r"PROTECCION RECIPROCA|SUPRESION DE VISAS|DE LA HAYA|"
    # la Ley 24.080 regula la publicación de los tratados: el resumen la cita
    # cuando anota la entrada en vigor de uno (27.028)
    r"LEY N\S? ?24\.?080")
# Instrumentos internos: Nación con provincias, con la Ciudad, pactos federales
_TRAT_INTERNO = re.compile(
    r"ESTADO NACIONAL Y (LA|LAS) PROVINCIA|INTERJURISDICCIONAL|PROVINCIA|PROVINCIAS|"
    r"CONSENSO FISCAL|PACTO FEDERAL|COMPROMISO FEDERAL|ACUERDO FEDERAL|CIUDAD AUTONOMA|"
    r"MUNICIPIO|CONVENIO COLECTIVO|PARITARI")
# Operaciones que no son un instrumento internacional a ratificar aunque la
# contraparte sea extranjera: conciliaciones con empresas (27.818, Bainbridge
# Ltd.), operaciones de crédito público del art. 75 inc. 7 (27.668, el
# programa con el Fondo Monetario Internacional), el acuerdo por la
# expropiación de YPF (26.932). Decisión de Juan del 29-oct-2026.
_TRAT_NO_ES = re.compile(
    r"JERARQUIA CONSTITUCIONAL|"
    r"ACUERDO DE CONCILIACION|CONCILIACION CELEBRAD|SOLUCION AMIGABLE|ARTICULO 75,? INCISO 7\b|"
    r"OPERACIONES DE CREDITO PUBLICO|FACILIDADES EXTENDIDAS|YACIMIENTOS PETROLIFEROS|REPSOL")
# Casos decididos uno por uno, por número de ley (ADR-0415). La regla de texto
# ya los resuelve así; la tabla fija la decisión aunque InfoLeg reescriba el
# sumario.
_LEYES_TRATADO_DECIDIDAS: dict[str, bool] = {
    "26932": False,   # acuerdo con Repsol por la expropiación de YPF
    "27668": False,   # programa de facilidades extendidas con el FMI (crédito público)
    "27818": False,   # acuerdo de conciliación con Bainbridge Ltd.
    "27531": True,    # octavo protocolo adicional a la Constitución de la Unión Postal Universal
    "27699": True,    # protocolo que modifica el convenio sobre datos personales (Estrasburgo)
}
_RE_NUMERO_LEY = re.compile(r"^\s*Ley\s+([\d\.]+)", re.IGNORECASE)
_RESUMEN_LEY: dict[str, str] = {}   # infoleg_id → resumen completo leído; no cambia


def clasificar_ley_tratado(sumario: str) -> str:
    """'tratado' / 'no' / 'indeterminado' según el sumario de la ley.

    Hace falta un verbo de aprobación (apruébase, ratifícase, adhesión,
    denuncia) y un instrumento, en cualquier orden; otorgar jerarquía
    constitucional a una convención ya aprobada no es aprobarla.
    'indeterminado' = aprueba un instrumento pero el texto no dice con quién: ni
    un Estado u organismo extranjero ni una provincia. Quien llama decide qué
    hacer con eso (leer el resumen completo y, si sigue, cortar)."""
    s = _normalizar(sumario)
    if not (_TRAT_ENCABEZADO.search(s) or _TRAT_APRUEBA.search(s)):
        return "no"
    # el verbo de aprobación puede ir antes o después del instrumento
    # («APRUEBASE EL CONVENIO…» o «CONVENIO … – APROBACION»), pero tiene que estar
    if not (_TRAT_VERBO.search(s) and _TRAT_MENCIONA_INSTRUMENTO.search(s)):
        return "no"
    if _TRAT_NO_ES.search(s):
        return "no"
    internacional = bool(_TRAT_INTERNACIONAL.search(s))
    if _TRAT_INTERNO.search(s) and not internacional:
        return "no"
    if internacional or _TRAT_ENCABEZADO_FUERTE.search(s):
        return "tratado"
    return "indeterminado"


def _resumen_completo_infoleg(session: requests.Session, item: dict) -> str:
    """El resumen entero de la ficha `verNorma.do` (la grilla lo recorta con
    «...»). RuntimeError si no se pudo leer: un sumario que no alcanza para
    clasificar no se completa adivinando."""
    iid = str(item["infoleg_id"])
    if iid in _RESUMEN_LEY:
        return _RESUMEN_LEY[iid]
    url = f"https://servicios.infoleg.gob.ar/infolegInternet/verNorma.do?id={iid}"
    r = None
    for _ in range(2):
        try:
            time.sleep(_PAUSA_TEXTO_INFOLEG)
            r = session.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        except requests.RequestException:
            r = None
            continue
        if r.status_code == 200:
            break
    if r is None or r.status_code != 200:
        raise RuntimeError(f"no se pudo leer la ficha de {item['norma'][:30]!r} "
                           f"({'sin respuesta' if r is None else f'HTTP {r.status_code}'})")
    if not getattr(r, "encoding", None) or r.encoding.lower() == "iso-8859-1":
        r.encoding = getattr(r, "apparent_encoding", None) or "latin-1"
    texto = re.sub(r"\s+", " ", BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True))
    m = re.search(r"Resumen:\s*(.+?)\s*(?:Texto completo de la norma|Esta norma|Copyright|$)", texto)
    if not m:
        raise RuntimeError(f"la ficha de {item['norma'][:30]!r} no trae el resumen")
    _RESUMEN_LEY[iid] = m.group(1)
    return m.group(1)


def _es_ley_de_tratado(session: requests.Session, item: dict) -> bool:
    """¿La ley aprueba un tratado internacional? (ADR-0415).

    Decide el sumario de la grilla; si viene recortado («...») y parece un
    instrumento, se lee el resumen completo de la ficha. Si aun así no se puede
    decir con quién es, ValueError con el número de ley: corta el conteo en
    vez de suponer, y se resuelve sumándola a `_LEYES_TRATADO_DECIDIDAS`."""
    num = _RE_NUMERO_LEY.search(item.get("norma", ""))
    numero = num.group(1).replace(".", "") if num else None
    if numero in _LEYES_TRATADO_DECIDIDAS:
        return _LEYES_TRATADO_DECIDIDAS[numero]
    sumario = item.get("sumario", "")
    clase = clasificar_ley_tratado(sumario)
    recortado = sumario.rstrip().endswith(("...", "…"))
    # recortado y menciona un instrumento en cualquier orden (26.986: «CONVENIO
    # CONSTITUTIVO … APRUEBANSE LAS MODIFICACIONES…»): lo decide el resumen entero
    if recortado and (clase != "no" or _TRAT_ENCABEZADO.search(_normalizar(sumario))
                      or _TRAT_MENCIONA_INSTRUMENTO.search(_normalizar(sumario))):
        clase = clasificar_ley_tratado(
            sumario.rstrip(" .…") + " " + _resumen_completo_infoleg(session, item))
    if clase == "indeterminado":
        raise ValueError(f"no se puede decidir si la {item.get('norma', '')[:12].strip()} "
                         f"aprueba un tratado internacional (sumario: {sumario[:120]!r}); "
                         f"decidirlo en _LEYES_TRATADO_DECIDIDAS")
    return clase == "tratado"


def ratio_dnu_insumos(session: requests.Session, action_url: str,
                      desde: date, hasta: date) -> dict:
    """Todo lo que hace falta para contar el ratio en cualquier ventana dentro
    de [desde, hasta], bajado UNA vez: leyes publicadas (cada una marcada
    tratado o no) y DNU publicados. La card lo pide para su ventana y la serie
    para el tramo que cubren todas las suyas; las dos cuentan con
    `ratio_dnu_contar`, así que no pueden divergir (ADR-0415)."""
    leyes = []
    for anio in range(desde.year, hasta.year + 1):
        a, b = max(desde, date(anio, 1, 1)), min(hasta, date(anio, 12, 31))
        leyes.extend(_infoleg_listado_completo(session, action_url, "1", a, b,
                                               invisibles_tolerados=2))
    for it in leyes:
        it["tratado"] = _es_ley_de_tratado(session, it)
    _, dnus = _infoleg_contar_dnus(session, action_url, desde, hasta)
    return {"desde": desde.isoformat(), "hasta": hasta.isoformat(),
            "leyes": leyes, "dnus": dnus}


def ratio_dnu_contar(insumos: dict, desde: date, hasta: date) -> dict:
    """Conteo de una ventana [desde, hasta] (fechas de publicación, las dos
    incluidas) sobre los insumos de `ratio_dnu_insumos`. Sin red."""
    if not (insumos["desde"] <= desde.isoformat() and hasta.isoformat() <= insumos["hasta"]):
        raise ValueError("la ventana pedida no está cubierta por los insumos bajados")
    d, h = desde.isoformat(), hasta.isoformat()
    leyes = [it for it in insumos["leyes"] if d <= it["fecha_pub"] <= h]
    tratados = [it for it in leyes if it["tratado"]]
    dnus = [it for it in insumos["dnus"] if d <= it["fecha_pub"] <= h]
    return {"dnus": len(dnus), "leyes_publicadas": len(leyes), "tratados": len(tratados),
            "leyes": len(leyes) - len(tratados),
            "inventario_dnu": dnus, "inventario_tratados": tratados}


# Identificador del sistema de gestión documental que encabeza el original de
# cada decreto del Presidente: `DNU-2026-867-APN-PTE` frente a
# `DECTO-2026-710-APN-PTE`. Hasta 2023 los de necesidad y urgencia se
# numeraban `DECNU-` y los comunes `DCTO-`. Es el tipo con el que se firmó, no
# un rótulo de catálogo (ADR-0410).
_RE_IDENT_DECRETO = re.compile(r"\b(DNU|DECNU|DECTO|DCTO)-(\d{4})-(\d+)-APN-PTE\b")
_RE_NUMERO_NORMA = re.compile(r"(\d+)\s*/\s*(\d{4})")
_TIPO_ORIGINAL: dict[str, str | None] = {}   # infoleg_id → tipo leído; no cambia nunca
_PAUSA_TEXTO_INFOLEG = 0.4


def _tipo_original_infoleg(session: requests.Session, item: dict) -> str | None:
    """'DNU' / 'DECTO' según el identificador del texto original publicado en
    InfoLeg, o None si el texto no trae el identificador de la propia
    norma; si el texto no se pudo bajar, RuntimeError (se exige el mismo número y año: el texto puede citar el de otra).
    Se memoriza todo texto leído —también el que no trae identificador—; un
    fallo de red no, y se reintenta la próxima vez."""
    iid = str(item["infoleg_id"])
    if iid in _TIPO_ORIGINAL:
        return _TIPO_ORIGINAL[iid]
    num = _RE_NUMERO_NORMA.search(item.get("norma", ""))
    if not num:
        return None
    lo = int(iid) // 5000 * 5000
    url = (f"https://servicios.infoleg.gob.ar/infolegInternet/anexos/"
           f"{lo}-{lo + 4999}/{iid}/norma.htm")
    # Un original que no se pudo bajar no autoriza a usar el rótulo, que ya se
    # sabe equivocado en varios casos: se reintenta una vez y, si sigue sin
    # responder, se corta. La card cae a cache marcada desactualizada y la
    # serie salta ese mes, en vez de publicar un conteo que parece verificado.
    r = None
    for _ in range(2):
        try:
            time.sleep(_PAUSA_TEXTO_INFOLEG)
            r = session.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        except requests.RequestException:
            r = None
            continue
        if r.status_code == 200:
            break
    if r is None or r.status_code != 200:
        raise RuntimeError(f"no se pudo leer el original de {item['norma'][:40]!r} "
                           f"({'sin respuesta' if r is None else f'HTTP {r.status_code}'})")
    tipo = None
    for m in _RE_IDENT_DECRETO.finditer(r.text):
        if m.group(3) == num.group(1) and m.group(2) == num.group(2):
            tipo = "DNU" if m.group(1) in ("DNU", "DECNU") else "DECTO"
            break
    _TIPO_ORIGINAL[iid] = tipo
    if tipo is None:
        print(f"[WARN] {CINTURON}.ratio_dnu: el original de {item['norma'][:40]!r} "
              f"no trae su identificador; se usa el rótulo de InfoLeg")
    return tipo


def _es_dnu_infoleg(session: requests.Session, item: dict) -> bool:
    """Decide el identificador del original; si no hay, el rótulo de la grilla."""
    tipo = _tipo_original_infoleg(session, item)
    if tipo is None:
        return bool(_RE_INFOLEG_DNU.match(item["norma"]))
    return tipo == "DNU"


# ── Sector privado: brecha de expectativas obra pública vs. privada ───────────
# INDEC publica la Encuesta Cualitativa de la Construcción dentro del ISAC. El
# Cuadro 7.1 pregunta a las grandes empresas constructoras cómo esperan que
# evolucione su actividad en los próximos tres meses, y —esto es lo que lo hace
# útil acá— responde por separado para OBRA PRIVADA y OBRA PÚBLICA.
#
# Se puntúa la BRECHA (pública − privada), no el nivel. Las dos submuestras son
# el mismo sector, con el mismo costo de insumos y el mismo ciclo macro: lo
# único que las distingue es quién les paga. La diferencia entre ambas aísla el
# componente que viene del Estado, depurado del ciclo económico.
#
# Que eso no es una racionalización se ve en la serie: la brecha marca 2024
# como el peor momento de los diez años disponibles (−29,8), mientras que el
# nivel de obra pública marca 2019 (−58,2), que fue la recesión de Macri y no un
# conflicto entre el gobierno y sus contratistas. La brecha separa las dos cosas
# y el nivel no (ADR-0088).

ISAC_URL = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_isac_{anio}.xls"
ISAC_HOJA = "Cuadro 7.1"
ISAC_MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
              "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
              "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
ISAC_VENTANA = 12   # meses del promedio móvil


def _isac_descargar() -> bytes:
    """El archivo rota de nombre cada enero (`sh_isac_<año>.xls`), así que se
    prueba el año corriente y se cae al anterior.

    INDEC devuelve **HTTP 200 con HTML** cuando el archivo no existe (soft-404),
    de modo que el status code no alcanza para saber si vino un XLS: se valida
    el content-type."""
    intentos = []
    for anio in (date.today().year, date.today().year - 1):
        url = ISAC_URL.format(anio=anio)
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            tipo = r.headers.get("content-type", "")
            if r.status_code == 200 and "excel" in tipo.lower():
                return r.content
            intentos.append(f"{anio}: HTTP {r.status_code} content-type={tipo!r}")
        except Exception as e:
            intentos.append(f"{anio}: {e}")
    raise ValueError("ISAC no descargable — " + " · ".join(intentos))


def brecha_obra_publica_serie() -> list:
    """Serie mensual de la brecha de expectativas, promedio móvil de 12 meses.

    Es la ÚNICA implementación del cálculo: la card de `fetch_brecha_obra_publica`
    devuelve el último punto de esta misma lista. Card y serie no pueden
    divergir porque son el mismo número, que es la propiedad que el gate G3
    verifica y que dos bugs de esta jornada (ADR-0086/0087) violaron por tener
    el cálculo escrito dos veces.

    [[YYYY-MM-01, brecha]] ascendente. La fecha identifica el INICIO del
    horizonte de expectativas, no el fin ni la fecha de publicación (ADR-0302).
    """
    import xlrd

    ws = xlrd.open_workbook(file_contents=_isac_descargar()).sheet_by_name(ISAC_HOJA)
    # Columnas: 1/3 = privada aumentará/disminuirá · 5/7 = pública. La 4 y la 8
    # son separadoras vacías, no datos.
    mensual = []
    for i in range(ws.nrows):
        etiqueta = str(ws.cell(i, 0).value)
        m = re.fullmatch(
            r"([a-zA-Zéí]+)\s+(?:de\s+)?(\d{4})\s*[-–]\s*"
            r"([a-zA-Zéí]+)\s+(?:de\s+)?(\d{4})(?:\s*\(\d+\))?",
            etiqueta.strip(), re.IGNORECASE)
        if not m:
            continue
        ym = (int(m[2]), ISAC_MESES[m[1].lower()])
        fin = (int(m[4]), ISAC_MESES[m[3].lower()])
        if (fin[0] * 12 + fin[1]) - (ym[0] * 12 + ym[1]) != 2:
            raise ValueError(f"Horizonte ISAC no trimestral: {etiqueta}")
        if ym > (date.today().year, date.today().month):
            raise ValueError(f"Inicio de expectativas ISAC futuro: {etiqueta}")
        try:
            valores = [float(ws.cell(i, j).value) for j in (1, 3, 5, 7)]
        except (ValueError, TypeError):
            raise ValueError(f"Porcentajes ISAC ausentes: {etiqueta}")
        if any(not math.isfinite(x) or not 0 <= x <= 100 for x in valores):
            raise ValueError(f"Porcentajes ISAC inválidos: {etiqueta}")
        priv = valores[0] - valores[1]
        publ = valores[2] - valores[3]
        mensual.append((ym, publ - priv))

    # El patrón completo excluye notas al pie; una fila de período repetida
    # o un salto de calendario no puede ocultarse al promediar.
    por_mes = dict(mensual)
    if len(por_mes) != len(mensual):
        raise ValueError("Horizontes ISAC duplicados")
    meses = sorted(por_mes)
    for a, b in zip(meses, meses[1:]):
        if (b[0] * 12 + b[1]) - (a[0] * 12 + a[1]) != 1:
            raise ValueError(f"Calendario ISAC incompleto entre {a} y {b}")
    if len(meses) < ISAC_VENTANA:
        raise ValueError(f"ISAC {ISAC_HOJA}: {len(meses)} meses, se necesitan {ISAC_VENTANA}")

    out = []
    for i in range(ISAC_VENTANA - 1, len(meses)):
        ventana = [por_mes[meses[j]] for j in range(i - ISAC_VENTANA + 1, i + 1)]
        y, mm = meses[i]
        out.append([f"{y}-{mm:02d}-01", round(sum(ventana) / ISAC_VENTANA, 1)])
    return out


def fetch_brecha_obra_publica() -> dict | None:
    """
    Brecha de expectativas entre empresas constructoras de obra pública y de
    obra privada (INDEC, Encuesta Cualitativa de la Construcción, Cuadro 7.1),
    en promedio móvil de 12 meses.

    Saldo de respuesta = %"aumentará" − %"disminuirá", por submuestra; la brecha
    es el saldo de obra pública menos el de obra privada. Más negativa = las
    empresas que dependen del Estado esperan peor que sus pares privadas =
    mayor tensión con el gobierno.

    Dimensión: sector privado (ADR-0088).
    """
    try:
        serie = brecha_obra_publica_serie()
        fecha, valor = serie[-1]
        inicio = date.fromisoformat(fecha)
        ordinal_fin = inicio.year * 12 + inicio.month - 1 + 2
        fin = f"{ordinal_fin // 12:04d}-{ordinal_fin % 12 + 1:02d}"
        anterior = _valor_un_anio_antes(serie, fecha)
        return {
            "valor":          valor,
            "unidad":         "puntos porcentuales de brecha (obra pública − privada, 12 meses)",
            "fuente":         "Instituto Nacional de Estadística y Censos (INDEC) · Encuesta Cualitativa de la Construcción (Cuadro 7.1)",
            "fecha_dato":     fecha,
            "referencia_temporal": "inicio del horizonte de expectativas",
            "periodo_expectativas": f"{fecha[:7]} a {fin}",
            "desactualizado": False,
            "variacion_12m":  None if anterior is None else round(valor - anterior, 1),
            "detalle_txt": (
                f"Brecha de {str(valor).replace('.', ',')} puntos porcentuales entre lo que esperan las "
                f"constructoras de obra pública y las de obra privada (promedio de 12 meses). "
                f"Último horizonte consultado: {fecha[:7]} a {fin}; la fecha identifica su inicio, "
                f"no una realización observada ni la fecha de publicación. "
                f"Negativa = las que dependen del Estado esperan peor que sus pares privadas."),
        }
    except Exception as e:
        _warn("brecha_obra_publica", str(e))
        return None


def inicio_ventana_365(hasta: date) -> date:
    """365 fechas incluidas: InfoLeg incluye desde y hasta (ADR-0307)."""
    return hasta - timedelta(days=364)


# Versión de método del cociente (ADR-0415). Un valor guardado sin ella se
# calculó CON las leyes de tratados en el denominador: es otra definición, y
# puntuarlo con las bandas escaladas a la referencia sin tratados mezclaría
# las dos. Sin esta marca, el valor no puntúa ni se publica como vigente.
METODO_RATIO_DNU = "0415"

UNIDAD_RATIO_DNU = ("decretos de necesidad y urgencia publicados por ley publicada, "
                    "sin contar las leyes que aprueban tratados internacionales")


def fetch_ratio_dnu() -> dict | None:
    """
    Ratio DNU = count(DNUs) / count(leyes publicadas) en los últimos 365 días
    (ventana móvil, ADR-0058 — antes era acumulado del año calendario en
    curso, resetado cada 1° de enero, igual que el defecto que hizo sacar a
    movilizacion_cepa del tablero por ADR-0052; el criterio no se le había
    aplicado a este indicador hasta esta revisión).
    Mayor ratio = mayor dependencia del decreto → debilidad legislativa y exposición judicial.
    Dimensión: capacidad legislativa del Ejecutivo (Luis Babino: Agregados de Poder).

    Los dos lados usan la MISMA convención jurídica: **publicación en el
    Boletín Oficial** (ADR-0241). Mezclar leyes sancionadas con DNU publicados
    compararía dos momentos distintos del trámite.

    Denominador sin tratados (ADR-0415): las leyes que aprueban un tratado
    internacional no cuentan, porque un tratado no se puede aprobar por
    decreto. Numerador completo: la búsqueda de texto más los rotulados DNU.

    Fuente: servicios.infoleg.gob.ar (`ratio_dnu_insumos` / `ratio_dnu_contar`,
    las mismas funciones que la serie mensual).
    """
    try:
        hasta = date.today()
        desde = inicio_ventana_365(hasta)

        session, action_url = _infoleg_abrir_sesion()
        c = ratio_dnu_contar(ratio_dnu_insumos(session, action_url, desde, hasta), desde, hasta)
        if c["leyes_publicadas"] == 0:
            raise ValueError("0 leyes — posible fallo en búsqueda InfoLeg (tipoNorma=1)")
        if c["leyes"] == 0:
            raise ValueError("todas las leyes de la ventana aprueban tratados: el cociente no está definido")
        dnus, leyes = c["dnus"], c["leyes"]
        ratio = round(dnus / leyes, 3)
        tratados = [_RE_NUMERO_LEY.search(it["norma"]).group(1) if _RE_NUMERO_LEY.search(it["norma"])
                    else it["norma"][:12].strip() for it in c["inventario_tratados"]]

        return {
            "valor": ratio,
            "metodo": METODO_RATIO_DNU,
            "dnu_count": dnus,
            "leyes_count": leyes,
            "leyes_publicadas": c["leyes_publicadas"],
            "tratados_excluidos": c["tratados"],
            "ventana_dias": 365,
            "unidad": UNIDAD_RATIO_DNU,
            "fuente": "InfoLeg — Ministerio de Justicia (base de normas nacionales)",
            "fecha_dato": str(date.today()),
            "desactualizado": False,
            "ventana_desde": desde.isoformat(),
            "ventana_hasta": hasta.isoformat(),
            "inventario_dnu": [{"norma": it["norma"].split(" PODER")[0].strip(),
                                "fecha_pub": it["fecha_pub"]} for it in c["inventario_dnu"]],
            "inventario_tratados": [{"ley": n, "fecha_pub": it["fecha_pub"]}
                                    for n, it in zip(tratados, c["inventario_tratados"])],
            "detalle_txt": (
                f"{dnus} decretos de necesidad y urgencia y {leyes} leyes publicados "
                f"en el Boletín Oficial entre el {_fecha_dmy(desde.isoformat())} y el "
                f"{_fecha_dmy(hasta.isoformat())}, sin contar {c['tratados']} leyes que "
                f"aprueban tratados internacionales: "
                f"{f'{ratio:.2f}'.replace('.', ',')} decretos por ley"),
        }

    except Exception as e:
        _warn("ratio_dnu", str(e))
        return None


# ── CEPA conflictividad ───────────────────────────────────────────────────────

_RE_CEPA_FECHA = re.compile(r'property="datePublished"\s+content="(\d{4}-\d{2}-\d{2})')


def _fecha_informe_cepa(html: str) -> str:
    """Fecha real de publicación del informe (meta datePublished), NO la
    fecha de la corrida del scraper -- necesaria para el backfill (cada
    informe histórico debe fechar SU período, no 'hoy'). Fallback a hoy si
    el informe no trae el tag (no esperado: confirmado presente en los 4
    informes históricos verificados en vivo, 2026-07-08)."""
    m = _RE_CEPA_FECHA.search(html)
    return m.group(1) if m else str(date.today())


def _extraer_cifra_cepa(html: str) -> dict | None:
    """Cifra de conflictividad de UN informe CEPA (índice 0-100
    normalizado), con el mismo regex que fetch_cepa_movilizacion() usa para
    el informe vigente. Reconoce dos patrones textuales, mutuamente
    excluyentes, cada uno con su propia escala de normalización:

      - "X casos por mes" / "promedio de X casos mensuales" -> TASA mensual
        (rama "m_mes", escala 0-CEPA_MAX_CASOS_MES).
      - "al menos N conflictos" / "se registraron N conflictos" -> CONTEO
        acumulado (rama "m_tot", escala 0-CEPA_MAX_CONFLICTOS_TOT).

    El dict devuelto incluye "rama": "m_mes" o "m_tot" para que el llamador
    pueda distinguir de forma explícita qué patrón matcheó (en vez de
    inspeccionar el string "metrica"). Devuelve None si el HTML no matchea
    ninguno de los dos patrones.

    Esta función NO sabe nada sobre qué informes deben excluirse de una
    serie histórica ni por qué -- eso es responsabilidad de cada llamador.
    En particular, un informe puede citar una cifra bajo un ancla temporal
    distinta a la del indicador vigente (p.ej. acumulado "desde enero 2024"
    en vez de "desde inicios del año en curso") y aun así matchear (rama
    m_mes o m_tot) si el patrón textual está presente en algún lugar del
    HTML -- ver docstring de fetch_cepa_movilizacion_serie() en
    descargar_series.py para el filtro real que excluye lecturas no
    comparables de la serie."""
    m_mes = re.search(
        r"(\d+(?:[.,]\d+)?)\s+casos?\s+por\s+mes"
        r"|promedio\s+de\s+(\d+(?:[.,]\d+)?)\s+casos?\s+mensuales?",
        html, re.IGNORECASE
    )
    m_tot = re.search(
        r"(?:al menos,?\s+|se registraron,?\s+al menos,?\s+|se registraron\s+)"
        r"(\d+)\s+conflictos?",
        html, re.IGNORECASE
    )
    if m_mes:
        raw = (m_mes.group(1) or m_mes.group(2)).replace(",", ".")
        cifra = float(raw)
        return {"valor": round(min(100.0, (cifra / CEPA_MAX_CASOS_MES) * 100.0), 1),
                "cifra_cruda": cifra, "metrica": f"{cifra} casos/mes", "rama": "m_mes"}
    if m_tot:
        cifra = float(m_tot.group(1))
        return {"valor": round(min(100.0, (cifra / CEPA_MAX_CONFLICTOS_TOT) * 100.0), 1),
                "cifra_cruda": cifra, "metrica": f"{cifra} conflictos acumulados", "rama": "m_tot"}
    return None


_MESES_CEPA = {m: i for i, m in enumerate(
    ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
     "septiembre", "octubre", "noviembre", "diciembre"), start=1)}
_RE_CEPA_PROMEDIO = re.compile(
    r"Entre\s+(\w+)\s+de\s+(\d{4})\s+y\s+(\w+)\s+de\s+(\d{4})\W[^.]{0,80}?"
    r"(\d+(?:[.,]\d+)?)\s+casos?\s+(?:por\s+mes|mensuales?)", re.IGNORECASE)


def _promedio_mensual_cepa(html: str) -> dict | None:
    """Promedio mensual de casos de conflictividad laboral del tramo MÁS
    RECIENTE que cita el informe («Entre noviembre de 2025 y octubre de 2026,
    el promedio subió a 33 casos mensuales»), normalizado 0-100 sobre
    CEPA_MAX_CASOS_MES (ADR-0433). Desde el informe 893 (12-nov-2026) CEPA dejó
    de publicar el acumulado del año que medía el indicador. None si el
    informe no trae ningún tramo con promedio."""
    from bs4 import BeautifulSoup
    texto = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    tramos = []
    for m in _RE_CEPA_PROMEDIO.finditer(texto):
        md, ad, mh, ah, cifra = m.groups()
        if md.lower() not in _MESES_CEPA or mh.lower() not in _MESES_CEPA:
            continue
        tramos.append(((int(ah), _MESES_CEPA[mh.lower()]), (int(ad), _MESES_CEPA[md.lower()]),
                       float(cifra.replace(",", "."))))
    if not tramos:
        return None
    (ah, mh), (ad, md), cifra = max(tramos)
    return {"valor": round(min(100.0, cifra / CEPA_MAX_CASOS_MES * 100.0), 1),
            "cifra_cruda": cifra, "rama": "m_mes",
            "periodo_desde": f"{ad}-{md:02d}", "periodo_hasta": f"{ah}-{mh:02d}",
            "metrica": f"{cifra:g} casos por mes ({ad}-{md:02d} a {ah}-{mh:02d})"}


def fetch_cepa_movilizacion() -> dict | None:
    """
    Conflictividad social CEPA — índice 0–100 normalizado.
    Estrategia: listar centrocepa.com.ar/informes → encontrar el último informe
    con "conflictividad" en la URL → parsear HTML del informe buscando
    "X casos por mes" o "al menos N conflictos".
    Dimensión: conflicto social (Matus).
    """
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        _warn("movilizacion_cepa", "beautifulsoup4 no disponible")
        return None

    try:
        # La sección de informes está paginada (start=0, 10, 20...).
        # Buscar en hasta 5 páginas (50 informes) para encontrar el más reciente
        # con "conflictividad" o "conflictos-laborales" en la URL.
        links = []
        for page in range(5):
            page_url = CEPA_INFORMES_URL if page == 0 else f"{CEPA_INFORMES_URL}?start={page * 10}"
            r = requests.get(page_url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
            page_links = [
                a for a in soup.find_all("a", href=True)
                if any(kw in a.get("href", "").lower() for kw in ("conflictividad", "conflictos-laborales"))
            ]
            links.extend(page_links)
            if links:
                break

        if not links:
            raise ValueError("No se encontraron links de conflictividad en las primeras 5 páginas de informes CEPA")

        def url_num(a):
            m = re.search(r"/(\d+)[/-]", a["href"])
            return int(m.group(1)) if m else 0

        links.sort(key=url_num, reverse=True)
        href = links[0]["href"]
        informe_url = ("https://centrocepa.com.ar" + href) if href.startswith("/") else href

        r2 = requests.get(informe_url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        r2.raise_for_status()

        # ADR-0433: el indicador mide el promedio mensual de casos del último
        # tramo que cita CEPA; el acumulado del año (rama m_tot) ya no se publica.
        cifra_info = _promedio_mensual_cepa(r2.text)
        if cifra_info is None:
            raise ValueError(f"informe más reciente ({informe_url}) sin promedio mensual de casos")

        return {
            **cifra_info,
            "unidad": "Índice (0–100)",
            "fuente": informe_url,
            "fecha_dato": _fecha_informe_cepa(r2.text),
            "desactualizado": False,
        }

    except Exception as e:
        _warn("movilizacion_cepa", str(e))
        return None


# ── Protestas CABA (ACLED) — reutilizado de gestión ──────────────────────────

def fetch_protestas_caba() -> dict | None:
    """Reutiliza el fetcher ACLED ya construido en gestion.py (ADR-0017) para
    eventos de protesta en CABA. En gestión es CONTEXTO y no puntúa
    ('premiaría menos marchas'); en política fue indicador del ITCP hasta
    ADR-0048 (revisión editorial: "no pertinente en este cinturón") — sigue
    relevándose como seguimiento interno oculto del snapshot."""
    return gestion.fetch_protestas_caba()


# ── Conflictividad social nacional (ACLED, país entero) ──────────────────────

STALE_CONFLICTIVIDAD_DAYS = 30   # el agregado ACLED es semanal con rezago corto
CONFLICTOS_LABORALES_URL = (
    "https://www.argentina.gob.ar/trabajo/estadisticas/relaciones-laborales/"
    "conflictos-laborales")
CONFLICTOS_LABORALES_XLSX_FALLBACK = (
    "https://www.argentina.gob.ar/sites/default/files/"
    "evolucion_mensual_de_la_conflictividad_laboral._datos_a_mayo_2026.xlsx")


def fetch_conflictividad_nacional() -> dict | None:
    """
    Conflictividad social nacional (ADR-0052): eventos de protesta y
    disturbios (Protests+Riots, ACLED) en TODO el país, acumulados en 12
    meses completos, expresados como % de variación contra el total 2023
    (la base del mandato). Reemplaza a movilizacion_cepa como el indicador
    puntuante de la dimensión conflicto_social del ITCP.

    "valor" ES la variación % (puntúa directo sobre BANDAS_ITCP, sin el
    caso especial que necesitaba protestas_caba, que exponía el conteo
    crudo). El conteo y la base quedan en el detalle (acum_12m,
    eventos_2023).

    Se agrupan semanas por el mes de su sábado inicial. El viernes final
    determina qué grupos mensuales están completos (ADR-0303); no se
    confunden con conteos exactos por fecha diaria de cada evento.
    La serie usable arranca en dic-2023 (primera ventana 12m íntegramente
    comparable con la base); la cobertura ACLED pre-2020 NO es confiable
    (2019 promedia 102 eventos/mes vs 240 de 2020 — artefacto de expansión
    de cobertura, ver ADR-0052) y no se usa ni para calibrar ni para el
    gráfico público.
    """
    try:
        store = gestion.actualizar_protestas_caba()
        descarga_exitosa = store is not None
        if store is None and gestion.PROTESTAS_STORE_PATH.exists():
            store = json.loads(gestion.PROTESTAS_STORE_PATH.read_text(encoding="utf-8"))
        if not store or "mensual_nacional" not in store:
            raise ValueError("store ACLED sin serie nacional (¿corrida vieja sin ADR-0052?)")
        from acled_calendario import serie_12m
        calculo = serie_12m(store, "mensual_nacional")
        ultimo = calculo["puntos"][-1]
        ult12, base_2023 = ultimo["acum_12m"], calculo["base_2023"]
        var = ultimo["variacion"]
        hasta = calculo["cobertura_hasta"]
        return {
            "valor":          var,
            "acum_12m":       ult12,
            "eventos_2023":   base_2023,
            "unidad":         "% frente a 2023",
            "fuente":         "Armed Conflict Location & Event Data (ACLED) — agregado semanal por provincia (acleddata.com)",
            "fecha_dato":     ultimo["fecha"],
            "cobertura_hasta": hasta,
            "referencia_temporal": "mes de inicio de las semanas ACLED",
            "desactualizado": (not descarga_exitosa or
                               _days_old(str(hasta)) > STALE_CONFLICTIVIDAD_DAYS),
            "obtenido_en": store["_meta"]["actualizado"],
            "detalle_txt": (f"{ult12} eventos de protesta y disturbios en el país en 12 meses "
                            f"(grupos hasta {ultimo['fecha'][:7]}) frente a {base_2023} en la base 2023 "
                            + f"({var:+.1f}%)".replace(".", ",")
                            + " — cuenta marchas, concentraciones y disturbios de ACLED en "
                              "las 24 jurisdicciones. Agrupa semanas sábado–viernes por "
                              "su mes de inicio; las semanas que cruzan de mes no se dividen."),
        }
    except Exception as e:
        _warn("conflictividad_nacional", str(e))
        return None


def _columna_jornadas_de_paro(ws) -> int:
    """Columna del total de jornadas de paro del cuadro C1, buscada por rótulo.

    El cuadro apila tres grupos —conflictos con paro, huelguistas y jornadas—
    y cada uno abre sus propias columnas de total y de sector. Tomar la columna
    por posición fija no falla el día que la Secretaría de Trabajo agrega o
    reordena una: devuelve otra magnitud, con un valor plausible que ningún
    control de frescura ni de coherencia card/serie puede distinguir.
    """
    filas = list(ws.iter_rows(min_row=1, max_row=8, values_only=True))
    for i, fila in enumerate(filas[1:], start=1):   # la fila 1 es el título del cuadro
        for j in range(1, len(fila)):               # la columna 0 es el período
            if "jornada" not in str(fila[j] or "").strip().lower():
                continue
            fin = next((k for k in range(j + 1, len(fila))
                        if str(fila[k] or "").strip()), len(fila))
            sub = filas[i + 1] if i + 1 < len(filas) else ()
            for k in range(j, min(fin, len(sub))):
                if str(sub[k] or "").strip().lower().startswith("total"):
                    return k
            if fin - j == 1:
                return j
            raise ValueError("conflictos laborales: el grupo de jornadas de paro "
                             "no declara columna de total")
    raise ValueError("conflictos laborales: columna de jornadas de paro no encontrada")


def _jornadas_acumuladas_12m(mensual: list) -> list:
    """Doce meses calendario; una fila faltante no puede acortar un año."""
    mensual = sorted(mensual)
    if len(mensual) < 12:
        raise ValueError("conflictos laborales: menos de 12 meses de jornadas")
    previo = None
    for ym, valor in mensual:
        anio, mes = map(int, ym.split('-'))
        if not 1 <= mes <= 12:
            raise ValueError("conflictos laborales: mes inválido")
        ordinal = anio * 12 + mes
        if previo is not None and ordinal != previo + 1:
            raise ValueError("conflictos laborales: meses duplicados o discontinuos")
        if isinstance(valor, bool) or not math.isfinite(valor) or valor < 0:
            raise ValueError("conflictos laborales: jornadas inválidas")
        previo = ordinal
    return [[f"{mensual[i][0]}-01", sum(v for _, v in mensual[i - 11:i + 1])]
            for i in range(11, len(mensual))]


def fetch_jornadas_individuales_no_trabajadas_serie() -> list:
    """Serie rolling-12 de jornadas individuales no trabajadas, total país.

    La Secretaría de Trabajo define la métrica como huelguistas por duración
    del paro y declara expresamente que, a diferencia de conflictos y
    huelguistas, sus valores mensuales sí pueden sumarse para períodos largos.
    Se descubre el XLSX vigente desde la página oficial; el enlace directo se
    conserva sólo como fallback ante cambios transitorios del HTML.
    """
    url_xlsx = CONFLICTOS_LABORALES_XLSX_FALLBACK
    try:
        r_page = requests.get(CONFLICTOS_LABORALES_URL, headers=HTTP_HEADERS,
                              timeout=HTTP_TIMEOUT)
        r_page.raise_for_status()
        soup = BeautifulSoup(r_page.text, "html.parser")
        hrefs = [a.get("href", "") for a in soup.find_all("a")]
        candidato = next((h for h in hrefs
                          if h.lower().endswith(".xlsx")
                          and "evolucion_mensual" in h.lower()), None)
        if candidato:
            from urllib.parse import urljoin
            url_xlsx = urljoin(CONFLICTOS_LABORALES_URL, candidato)
    except requests.RequestException:
        # La planilla directa puede seguir disponible aunque falle la página
        # índice; el fallback permite conservar esa independencia.
        pass

    r = requests.get(url_xlsx, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
    r.raise_for_status()
    # La planilla oficial trae rangos de impresión inválidos en varias hojas;
    # openpyxl los ignora correctamente, pero emite catorce warnings por
    # corrida. No son una condición del dato y ensucian el log operativo.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Print area cannot be set")
        wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True,
                                    data_only=True)
    ws = next((wb[s] for s in wb.sheetnames
               if str(wb[s].cell(1, 1).value or "").startswith("C1.")), None)
    if ws is None:
        raise ValueError("conflictos laborales: cuadro C1 no encontrado")

    col = _columna_jornadas_de_paro(ws)
    mensual = []
    for row in ws.iter_rows(values_only=True):
        fecha = row[0] if row else None
        valor = row[col] if len(row) > col else None
        if not hasattr(fecha, "year") or not isinstance(valor, (int, float)):
            continue
        mensual.append((f"{fecha.year:04d}-{fecha.month:02d}", valor))
    return _jornadas_acumuladas_12m(mensual)


def fetch_jornadas_individuales_no_trabajadas() -> dict | None:
    """Intensidad laboral oficial acumulada en los últimos doce meses."""
    try:
        serie = fetch_jornadas_individuales_no_trabajadas_serie()
        fecha, valor = serie[-1]
        return {
            "valor": valor,
            "unidad": "jornadas individuales no trabajadas (12m)",
            "fuente": "Secretaría de Trabajo — Estadísticas de conflictos laborales",
            "fecha_dato": fecha,
            "desactualizado": False,
            "detalle_txt": (
                f"{valor:,}".replace(",", ".")
                + " jornadas en los últimos 12 meses. La fuente las calcula como "
                  "huelguistas × duración del paro y permite sumar los meses; "
                  "mide intensidad laboral, no cantidad de protestas."),
        }
    except Exception as e:
        _warn("jornadas_individuales_no_trabajadas_12m", str(e))
        return None


# ── IAF — Índice de Armonía Federal (transferencias) ─────────────────────────

_MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
             "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _etiqueta_mes(ym: str) -> str:
    return f"{_MESES_ES[int(ym[5:7]) - 1]} {ym[:4]}"


def _periodo_12m(fin: str) -> str:
    """«sep 2025–ago 2026 vs sep 2024–ago 2025» para la ventana que termina en `fin`."""
    return (f"{_etiqueta_mes(_mes_siguiente(fin, -11))}–{_etiqueta_mes(fin)} frente a "
            f"{_etiqueta_mes(_mes_siguiente(fin, -23))}–{_etiqueta_mes(_mes_siguiente(fin, -12))}")


def fetch_iaf_transferencias() -> dict | None:
    """
    Variación real de los últimos 12 meses móviles de las transferencias
    federales (RON Hacienda) contra los 12 previos (ADR-0353).
    Dimensión: armonía fiscal federal (Luis Babino: Agregados de Poder — IAF).

    Universo (ADR-0066): lo girado a jurisdicciones —Provincias, C.A.B.A. y
    Fondo Compensador, incluida la compensación del Consenso Fiscal—. Quedan
    afuera Tesoro Nacional, Seguridad Social y Fondo A.T.N., que no salen de la
    Nación.

    Deflactor (ADR-0239): **cada flujo mensual a precios de su propio mes**.

    Ventana (ADR-0353): hasta el último mes que tiene IPC publicado. Antes se
    comparaban años calendario cerrados (en octubre de 2026, 2025 contra 2024:
    diez meses de rezago) y la planilla ya traía enero a septiembre de 2026.
    """
    try:
        ventanas = _iaf_12m_moviles()
        if not ventanas:
            raise ValueError("sin ventanas de 24 meses con planilla e IPC")
        fin = max(ventanas)
        var_real, var_nominal, deflactor, tot_ref, tot_ant = ventanas[fin]
        ultimo_dia = (date(int(fin[:4]) + (int(fin[5:7]) == 12), int(fin[5:7]) % 12 + 1, 1)
                      - timedelta(days=1))

        return {
            "valor": round(var_real * 100.0, 1),
            "var_nominal_pct": round(var_nominal * 100.0, 1),
            "total_ref_mm": round(tot_ref / 1e6, 0),
            "total_ant_mm": round(tot_ant / 1e6, 0),
            "periodo": _periodo_12m(fin),
            "ipc_aplicado_pct": round(deflactor * 100.0, 1),
            "unidad": "% interanual real",
            "fuente": ("Secretaría de Hacienda — transferencias de recursos de origen nacional, planilla mensual consolidada + índice de precios al consumidor del "
                       "Instituto Nacional de Estadística y Censos (deflactado mes a mes)"),
            "detalle_txt": (
                f"12 meses a {_etiqueta_mes(fin)}: {var_nominal * 100:+.1f}% nominal contra un deflactor "
                f"de {deflactor * 100:.1f}% ponderado por el flujo de cada mes "
                f"→ {var_real * 100:+.1f}% real"
            ),
            # La fecha del DATO es el cierre del último mes de la ventana (el
            # último con IPC publicado), no la de la corrida: G2 mide el rezago
            # con este campo y una fecha de hoy lo esconde (29-jul-2026).
            "fecha_dato": ultimo_dia.isoformat(),
            "desactualizado": False,
        }

    except Exception as e:
        _warn("iaf_transferencias", str(e))
        return None


# ── Transferencias no automáticas a provincias (ADR-0378) ────────────────────
# Reemplaza a `iaf_transferencias` en alianzas_territoriales. Mide lo que la
# Nación gira a las provincias por decisión —no lo que les corresponde por ley—:
# el devengado mensual de las transferencias a instituciones provinciales y
# municipales (inciso 5, principales 7 corrientes y 8 de capital) de la API de
# Presupuesto Abierto. La coparticipación y el RON no pasan por el presupuesto
# como gasto —se detraen de la recaudación—, así que no están en la consulta.

# ADR-0397: el indicador es el NIVEL real de los últimos 12 meses contra el
# total real de 2023, así que basta con consultar desde ese ejercicio.
TRANSF_NA_DESDE = 2023            # año base: la primera ventana (dic-2023) es la base misma
TRANSF_NA_ANIO_BASE = 2023
TRANSF_NA_ATN = "aportes del tesoro nacional"
_TRANSF_NA_MEMO: dict = {}


def _transf_na_excluida(fila: dict) -> str | None:
    """Motivo por el que una fila de principal 7/8 es AUTOMÁTICA (o no es
    política hacia las provincias) y queda afuera; None si entra.

    - 91/67: coparticipación de CABA fijada por ley (27.606) y por fallo de la
      Corte (CSJN 1864/2022): es lo que le corresponde, no una decisión.
    - FONID: fondo por ley, repartido por fórmula.
    - Cajas previsionales provinciales: cobertura de déficit por convenio.
    - Funcionamiento de hospitales nacionales (Garrahan, El Cruce, SAMIC…):
      financia entes nacionales o de gestión compartida, no un vínculo político.
    El programa se identifica por su código sólo para 91/67 (estable); el resto
    por la descripción de la actividad porque la jurisdicción cambia con cada
    reorganización de ministerios (ATN estuvo en la 30 y en la 25)."""
    desc = str(fila.get("actividad_desc") or "").lower()
    try:
        if int(fila.get("jurisdiccion_id") or 0) == 91 and int(fila.get("programa_id") or 0) == 67:
            return "cautelar"
    except (TypeError, ValueError):
        pass
    if "fondo nacional de incentivo docente" in desc:
        return "fonid"
    if "cajas previsionales" in desc:
        return "cajas"
    if desc.startswith("funcionamiento hospital"):
        return "hospitales"
    return None


def _transf_na_mensual_de_filas(filas_por_anio: dict) -> dict:
    """{YYYY-MM: {atn, corrientes, capital}} en millones de pesos corrientes,
    desde las filas de la API ({anio: [fila…]}). Todo mes de un ejercicio
    consultado existe en el resultado (en cero si no tuvo devengado)."""
    out: dict = {}
    for anio, filas in filas_por_anio.items():
        for k in range(1, 13):
            out[f"{anio}-{k:02d}"] = {"atn": 0.0, "corrientes": 0.0, "capital": 0.0}
        for f in filas:
            try:
                principal = int(f.get("principal_id") or 0)
                mes = int(f.get("impacto_presupuestario_mes") or 0)
                dev = float(f.get("credito_devengado") or 0)
            except (TypeError, ValueError):
                continue
            if principal not in (7, 8) or not 1 <= mes <= 12:
                continue
            if _transf_na_excluida(f):
                continue
            d = out[f"{anio}-{mes:02d}"]
            if principal == 7 and TRANSF_NA_ATN in str(f.get("actividad_desc") or "").lower():
                d["atn"] += dev
            elif principal == 7:
                d["corrientes"] += dev
            else:
                d["capital"] += dev
    return out


def _transf_na_mensual(hoy: date | None = None) -> dict:
    """Devengado mensual no automático desde 2023, SOLO meses cerrados.

    El mes en curso queda afuera: es parcial y comparar 12 meses completos con
    uno a medias daría una caída falsa. Una consulta por ejercicio (la API no
    tiene operador `in` y el filtro por principal se hace acá)."""
    hoy = hoy or date.today()
    if _TRANSF_NA_MEMO.get("hoy") == hoy:
        return _TRANSF_NA_MEMO["mensual"]
    token = gestion._pa_token()
    if not token:
        raise ValueError("falta PRESUPUESTO_ABIERTO_TOKEN")
    columnas = ["impacto_presupuestario_mes", "jurisdiccion_id", "programa_id",
                "actividad_desc", "principal_id", "credito_devengado"]
    filas = {}
    for anio in range(TRANSF_NA_DESDE, hoy.year + 1):
        filas[anio] = gestion._pa_credito(
            token, anio, [{"column": "inciso_id", "operator": "equal", "value": "5"}],
            columns=columnas)
    mensual = _transf_na_mensual_de_filas(filas)
    ult_cerrado = _mes_siguiente(f"{hoy.year}-{hoy.month:02d}", -1)
    mensual = {m: v for m, v in mensual.items() if m <= ult_cerrado}
    if not any(sum(v.values()) > 0 for v in mensual.values()):
        raise ValueError("Presupuesto Abierto no devolvió transferencias a provincias")
    _TRANSF_NA_MEMO.update({"hoy": hoy, "mensual": mensual})
    return mensual


def _transf_na_nivel_vs_base(mensual: dict | None = None, ipc: dict | None = None) -> dict:
    """{YYYY-MM: (var_real, real_ref, real_base, nom_ref, comp_ref)} (ADR-0397).

    El NIVEL real de los 12 meses que terminan en YYYY-MM contra el total real
    de 2023 (TRANSF_NA_ANIO_BASE), la misma lectura que conflictividad_nacional
    (ADR-0390). Cada flujo se lleva a precios de SU mes (dividido por el IPC de
    ese mes, ADR-0239) antes de sumar; `real_ref` y `real_base` quedan
    expresados a precios del último mes de la ventana (millones de pesos), así
    que se pueden leer juntos. `comp_ref` es la composición nominal de la
    ventana {atn, corrientes, capital}. Sólo hay punto si los 12 meses de la
    ventana y los 12 de la base tienen devengado Y IPC. La primera ventana
    (dic-2023) es la base misma y da 0."""
    mensual = _transf_na_mensual() if mensual is None else mensual
    ipc = _ipc_indice_mensual() if ipc is None else ipc
    tot = lambda m: sum(mensual[m].values())
    base = [f"{TRANSF_NA_ANIO_BASE}-{k:02d}" for k in range(1, 13)]
    if not all(m in mensual and m in ipc for m in base):
        return {}
    real_base = sum(tot(m) / ipc[m] for m in base)
    if real_base <= 0:
        return {}
    out = {}
    for fin in sorted(mensual):
        if fin < base[-1]:
            continue
        ref = [_mes_siguiente(fin, -k) for k in range(11, -1, -1)]
        if not all(m in mensual and m in ipc for m in ref):
            continue
        real_ref = sum(tot(m) / ipc[m] for m in ref)
        comp = {k: sum(mensual[m][k] for m in ref) for k in ("atn", "corrientes", "capital")}
        out[fin] = (real_ref / real_base - 1.0, real_ref * ipc[fin], real_base * ipc[fin],
                    sum(tot(m) for m in ref), comp)
    return out


def _billones(millones: float) -> str:
    """Millones de pesos → «1,25» (billones, es-AR)."""
    return f"{millones / 1e6:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fetch_transferencias_no_automaticas() -> dict | None:
    """
    Nivel real de los últimos 12 meses de lo que la Nación gira a las provincias
    y municipios POR DECISIÓN —Aportes del Tesoro Nacional, transferencias
    corrientes y de capital por programa— contra el total real de 2023
    (ADR-0397; antes, variación contra los 12 meses previos, ADR-0378).
    Reemplaza a `iaf_transferencias`, que medía el RON automático.

    Fuente: Presupuesto Abierto (devengado, inciso 5, principales 7 y 8), sin
    la coparticipación de CABA por fallo, el FONID, las cajas previsionales ni
    los hospitales nacionales (`_transf_na_excluida`). Deflactor (ADR-0239):
    cada flujo mensual a precios de su propio mes. Ventana: hasta el último mes
    cerrado que tiene IPC publicado (ADR-0353).

    Quedan afuera los adelantos financieros del Tesoro: se dictan por decreto
    individual y no existe una serie mensual consolidada.
    """
    try:
        ventanas = _transf_na_nivel_vs_base()
        if not ventanas:
            raise ValueError(f"sin ventana de 12 meses ni base {TRANSF_NA_ANIO_BASE} con devengado e IPC")
        fin = max(ventanas)
        var_real, real_ref, real_base, nom_ref, comp = ventanas[fin]
        ultimo_dia = (date(int(fin[:4]) + (int(fin[5:7]) == 12), int(fin[5:7]) % 12 + 1, 1)
                      - timedelta(days=1))
        periodo = (f"{_etiqueta_mes(_mes_siguiente(fin, -11))}–{_etiqueta_mes(fin)} "
                   f"frente a {TRANSF_NA_ANIO_BASE}")
        return {
            "valor": round(var_real * 100.0, 1),
            "total_ref_billones": round(nom_ref / 1e6, 2),
            "real_ref_billones": round(real_ref / 1e6, 2),
            "real_base_billones": round(real_base / 1e6, 2),
            "atn_ref_billones": round(comp["atn"] / 1e6, 2),
            "periodo": periodo,
            "unidad": f"% real frente a {TRANSF_NA_ANIO_BASE}",
            "fuente": ("Presupuesto Abierto (Ministerio de Economía) — devengado de transferencias a "
                       "provincias y municipios, sin las automáticas por ley o fallo; IPC INDEC "
                       "(deflactado mes a mes)"),
            "detalle_txt": (
                f"12 meses a {_etiqueta_mes(fin)}: ${_billones(nom_ref)} billones devengados "
                f"(Aportes del Tesoro Nacional ${_billones(comp['atn'])} · transferencias corrientes "
                f"${_billones(comp['corrientes'])} · de capital ${_billones(comp['capital'])}). "
                f"A precios de {_etiqueta_mes(fin)}, ${_billones(real_ref)} billones contra "
                f"${_billones(real_base)} de todo {TRANSF_NA_ANIO_BASE} → "
                f"{var_real * 100:+.1f}% real ({periodo}); cada mes deflactado por su índice de precios al consumidor"
            ),
            "fecha_dato": ultimo_dia.isoformat(),
            "desactualizado": False,
        }
    except Exception as e:
        _warn("transferencias_no_automaticas", str(e))
        return None


# ── HCDN CKAN — eficacia legislativa ─────────────────────────────────────────

def _hcdn_paginate(resource_id: str, *, q: str = "") -> list[dict]:
    """Fetch all records from a CKAN datastore resource, handling pagination."""
    records: list[dict] = []
    offset = 0
    while True:
        params: dict = {"resource_id": resource_id, "limit": 500, "offset": offset}
        if q:
            params["q"] = q
        r = requests.get(HCDN_CKAN, params=params, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        result = r.json().get("result")
        if not result:
            raise ValueError(f"CKAN sin result para resource_id={resource_id[:8]}…")
        batch = result.get("records", [])
        records.extend(batch)
        if len(batch) < 500:
            break
        offset += 500
    return records


def _fecha_publicacion_proyecto(proyecto: dict) -> str:
    """Fecha de publicación, con rectificaciones del TP original.

    El ID identifica la publicación, no la firma del mensaje. Evidencia:
    docs/auditorias/2026-09-08/cotejo-cohorte-tramites.json.
    Se conserva intacta la fila bruta del catálogo.
    """
    fechas_tp = {
        # https://www2.hcdn.gob.ar/secparl/dsecretaria/s_t_parlamentario/2024/index.html
        "HCDN142TP223": "2025-01-20",
        # https://www2.hcdn.gob.ar/secparl/dsecretaria/s_t_parlamentario/2025/index.html
        "HCDN143TP109": "2025-08-06",
    }
    return fechas_tp.get(
        proyecto.get("PUBLICACION_ID"),
        str(proyecto.get("PUBLICACION_FECHA", ""))[:10],
    )


def _leyes_sancionadas_filas() -> list[dict]:
    """Filas del dataset leyes-sancionadas con las correcciones documentadas
    aplicadas; cada fecha ausente o ilegible que quede se registra como
    [COTEJO_MANUAL] (no se rellena)."""
    from cotejo_manual import aplicar_correcciones_sancion, revisar_fechas_sancion
    filas = aplicar_correcciones_sancion(_hcdn_paginate(HCDN_LEYES_SANC_RID))
    revisar_fechas_sancion(filas, HCDN_CKAN + "?resource_id=" + HCDN_LEYES_SANC_RID)
    return filas


def _leyes_sancionadas_fechadas() -> list[tuple[str, str]]:
    """(PROYECTO_ID, SANCION_DEFINITIVA canónica) de cada ley sancionada.

    Regla compartida por la card y la serie de eficacia_legislativa: toda
    fila tiene que traer una fecha canónica (propia o documentada en
    sanciones_fechas_verificadas.json). Si queda alguna sin fecha, falla —el
    cotejo ya quedó registrado— para que card y serie conserven su último
    valor verificable en vez de publicar un porcentaje parcial."""
    from cotejo_manual import fecha_canonica
    filas = _leyes_sancionadas_filas()
    sin_fecha = [r for r in filas if fecha_canonica(r.get("SANCION_DEFINITIVA")) is None]
    if sin_fecha:
        raise ValueError(
            f"leyes-sancionadas con {len(sin_fecha)} fila(s) sin fecha de sanción "
            "canónica; documentar la fecha real en "
            "data/politica/sanciones_fechas_verificadas.json"
        )
    return [
        (str(r["PROYECTO_ID"]).strip(), fecha_canonica(r.get("SANCION_DEFINITIVA")))
        for r in filas
        if r.get("PROYECTO_ID")
    ]


def _leyes_sancionadas_ids(hasta: str | None = None) -> set[str]:
    """PROYECTO_IDs con sanción definitiva según el dataset oficial
    leyes-sancionadas de HCDN (cada fila trae número de ley, fecha de
    sanción definitiva y cámara sancionadora — cubre las sanciones que
    ocurren en el SENADO, invisibles en movimientos-de-proyectos, que solo
    registra la vida del expediente en Diputados; ADR-0062). Reemplaza a la
    detección por texto de movimiento (q='SANCION' + filtro de medias
    sanciones): el registro de leyes trae solo sanciones definitivas por
    construcción, así que las ambigüedades de etiquetas ('TEXTO DE LA MEDIA
    SANCION' vs 'CONSIDERACION Y SANCION', auditoría 2026-07-09) dejan de
    existir para eficacia_legislativa.

    `hasta` (ISO YYYY-MM-DD) acota por SANCION_DEFINITIVA — la card lo usa
    con la fecha de hoy y la serie histórica con el cierre de cada mes, para
    que un punto ya publicado no cambie retroactivamente cuando un proyecto
    se sanciona más tarde. Con cota rige `_leyes_sancionadas_fechadas`: una
    fecha ausente o ilegible hace fallar el cálculo. Sin cota no hay timing
    que verificar y las filas entran todas."""
    if hasta is None:
        return {str(r["PROYECTO_ID"]).strip() for r in _leyes_sancionadas_filas() if r.get("PROYECTO_ID")}
    return {pid for pid, fecha in _leyes_sancionadas_fechadas() if fecha <= hasta}


def _eficacia_filas_buscador(desde: str) -> list[dict]:
    """Proyectos de ley del Ejecutivo desde `desde`, con su sanción, sacados del
    buscador de proyectos de Diputados (ADR-0432). Misma regla que el CKAN:
    un proyecto con número de ley y sin fecha de sanción hace fallar el
    cálculo, para conservar el último valor verificable."""
    import hcdn_buscador
    filas = hcdn_buscador.proyectos_pe(desde)
    sin_fecha = [f["PROYECTO_ID"] for f in filas if f["LEY"] and not f["SANCION_DEFINITIVA"]]
    if sin_fecha:
        raise ValueError(f"buscador de Diputados: ley sin fecha de sanción en {sin_fecha}")
    return filas


def fetch_eficacia_legislativa() -> dict | None:
    """
    % de proyectos ejecutivos MADUROS que se sancionaron alguna vez (ADR-0061,
    reemplaza a ADR-0050 — mismo defecto en espejo que motivó, ese mismo día,
    la corrección de ratio_dnu en ADR-0058/0059).

    ADR-0050 exigía que PUBLICACION_FECHA y la sanción cayeran en la MISMA
    ventana de 365 días: un proyecto recién enviado casi nunca alcanza a
    sancionarse todavía, así que el % quedaba estructuralmente deprimido. Esa
    ADR asumió que ni un Ejecutivo con mayoría sólida podría superar 35-55%,
    pero nunca lo verificó contra ningún caso real — verificado hoy contra
    Directorio Legislativo (tasas de éxito eventual: CFK 2do mandato 82%,
    Alberto Fernández primer año 67% con 63 días de trámite promedio): el
    trámite típico histórico (63-112 días) deja tiempo de sobra dentro de una
    ventana de 12 meses salvo para lo publicado en sus últimos 2-3 meses — el
    sesgo era real pero mucho menor al asumido.

    Cohorte MADURA (en vez de ventana compartida): proyectos PE publicados
    entre hoy−730 y hoy−365 días inclusivos — 366 fechas posibles,
    desplazado un año atrás para que CADA proyecto de la cohorte haya tenido
    AL MENOS 365 días de margen antes de evaluarlo. Elimina el sesgo de raíz
    en vez de compensarlo con anclas más generosas.

    Identificación PE: EXP_DIPUTADOS o EXP_SENADO con patrón NNNN-PE-AAAA o
    NNNN-JGM-AAAA (ADR-0063: el Presupuesto anual entra siempre por la
    Jefatura de Gabinete, art. 100 inc. 6 CN — sin la sigla JGM el indicador
    era ciego a la ley más importante del año), y TIPO con "PROYECTO DE LEY"
    (ADR-0062: los TIPO "MENSAJE" a secas son comunicaciones administrativas
    — avisos de vetos, resoluciones, decisiones administrativas de JGM — que
    jamás pueden sancionarse y contaminaban el denominador).

    Aprobación: PROYECTO_ID presente en el dataset oficial leyes-sancionadas
    de HCDN (ADR-0062). El dataset movimientos-de-proyectos que se usaba
    antes solo registra la vida del expediente EN DIPUTADOS: para un
    proyecto con origen en Diputados la sanción definitiva ocurre en el
    SENADO y jamás aparece como movimiento "SANCION" — el numerador era
    ciego a toda ley sancionada por la cámara revisora (verificado: leyes
    27.783, 27.799 y 27.801, las tres PE de la cohorte auditada entonces, las tres
    invisibles para la métrica anterior; el 0,0% publicado era en realidad
    18,8%).

    Fuente: datos.hcdn.gob.ar CKAN
      - proyectos-parlamentarios: 22b2d52c-7a0e-426b-ac0a-a3326c388ba6
      - leyes-sancionadas:        68dfd7f8-91f3-4ecf-aebf-a860d1ca1a98
    """
    try:
        hoy = date.today()
        cohorte_hasta = (hoy - timedelta(days=365)).isoformat()[:10]
        cohorte_desde = (hoy - timedelta(days=730)).isoformat()[:10]

        fuente = "datos.hcdn.gob.ar — proyectos-parlamentarios + leyes-sancionadas"
        try:
            # q= del CKAN es búsqueda full-text por token: una consulta por sigla
            # (los sets de abajo deduplican solos)
            raw_pe = (_hcdn_paginate(HCDN_PROYECTOS_RID, q="-PE-")
                      + _hcdn_paginate(HCDN_PROYECTOS_RID, q="-JGM-"))
            pe_cohorte: set[str] = {
                r["PROYECTO_ID"]
                for r in raw_pe
                if cohorte_desde <= _fecha_publicacion_proyecto(r) <= cohorte_hasta
                and "PROYECTO DE LEY" in str(r.get("TIPO", "")).upper()
                and (
                    _RE_PE_EXP.search(r.get("EXP_DIPUTADOS", "") or "")
                    or _RE_PE_EXP.search(r.get("EXP_SENADO", "") or "")
                )
            }
            sancionados = _leyes_sancionadas_ids(hasta=hoy.isoformat())
        except requests.RequestException as e_ckan:
            # datos.hcdn.gob.ar caído desde el 4-nov-2026: el buscador de
            # proyectos trae los mismos expedientes (ADR-0432). Sólo una falla
            # de requests (red, HTTP, o una página que no es JSON) pasa al
            # buscador: un dato inválido del CKAN (una fecha de sanción
            # ilegible) sigue fallando y conserva el último valor.
            print(f"  [WARN] eficacia_legislativa: CKAN de Diputados sin respuesta "
                  f"({e_ckan}); se usa el buscador de proyectos")
            # El filtro del buscador es por fecha de ingreso, no de publicación,
            # y un mensaje puede publicarse meses después: un año de margen.
            filas = _eficacia_filas_buscador(
                (date.fromisoformat(cohorte_desde) - timedelta(days=365)).isoformat())
            pe_cohorte = {f["PROYECTO_ID"] for f in filas
                          if cohorte_desde <= _fecha_publicacion_proyecto(f) <= cohorte_hasta}
            sancionados = {f["PROYECTO_ID"] for f in filas
                           if f["SANCION_DEFINITIVA"] and f["SANCION_DEFINITIVA"] <= hoy.isoformat()}
            fuente = "hcdn.gob.ar — buscador de proyectos (proyectos del Ejecutivo y su sanción)"
        if not pe_cohorte:
            raise ValueError("Sin proyectos de ley PE en la cohorte madura (hoy-730d a hoy-365d)")

        aprobados = pe_cohorte & sancionados
        total     = len(pe_cohorte)
        count     = len(aprobados)
        pct       = round(count / total * 100.0, 1) if total else 0.0

        return {
            "valor":             pct,
            "aprobados_n":       count,
            "enviados_n":        total,
            "cohorte_desde":     cohorte_desde,
            "cohorte_hasta":     cohorte_hasta,
            "dias_madurado_min": 365,
            "unidad":            "% de proyectos",
            "fuente":            fuente,
            "fecha_dato":        str(hoy),
            "desactualizado":    False,
        }

    except Exception as e:
        _warn("eficacia_legislativa", str(e))
        return None


# ── HCDN CKAN — veto por quórum ──────────────────────────────────────────────

# ── Sesiones de Diputados: qué cuenta como fracaso de quórum (ADR-0091) ──────
# Auditoría de los registros crudos del dataset de sesiones HCDN, 2026-07-19.
# El campo REUNION_TIPO tiene estos valores (Diputados, 2024-2026):
#
#   Especial                                    29   SESION_NO asignado  ·  11,8 h medianas
#   Minoría                                     11   SESION_NO = 0 en 11/11  ·  2,0 h
#   Informativa                                  4   SESION_NO asignado  ·   7,0 h
#   Informativa Art. 71 CN - Citada - Fracasada  2   SESION_NO = 0  ·  0,0 h
#   Preparatoria / Presupuesto / Homenaje        4
#
# "Minoría" es el fracaso de quórum: la sesión se convocó, esperó unas dos horas,
# nunca se constituyó y no recibió número de sesión. La versión anterior de este
# indicador buscaba la subcadena "fracasada", con lo cual (a) omitía las once
# sesiones caídas y (b) contaba como fracaso las dos informativas del art. 71 CN
# que no se realizaron — que duran 0,0 h y son otro fenómeno: el jefe de
# Gabinete que no concurre, no el quórum que no se junta.
#
# El denominador son las sesiones convocadas para tratar temas: especiales
# (incluidas continuaciones; ADR-0308 excluye homenajes) más las que quedaron en minoría. Quedan
# afuera las informativas, la preparatoria y la presentación de presupuesto, que
# no son instancias donde el oficialismo necesite juntar quórum para avanzar.

HCDN_SESIONES_INDICE = "https://www.hcdn.gob.ar/sesiones/"


def _sesiones_desde_indice(html: str) -> list[dict]:
    """Reuniones legislativas por identidad y fecha del índice oficial (ADR-0308)."""
    # Desde nov-2026 el índice enlaza cada reunión con una dirección opaca
    # (`/_q/<hash>.html`) en vez de `sesion.html?id=…&periodo=…&reunion=…`. La
    # identidad pasa a ser «período-reunión»: el período sale del encabezado del
    # panel («PERIODO 144 (…)») y la reunión del rótulo («8° Reunión - …»). El
    # registro de convocantes guarda esa misma clave (y el id viejo, de archivo).
    registros: dict[str, dict] = {}
    for enlace in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        url = urljoin(HCDN_SESIONES_INDICE, enlace["href"])
        parsed = urlparse(url)
        if parsed.netloc != "www.hcdn.gob.ar":
            continue
        titulo = enlace.get_text(" ", strip=True)
        if parsed.path.endswith("/sesion.html"):
            q = parse_qs(parsed.query)
            if not all(k in q for k in ("id", "periodo", "reunion")):
                continue
            iid, reunion = q["id"][0], q["reunion"][0]
        elif re.fullmatch(r"/_q/[0-9a-f]+\.html", parsed.path):
            panel = enlace.find_parent(class_="js-accordion__panel")
            cab = panel.find(class_="js-accordion__header") if panel else None
            mp = re.search(r"PERIODO\s+(\d+)", cab.get_text(" ", strip=True)) if cab else None
            mr = re.match(r"(\d+)\s*°\s*Reuni", titulo)
            iid = f"{mp[1]}-{mr[1]}" if mp and mr else ""
            reunion = mr[1] if mr else ""
        else:
            continue
        tipo = unicodedata.normalize("NFKD", titulo).encode("ascii", "ignore").decode().lower()
        if any(t in tipo for t in ("asamblea", "informativa", "preparatoria", "presupuesto", "homenaje", "no efectuada")):
            continue
        minoria = "minoria" in tipo
        if not minoria and not any(t in tipo for t in ("sesion ordinaria", "sesion extraordinaria", "sesion especial")):
            continue
        m = re.search(r"\((\d{2}/\d{2}/\d{4})\)\s*$", titulo)
        if not m:
            raise ValueError("reunión legislativa sin fecha reconocible en el índice")
        fecha = datetime.strptime(m[1], "%d/%m/%Y").date()
        if not date(2023, 1, 1) <= fecha <= date.today():
            continue
        if not re.fullmatch(r"\d+(-\d+)?", iid) or not reunion.isdigit():
            raise ValueError(f"reunión legislativa sin identidad válida: {titulo!r}")
        registro = {"id": iid, "fecha": fecha.isoformat(), "en_minoria": minoria,
                    "titulo": titulo, "url": url}
        if iid in registros and registros[iid] != registro:
            raise ValueError("identidad de reunión con datos contradictorios")
        registros[iid] = registro
    if not registros:
        raise ValueError("índice de Diputados sin reuniones legislativas reconocibles")
    return sorted(registros.values(), key=lambda r: (r["fecha"], r["id"]))


def _sesiones_diputados_registros() -> list[dict]:
    r = requests.get(HCDN_SESIONES_INDICE, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    # Desde nov-2026 el portal responde sin charset y requests cae en Latin-1:
    # «Sesión» llega como «SesiÃ³n» y ninguna reunión se reconoce. Es UTF-8.
    return _sesiones_desde_indice(r.content.decode("utf-8"))


def _convocantes_minoria() -> dict[str, dict]:
    """{id de reunión → entrada} del registro de convocantes (ADR-0358)."""
    registro = json.loads(QUORUM_CONVOCANTE_PATH.read_text(encoding="utf-8"))
    out = {}
    for e in registro["sesiones"]:
        if e.get("convocante") not in ("oposicion", "oficialismo") or not str(e.get("fuente") or "").strip():
            raise ValueError(f"convocante de la reunión {e.get('id')} sin valor válido o sin fuente")
        if str(e["id"]) in out:
            raise ValueError(f"reunión {e['id']} repetida en el registro de convocantes")
        out[str(e["id"])] = e
    return out


def _sesiones_para_veto(registros: list[dict], avisar: bool = False) -> tuple[list[tuple[str, bool]], int]:
    """(fecha, en_minoría) del universo de veto_quorum y cuántas caídas quedaron
    afuera por haberlas convocado la oposición (ADR-0358).

    Una sesión que la oposición pidió y no juntó quórum es una votación que el
    oficialismo ganó quedándose afuera, no un Congreso que el gobierno no puede
    reunir: sale del numerador y del denominador. Una caída que todavía no está
    en el registro cuenta como hasta ahora y, con `avisar`, pide cotejo."""
    convocantes = _convocantes_minoria()
    sesiones, excluidas = [], 0
    for r in registros:
        if r["en_minoria"]:
            e = convocantes.get(r["id"])
            if e is None:
                if avisar:
                    from cotejo_manual import registrar
                    registrar("veto_quorum", f"reunión {r['id']} del {r['fecha']}",
                              "sesión en minoría sin convocante cargado: cuenta como caída del "
                              "oficialismo hasta que se registre en "
                              "data/politica/sesiones_minoria_convocante.json", r["url"])
            elif e["convocante"] == "oposicion":
                excluidas += 1
                continue
        sesiones.append((r["fecha"], r["en_minoria"]))
    return sesiones, excluidas


def _hcdn_sesiones_legislativas() -> list[tuple[str, bool]]:
    """Compatibilidad del descargador: conserva reuniones distintas del mismo día
    y aplica la misma regla de convocante que la card (ADR-0358)."""
    return _sesiones_para_veto(_sesiones_diputados_registros())[0]


def _veto_quorum_tasa_12m(sesiones: list, referencia: date):
    """(pct, total, fracasadas) en los 12 meses calendario que terminan en el
    mes de `referencia`. None si no hubo sesiones en la ventana — sin
    denominador no hay tasa y el motor renormaliza, igual que bloqueo_sostenido.

    La ventana móvil reemplaza al período legislativo (ADR-0091): con el
    período, el denominador arrancaba en cero cada marzo y el indicador
    publicaba puntaje máximo sobre dos o tres sesiones. Con 0 de 5 —el estado
    del 19-jul-2026— la tasa real de fracaso podía llegar al 60% con 95% de
    confianza, que puntúa 10; se estaba publicando 100."""
    meses = referencia.year * 12 + (referencia.month - 1)
    desde = meses - 11
    ym_desde = f"{desde // 12}-{desde % 12 + 1:02d}"
    ym_hasta = f"{referencia.year}-{referencia.month:02d}"
    en_ventana = [f for d, f in sesiones
                 if ym_desde <= d[:7] <= ym_hasta and d <= referencia.isoformat()]
    if not en_ventana:
        return None
    total = len(en_ventana)
    fracasadas = sum(1 for f in en_ventana if f)
    return round(fracasadas / total * 100.0, 1), total, fracasadas


def fetch_veto_quorum() -> dict | None:
    """
    % de sesiones plenarias (Diputados) frustradas por falta de quórum en
    los doce meses calendario de la ventana vigente (ADR-0091).
    El inventario usa reuniones legislativas y en minoría del índice HCDN;
    las reuniones en minoría identifican las frustradas por quórum.

    Las citadas no efectuadas se excluyen: su rótulo no prueba falta de quórum.
    Las caídas que convocó la oposición tampoco cuentan (ADR-0358).

    Fuente: hcdn.gob.ar/sesiones/ (ADR-0308), con fechas y reuniones vigentes.
    El puntaje se obtiene de las bandas vigentes del motor ITCP; este
    colector devuelve la tasa y su universo, no una tensión calculada aparte.
    """
    try:
        registros = _sesiones_diputados_registros()
        sesiones, _ = _sesiones_para_veto(registros, avisar=True)
        tasa = _veto_quorum_tasa_12m(sesiones, date.today())
        # Las de la oposición que caen en la misma ventana, sólo para el texto.
        convocantes = _convocantes_minoria()
        excluidas_n = (_veto_quorum_tasa_12m(
            [(r["fecha"], True) for r in registros if r["en_minoria"]
             and convocantes.get(r["id"], {}).get("convocante") == "oposicion"],
            date.today()) or (0, 0, 0))[1]
        if tasa is None:
            raise ValueError("sin sesiones legislativas en la ventana de 12 meses")
        pct, total_n, fracasadas_n = tasa
        return {
            "valor":        pct,
            "fracasadas_n": fracasadas_n,
            "total_n":      total_n,
            "excluidas_oposicion_n": excluidas_n,
            "unidad":       "% de sesiones",
            "fuente":       "Cámara de Diputados — índice oficial de sesiones y versiones taquigráficas",
            "fecha_dato":   str(date.today()),
            "desactualizado": False,
            "ultima_reunion_registrada": registros[-1]["fecha"],
            "detalle_txt": (f"{fracasadas_n} de {total_n} reuniones legislativas registradas en "
                            f"los 12 meses calendario hasta la fecha de consulta quedaron en minoría. "
                            + ((f"No cuenta 1 sesión que pidió la oposición y no juntó quórum: "
                                if excluidas_n == 1 else
                                f"No cuentan {excluidas_n} sesiones que pidió la oposición y no juntaron quórum: ")
                               + "ahí el que gana es el oficialismo. " if excluidas_n else "")
                            + f"Última reunión: {registros[-1]['fecha']}. El mes en curso es parcial; "
                            f"se excluyen convocatorias futuras y citadas no efectuadas."),
        }

    except Exception as e:
        _warn("veto_quorum", str(e))
        return None


# ── HCDN CKAN — comisiones caídas ─────────────────────────────────────────────

HCDN_DICTAMENES_CACHE = PROJECT_DIR / "data" / "politica" / "hcdn_dictamenes_cache.json"


def _dictamenes_buscador() -> dict:
    """Proyectos con dictamen de Diputados del año actual y el anterior, de la
    caché incremental del buscador (ADR-0436)."""
    import hcdn_buscador
    hoy = date.today()
    return hcdn_buscador.dictamenes_diputados([hoy.year - 1, hoy.year], HCDN_DICTAMENES_CACHE,
                                              hoy.isoformat())


def _comisiones_caidas_buscador(cutoff: str) -> dict:
    import hcdn_buscador
    conteo = hcdn_buscador.comisiones_caidas(_dictamenes_buscador(), cutoff, date.today().isoformat())
    if conteo is None:
        raise ValueError("buscador de Diputados: sin dictámenes en la ventana de 12 meses")
    total_n, aprobados_n = conteo
    return {
        "valor":        round((total_n - aprobados_n) / total_n * 100.0, 1),
        "dictamen_n":   total_n,
        "aprobados_n":  aprobados_n,
        "caidas_n":     total_n - aprobados_n,
        "ventana_dias": 365,
        "unidad":       "% de proyectos",
        "fuente":       "hcdn.gob.ar — buscador de proyectos (dictámenes y sanciones)",
        "fecha_dato":   str(date.today()),
        "desactualizado": False,
    }


def fetch_comisiones_caidas() -> dict | None:
    """
    % proyectos con dictamen 'Orden del Día' en los últimos 12 meses que no fueron sancionados.
    Identifica proyectos con dictamen listo para el recinto (OD) pero sin SANCION en movimientos.

    Si dictámenes incluye PROYECTO_ID → join directo a movimientos.
    Si solo incluye EXPEDIENTE → map a PROYECTO_ID vía proyectos-parlamentarios.

    Fuente: datos.hcdn.gob.ar CKAN
      - dictámenes:           59595a93-5a5e-4ba6-a3db-c1044e2f949e
      - movimientos-de-proyectos: 6108ea83-3f12-423c-a136-df1ae9cb2972
      - proyectos-parlamentarios: 22b2d52c-7a0e-426b-ac0a-a3326c388ba6 (si hace falta join)

    Score: 20%→0, 40%→5, 60%+→10  (formula: (valor − 20) / 4)
    """
    try:
        year   = date.today().year
        cutoff = (date.today() - timedelta(days=365)).isoformat()[:10]

        # Dictámenes: dos pasadas para cubrir la ventana de 12 meses
        try:
            raw_cur  = _hcdn_paginate(HCDN_DICTAMENES_RID, q=str(year))
            raw_prev = _hcdn_paginate(HCDN_DICTAMENES_RID, q=str(year - 1))
        except requests.RequestException as e_ckan:
            print(f"  [WARN] comisiones_caidas: CKAN de Diputados sin respuesta ({e_ckan}); "
                  "se usa el buscador de proyectos")
            return _comisiones_caidas_buscador(cutoff)
        all_dict = raw_cur + raw_prev

        # Python-side: FECHA >= cutoff AND TIPO contiene "orden" (Orden del Día)
        od_records = [
            r for r in all_dict
            if str(r.get("FECHA", ""))[:10] >= cutoff
            and "orden" in str(r.get("TIPO", "")).lower()
        ]

        if not od_records:
            muestra = list(all_dict[0].keys()) if all_dict else []
            raise ValueError(
                f"Sin dictámenes 'Orden del Día' en ventana 12m "
                f"({len(all_dict)} registros totales, campos: {muestra})"
            )

        # dictámenes.EXPEDIENTE = HCDN project ID (same format as movimientos.PROYECTO_ID)
        od_ids: set[str] = {
            str(r["EXPEDIENTE"]).strip()
            for r in od_records if r.get("EXPEDIENTE")
        }

        if not od_ids:
            raise ValueError("Sin EXPEDIENTE válidos en dictámenes OD")

        # Sancionados en la ventana
        raw_san = _hcdn_paginate(HCDN_MOVIMIENTOS_RID, q="SANCION")
        sancionados: set[str] = {
            str(r["PROYECTO_ID"]).strip()
            for r in raw_san
            if str(r.get("FECHA", ""))[:10] >= cutoff and r.get("PROYECTO_ID")
        }

        aprobados_n = len(od_ids & sancionados)
        total_n     = len(od_ids)
        caidas_n    = total_n - aprobados_n
        pct         = round(caidas_n / total_n * 100.0, 1) if total_n else 0.0

        return {
            "valor":        pct,
            "dictamen_n":   total_n,
            "aprobados_n":  aprobados_n,
            "caidas_n":     caidas_n,
            "ventana_dias": 365,
            "unidad":       "% de proyectos",
            "fuente":       "datos.hcdn.gob.ar — dictámenes + movimientos-de-proyectos",
            "fecha_dato":   str(date.today()),
            "desactualizado": False,
        }

    except Exception as e:
        _warn("comisiones_caidas", str(e))
        return None


# ── Poder judicial — cobertura de cargos de juez (ADR-0126) ──────────────────

def _jus_csv(consulta: str) -> list[dict]:
    """Filas del primer recurso CSV del dataset que matchea `consulta`.

    La URL del CSV lleva la fecha de actualización en el nombre
    (`...-jueces-20260605.csv`) y cambia con cada publicación, así que se
    resuelve por API y NUNCA se arma a mano — mismo criterio que los informes
    de desregulación (ADR-0125).
    """
    import csv

    r = requests.get(JUS_API, params={"q": consulta, "rows": 5},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    for paquete in r.json()["result"]["results"]:
        if not paquete["title"].lower().startswith(consulta.split(" de ")[0].lower()):
            continue
        for recurso in paquete.get("resources", []):
            if recurso.get("format", "").upper() != "CSV":
                continue
            rr = requests.get(recurso["url"], headers=HTTP_HEADERS, timeout=60)
            rr.raise_for_status()
            texto = rr.content.decode("utf-8-sig", "replace")
            return list(csv.DictReader(io.StringIO(texto)))
    raise ValueError(f"sin recurso CSV para '{consulta}'")


# Renovaciones de mandatos existentes, cotejadas en los artículos 1 del BO.
# El CSV no tiene una columna que las distinga de altas. No inferir que toda
# designación cubre una vacante. Registro y límites en ADR-0297.
_JUS_RENOVACIONES = {
    (876, 2024), (875, 2024), (736, 2025), (367, 2026),
    (615, 2026), (645, 2026), (853, 2026),
}


def _jus_es_movimiento_del_universo(fila: dict, campo: str) -> bool:
    """Descarta Corte Suprema y renovaciones del conteo de tribunales inferiores.

    No resuelve por sí solo promociones, habilitaciones o remociones: esos
    movimientos requieren conciliar el stock, no sólo filtrar fechas.
    """
    texto = unicodedata.normalize(
        "NFKD", " ".join(str(fila.get(k) or "") for k in
                         ("camara", "organo_nombre", "cargo_detalle")),
    )
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    if "corte suprema" in texto:
        return False
    if campo == "fecha_desginacion":
        norma = re.search(r"(\d+)\s*/\s*(\d{4})", str(fila.get("norma_numero") or ""))
        if norma and tuple(map(int, norma.groups())) in _JUS_RENOVACIONES:
            return False
    return True


def _jus_fechas(filas: list[dict], campo: str, tipo: str = "Juez") -> list[str]:
    """Fechas ISO de los eventos de `tipo` (los registros mezclan jueces,
    fiscales y defensores; el padrón que ancla la serie es sólo de jueces)."""
    out = []
    for f in filas:
        if f.get("cargo_tipo") != tipo:
            continue
        if not _jus_es_movimiento_del_universo(f, campo):
            continue
        v = (f.get(campo) or "").strip()
        if len(v) >= 10 and v[:2] == "20":
            out.append(v[:10])
    return sorted(out)


# ── Detector de novedades de postura empresaria (ADR-0149) ──────────────────
# Vigila las dos cámaras del registro de ADR-0148 y marca los comunicados
# nuevos como pendientes de codificar. NO puntúa y NO toca el ITCP: la postura
# la asigna una persona, y hasta que no haya segunda pasada con kappa ≥ 0,70 el
# indicador no se publica. Lo que esto evita es que el registro se quede viejo
# entre tanto — sin vigilancia, 103 comunicados codificados a mano dejan de
# servir apenas la cámara publica el siguiente.
#
# Mismo patrón que ADR-0129 (privatizaciones) y ADR-0141 (fallos de la CSJN):
# automatiza la omisión, no el juicio.
APOYO_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_empresario_novedades.json"
APOYO_CODIFICACION_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_empresario_codificacion.json"

# La UIA migró en agosto de 2026 de /prensa/{id}/ a un sitio Next con slugs.
# El HTML inicial trae el listado de novedades y cada ficha trae fecha, título
# y cuerpo en el stream RSC, por lo que no hace falta ejecutar JavaScript.
UIA_NOVEDADES_URL = "https://www.uia.org.ar/uia/novedades"
AEA_PRENSA_URL = "https://www.aeanet.net/prensa.html"

_MESES_AEA = {m: i for i, m in enumerate(
    ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
     "agosto", "septiembre", "octubre", "noviembre", "diciembre"], 1)}


def _limpio(html: str) -> str:
    return unescape(re.sub(r"<[^>]+>|\s+", " ", html)).strip()


def _uia_cuerpo(html: str) -> str:
    """Extrae el rich text completo del stream RSC del sitio Next de UIA."""
    bloques = re.findall(
        r'(?:\\u003cp\b.*?\\u003c/p\\u003e)+', html, re.S | re.I)
    # Desde oct-2026 la nota puede venir partida en varios bloques (una imagen
    # o un título en el medio): quedarse con el más largo cortaba el texto a
    # la mitad. Se unen en orden, sin repetidos y sin el texto de «página no
    # encontrada» que el sitio trae en todas sus páginas.
    vistos, partes = set(), []
    for b in bloques:
        if "enlace sea incorrecto" in b or b in vistos:
            continue
        vistos.add(b)
        partes.append(b)
    if not partes:
        return ""
    cuerpo = " ".join(partes)
    cuerpo = cuerpo.replace(r"\u003c", "<").replace(r"\u003e", ">")
    return _limpio(cuerpo.replace(r'\"', '"'))


def _uia_comunicado(url: str, session: requests.Session) -> dict | None:
    """Una novedad del sitio vigente de UIA, identificada por su slug."""
    r = session.get(url, timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        return None
    fecha = re.search(
        r'<meta\s+property="article:published_time"\s+content="(20\d{2}-\d{2}-\d{2})"',
        r.text, re.I)
    titulo = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', r.text, re.I)
    if not (fecha and titulo):
        return None
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    return {"camara": "UIA", "id": slug,
            "fecha": fecha.group(1), "titulo": unescape(titulo.group(1)),
            "texto": _uia_cuerpo(r.text),
            "url": url}


def _uia_comunicados(session: requests.Session, omitidos: set[str] | None = None) -> list[dict]:
    """Novedades visibles en el listado vigente; no re-fetch las ya vistas."""
    r = session.get(UIA_NOVEDADES_URL, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    slugs = sorted(set(re.findall(r'href="/uia/novedades/([^"/?#]+)', r.text)))
    salida, omitidos = [], omitidos or set()
    for slug in slugs:
        if slug in omitidos:
            continue
        url = f"{UIA_NOVEDADES_URL}/{slug}"
        try:
            c = _uia_comunicado(url, session)
        except Exception as e:
            print(f"  [WARN] apoyo/UIA {slug}: {e}")
            continue
        if c:
            salida.append(c)
    return salida


def _aea_comunicados(session: requests.Session) -> list[dict]:
    """Comunicados de AEA. La fecha vive en un bloque `post-meta` POSTERIOR al
    título, así que se parte por ahí en vez de buscar hacia adelante."""
    r = session.get(AEA_PRENSA_URL, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    html = r.text
    if "Ã" in html:                      # el sitio declara latin-1 y sirve utf-8
        html = html.encode("latin1", "ignore").decode("utf-8", "ignore")
    salida, partes = [], re.split(r'<div class="post-meta">', html)
    for i in range(len(partes) - 1):
        titulos = re.findall(r"<h2[^>]*>(.*?)</h2>", partes[i], re.S)
        fecha = re.search(r"(\d{1,2})\s+de\s+(\w+)\s+de\s+(20\d{2})",
                          partes[i + 1][:400], re.I)
        if not (titulos and fecha):
            continue
        mes = _MESES_AEA.get(fecha.group(2).lower())
        titulo = _limpio(titulos[-1])
        if not mes or len(titulo) < 8:
            continue
        iso = f"{fecha.group(3)}-{mes:02d}-{int(fecha.group(1)):02d}"
        salida.append({"camara": "AEA", "id": _apoyo_clave_aea(iso, titulo),
                       "fecha": iso, "titulo": titulo, "url": AEA_PRENSA_URL})
    return salida


def _apoyo_clave_aea(fecha_iso: str, titulo: str) -> str:
    """AEA no numera sus comunicados y publica más de uno el mismo día, así que
    la fecha sola no identifica: la clave lleva además el título normalizado."""
    slug = re.sub(r"[^a-z0-9]+", "-",
                  unicodedata.normalize("NFKD", titulo.lower())
                  .encode("ascii", "ignore").decode()).strip("-")
    return f"{fecha_iso}-{slug[:40]}"


def _apoyo_ya_codificados() -> set[str]:
    """Claves del registro de ADR-0148, para no re-avisar lo ya clasificado."""
    try:
        d = json.loads(APOYO_CODIFICACION_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return set()
    claves = set()
    for c in d.get("casos", []):
        cam = c.get("camara", "AEA")
        if cam == "UIA":
            claves.add(f"UIA|{c.get('id')}")
        else:
            claves.add(f"AEA|{_apoyo_clave_aea(c['fecha'], c.get('titulo', ''))}")
    return claves


def _apoyo_firmas_codificadas() -> set[tuple[str, str]]:
    """Fecha+título evita reavisar notas migradas cuyo id viejo desapareció."""
    try:
        casos = json.loads(APOYO_CODIFICACION_PATH.read_text(
            encoding="utf-8-sig")).get("casos", [])
    except (OSError, json.JSONDecodeError):
        return set()
    return {(c.get("fecha", ""), _apoyo_clave_aea("", c.get("titulo", "")))
            for c in casos}


APOYO_DESDE = "2023-12"        # arranque del período (asunción Milei)

# Cámaras que ENTRAN al cálculo (ADR-0334). AEA sale del perímetro: dejó de
# publicar el 31-mar-2026 y el rótulo no puede prometer dos cámaras midiendo una.
# Sus 46 comunicados codificados NO se borran —siguen en el registro y la guarda
# de ADR-0332 la sigue vigilando—, así que reponerla es volver a nombrarla acá.
APOYO_CAMARAS_PERIMETRO = ("UIA",)

# Mínimo de comunicados computables en la ventana móvil para publicar el saldo
# (ADR-0335). El saldo es (apoyos − críticas) / (apoyos + críticas): con dos
# observaciones sólo puede valer −1, 0 o +1, así que su precisión aparente —tres
# decimales— no existe. Nació con el recorte de ADR-0334: con las dos cámaras
# había un mes frágil de 34 y con una sola quedaban nueve de treinta, los tres
# primeros en −1,0 sobre dos comunicados.
APOYO_MIN_OBSERVACIONES = 3
def apoyo_empresario_serie() -> list:
    """Saldo de postura empresaria hacia el Ejecutivo nacional, ventana móvil
    de 12 meses: (apoyos − críticas) / (apoyos + críticas).

    Es la ÚNICA implementación del cálculo: `fetch_apoyo_empresario` devuelve el
    último punto de esta misma lista, así que card y serie no pueden divergir
    (misma disciplina que `brecha_obra_publica_serie`; escribir la cuenta dos
    veces causó ADR-0086 y ADR-0087).

    Sólo cuentan los comunicados con destinatario `ejecutivo_nacional` y postura
    `apoyo` o `critica`: un neutro no toma posición y un dudoso no se pudo
    determinar, así que ninguno de los dos entra (reglas v2, ADR-0150). Un mes
    sin comunicados computables NO se rellena con cero — cero significa
    equilibrio entre apoyo y crítica, que es una afirmación distinta de «no se
    pronunció» — así que ese mes simplemente no tiene punto.

    **Corpus cerrado (ADR-0310).** La serie llega sólo hasta el último mes con
    el inventario completo: si hay un comunicado detectado sin codificar, el
    mes de ese comunicado y los siguientes no se calculan hasta codificarlo.
    Así el saldo nunca vuelve a medir «qué se alcanzó a clasificar», que fue lo
    que lo sacó del ITCP (ADR-0246); el dato queda viejo a la vista y el
    rezago máximo del índice lo marca.

    **Industria = UIA + AFAC (ADR-0391).** Desde el 27-oct-2026 la industria
    promedia por cámara, como el campo (ADR-0384): la UIA aporta su saldo de su
    registro y AFAC el suyo de `apoyo_industria_codificacion.json`, cada una con
    su propio mínimo; si una no llega ese mes, cuenta la que llega. Los
    pendientes de cualquiera de los dos inventarios cortan la serie.

    [[YYYY-MM-01, saldo]] ascendente, saldo en [−1, +1].
    """
    return _apoyo_saldo_serie((APOYO_CODIFICACION_PATH, APOYO_INDUSTRIA_CODIFICACION_PATH),
                              APOYO_CAMARAS_PERIMETRO + APOYO_INDUSTRIA_CAMARAS,
                              (APOYO_NOVEDADES_PATH, APOYO_INDUSTRIA_NOVEDADES_PATH),
                              "apoyo_empresario", por_camara=True)


def _apoyo_computable(c: dict) -> bool:
    """Un caso entra al saldo si habla al Ejecutivo nacional, apoya o critica y
    no es la crónica de un acto ya contado por su declaración (`duplica_a`,
    ADR-0391). Los pendientes de adjudicación tienen postura null y no entran."""
    return (c.get("destinatario") == "ejecutivo_nacional"
            and c.get("postura") in ("apoyo", "critica")
            and not c.get("duplica_a"))


def _apoyo_casos(codificacion) -> list:
    """Casos de uno o varios registros (un Path o una tupla de Paths)."""
    rutas = (codificacion,) if isinstance(codificacion, Path) else tuple(codificacion)
    casos = []
    for r in rutas:
        casos += json.loads(r.read_text(encoding="utf-8-sig"))["casos"]
    return casos


def _apoyo_saldo_serie(codificacion, camaras: tuple, novedades,
                       nombre: str, cobertura_desde: str | None = None,
                       por_camara: bool = False) -> list:
    """El cálculo del saldo, común a todos los sectores (ADR-0380): mismo
    registro, mismas reglas, misma ventana, mismo mínimo y mismo corpus cerrado.
    Lo único que cambia entre `apoyo_empresario` y `apoyo_comercio` es qué
    cámaras entran, de qué archivo salen y qué inventario de pendientes corta
    la serie.

    `por_camara=True` (campo, ADR-0384): el saldo es el promedio simple de los
    saldos de cada cámara que tenga el mínimo de comunicados en la ventana, y
    no el saldo de todas las notas juntas.

    `codificacion` y `novedades` pueden ser un Path o una tupla (la industria
    lee la UIA y AFAC de dos registros, ADR-0391): el tope es el más bajo de los
    inventarios."""
    comp = [(c["fecha"], c["postura"], c["camara"]) for c in _apoyo_casos(codificacion)
            if c["camara"] in camaras and _apoyo_computable(c)]
    if not comp:
        raise ValueError(f"{nombre}: el registro no tiene casos computables")

    y, m = map(int, APOYO_DESDE.split("-"))
    hoy = date.today()
    novs = (novedades,) if isinstance(novedades, Path) or novedades is None else tuple(novedades)
    tope = min(_apoyo_tope(hoy, n) for n in novs)
    out = []
    while (y, m) <= tope:
        # Doce meses calendario: del mes siguiente al de hace un año al mes
        # de referencia (antes tomaba trece: de oct-2025 a oct-2026; Codex,
        # 27-oct-2026).
        ini = _apoyo_inicio_ventana(f"{y:04d}-{m:02d}")
        fin = f"{y:04d}-{m:02d}-31"
        # Un mes cuya ventana empieza antes de que exista el archivo de alguna
        # cámara del perímetro no se calcula: mediría lo que el sitio conserva
        # y no lo que la cámara dijo (ADR-0384).
        if cobertura_desde and ini < cobertura_desde:
            m += 1
            if m == 13:
                y, m = y + 1, 1
            continue
        if por_camara:
            saldos = _apoyo_saldos_por_camara(comp, ini, fin)
            if saldos:
                out.append([f"{y:04d}-{m:02d}-01",
                            round(sum(s_ for _, _, s_ in saldos.values()) / len(saldos), 3)])
        else:
            v = [p for f, p, _ in comp if ini <= f <= fin]
            a, c = v.count("apoyo"), v.count("critica")
            if a + c >= APOYO_MIN_OBSERVACIONES:
                out.append([f"{y:04d}-{m:02d}-01", round((a - c) / (a + c), 3)])
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def _apoyo_saldos_por_camara(comp: list, ini: str, fin: str) -> dict:
    """{cámara: (apoyos, críticas, saldo)} de las cámaras con el mínimo de
    comunicados computables en la ventana. `comp` = [(fecha, postura, cámara)].
    Una cámara que no llega al mínimo ese mes no promedia (ADR-0384)."""
    out = {}
    for cam in sorted({k for _, _, k in comp}):
        v = [p for f, p, k in comp if k == cam and ini <= f <= fin]
        a, c = v.count("apoyo"), v.count("critica")
        if a + c >= APOYO_MIN_OBSERVACIONES:
            out[cam] = (a, c, (a - c) / (a + c))
    return out


def _valor_un_anio_antes(serie: list, fecha: str):
    """El punto del MISMO mes del año anterior, o None si la serie no lo tiene.
    `serie[-13]` contaba observaciones, no meses: con huecos comparaba contra
    otro mes (Codex, 27-oct-2026)."""
    objetivo = f"{int(fecha[:4]) - 1:04d}{fecha[4:7]}"
    for f, v in serie:
        if str(f)[:7] == objetivo:
            return v
    return None


def _apoyo_inicio_ventana(ym: str) -> str:
    """Primer día de la ventana de 12 meses calendario que termina en `ym`."""
    y, m = int(ym[:4]), int(ym[5:7])
    # oct-2026 → 2025-11-01; dic-2026 → 2026-01-01
    return f"{y - 1:04d}-{m + 1:02d}-01" if m < 12 else f"{y:04d}-01-01"


def _apoyo_tope(hoy: date, novedades: Path | None = None) -> tuple[int, int]:
    """Último (año, mes) con el inventario completo y comprobado (ADR-0310).

    Tres cosas lo bajan del mes en curso, y ninguna se puede ignorar sin que el
    saldo vuelva a calcularse sobre un corpus que no se sabe completo:
      · un comunicado pendiente → corta en el mes anterior al más viejo;
      · un pendiente con fecha inválida o faltante → no se sabe dónde cae, así
        que corta en el mes anterior al actual;
      · el inventario no se comprobó este mes (las dos cámaras no respondieron
        en la misma corrida desde entonces) → corta en el mes de la última
        comprobación. Si nunca se registró una, no corta: es el estado previo a
        ADR-0310 y lo fija la primera corrida del detector.
    """
    def anterior(y, m):
        return (y, m - 1) if m > 1 else (y - 1, 12)

    tope = (hoy.year, hoy.month)
    try:
        store = json.loads((novedades or APOYO_NOVEDADES_PATH).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return tope
    for p in store.get("pendientes", {}).values():
        try:
            f = date.fromisoformat(str(p.get("fecha", ""))[:10])
            corte = anterior(f.year, f.month)
        except ValueError:
            corte = anterior(hoy.year, hoy.month)
        tope = min(tope, corte)
    verificado = (store.get("_meta") or {}).get("inventario_verificado")
    if verificado:
        try:
            v = date.fromisoformat(str(verificado)[:10])
            tope = min(tope, (v.year, v.month))
        except ValueError:
            tope = min(tope, anterior(hoy.year, hoy.month))
    return tope


def avisar_apoyo_pendientes(pendientes: dict) -> None:
    """Cada comunicado sin codificar va a #monitor-alertas como cotejo manual.

    Mientras haya uno, la serie se corta (ADR-0310): sin aviso, el indicador se
    quedaría viejo en silencio hasta que el rezago lo marque."""
    from cotejo_manual import registrar
    for clave, p in sorted(pendientes.items()):
        registrar("apoyo_empresario", clave,
                  "Comunicado sin codificar: la serie se corta en el mes anterior hasta codificarlo "
                  "con el manual v2 y doble codificación ciega (data/politica/apoyo_empresario_codificacion.json).",
                  p.get("url") or APOYO_NOVEDADES_PATH.name)


def _apoyo_pendientes(novedades: Path | None = None) -> int:
    """Cuántos comunicados detectados esperan codificación humana (ADR-0149).

    Este indicador es el único del cinturón cuyo dato lo actualiza una PERSONA,
    no el cron: si nadie codifica, la serie se congela sin que falle nada. Por
    eso el número va a la card, a la vista."""
    try:
        store = json.loads((novedades or APOYO_NOVEDADES_PATH).read_text(encoding="utf-8-sig"))
        return len(store.get("pendientes", {}))
    except (OSError, json.JSONDecodeError):
        return 0


def fetch_apoyo_empresario() -> dict | None:
    """
    Postura pública de la industria (UIA y AFAC; AEA quedó fuera del cálculo,
    ADR-0334) hacia el Ejecutivo nacional, saldo en ventana móvil de 12 meses
    (ADR-0150), promediado por cámara desde ADR-0391.

    Más negativo = las cámaras de la industria critican más de lo que apoyan =
    mayor tensión con el sector privado organizado.

    Fuente: comunicados institucionales fechados de uia.org.ar/uia/novedades y
    afac.org.ar (y los de aeanet.net/prensa.html, codificados y fuera del cálculo), codificados con el protocolo de ADR-0131 — dos
    codificadores ciegos entre sí, desacuerdos adjudicados por el autor del
    manual; el kappa de cada tanda está en `apoyo_empresario_codificacion.json`.
    Suspendido por ADR-0246 y repuesto por ADR-0310.

    Dimensión: sector privado (ADR-0088).
    """
    try:
        serie = apoyo_empresario_serie()
        fecha, valor = serie[-1]
        anterior = _valor_un_anio_antes(serie, fecha)
        ini, fin = _apoyo_inicio_ventana(fecha[:7]), f"{fecha[:7]}-31"
        # La misma ventana que el punto de la serie, con su límite superior: si
        # la serie está cortada, contar lo codificado después descompondría un
        # saldo que no es el publicado.
        # MISMO perímetro que `apoyo_empresario_serie`: contar acá los comunicados
        # de una cámara que no entra al saldo publicaba «10 en la ventana» debajo
        # de un saldo calculado sobre 9 (ADR-0334).
        comp = [c for c in _apoyo_casos((APOYO_CODIFICACION_PATH, APOYO_INDUSTRIA_CODIFICACION_PATH))
                if c["camara"] in APOYO_CAMARAS_PERIMETRO + APOYO_INDUSTRIA_CAMARAS
                and _apoyo_computable(c) and ini <= c["fecha"] <= fin]
        saldos = _apoyo_saldos_por_camara([(c["fecha"], c["postura"], c["camara"]) for c in comp], ini, fin)
        # Sólo cuentan las cámaras que promedian (ADR-0391): las demás no llegaron al mínimo.
        comp = [c for c in comp if c["camara"] in saldos]
        apoyos = sum(1 for c in comp if c["postura"] == "apoyo")
        pend = _apoyo_pendientes() + _apoyo_pendientes(APOYO_INDUSTRIA_NOVEDADES_PATH)
        nombres = {"UIA": "la UIA", "AFAC": "AFAC", "AEA": "AEA"}
        por_cam_txt = "; ".join(
            f"{nombres.get(k, k)} {str(round(v[2], 3)).replace('-', '−').replace('.', ',')} "
            f"({v[0]} de apoyo, {v[1]} de crítica)" for k, v in saldos.items())
        return {
            "valor":          valor,
            "unidad":         "saldo de postura (−1 a +1, 12m móviles)",
            # Sin número de ADR: este string se publica (G6).
            "fuente":         "Comunicados de la Unión Industrial Argentina (UIA) y la Asociación de Fábricas Argentinas de Componentes (AFAC) — codificación CIGOB",
            "fecha_dato":     fecha,
            # Cortada por el inventario (ADR-0310), la card es un dato congelado
            # y se declara así; al día llega al mes en curso.
            "desactualizado": fecha[:7] < date.today().isoformat()[:7],
            "variacion_12m":  None if anterior is None else round(valor - anterior, 3),
            "comunicados_ventana": len(comp),
            "apoyos_ventana":      apoyos,
            "criticas_ventana":    len(comp) - apoyos,
            "pendientes_de_codificar": pend,
            "saldos_por_camara": {k: round(v[2], 3) for k, v in saldos.items()},
            "detalle_txt": (
                f"En los últimos doce meses las cámaras de la industria se pronunciaron {len(comp)} veces "
                f"sobre medidas del Gobierno nacional: {apoyos} de apoyo y "
                f"{len(comp) - apoyos} de crítica. El saldo es el promedio simple de los "
                f"saldos de cada cámara ({por_cam_txt}): "
                # signo menos tipográfico, como en la unidad y en las anclas
                f"{str(valor).replace('-', '−').replace('.', ',')} en una escala de "
                f"−1 (todo crítica) a +1 (todo apoyo)."
                + (f" Hay {pend} comunicado{'s' if pend != 1 else ''} detectado"
                   f"{'s' if pend != 1 else ''} sin codificar." if pend else "")),
        }
    except Exception as e:
        _warn("apoyo_empresario", str(e))
        return None


# ── Postura pública del comercio (ADR-0380) ─────────────────────────────────
# Segundo sector de la dimensión de sector privado, a partes iguales con la
# industria (UIA). Mismo protocolo que ADR-0131/0150 —mismas reglas, mismos dos
# ejes, mismo saldo de 12 meses, mismo mínimo de tres comunicados y mismo corpus
# cerrado—; lo único propio es el registro (otro archivo, para no tocar el de
# la UIA y AEA) y el detector, que vigila las cámaras del perímetro.
#
# Perímetro (ADR-0380): sólo la CAC. El criterio de entrada de Luis (reunión del
# 26-oct-2026) es un mínimo de 4 comunicados con postura sobre el Gobierno
# nacional en 12 meses, y en la ventana de la card al 27-oct-2026 (oct-2025 a
# oct-2026) lo cumple la CAC (4) pero no CAME (2: calló frente al Ejecutivo en
# 2026, tras 24 en 2024-2025). CAME
# queda CODIFICADA en el registro —como AEA en el de la industria, ADR-0334— y
# volver a nombrarla acá la repone en el cálculo y en el detector.
APOYO_CAMARAS_CODIFICACION_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_camaras_codificacion.json"
APOYO_CAMARAS_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_camaras_novedades.json"
APOYO_COMERCIO_CAMARAS = ("CAC",)

CAC_COMUNICADOS_URL = "https://www.cac.com.ar/categoria/comunicados-de-prensa"
CAME_COMUNICADOS_URL = "https://www.redcame.org.ar/prensa/comunicados/"
APOYO_COMERCIO_DESDE = "2023-12-10"      # asunción de Milei: primer día del período

# Informes estadísticos periódicos propios de cada cámara (consumo, venta ilegal,
# locales, comercio con Brasil, ventas minoristas pyme, producción industrial
# pyme, brecha de precios, impacto de fines de semana largos, firma de
# paritarias). Son la salida de un tablero, no una toma de posición: se archivan
# sin codificar y se cuentan en el relevamiento. La regla se escribió antes de
# codificar (ADR-0380) y se aplica por título.
APOYO_COMERCIO_ESTADISTICO = re.compile(
    r"ventas minoristas|producci[oó]n industrial pyme|brecha de precios|"
    r"las ventas (por|del|descend)|impacto econ[oó]mico|turistas|viajeros|"
    r"fin de semana|feriado|vacaciones|temporada|paritaria|consumo|venta ilegal|"
    r"locales|comercio (bilateral|con brasil|entre argentina)|"
    r"exportaciones (a|hacia|argentinas|de las)|intercambio|desocupaci[oó]n|"
    r"con brasil|reyes magos|mundial|d[ií]a del|industria pyme|"
    r"precios de los agroalimentos|navidad", re.I)

_MESES_CAC = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
              "junio": 6, "julio": 7, "agosto": 8, "agostos": 8,   # el sitio escribe «agostos» en un título
              "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}


def _texto_limpio_html(fragmento: str) -> str:
    fragmento = re.sub(r"<(script|style).*?</\1>", " ", fragmento, flags=re.S)
    fragmento = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", fragmento)
    t = unescape(re.sub(r"<[^>]+>", " ", fragmento))
    t = re.sub(r"[ \t\r\f\v ]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def _cac_listado(session: requests.Session, paginas: int = 2) -> list[dict]:
    """Tarjetas (slug, fecha) del listado «Comunicados de prensa» de la CAC.
    Webflow nombra el parámetro de paginación con un hash que puede cambiar: se
    lo lee del propio enlace «siguiente» en vez de fijarlo."""
    salida, url = [], CAC_COMUNICADOS_URL
    for _ in range(paginas):
        r = session.get(url, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        r.encoding = "utf-8"
        # En la tarjeta la fecha va ANTES del enlace. Hasta el 28-dic-2026 se
        # tomaba la que venía después, que es la de la tarjeta siguiente.
        for d, href in re.findall(
                r'class="[^"]*fecha[^"]*">[^<\d]*(\d{1,2} de [a-z]+ de \d{4})'
                r'(?:(?!class="[^"]*fecha).)*?href="(/noticias/[^"]+)"', r.text, re.S):
            m = re.match(r"(\d{1,2}) de (\w+) de (\d{4})", d)
            mes = _MESES_CAC.get(m.group(2).lower()) if m else None
            if mes:
                salida.append({"slug": href.rsplit("/", 1)[-1],
                               "fecha": f"{m.group(3)}-{mes:02d}-{int(m.group(1)):02d}",
                               "url": "https://www.cac.com.ar" + href})
        sig = re.search(r'href="(\?[0-9a-f]+_page=2)"', r.text)
        if not sig:
            break
        url = f"{CAC_COMUNICADOS_URL}{sig.group(1)}"
    return list({c["slug"]: c for c in salida}.values())


def _cac_comunicado(c: dict, session: requests.Session) -> dict | None:
    r = session.get(c["url"], timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        return None
    r.encoding = "utf-8"
    ti = re.search(r'class="noticia-title[^"]*">(.*?)</(?:div|h\d)>', r.text, re.S)
    co = re.search(r'class="noticia-copete-rich[^"]*">(.*?)</div>', r.text, re.S)
    bo = (re.search(r'class="noticia-contenido w-richtext">(.*?)</div>\s*(?:<div class="rich-relacionadas|<div class="noticia-)', r.text, re.S)
          or re.search(r'class="noticia-contenido w-richtext">(.*?)</div>', r.text, re.S))
    if not (ti and bo):
        return None
    texto = ((_texto_limpio_html(co.group(1)) + "\n") if co else "") + _texto_limpio_html(bo.group(1))
    return {"camara": "CAC", "id": c["slug"], "fecha": c["fecha"],
            "titulo": _texto_limpio_html(ti.group(1)), "texto": texto, "url": c["url"]}


def _came_listado(session: requests.Session, paginas: int = 2) -> list[dict]:
    """Comunicados de prensa de CAME: id numérico, título y fecha de cada tarjeta.

    Se lee la tarjeta entera (enlace + título + fecha) y no por separado: la
    página trae además enlaces a «últimas noticias» en la barra lateral, y
    emparejar enlaces con títulos por posición le ponía a un título el cuerpo de
    otra nota (se vio en la primera codificación, ADR-0380)."""
    salida = []
    for p in range(1, paginas + 1):
        r = session.get(CAME_COMUNICADOS_URL + (f"p{p}/" if p > 1 else ""), timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        html = r.content.decode("latin-1", "replace")
        for href, titulo, fecha in re.findall(
                r'<a href="(/prensa/\d+/[^"]+)">(?:(?!<a href=).)*?<h2[^>]*>(.*?)</h2>\s*<em class="date[^>]*>(.*?)</em>',
                html, re.S):
            m = re.match(r"(\d{1,2}) de (\w+) (\d{4})", unescape(fecha).strip())
            mes = _MESES_CAC.get(m.group(2).lower()) if m else None
            if not mes:
                continue
            salida.append({"id": href.split("/")[2], "titulo": _texto_limpio_html(titulo),
                           "fecha": f"{m.group(3)}-{mes:02d}-{int(m.group(1)):02d}",
                           "url": "https://www.redcame.org.ar" + href})
    return list({c["id"]: c for c in salida}.values())


def _came_comunicado(c: dict, session: requests.Session) -> dict | None:
    r = session.get(c["url"], timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        return None
    html = r.content.decode("latin-1", "replace")
    m = (re.search(r'<div class="nota-completa[^"]*">(.*?)<div class="mod-ultimas-noticias', html, re.S)
         or re.search(r'<div class="nota-completa[^"]*">(.*)', html, re.S))
    if not m:
        return None
    texto = _texto_limpio_html(m.group(1))
    # La nota abre con un encabezado repetido (volanta, título, fecha, «Compartir»)
    # cerrado por un comentario HTML que el sitio deja visible; se descarta.
    corte = texto.find("-->", 0, 400)
    if corte != -1 and "Compartir" in texto[:corte]:
        texto = texto[corte + 3:].strip()
    return {"camara": "CAME", "id": c["id"], "fecha": c["fecha"], "titulo": c["titulo"],
            "texto": texto, "url": c["url"]}


def detectar_novedades_comercio() -> dict:
    """Comunicados nuevos de las cámaras del perímetro del comercio, pendientes
    de codificar (ADR-0380).

    Mismo contrato que `detectar_novedades_empresarias` (ADR-0149/0310): detecta,
    no clasifica; los pendientes cortan la serie de `apoyo_comercio` en el mes
    anterior al más viejo; y `inventario_verificado` sólo avanza en una corrida
    en la que respondieron todas las cámaras del perímetro. Los informes estadísticos periódicos
    (`APOYO_COMERCIO_ESTADISTICO`) se anotan como revisados y no se descargan.
    """
    try:
        store = json.loads(APOYO_CAMARAS_NOVEDADES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        store = {}
    revisadas = store.setdefault("revisadas", {})
    pendientes = store.setdefault("pendientes", {})
    try:
        casos = json.loads(APOYO_CAMARAS_CODIFICACION_PATH.read_text(encoding="utf-8-sig")).get("casos", [])
    except (OSError, json.JSONDecodeError):
        casos = []
    for c in casos:
        revisadas.setdefault(f"{c['camara']}|{c['id']}", {"origen": "codificacion ADR-0380"})
    try:
        archivados = json.loads(APOYO_CAMARAS_CODIFICACION_PATH.read_text(
            encoding="utf-8-sig")).get("archivados_estadisticos", [])
    except (OSError, json.JSONDecodeError):
        archivados = []
    for c in archivados:
        revisadas.setdefault(f"{c['camara']}|{c['id']}",
                             {"origen": "informe estadístico periódico, no se codifica (ADR-0380)"})

    session = requests.Session()
    session.headers.update(HTTP_HEADERS)
    nuevas = vistos = respondieron = 0

    def anotar(c: dict, bajar) -> None:
        nonlocal nuevas, vistos
        vistos += 1
        clave = f"{c['camara']}|{c['id']}"
        if clave in revisadas or c["fecha"] < APOYO_COMERCIO_DESDE:
            return
        if APOYO_COMERCIO_ESTADISTICO.search(c.get("titulo", "")):
            revisadas[clave] = {"fecha": c["fecha"], "titulo": c.get("titulo", "")[:160],
                                "origen": "informe estadístico periódico, no se codifica (ADR-0380)"}
            return
        completo = bajar(c)
        if not completo:
            raise RuntimeError(f"no se pudo leer {c['url']}")
        revisadas[clave] = {"fecha": completo["fecha"], "titulo": completo["titulo"][:160]}
        pendientes[clave] = {**completo, "postura": None, "destinatario": None,
                             "nota": "sin codificar — ver apoyo_empresario_reglas.json"}
        nuevas += 1

    if "CAC" in APOYO_COMERCIO_CAMARAS:
        try:
            for c in _cac_listado(session):
                if f"CAC|{c['slug']}" in revisadas:
                    continue
                # el título real sólo se conoce al bajar la nota; el listado trae el slug
                c["id"], c["camara"] = c["slug"], "CAC"
                c["titulo"] = c["slug"].replace("-", " ")
                anotar(c, lambda x: _cac_comunicado(x, session))
            respondieron += 1
        except Exception as e:
            print(f"  [WARN] apoyo/CAC: {e}")

    if "CAME" in APOYO_COMERCIO_CAMARAS:
        try:
            for c in _came_listado(session):
                c["camara"] = "CAME"
                anotar(c, lambda x: _came_comunicado(x, session))
            respondieron += 1
        except Exception as e:
            print(f"  [WARN] apoyo/CAME: {e}")

    verificado = (store.get("_meta") or {}).get("inventario_verificado")
    if respondieron == len(APOYO_COMERCIO_CAMARAS):
        verificado = date.today().isoformat()
    store["_meta"] = {
        "descripcion": ("Comunicados nuevos de las cámaras del perímetro del comercio "
                        "(hoy la CAC) pendientes de codificar (ADR-0380). Detección automática; la postura y el destinatario "
                        "los asigna una persona con las reglas de "
                        "apoyo_empresario_reglas.json. Los pendientes cortan la serie de "
                        "apoyo_comercio en el mes anterior al más viejo, e "
                        "`inventario_verificado` es la última corrida en la que "
                        "respondieron todas las cámaras del perímetro. Sacar de 'pendientes' lo ya codificado."),
        "fuentes": {c: {"CAC": CAC_COMUNICADOS_URL, "CAME": CAME_COMUNICADOS_URL}[c]
                    for c in APOYO_COMERCIO_CAMARAS},
        "ultima_corrida": date.today().isoformat(),
        "inventario_verificado": verificado,
        "comunicados_vistos": vistos,
        "nuevos_en_la_corrida": nuevas,
    }
    APOYO_CAMARAS_NOVEDADES_PATH.parent.mkdir(parents=True, exist_ok=True)
    APOYO_CAMARAS_NOVEDADES_PATH.write_text(
        json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return store


def avisar_apoyo_comercio_pendientes(pendientes: dict) -> None:
    """Cada comunicado de CAC/CAME sin codificar va a #monitor-alertas como cotejo
    manual: mientras haya uno, la serie de `apoyo_comercio` se corta."""
    from cotejo_manual import registrar
    for clave, p in sorted(pendientes.items()):
        registrar("apoyo_comercio", clave,
                  "Comunicado sin codificar: la serie se corta en el mes anterior hasta codificarlo "
                  "con el manual v2 y doble codificación ciega (data/politica/apoyo_camaras_codificacion.json).",
                  p.get("url") or APOYO_CAMARAS_NOVEDADES_PATH.name)


def apoyo_comercio_serie() -> list:
    """Saldo de postura del comercio (CAC) hacia el Ejecutivo nacional,
    12 meses móviles. Misma cuenta que `apoyo_empresario_serie`: ver
    `_apoyo_saldo_serie`. [[YYYY-MM-01, saldo]] ascendente, saldo en [−1, +1]."""
    return _apoyo_saldo_serie(APOYO_CAMARAS_CODIFICACION_PATH, APOYO_COMERCIO_CAMARAS,
                              APOYO_CAMARAS_NOVEDADES_PATH, "apoyo_comercio")


def fetch_apoyo_comercio() -> dict | None:
    """
    Postura pública de la Cámara Argentina de Comercio y Servicios (CAC) hacia el
    Ejecutivo nacional, saldo en ventana móvil de 12 meses (ADR-0380).

    Más negativo = la cámara del comercio critica más de lo que apoya.
    Fuente: comunicados de prensa de cac.com.ar, codificados con
    el protocolo de ADR-0131 (dos codificadores ciegos entre sí, desacuerdos
    adjudicados por el autor del manual).

    Dimensión: sector privado (ADR-0088).
    """
    try:
        serie = apoyo_comercio_serie()
        fecha, valor = serie[-1]
        anterior = _valor_un_anio_antes(serie, fecha)
        d = json.loads(APOYO_CAMARAS_CODIFICACION_PATH.read_text(encoding="utf-8-sig"))
        # MISMO perímetro y MISMA ventana que el punto de la serie (ADR-0334).
        comp = [c for c in d["casos"]
                if c["camara"] in APOYO_COMERCIO_CAMARAS
                and _apoyo_computable(c)
                and _apoyo_inicio_ventana(fecha[:7]) <= c["fecha"] <= f"{fecha[:7]}-31"]
        apoyos = sum(1 for c in comp if c["postura"] == "apoyo")
        try:
            pend = len(json.loads(APOYO_CAMARAS_NOVEDADES_PATH.read_text(
                encoding="utf-8-sig")).get("pendientes", {}))
        except (OSError, json.JSONDecodeError):
            pend = 0
        return {
            "valor":          valor,
            "unidad":         "saldo de postura (−1 a +1, 12m móviles)",
            # Sin número de ADR: este string se publica (G6).
            "fuente":         "Comunicados de la Cámara Argentina de Comercio y Servicios (CAC) — codificación CIGOB",
            "fecha_dato":     fecha,
            "desactualizado": fecha[:7] < date.today().isoformat()[:7],
            "variacion_12m":  None if anterior is None else round(valor - anterior, 3),
            "comunicados_ventana": len(comp),
            "apoyos_ventana":      apoyos,
            "criticas_ventana":    len(comp) - apoyos,
            "pendientes_de_codificar": pend,
            "detalle_txt": (
                f"En los últimos doce meses la Cámara Argentina de Comercio y Servicios "
                f"se pronunció {len(comp)} veces sobre medidas del Gobierno nacional: "
                f"{apoyos} de apoyo y {len(comp) - apoyos} de crítica. Saldo "
                f"{str(valor).replace('-', '−').replace('.', ',')} en una escala de "
                f"−1 (todo crítica) a +1 (todo apoyo)."
                + (f" Hay {pend} comunicado{'s' if pend != 1 else ''} detectado"
                   f"{'s' if pend != 1 else ''} sin codificar." if pend else "")),
        }
    except Exception as e:
        _warn("apoyo_comercio", str(e))
        return None


# ── Postura pública del campo (ADR-0384) ────────────────────────────────────
# Tercer sector de la dimensión de sector privado, junto a la industria (UIA) y
# el comercio (CAC). Mismo protocolo que ADR-0131/0150/0380 —mismas reglas,
# mismos dos ejes, mismo saldo de 12 meses, mismo mínimo de tres comunicados y
# mismo corpus cerrado—; lo propio es el registro (otro archivo, para no tocar
# el de otro sector) y el detector, que vigila las cámaras del perímetro.
#
# Las tres cámaras del campo con sección de prensa se relevaron y clasificaron
# completas (Coninagro, SRA, CRA; la FAA no tiene sección de prensa). Cuáles
# ENTRAN al cálculo lo fija `APOYO_CAMPO_CAMARAS` con el criterio de entrada de
# Luis (reunión del 26-oct-2026): mínimo de 4 comunicados con postura dirigidos
# al Ejecutivo nacional en la ventana de 12 meses calendario. Las que no lo
# cumplen quedan CODIFICADAS en el registro, como CAME en el comercio
# (ADR-0380): nombrarlas de nuevo acá las repone en el cálculo y en el detector.
#
# Diferencia con la industria y el comercio: el saldo NO es el de todas las
# notas juntas sino el PROMEDIO SIMPLE de los saldos de cada cámara con el
# mínimo de comunicados en la ventana (propuesta de Luis, 27-oct-2026). Con las
# notas juntas la CRA, que publica mucho más, dominaba el resultado.
APOYO_CAMPO_CODIFICACION_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_campo_codificacion.json"
APOYO_CAMPO_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_campo_novedades.json"
APOYO_CAMPO_DESACUERDOS_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_campo_desacuerdos.json"
APOYO_CAMPO_CAMARAS = ("CONINAGRO", "SRA", "CRA")

CONINAGRO_POSTS_URL = "https://www.coninagro.org.ar/wp-json/wp/v2/posts"
SRA_COMUNICACION_URL = "https://www.sra.ar/comunicacion/"
CRA_PRENSA_URL = "https://www.cra.org.ar/prensa/"
LECTOR_EXTERNO_URL = "https://api.keenable.ai/v1/fetch/public"
APOYO_CAMPO_DESDE = "2023-12-10"      # asunción de Milei: primer día del período
# Desde cuándo conserva archivo el sitio de cada cámara, si es después del
# período: el sitio de la SRA empieza el 21-ene-2025 (el anterior,
# ruralarg.org.ar, no responde). La serie sólo arranca en el primer mes cuya
# ventana de 12 meses cae entera dentro del archivo de TODAS las del perímetro.
APOYO_CAMPO_ARCHIVO_DESDE = {"SRA": "2025-01-21"}

# Informes estadísticos periódicos de Coninagro (semáforo de economías
# regionales, relaciones insumo-producto, «Del sueldo al plato», pulso del agro,
# datos de inflación, comercialización de granos, financiamiento productivo,
# poder de compra, galerías de fotos…): la salida de un tablero propio, no una
# toma de posición. Se archivan sin codificar. La regla se escribió antes de
# codificar (ADR-0384) y se aplica por título.
APOYO_CAMPO_ESTADISTICO = re.compile(
    r"sem[aá]foro|informe t[eé]cnico|insumo.{0,4}producto|relaciones? insumo|del sueldo al plato|"
    r"pulso del agro|(datos|an[aá]lisis)( de| de los)? inflaci[oó]n|comercializaci[oó]n de granos|"
    r"financiamiento productivo|(reporte de )?producci[oó]n agropecuaria|poder (de compra|adquisitivo)|"
    r"relaci[oó]n entre precios|cr[eé]dito al sector|indicadores de actividad|costo de invertir|"
    r"an[aá]lisis importaci[oó]n|impacto de los precios|as[ií] est[aá]n las econom[ií]as regionales|"
    r"econom[ií]as regionales seg[uú]n|galer[ií]a de fotos|precio de la leche|tarifa de referencia|"
    r"informe campa[nñ]a|precio de los alimentos|inflaci[oó]n: ", re.I)
# Páginas técnicas del sitio de la SRA que no son un comunicado («Banner Inicio»,
# «Prueba», «Revista La Rural», «Diario de Noticias»): título genérico y menos de
# 700 caracteres de texto.
APOYO_CAMPO_SIN_CONTENIDO = re.compile(r"^(banner|prueba$|revista la rural|diario de noticias)", re.I)


def _es_archivable_campo(titulo: str, texto: str = "") -> str | None:
    """Motivo por el que una nota del campo no se codifica, o None si se codifica."""
    if APOYO_CAMPO_SIN_CONTENIDO.search(titulo) and len(texto) < 700:
        return "página sin contenido de comunicado"
    if APOYO_CAMPO_ESTADISTICO.search(titulo):
        return "informe estadístico periódico"
    return None


def _coninagro_listado(session: requests.Session, paginas: int = 1) -> list[dict]:
    """Notas de Coninagro con su texto completo, de la API de WordPress del sitio.

    La API devuelve título y cuerpo del MISMO registro, así que no existe el
    error de emparejamiento que tuvo CAME (ADR-0380). El sitio no separa los
    comunicados de las notas: se toma todo lo publicado."""
    salida = []
    for p in range(1, paginas + 1):
        r = session.get(CONINAGRO_POSTS_URL, timeout=HTTP_TIMEOUT, params={
            "per_page": 100, "page": p, "_fields": "id,date,link,title,content"})
        r.raise_for_status()
        for x in r.json():
            salida.append({"camara": "CONINAGRO", "id": str(x["id"]), "fecha": str(x["date"])[:10],
                           "titulo": _texto_limpio_html(x["title"]["rendered"]),
                           "texto": _texto_limpio_html(x["content"]["rendered"]), "url": x["link"]})
    return salida


def _lector_externo(urls: list[str]) -> dict[str, str]:
    """{url: markdown} de páginas que el sitio no le entrega al colector, leídas EN VIVO con Keenable (ADR-0453).

    Sin clave: `/v1/fetch/public`, hasta 10 páginas por llamada y con un límite por IP. Una página con error,
    cortada o servida de una copia vieja levanta un error: el inventario se da por comprobado sólo si se leyó
    lo que el sitio muestra hoy."""
    salida = {}
    for i in range(0, len(urls), 10):
        tanda = urls[i:i + 10]
        r = requests.post(LECTOR_EXTERNO_URL, timeout=90, headers={"X-Keenable-Title": "lector-comunicados"},
                          json={"urls": tanda, "retrieval": {"max_age_hours": 0}, "content": {"max_chars": 60000}})
        r.raise_for_status()
        for x in r.json()["results"]:
            if x.get("error") or x.get("stale") is not False or x.get("truncated") is not False or not x.get("content"):
                raise ValueError(f"lector externo: {x.get('url')} no se leyó en vivo y completa")
            salida[x["url"]] = x["content"]
        faltan = [u for u in tanda if u not in salida]
        if faltan:
            raise ValueError(f"lector externo: faltan {faltan}")
    return salida


def _sra_listado_externo(paginas: int) -> list[dict]:
    """Las tarjetas del listado de la SRA leídas del markdown: `**título** … ](https://www.sra.ar/262-…)`."""
    urls = [f"{SRA_COMUNICACION_URL}?page={p}" for p in range(1, paginas + 1)]
    textos = _lector_externo(urls)
    salida: dict[str, dict] = {}
    for u in urls:
        desde = leidas = 0
        for m in re.finditer(r"\]\((https://www\.sra\.ar/(\d+)-[^)\s]+)\)", textos[u]):
            titulos = re.findall(r"\*\*(.+?)\*\*", textos[u][desde:m.start()], re.S)
            desde = m.end()
            if titulos:
                leidas += 1
                salida.setdefault(m[2], {"id": m[2], "titulo": _texto_limpio_html(titulos[0]), "url": m[1],
                                         "externo": True})
        if not leidas:
            raise ValueError("listado de la SRA sin tarjetas legibles en el lector externo")
    return list(salida.values())


def _sra_listado(session: requests.Session, paginas: int = 2) -> list[dict]:
    """Tarjetas (id, título, fecha) del listado de comunicación de la SRA. El
    sitio escapa saltos de línea dentro del `href` (`&#10;&#9;/245-…`): se
    des-escapa la tarjeta entera antes de leerla."""
    salida = []
    for p in range(1, paginas + 1):
        r = session.get(SRA_COMUNICACION_URL, params={"page": p}, timeout=HTTP_TIMEOUT)
        if getattr(r, "status_code", 200) == 403:
            # Desde el 28-dic-2026 el sitio pide una verificación de navegador; su robots.txt permite leerlo.
            print("  [INFO] apoyo/SRA: el sitio responde 403; se lee con el lector externo (ADR-0453)")
            return _sra_listado_externo(paginas)
        r.raise_for_status()
        r.encoding = "utf-8"          # el sitio nuevo no declara charset: requests leía latin-1
        tarjetas = re.findall(r"<article .*?</article>", r.text, re.S)
        leidas = 0
        for tarjeta in tarjetas:
            t = unescape(tarjeta)
            href = re.search(r'<a href="\s*(/[^"]+)"', t)
            tit = re.search(r"<h2[^>]*>(.*?)</h2>", t, re.S)
            if not (href and tit):
                continue
            ruta = href.group(1).strip()
            c = {"id": ruta.strip("/").split("-")[0], "titulo": _texto_limpio_html(tit.group(1)),
                 "url": "https://www.sra.ar" + ruta}
            # Desde el rediseño de dic-2026 la tarjeta no trae la fecha: la lee
            # `_sra_comunicado` de la nota. Sin «fecha» la nota se baja siempre.
            fec = re.search(r'itemprop="datePublished" content="(\d{4}-\d{2}-\d{2})', t)
            if fec:
                c["fecha"] = fec.group(1)
            salida.append(c)
            leidas += 1
        # Un listado con tarjetas y ninguna legible es un cambio de HTML, no una
        # semana sin comunicados: sin esto la SRA contaba como leída sin leer nada
        # (9-nov al 18-dic-2026).
        if tarjetas and not leidas:
            raise ValueError("listado de la SRA con tarjetas que no se pueden leer: cambió el HTML")
    return list({c["id"]: c for c in salida}.values())


def _sra_comunicado_externo(c: dict) -> dict | None:
    """La nota leída del markdown: título en `# …` y fecha en una línea propia («23 de Diciembre, 2026»)."""
    t = _lector_externo([c["url"]])[c["url"]]
    h1 = re.search(r"^# (.+)$", t, re.M)
    if not h1 or re.sub(r"\W+", "", h1[1].lower()) != re.sub(r"\W+", "", c["titulo"].lower()):
        return None
    f = re.search(r"^\s*(\d{1,2}) de ([A-Za-z]+), (\d{4})\s*$", t, re.M)
    if not f or f[2].lower() not in _MESES_ES:
        return None
    fecha = date(int(f[3]), _MESES_ES.index(f[2].lower()) + 1, int(f[1])).isoformat()
    return {"camara": "SRA", "id": c["id"], "fecha": fecha, "titulo": h1[1].strip(),
            "texto": t[h1.end():].strip(), "url": c["url"]}


def _sra_comunicado(c: dict, session: requests.Session) -> dict | None:
    if c.get("externo"):
        return _sra_comunicado_externo(c)
    r = session.get(c["url"], timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        return None
    r.encoding = "utf-8"
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", r.text, re.S)
    if not h1:
        return None
    titulo = _texto_limpio_html(h1.group(1))
    # El título de la página tiene que ser el de la tarjeta: si no, el cuerpo es de otra nota.
    if re.sub(r"\W+", "", titulo.lower()) != re.sub(r"\W+", "", c["titulo"].lower()):
        return None
    fin = r.text.find("</article>", h1.end())
    texto = _texto_limpio_html(r.text[h1.end():fin if fin != -1 else h1.end() + 60000])
    fecha = c.get("fecha")
    if not fecha:
        # JSON-LD de la nota, en UTC: se pasa a la hora de Argentina (UTC−3).
        iso = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})', r.text)
        if not iso:
            return None
        fecha = (datetime.fromisoformat(iso.group(1)) - timedelta(hours=3)).date().isoformat()
    return {"camara": "SRA", "id": c["id"], "fecha": fecha, "titulo": titulo, "texto": texto, "url": c["url"]}


def _cra_listado(session: requests.Session, paginas: int = 1) -> list[dict]:
    """Enlaces de la portada de «Prensa» de la CRA (los 21 más recientes).

    El listado de la CRA no pagina por URL (el «Ver más» es un POST) y solo
    llega hasta febrero de 2026; el histórico se recuperó una vez enumerando
    los ids, y para las novedades alcanza la portada. El título y la fecha se
    leen de la propia nota."""
    r = session.get(CRA_PRENSA_URL, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    enlaces = dict.fromkeys(re.findall(r'href="(/prensa/[^"/]+/)"', r.text))
    return [{"url": "https://www.cra.org.ar" + h, "id": h.strip("/").split("/")[-1]} for h in enlaces]


def _cra_comunicado(c: dict, session: requests.Session) -> dict | None:
    """Una nota de la sección «Prensa» de la CRA, del JSON-LD de la página (el
    HTML del sitio cierra el `<h1>` con `</h2>`). Devuelve None si la nota no es
    de la sección Prensa (la CRA comparte los ids con «Actualidad»)."""
    r = session.get(c["url"], timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        return None
    raw = r.content.decode("utf-8", "replace")
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        try:
            j = json.loads(m.group(1))
        except ValueError:
            continue
        if isinstance(j, dict) and j.get("articleBody") is not None:
            if j.get("articleSection") != "Prensa":
                return None
            texto = re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\r\f\v\xa0]+", " ", j["articleBody"])).strip()
            # Las notas recientes se enlazan por slug; el id numérico (el del
            # registro) sale del propio botón de compartir de la página.
            num = re.search(r'data-contentID="(\d+)"', raw)
            return {"camara": "CRA", "id": num.group(1) if num else c["id"],
                    "fecha": str(j.get("datePublished", ""))[:10],
                    "titulo": unescape(j.get("headline", "")), "texto": texto, "url": c["url"]}
    return None


def detectar_novedades_campo() -> dict:
    """Comunicados nuevos de las cámaras del perímetro del campo, pendientes de
    codificar (ADR-0384).

    Mismo contrato que `detectar_novedades_comercio` (ADR-0149/0310/0380):
    detecta, no clasifica; los pendientes cortan la serie de `apoyo_campo` en el
    mes anterior al más viejo; e `inventario_verificado` sólo avanza en una
    corrida en la que respondieron todas las cámaras del perímetro."""
    try:
        store = json.loads(APOYO_CAMPO_NOVEDADES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        store = {}
    revisadas = store.setdefault("revisadas", {})
    pendientes = store.setdefault("pendientes", {})
    try:
        reg = json.loads(APOYO_CAMPO_CODIFICACION_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        reg = {}
    for c in reg.get("casos", []):
        revisadas.setdefault(f"{c['camara']}|{c['id']}", {"origen": "codificacion ADR-0384"})
    for c in reg.get("archivados_estadisticos", []):
        revisadas.setdefault(f"{c['camara']}|{c['id']}",
                             {"origen": "no se codifica (ADR-0384): " + c.get("motivo", "informe estadístico periódico")})

    session = requests.Session()
    session.headers.update(HTTP_HEADERS)
    nuevas = vistos = respondieron = 0

    def anotar(c: dict, bajar) -> None:
        nonlocal nuevas, vistos
        vistos += 1
        clave = f"{c['camara']}|{c['id']}"
        if clave in revisadas or c.get("fecha", "9999") < APOYO_CAMPO_DESDE:
            return
        if c.get("texto") is None and (motivo := _es_archivable_campo(c.get("titulo", ""))):
            revisadas[clave] = {"fecha": c.get("fecha"), "titulo": c.get("titulo", "")[:160],
                                "origen": f"no se codifica (ADR-0384): {motivo}"}
            return
        completo = c if c.get("texto") is not None else bajar(c)
        if not completo:
            raise RuntimeError(f"no se pudo leer {c.get('url')}")
        if completo.get("fecha", "9999") < APOYO_CAMPO_DESDE:
            revisadas[clave] = {"fecha": completo["fecha"], "titulo": completo.get("titulo", "")[:160]}
            return
        motivo = _es_archivable_campo(completo.get("titulo", ""), completo.get("texto", ""))
        revisadas[clave] = {"fecha": completo["fecha"], "titulo": completo["titulo"][:160]}
        if motivo:
            revisadas[clave]["origen"] = f"no se codifica (ADR-0384): {motivo}"
            return
        pendientes[clave] = {**completo, "postura": None, "destinatario": None,
                             "nota": "sin codificar — ver apoyo_empresario_reglas.json"}
        nuevas += 1

    if "CONINAGRO" in APOYO_CAMPO_CAMARAS:
        try:
            for c in _coninagro_listado(session):
                c["camara"] = "CONINAGRO"
                anotar(c, None)
            respondieron += 1
        except Exception as e:
            print(f"  [WARN] apoyo/CONINAGRO: {e}")
    if "SRA" in APOYO_CAMPO_CAMARAS:
        try:
            for c in _sra_listado(session):
                c["camara"] = "SRA"
                anotar(c, lambda x: _sra_comunicado(x, session))
            respondieron += 1
        except Exception as e:
            print(f"  [WARN] apoyo/SRA: {e}")
    if "CRA" in APOYO_CAMPO_CAMARAS:
        try:
            for c in _cra_listado(session):
                c["camara"] = "CRA"
                clave = f"CRA|{c['id']}"
                if clave in revisadas:
                    continue
                completo = _cra_comunicado(c, session)
                if completo is None:      # otra sección del sitio: no es prensa
                    revisadas[clave] = {"origen": "no es de la sección Prensa"}
                    continue
                if completo["id"] != c["id"]:   # enlace por slug: no volver a bajarla
                    revisadas[clave] = {"origen": f"slug de CRA|{completo['id']}"}
                anotar({**completo, "camara": "CRA"}, None)
            respondieron += 1
        except Exception as e:
            print(f"  [WARN] apoyo/CRA: {e}")

    verificado = (store.get("_meta") or {}).get("inventario_verificado")
    if respondieron == len(APOYO_CAMPO_CAMARAS):
        verificado = date.today().isoformat()
    store["_meta"] = {
        "descripcion": ("Comunicados nuevos de las cámaras del perímetro del campo pendientes de "
                        "codificar (ADR-0384). Detección automática; la postura y el destinatario "
                        "los asigna una persona con las reglas de apoyo_empresario_reglas.json. "
                        "Los pendientes cortan la serie de apoyo_campo en el mes anterior al más "
                        "viejo, e `inventario_verificado` es la última corrida en la que "
                        "respondieron todas las cámaras del perímetro. Sacar de 'pendientes' lo ya codificado."),
        "fuentes": {c: {"CONINAGRO": CONINAGRO_POSTS_URL, "SRA": SRA_COMUNICACION_URL,
                        "CRA": CRA_PRENSA_URL}[c] for c in APOYO_CAMPO_CAMARAS},
        "ultima_corrida": date.today().isoformat(),
        "inventario_verificado": verificado,
        "comunicados_vistos": vistos,
        "nuevos_en_la_corrida": nuevas,
    }
    APOYO_CAMPO_NOVEDADES_PATH.parent.mkdir(parents=True, exist_ok=True)
    APOYO_CAMPO_NOVEDADES_PATH.write_text(
        json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return store


def avisar_apoyo_campo_pendientes(pendientes: dict) -> None:
    """Cada comunicado del campo sin codificar va a #monitor-alertas como cotejo
    manual: mientras haya uno, la serie de `apoyo_campo` se corta."""
    from cotejo_manual import registrar
    for clave, p in sorted(pendientes.items()):
        registrar("apoyo_campo", clave,
                  "Comunicado sin codificar: la serie se corta en el mes anterior hasta codificarlo "
                  "con el manual v2 y doble codificación ciega (data/politica/apoyo_campo_codificacion.json).",
                  p.get("url") or APOYO_CAMPO_NOVEDADES_PATH.name)


def apoyo_campo_serie() -> list:
    """Saldo de postura del campo (cámaras del perímetro) hacia el Ejecutivo
    nacional, 12 meses móviles. Misma cuenta que `apoyo_empresario_serie`: ver
    `_apoyo_saldo_serie`. [[YYYY-MM-01, saldo]] ascendente, saldo en [−1, +1]."""
    return _apoyo_saldo_serie(APOYO_CAMPO_CODIFICACION_PATH, APOYO_CAMPO_CAMARAS,
                              APOYO_CAMPO_NOVEDADES_PATH, "apoyo_campo", por_camara=True,
                              cobertura_desde=max(APOYO_CAMPO_ARCHIVO_DESDE.get(c, APOYO_CAMPO_DESDE)
                                                  for c in APOYO_CAMPO_CAMARAS))


def _campo_camaras_afuera(comp: list, saldos: dict, fecha: str) -> str:
    """Frase para la card: qué cámaras no promedian este mes por no llegar al
    mínimo, y si dejaron de hacerlo justo ahora. Sin esto, el saldo que se mueve
    porque salió una cámara se lee como un cambio de postura del sector (enero de
    2027: salió la SRA y pasó de -0,011 a -0,417 sin una crítica nueva).
    `comp` = [(fecha, postura, cámara)] de todo el registro."""
    nombres = {"CONINAGRO": "Coninagro", "SRA": "la Sociedad Rural Argentina",
               "CRA": "Confederaciones Rurales Argentinas"}
    ini, fin = _apoyo_inicio_ventana(fecha[:7]), f"{fecha[:7]}-31"
    previo = (date.fromisoformat(f"{fecha[:7]}-01") - timedelta(days=1)).isoformat()[:7]
    antes = _apoyo_saldos_por_camara(comp, _apoyo_inicio_ventana(previo), f"{previo}-31")
    frases, salio = [], False
    for cam in APOYO_CAMPO_CAMARAS:
        if cam in saldos:
            continue
        n = sum(1 for f, _, k in comp if k == cam and ini <= f <= fin)
        salio = salio or cam in antes
        frases.append(f"{nombres[cam]} no cuenta este mes: tiene {n} comunicado{'' if n == 1 else 's'} con "
                      f"postura en doce meses y el mínimo es {APOYO_MIN_OBSERVACIONES}.")
    if not frases:
        return ""
    texto = " " + " ".join(f[0].upper() + f[1:] for f in frases)
    if salio:
        texto += (" El mes anterior sí contaba: parte del cambio del saldo viene de su salida, "
                  "no de un cambio de postura.")
    return texto


def fetch_apoyo_campo() -> dict | None:
    """
    Postura pública de las cámaras del campo del perímetro hacia el Ejecutivo
    nacional, saldo en ventana móvil de 12 meses (ADR-0384).

    Más negativo = las cámaras del campo critican más de lo que apoyan.
    Fuente: comunicados de prensa de los sitios de las cámaras, codificados con
    el protocolo de ADR-0131 (dos lectores ciegos entre sí, desacuerdos
    adjudicados por una persona).

    Dimensión: sector privado (ADR-0088).
    """
    try:
        serie = apoyo_campo_serie()
        fecha, valor = serie[-1]
        anterior = _valor_un_anio_antes(serie, fecha)
        d = json.loads(APOYO_CAMPO_CODIFICACION_PATH.read_text(encoding="utf-8-sig"))
        # MISMO perímetro y MISMA ventana que el punto de la serie (ADR-0334).
        comp = [c for c in d["casos"]
                if c["camara"] in APOYO_CAMPO_CAMARAS
                and _apoyo_computable(c)
                and _apoyo_inicio_ventana(fecha[:7]) <= c["fecha"] <= f"{fecha[:7]}-31"]
        saldos = _apoyo_saldos_por_camara([(c["fecha"], c["postura"], c["camara"]) for c in comp],
                                          _apoyo_inicio_ventana(fecha[:7]), f"{fecha[:7]}-31")
        # Sólo cuentan las cámaras que promedian: las demás no llegaron al mínimo.
        comp = [c for c in comp if c["camara"] in saldos]
        apoyos = sum(1 for c in comp if c["postura"] == "apoyo")
        nombres = {"CONINAGRO": "Coninagro", "SRA": "la SRA", "CRA": "CRA"}
        por_cam_txt = "; ".join(
            f"{nombres[k]} {str(round(v[2], 3)).replace('-', '−').replace('.', ',')} ({v[0]} de apoyo, {v[1]} de crítica)"
            for k, v in saldos.items())
        try:
            pend = len(json.loads(APOYO_CAMPO_NOVEDADES_PATH.read_text(
                encoding="utf-8-sig")).get("pendientes", {}))
        except (OSError, json.JSONDecodeError):
            pend = 0
        return {
            "valor":          valor,
            "unidad":         "saldo de postura (−1 a +1, 12m móviles)",
            # Sin número de ADR: este string se publica (G6).
            "fuente":         "Comunicados de Coninagro, la Sociedad Rural Argentina (SRA) y las Confederaciones Rurales Argentinas (CRA) — codificación CIGOB",
            "fecha_dato":     fecha,
            "desactualizado": fecha[:7] < date.today().isoformat()[:7],
            "variacion_12m":  None if anterior is None else round(valor - anterior, 3),
            "comunicados_ventana": len(comp),
            "apoyos_ventana":      apoyos,
            "criticas_ventana":    len(comp) - apoyos,
            "pendientes_de_codificar": pend,
            "saldos_por_camara": {k: round(v[2], 3) for k, v in saldos.items()},
            "detalle_txt": (
                f"En los últimos doce meses las cámaras del campo se pronunciaron {len(comp)} veces "
                f"sobre medidas del Gobierno nacional: {apoyos} de apoyo y {len(comp) - apoyos} de crítica. "
                f"El saldo es el promedio simple de los saldos de cada cámara ({por_cam_txt}): "
                f"{str(valor).replace('-', '−').replace('.', ',')} en una escala de "
                f"−1 (todo crítica) a +1 (todo apoyo)."
                + _campo_camaras_afuera(
                    [(c["fecha"], c["postura"], c["camara"]) for c in d["casos"]
                     if c["camara"] in APOYO_CAMPO_CAMARAS and _apoyo_computable(c)], saldos, fecha)
                + (f" Hay {pend} comunicado{'s' if pend != 1 else ''} detectado"
                   f"{'s' if pend != 1 else ''} sin codificar." if pend else "")),
        }
    except Exception as e:
        _warn("apoyo_campo", str(e))
        return None


# ── Guarda de cámara muda (ADR-0332) ───────────────────────────────────────
# Las cámaras que este indicador promete medir. Si una no se puede evaluar, la
# guarda lo DICE: "no evaluable" no puede parecerse a "no está muda" (revisión
# adversarial del 20-sep-2026, hallazgo 1).
CAMARAS_VIGILADAS = ("AEA", "UIA")

# Con menos huecos observados que esto la cadencia no se puede estimar. No es un
# umbral de días: decide si hay evidencia suficiente, y cuando no la hay la
# guarda avisa que no está mirando en vez de callarse.
CAMARA_MUDA_PISO_HUECOS = 10


def _percentil(ordenada: list, q: float):
    """Percentil por el método del más cercano sobre una lista ya ordenada."""
    i = min(len(ordenada) - 1, max(0, round(q * (len(ordenada) - 1))))
    return ordenada[i]


def _mediana(ordenada: list):
    n = len(ordenada)
    if n % 2:
        return ordenada[n // 2]
    m = (ordenada[n // 2 - 1] + ordenada[n // 2]) / 2
    return int(m) if m == int(m) else m


def _apoyo_fechas_del_inventario() -> dict:
    """Fechas publicadas por cámara según el INVENTARIO, no el corpus codificado.

    Un comunicado recién detectado entra a `pendientes`, no a la codificación.
    Mirar sólo lo codificado haría que la guarda siguiera diciendo «muda» después
    de que la cámara volvió a publicar, hasta que alguien la clasifique — o sea
    mediría nuestro atraso, no el silencio de la fuente (hallazgo 2).
    """
    fechas = {cam: set() for cam in CAMARAS_VIGILADAS}
    d = json.loads(APOYO_CODIFICACION_PATH.read_text(encoding="utf-8-sig"))
    fuentes = [d["casos"]]
    try:
        store = json.loads(APOYO_NOVEDADES_PATH.read_text(encoding="utf-8-sig"))
        fuentes.append(list((store.get("pendientes") or {}).values()))
    except (OSError, json.JSONDecodeError):
        pass  # sin inventario de pendientes se mide sólo sobre lo codificado
    for fuente in fuentes:
        for c in fuente:
            cam = c.get("camara")
            if cam in fechas and fecha_canonica_apoyo(c.get("fecha")):
                fechas[cam].add(str(c["fecha"])[:10])
    return fechas


def fecha_canonica_apoyo(valor) -> bool:
    """True si `valor` empieza con una fecha ISO válida."""
    try:
        date.fromisoformat(str(valor)[:10])
        return True
    except (ValueError, TypeError):
        return False


def silencio_por_camara(hoy: date | None = None) -> dict:
    """Estado de silencio de cada cámara vigilada, contra su propia cadencia.

    Devuelve SIEMPRE una entrada por cámara de `CAMARAS_VIGILADAS`, con
    `evaluable` en False y un `motivo` cuando no se puede juzgar. Un dict vacío
    era indistinguible de «ninguna está muda».

    El umbral es el **percentil 95** de los huecos que la cámara ya se tomó, no
    el máximo: con el máximo, un silencio extraordinario se convertía en el nuevo
    umbral una vez cerrado y la guarda se volvía menos sensible justamente por
    los incidentes que tenía que detectar (hallazgo 3). Va por cámara porque
    publican a ritmos incomparables — medido al 20-sep-2026, AEA tiene mediana 43
    días y p95 151; UIA mediana 7 y p95 38.
    """
    hoy = hoy or date.today()
    try:
        fechas_por_camara = _apoyo_fechas_del_inventario()
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as e:
        return {cam: {"evaluable": False,
                      "motivo": f"no se pudo leer el inventario de comunicados: {e}"}
                for cam in CAMARAS_VIGILADAS}

    out = {}
    for cam in CAMARAS_VIGILADAS:
        fechas = sorted(fechas_por_camara.get(cam) or ())
        if not fechas:
            out[cam] = {"evaluable": False,
                        "motivo": "no hay ningún comunicado suyo en el inventario"}
            continue
        ultimo = fechas[-1]
        silencio = (hoy - date.fromisoformat(ultimo)).days
        huecos = sorted(g for g in
                        ((date.fromisoformat(b) - date.fromisoformat(a)).days
                         for a, b in zip(fechas, fechas[1:])) if g > 0)
        base = {"ultimo": ultimo, "silencio": silencio, "huecos": len(huecos)}
        if silencio < 0:
            out[cam] = {**base, "evaluable": False,
                        "motivo": f"su último comunicado tiene fecha futura ({ultimo})"}
        elif len(huecos) < CAMARA_MUDA_PISO_HUECOS:
            out[cam] = {**base, "evaluable": False,
                        "motivo": (f"sólo {len(huecos)} huecos observados, menos que el "
                                   f"piso de {CAMARA_MUDA_PISO_HUECOS}: no se puede "
                                   f"estimar su cadencia")}
        else:
            out[cam] = {**base, "evaluable": True,
                        "umbral": _percentil(huecos, 0.95),
                        "maximo_historico": huecos[-1],
                        "mediana": _mediana(huecos)}
    return out


def _avisar_camara_muda(hoy: date | None = None) -> list:
    """Registra un cotejo manual por cámara muda, y otro por cámara no evaluable.

    Existe porque NADA lo miraba: el corpus cerrado de ADR-0310 detecta
    comunicados sin codificar y `inventario_verificado` comprueba que las dos
    cámaras RESPONDAN, pero una cámara cuya página contesta y no publica nada
    pasa las dos sin activarlas.
    """
    raiz = str(Path(__file__).resolve().parents[1])
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    from cotejo_manual import registrar
    avisadas = []
    for cam, s in sorted(silencio_por_camara(hoy).items()):
        fuente = AEA_PRENSA_URL if cam == "AEA" else UIA_NOVEDADES_URL
        if not s["evaluable"]:
            avisadas.append(f"{cam}:no-evaluable")
            registrar(
                "apoyo_empresario", f"vigilancia de {cam} sin evaluar",
                f"La guarda de cámara muda no pudo juzgar a {cam}: {s['motivo']}. "
                f"Mientras no se pueda evaluar, un silencio de esa cámara NO se "
                f"detecta, así que esto no es lo mismo que «{cam} está publicando». "
                f"Revisar el inventario y la codificación de comunicados.", fuente)
            continue
        if s["silencio"] <= s["umbral"]:
            continue
        avisadas.append(cam)
        registrar(
            "apoyo_empresario", f"{cam} muda desde {s['ultimo']}",
            f"{cam} lleva {s['silencio']} días sin publicar un comunicado. Su umbral "
            f"es {s['umbral']} días —el percentil 95 de sus {s['huecos']} huecos, "
            f"mediana {s['mediana']}, máximo {s['maximo_historico']}—, así que el "
            f"silencio no tiene precedente. "
            + (f"Ya está fuera del cálculo (ADR-0334): este aviso se resuelve solo el "
               f"día que vuelva a publicar, y esa es la señal para reponerla en "
               f"APOYO_CAMARAS_PERIMETRO."
               if cam not in APOYO_CAMARAS_PERIMETRO else
               f"Verificar en la fuente si dejó de publicar, si cambió la sección o si "
               f"el extractor se rompió; si dejó de publicar de verdad, decidirlo en un "
               f"ADR y no dejarlo pasar en silencio."), fuente)
    return avisadas


# ── Bancos (ADEBA, ABA, ABAPPRA) y CAMARCO: el corpus (ADR-0391) ────────────
#
# Decisión de Juan, 27-oct-2026: los bancos cuentan como UN sector (cada
# comunicado una vez aunque lo firmen varias cámaras). Esto arma el corpus, la
# regla de archivo y los lotes para los lectores; lo que entra al cálculo lo
# fijan `APOYO_CONSTRUCCION_CAMARAS` (CAMARCO, que cumple el mínimo de Luis) y
# `APOYO_BANCOS_CAMARAS` (vacío: los bancos no llegan, quedan clasificados).
APOYO_BANCOS_CAMARCO_CORPUS_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_bancos_camarco_corpus.json"
APOYO_BANCOS_CAMARCO_RELEVAMIENTO_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_bancos_camarco_relevamiento.json"
APOYO_BANCOS_CAMARCO_DESDE = "2023-12-10"      # asunción de Milei: primer día del período
ADEBA_POSTS_URL = "https://www.adeba.com.ar/wp-json/wp/v2/posts"
ADEBA_COMUNICADOS_CAT = 255
ABA_POSTS_URL = "https://aba-argentina.com/wp-json/wp/v2/posts"
# ABA reparte sus comunicados entre «Comunicados ABA» (103), «Gacetillas» (101) y
# «Prensa» (107); «Capacitaciones», «Informes», «Columnas» y «Artículos» no.
ABA_COMUNICADOS_CATS = (103, 101, 107)
ABAPPRA_COMUNICADOS_URL = "https://abappra.org.ar/comunicados"
CAMARCO_POSTS_URL = "https://www.camarco.org.ar/wp-json/wp/v2/posts"

# Informes periódicos de las cámaras de bancos (síntesis normativa, estadísticas,
# índices, boletines, rankings): la salida de un tablero, no una toma de posición.
# Se archivan sin clasificar y quedan listados para auditoría. La regla se
# escribió antes de clasificar, como la del comercio (ADR-0380) y el campo (ADR-0384).
APOYO_BANCOS_ESTADISTICO = re.compile(
    r"s[ií]ntesis normativa|estad[ií]stic|[ií]ndices? de |bolet[ií]n|"
    r"informe (mensual|semanal|trimestral|anual|de coyuntura|de actividad|monetario)|"
    r"indicadores|ranking|resultados de (los bancos|20\d\d)|evoluci[oó]n (del|de los) (cr[eé]dito|dep[oó]sitos)|"
    r"lideraron los resultados", re.I)

# CAMARCO publica todo en un solo WordPress: agenda, cursos, delegaciones y
# comunicados. Se archivan sin clasificar (1) las series periódicas por título
# —Indicador CAMARCO, Flash CAMARCO, acuerdos salariales de la UOCRA, cartelera,
# llamados a licitación, remates— y (2) las publicaciones de formación y
# divulgación por categoría del sitio: Escuela de Gestión (46), TIIC (27),
# Charlas de Obra (561), Revista Construcciones (510), Indicador (587), Flash
# (574) y Bolsa de Trabajo (495). Ninguna de ellas contiene comunicados de
# postura: se comprobó que ni una nota con «comunicado», «declaración» o
# «Consejo Federal» en el título cae en esas categorías.
APOYO_CAMARCO_ESTADISTICO = re.compile(
    r"^indicador camarco|flash camarco|acuerdo salarial|homologaci[oó]n acuerdo|"
    r"ampliaci[oó]n de acuerdo salarial|uocra cultura|cartelera|llamados? a licitaci[oó]n|"
    r"licitaci[oó]n p[uú]blica|remates z[aá]rate|^programaci[oó]n de", re.I)
APOYO_CAMARCO_CATEGORIAS_ARCHIVADAS = {46, 27, 561, 510, 587, 574, 495}

_G6 = re.compile(r"\bG-?6\b|grupo de los (6|seis)", re.I)
# Otras entidades que nombran al G6 sin ser el G6: el CPI (Consejo de Políticas
# de Infraestructura, que lo integra) y el J6 (sus jóvenes).
_G6_AJENO = re.compile(r"\bCPI\b|\bJ6\b|Consejo de Pol[ií]ticas de Infraestructura", re.I)
# Shortcodes de WPBakery/Salient que CAMARCO deja visibles en el cuerpo de cada
# nota: ~1.200 caracteres de atributos antes del texto.
_SHORTCODE_WP = re.compile(r"\[/?(?:vc_\w+|image_with_animation|nectar_\w+|fancy_\w+|gallery)\b[^\]]*\]")


def _es_archivable_bancos(titulo: str) -> str | None:
    """Motivo por el que un comunicado de bancos no se clasifica, o None."""
    if APOYO_BANCOS_ESTADISTICO.search(titulo):
        return "informe periódico (síntesis normativa, estadística, índice o boletín)"
    return None


def _es_archivable_camarco(titulo: str, categorias=()) -> str | None:
    """Motivo por el que una nota de CAMARCO no se clasifica, o None."""
    if APOYO_CAMARCO_ESTADISTICO.search(titulo):
        return "serie periódica por título"
    if set(categorias) & APOYO_CAMARCO_CATEGORIAS_ARCHIVADAS:
        return "publicación de formación o divulgación (categoría del sitio)"
    return None


def _wp_posts(session: requests.Session, url: str, camara: str, params: dict | None = None,
              max_paginas: int | None = None) -> list[dict]:
    """Todas las notas desde el 10-dic-2023 de una API de WordPress, con su texto
    completo. Título y cuerpo salen del MISMO registro, así que no existe el error
    de emparejamiento que tuvo CAME (ADR-0380). Pagina hasta que el sitio
    contesta 400 (página inexistente) o devuelve menos de 100. El detector
    nocturno pide sólo la primera página (`max_paginas=1`, las 100 más nuevas)."""
    salida, p = [], 1
    while max_paginas is None or p <= max_paginas:
        r = session.get(url, timeout=HTTP_TIMEOUT * 3, params={
            **(params or {}), "per_page": 100, "page": p, "after": f"{APOYO_BANCOS_CAMARCO_DESDE}T00:00:00",
            "_fields": "id,date,link,title,content,categories"})
        # 400 = página inexistente: fin de la paginación, pero SÓLO después de la
        # primera; un 400 en la página 1 es una falla y no puede verificar nada.
        if getattr(r, "status_code", 200) == 400 and p > 1:
            break
        r.raise_for_status()
        lote = r.json()
        for x in lote:
            salida.append({"camara": camara, "id": str(x["id"]), "fecha": str(x["date"])[:10],
                           "titulo": _texto_limpio_html(x["title"]["rendered"]),
                           "texto": _texto_limpio_html(_SHORTCODE_WP.sub(" ", x["content"]["rendered"])), "url": x["link"],
                           "categorias": list(x.get("categories") or [])})
        if len(lote) < 100:
            break
        p += 1
    return salida


def _adeba_listado(session: requests.Session) -> list[dict]:
    """Categoría «comunicados» de ADEBA (id 255). El feed general no sirve: está
    lleno de «Síntesis normativa» (4.100 notas desde ago-2024)."""
    return _wp_posts(session, ADEBA_POSTS_URL, "ADEBA", {"categories": ADEBA_COMUNICADOS_CAT})


def _aba_listado(session: requests.Session) -> list[dict]:
    return _wp_posts(session, ABA_POSTS_URL, "ABA", {"categories": ",".join(map(str, ABA_COMUNICADOS_CATS))})


def _camarco_listado(session: requests.Session, max_paginas: int | None = None) -> list[dict]:
    return _wp_posts(session, CAMARCO_POSTS_URL, "CAMARCO", max_paginas=max_paginas)


def _abappra_listado(session: requests.Session) -> list[dict]:
    """Comunicados oficiales de ABAPPRA: una sola página, sin paginar, con las
    entradas separadas por `<hr>` y encabezadas por `<p>AAAA-MM-DD</p>`. No tienen
    título propio ni enlace individual: el título es el primer texto en negrita
    (o la primera línea) y la URL lleva la fecha como ancla."""
    r = session.get(ABAPPRA_COMUNICADOS_URL, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    html = r.content.decode("utf-8", "replace") if hasattr(r, "content") else r.text
    ini = html.find("COMUNICADOS OFICIALES")
    fin = html.find("<footer", ini if ini != -1 else 0)
    cuerpo = html[ini if ini != -1 else 0:fin if fin != -1 else len(html)]
    salida, vistos = [], collections.Counter()
    for trozo in re.split(r"<hr\s*/?>", cuerpo):
        m = re.search(r"<p>\s*(\d{4}-\d{2}-\d{2})\s*</p>", trozo)
        if not m or m.group(1) < APOYO_BANCOS_CAMARCO_DESDE:
            continue
        fecha, resto = m.group(1), trozo[m.end():]
        fuerte = re.search(r"<strong>(.*?)</strong>", resto, re.S)
        texto = _texto_limpio_html(resto)
        if not texto:
            continue
        titulo = (_texto_limpio_html(fuerte.group(1)) if fuerte else "") or texto.split("\n", 1)[0]
        vistos[fecha] += 1
        sufijo = f"-{vistos[fecha]}" if vistos[fecha] > 1 else ""
        salida.append({"camara": "ABAPPRA", "id": f"{fecha}{sufijo}", "fecha": fecha,
                       "titulo": re.sub(r"\s+", " ", titulo)[:240], "texto": texto,
                       "url": f"{ABAPPRA_COMUNICADOS_URL}#{fecha}{sufijo}", "categorias": []})
    return salida


def _norm_texto(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def _son_el_mismo_comunicado(a: dict, b: dict) -> bool:
    """Dos notas de cámaras distintas son el mismo comunicado si salieron con
    pocos días de diferencia y tienen el mismo título normalizado, un título casi
    igual o un texto casi igual (los comunicados conjuntos se publican en cada
    sitio con retoques de forma)."""
    if a["camara"] == b["camara"]:
        return False
    if abs((date.fromisoformat(a["fecha"]) - date.fromisoformat(b["fecha"])).days) > 14:
        return False
    ta, tb = _norm_texto(a["titulo"]), _norm_texto(b["titulo"])
    if ta == tb or difflib.SequenceMatcher(None, ta, tb).ratio() >= 0.85:
        return True
    xa, xb = _norm_texto(a["texto"])[:1500], _norm_texto(b["texto"])[:1500]
    return min(len(xa), len(xb)) > 200 and difflib.SequenceMatcher(None, xa, xb, autojunk=False).ratio() >= 0.8


def _deduplicar_bancos(notas: list[dict]) -> list[dict]:
    """Una entrada por comunicado de bancos, con todas las firmantes.

    Agrupa por componentes conexas de `_son_el_mismo_comunicado`. Representante:
    el texto más largo (desempata ADEBA, ABA, ABAPPRA). `firmantes` = cámaras en
    cuyos sitios se publicó; `fuentes` = una URL por cámara."""
    orden = {"ADEBA": 0, "ABA": 1, "ABAPPRA": 2}
    padre = list(range(len(notas)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i
    for i in range(len(notas)):
        for j in range(i + 1, len(notas)):
            if _son_el_mismo_comunicado(notas[i], notas[j]):
                padre[raiz(i)] = raiz(j)
    grupos = collections.defaultdict(list)
    for i, n in enumerate(notas):
        grupos[raiz(i)].append(n)
    salida = []
    for g in grupos.values():
        g.sort(key=lambda n: (-len(n["texto"]), orden.get(n["camara"], 9)))
        rep = dict(g[0])
        firmantes = sorted({n["camara"] for n in g}, key=lambda c: orden.get(c, 9))
        rep["firmantes"] = firmantes
        rep["fuentes"] = {n["camara"]: n["url"] for n in sorted(g, key=lambda n: orden.get(n["camara"], 9))}
        rep["fecha"] = min(n["fecha"] for n in g)
        rep["camara"] = "BANCOS"
        rep["id"] = f"{g[0]['camara'].lower()}-{g[0]['id']}" if len(g) == 1 else \
            "-".join(f"{n['camara'].lower()}{n['id']}" for n in sorted(g, key=lambda n: orden.get(n["camara"], 9)))
        rep.pop("categorias", None)
        salida.append(rep)
    salida.sort(key=lambda n: (n["fecha"], n["id"]))
    return salida


def _es_g6(titulo: str, texto: str) -> bool:
    """Comunicado del G6: lo nombra el título, o lo nombra el arranque del texto
    (primeros 250 caracteres) sin que la nota sea del CPI ni del J6, que lo
    mencionan como integrantes."""
    if _G6.search(titulo):
        return True
    arranque = texto[:250]
    return bool(_G6.search(arranque)) and not (_G6_AJENO.search(titulo) or _G6_AJENO.search(arranque))


def _marcar_g6(notas: list[dict]) -> None:
    for n in notas:
        n["g6"] = _es_g6(n["titulo"], n["texto"])


def construir_corpus_bancos_camarco(session: requests.Session) -> dict:
    """Corpus de bancos (compuesto) y CAMARCO, sin clasificar (ADR-0391).
    Devuelve las notas a clasificar, las archivadas por regla de título y las
    cifras de dedup para el relevamiento."""
    crudas = {"ADEBA": _adeba_listado(session), "ABA": _aba_listado(session),
              "ABAPPRA": _abappra_listado(session), "CAMARCO": _camarco_listado(session)}
    bancos_ok, bancos_arch = [], []
    for cam in ("ADEBA", "ABA", "ABAPPRA"):
        for n in crudas[cam]:
            motivo = _es_archivable_bancos(n["titulo"])
            (bancos_arch if motivo else bancos_ok).append({**n, **({"motivo": motivo} if motivo else {})})
    camarco_ok, camarco_arch = [], []
    for n in crudas["CAMARCO"]:
        motivo = _es_archivable_camarco(n["titulo"], n.get("categorias", ()))
        if motivo:
            camarco_arch.append({**n, "motivo": motivo})
        else:
            camarco_ok.append(n)
    # Los archivados de bancos también se deduplican, para que el recuento cierre
    # contra la misma cuenta («un comunicado, una vez»).
    bancos = _deduplicar_bancos(bancos_ok)
    bancos_archivados = _deduplicar_bancos(bancos_arch)
    for n in bancos_archivados:
        n["motivo"] = _es_archivable_bancos(n["titulo"]) or "informe periódico"
    camarco = []
    for n in camarco_ok:
        n = dict(n)
        n.pop("categorias", None)
        n["firmantes"] = ["CAMARCO"]
        camarco.append(n)
    for lote in (bancos, camarco):
        _marcar_g6(lote)
    camarco_archivados = [{"camara": "CAMARCO", "id": n["id"], "fecha": n["fecha"], "titulo": n["titulo"],
                           "url": n["url"], "motivo": n["motivo"]} for n in camarco_arch]
    bancos_archivados = [{"camara": "BANCOS", "id": n["id"], "fecha": n["fecha"], "titulo": n["titulo"],
                          "url": n["url"], "firmantes": n["firmantes"], "motivo": n["motivo"]} for n in bancos_archivados]
    return {"crudas": crudas, "bancos": bancos, "camarco": camarco,
            "archivados": sorted(bancos_archivados + camarco_archivados, key=lambda n: (n["camara"], n["fecha"]))}


# ── La industria suma a AFAC, y entra la construcción (ADR-0391) ────────────
#
# Decisiones de Juan, 27-oct-2026, con el criterio de entrada de Luis (mínimo de
# 4 comunicados dirigidos al Ejecutivo nacional con postura en 12 meses
# calendario):
#   · AFAC (autopartistas) cumple y entra DENTRO de la industria: la card
#     `apoyo_empresario` pasa a promediar por cámara la UIA y AFAC, como el
#     campo (ADR-0384). Su registro es propio para no tocar el de la UIA.
#   · CAMARCO cumple y entra como sector nuevo, `apoyo_construccion`.
#   · Los bancos (ADEBA, ABA, ABAPPRA como un solo sector) no llegan (3): quedan
#     clasificados fuera del cálculo, como CAME. Nombrarlos en
#     `APOYO_BANCOS_CAMARAS` repone su saldo.
#   · Regla nueva, general: la crónica de un acto ya cubierto por su declaración
#     no se cuenta de nuevo. Se marca en el registro con `duplica_a` (lo mira
#     `_apoyo_computable`), no se deduce por fecha.
APOYO_INDUSTRIA_CODIFICACION_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_industria_codificacion.json"
APOYO_INDUSTRIA_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_industria_novedades.json"
APOYO_AFAC_CORPUS_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_afac_corpus.json"
APOYO_INDUSTRIA_CAMARAS = ("AFAC",)
APOYO_INDUSTRIA_DESDE = "2023-12-10"     # asunción de Milei: primer día del período

AFAC_API_URL = "https://afac.org.ar/Api/api/Noticias"
AFAC_SECCION_COMUNICADOS = 2              # «Comunicados de prensa» en la API del sitio
AFAC_NOTICIA_URL = "https://www.afac.org.ar/comunicaciones/comunicadosdeprensa/noticia?id={}"
AFAC_ADJUNTO_URL = "https://afac.org.ar/Api/imagenes/noticias/{}"

# Informes estadísticos periódicos de AFAC: informe de actividad del sector y de
# comercio exterior autopartista (con sus variantes de título). Son la salida de
# un tablero, no una toma de posición: se archivan sin clasificar, por la misma
# regla de títulos que la CAC y CAME (ADR-0380). Decisión de Juan, 27-oct-2026:
# los desacuerdos entre lectores sobre estas notas no se adjudican, se archivan.
APOYO_AFAC_ESTADISTICO = re.compile(
    r"^informe de actividad|^comercio exterior (autopartista|de autopartes)|^informe de comercio exterior", re.I)


def _es_archivable_afac(titulo: str) -> str | None:
    """Motivo por el que una nota de AFAC no se clasifica, o None."""
    if APOYO_AFAC_ESTADISTICO.search(titulo.strip()):
        return "informe estadístico periódico"
    return None


def _afac_listado(session: requests.Session) -> list[dict]:
    """Inventario de «Comunicados de prensa» de AFAC desde el período, de la API
    pública del sitio (`Noticias/GetByFilter`, la misma que llama su página)."""
    r = session.post(f"{AFAC_API_URL}/GetByFilter", timeout=HTTP_TIMEOUT * 3,
                     json={"idSeccion": AFAC_SECCION_COMUNICADOS, "DateFrom": None, "DateTo": None})
    r.raise_for_status()
    datos = r.json().get("data")
    # Sin `data` es una respuesta fallida, no un listado vacío: no puede
    # dar por verificado el inventario (Codex, 27-oct-2026).
    if not isinstance(datos, list):
        raise RuntimeError("AFAC: la API no devolvió el listado")
    salida = []
    for x in datos:
        fecha = str(x.get("fecha", ""))[:10]
        if fecha < APOYO_INDUSTRIA_DESDE:
            continue
        salida.append({"camara": "AFAC", "id": str(x["id"]), "fecha": fecha,
                       "titulo": unescape(x.get("titulo") or "").strip(),
                       "url": AFAC_NOTICIA_URL.format(x["id"]), "adjunto": x.get("adjunto")})
    return salida


def _afac_comunicado(c: dict, session: requests.Session) -> dict | None:
    """Cuerpo de una nota de AFAC (`Noticias/GetById`). El campo `desarrollo` es
    HTML escapado dos veces. El PDF adjunto no se lee acá: queda la URL para
    quien la clasifique."""
    r = session.get(f"{AFAC_API_URL}/GetById/{c['id']}", timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        return None
    d = (r.json() or {}).get("data") or {}
    texto = _texto_limpio_html(unescape(d.get("desarrollo") or ""))
    out = {"camara": "AFAC", "id": str(c["id"]), "fecha": c["fecha"],
           "titulo": unescape(d.get("titulo") or c.get("titulo") or "").strip(),
           "texto": texto, "url": c["url"]}
    if c.get("adjunto"):
        out["pdf_url"] = AFAC_ADJUNTO_URL.format(c["adjunto"].replace(" ", "%20"))
    return out


def _detectar_novedades(store_path: Path, registro_path: Path, origen: str, camaras: tuple,
                        fuentes: dict, listar: dict, bajar: dict, archivable, desde: str,
                        indicador: str) -> dict:
    """Contrato común de los detectores de ADR-0391 (el de ADR-0149/0310/0380):
    detecta, no clasifica; lo ya registrado (clasificado o archivado) no se
    vuelve a avisar; un informe periódico se anota como revisado; lo nuevo queda
    pendiente con postura null y corta la serie; `inventario_verificado` sólo
    avanza si respondieron todas las cámaras del perímetro."""
    try:
        store = json.loads(store_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        store = {}
    revisadas = store.setdefault("revisadas", {})
    pendientes = store.setdefault("pendientes", {})
    try:
        reg = json.loads(registro_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        reg = {}
    for c in reg.get("casos", []):
        revisadas.setdefault(f"{c['camara']}|{c['id']}", {"origen": f"codificacion {origen}"})
    for c in reg.get("archivados_estadisticos", []):
        revisadas.setdefault(f"{c['camara']}|{c['id']}",
                             {"origen": f"no se codifica ({origen}): " + c.get("motivo", "informe periódico")})

    session = requests.Session()
    session.headers.update(HTTP_HEADERS)
    nuevas = vistos = respondieron = 0
    for cam in camaras:
        try:
            for c in listar[cam](session):
                vistos += 1
                clave = f"{cam}|{c['id']}"
                if clave in revisadas or c.get("fecha", "9999") < desde:
                    continue
                motivo = archivable(c)
                if motivo:
                    revisadas[clave] = {"fecha": c["fecha"], "titulo": c.get("titulo", "")[:160],
                                        "origen": f"no se codifica ({origen}): {motivo}"}
                    continue
                completo = c if c.get("texto") is not None else bajar[cam](c, session)
                if not completo:
                    raise RuntimeError(f"no se pudo leer {c.get('url')}")
                revisadas[clave] = {"fecha": completo["fecha"], "titulo": completo.get("titulo", "")[:160]}
                pendientes[clave] = {**{k: v for k, v in completo.items() if k != "categorias"},
                                     "camara": cam, "postura": None, "destinatario": None,
                                     "nota": "sin codificar — ver apoyo_empresario_reglas.json"}
                nuevas += 1
            respondieron += 1
        except Exception as e:
            print(f"  [WARN] apoyo/{cam}: {e}")

    verificado = (store.get("_meta") or {}).get("inventario_verificado")
    if respondieron == len(camaras):
        verificado = date.today().isoformat()
    store["_meta"] = {
        "descripcion": (f"Comunicados nuevos de las cámaras del perímetro ({', '.join(camaras)}) "
                        f"pendientes de codificar ({origen}). Detección automática; la postura y el "
                        "destinatario los asigna una persona con las reglas de apoyo_empresario_reglas.json. "
                        f"Los pendientes cortan la serie de {indicador} en el mes anterior al más viejo, e "
                        "`inventario_verificado` es la última corrida en la que respondieron todas las "
                        "cámaras del perímetro. Sacar de 'pendientes' lo ya codificado."),
        "fuentes": {c: fuentes[c] for c in camaras},
        "ultima_corrida": date.today().isoformat(),
        "inventario_verificado": verificado,
        "comunicados_vistos": vistos,
        "nuevos_en_la_corrida": nuevas,
    }
    store_path.parent.mkdir(parents=True, exist_ok=True)
    store_path.write_text(json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return store


def detectar_novedades_industria() -> dict:
    """Comunicados nuevos de AFAC pendientes de codificar (ADR-0391). La UIA la
    vigila `detectar_novedades_empresarias`; los dos inventarios cortan la serie
    de `apoyo_empresario`."""
    return _detectar_novedades(
        APOYO_INDUSTRIA_NOVEDADES_PATH, APOYO_INDUSTRIA_CODIFICACION_PATH, "ADR-0391",
        APOYO_INDUSTRIA_CAMARAS, {"AFAC": f"{AFAC_API_URL}/GetByFilter"},
        {"AFAC": _afac_listado}, {"AFAC": _afac_comunicado},
        lambda c: _es_archivable_afac(c.get("titulo", "")), APOYO_INDUSTRIA_DESDE, "apoyo_empresario")


def avisar_apoyo_industria_pendientes(pendientes: dict) -> None:
    """Cada comunicado de AFAC sin codificar va a #monitor-alertas como cotejo
    manual: mientras haya uno, la serie de `apoyo_empresario` se corta."""
    from cotejo_manual import registrar
    for clave, p in sorted(pendientes.items()):
        registrar("apoyo_empresario", clave,
                  "Comunicado sin codificar: la serie se corta en el mes anterior hasta codificarlo "
                  "con el manual v2 y doble codificación ciega (data/politica/apoyo_industria_codificacion.json).",
                  p.get("url") or APOYO_INDUSTRIA_NOVEDADES_PATH.name)


# Construcción: CAMARCO (ADR-0391). Mismo saldo, mismo mínimo, mismas bandas.
APOYO_CONSTRUCCION_CODIFICACION_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_construccion_codificacion.json"
APOYO_CONSTRUCCION_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_construccion_novedades.json"
APOYO_CONSTRUCCION_CAMARAS = ("CAMARCO",)


def detectar_novedades_construccion() -> dict:
    """Notas nuevas de CAMARCO pendientes de codificar (ADR-0391). Pagina TODO
    el WordPress desde el período: con sólo las 100 más nuevas, si se juntaban
    más de 100 entre dos consultas las anteriores se perdían y el inventario se
    daba por verificado igual (Codex, 27-oct-2026). Archiva por título o
    categoría lo que no es comunicado."""
    return _detectar_novedades(
        APOYO_CONSTRUCCION_NOVEDADES_PATH, APOYO_CONSTRUCCION_CODIFICACION_PATH, "ADR-0391",
        APOYO_CONSTRUCCION_CAMARAS, {"CAMARCO": CAMARCO_POSTS_URL},
        {"CAMARCO": lambda s: _camarco_listado(s)}, {"CAMARCO": None},
        lambda c: _es_archivable_camarco(c.get("titulo", ""), c.get("categorias", ())),
        APOYO_BANCOS_CAMARCO_DESDE, "apoyo_construccion")


def avisar_apoyo_construccion_pendientes(pendientes: dict) -> None:
    """Cada nota de CAMARCO sin codificar va a #monitor-alertas como cotejo
    manual: mientras haya una, la serie de `apoyo_construccion` se corta."""
    from cotejo_manual import registrar
    for clave, p in sorted(pendientes.items()):
        registrar("apoyo_construccion", clave,
                  "Comunicado sin codificar: la serie se corta en el mes anterior hasta codificarlo "
                  "con el manual v2 y doble codificación ciega (data/politica/apoyo_construccion_codificacion.json). "
                  "Si es la crónica de un acto ya contado por su declaración, se registra con `duplica_a`.",
                  p.get("url") or APOYO_CONSTRUCCION_NOVEDADES_PATH.name)


def apoyo_construccion_serie() -> list:
    """Saldo de postura de la construcción (CAMARCO) hacia el Ejecutivo
    nacional, 12 meses móviles. Misma cuenta que `apoyo_empresario_serie`: ver
    `_apoyo_saldo_serie`. [[YYYY-MM-01, saldo]] ascendente, saldo en [−1, +1]."""
    return _apoyo_saldo_serie(APOYO_CONSTRUCCION_CODIFICACION_PATH, APOYO_CONSTRUCCION_CAMARAS,
                              APOYO_CONSTRUCCION_NOVEDADES_PATH, "apoyo_construccion")


def fetch_apoyo_construccion() -> dict | None:
    """
    Postura pública de la Cámara Argentina de la Construcción (CAMARCO) hacia
    el Ejecutivo nacional, saldo en ventana móvil de 12 meses (ADR-0391).

    Más negativo = la cámara de la construcción critica más de lo que apoya.
    Fuente: notas fechadas de camarco.org.ar, codificadas con el protocolo de
    ADR-0131 (dos lectores ciegos entre sí, desacuerdos que deciden el puntaje
    adjudicados por una persona). Una crónica de un acto ya contado por su
    declaración no se cuenta de nuevo (`duplica_a`).

    Dimensión: sector privado (ADR-0088).
    """
    try:
        serie = apoyo_construccion_serie()
        fecha, valor = serie[-1]
        anterior = _valor_un_anio_antes(serie, fecha)
        ini, fin = _apoyo_inicio_ventana(fecha[:7]), f"{fecha[:7]}-31"
        comp = [c for c in _apoyo_casos(APOYO_CONSTRUCCION_CODIFICACION_PATH)
                if c["camara"] in APOYO_CONSTRUCCION_CAMARAS and _apoyo_computable(c)
                and ini <= c["fecha"] <= fin]
        apoyos = sum(1 for c in comp if c["postura"] == "apoyo")
        pend = _apoyo_pendientes(APOYO_CONSTRUCCION_NOVEDADES_PATH)
        return {
            "valor":          valor,
            "unidad":         "saldo de postura (−1 a +1, 12m móviles)",
            # Sin número de ADR: este string se publica (G6).
            "fuente":         "Comunicados de la Cámara Argentina de la Construcción (CAMARCO) — codificación CIGOB",
            "fecha_dato":     fecha,
            "desactualizado": fecha[:7] < date.today().isoformat()[:7],
            "variacion_12m":  None if anterior is None else round(valor - anterior, 3),
            "comunicados_ventana": len(comp),
            "apoyos_ventana":      apoyos,
            "criticas_ventana":    len(comp) - apoyos,
            "pendientes_de_codificar": pend,
            "detalle_txt": (
                f"En los últimos doce meses la Cámara Argentina de la Construcción "
                f"se pronunció {len(comp)} veces sobre medidas del Gobierno nacional: "
                f"{apoyos} de apoyo y {len(comp) - apoyos} de crítica. Saldo "
                f"{str(valor).replace('-', '−').replace('.', ',')} en una escala de "
                f"−1 (todo crítica) a +1 (todo apoyo)."
                + (f" Hay {pend} comunicado{'s' if pend != 1 else ''} detectado"
                   f"{'s' if pend != 1 else ''} sin codificar." if pend else "")),
        }
    except Exception as e:
        _warn("apoyo_construccion", str(e))
        return None


# Bancos (ADR-0391): un solo sector, clasificado y FUERA del cálculo porque no
# llega al mínimo de Luis (3 en la ventana de la card). Como CAME en el comercio,
# volver a nombrarlos acá ("BANCOS",) repone su saldo; sumarlos a la dimensión
# de sector privado es además una decisión de peso (DIMENSIONES_ITCP).
APOYO_BANCOS_CODIFICACION_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_bancos_codificacion.json"
APOYO_BANCOS_NOVEDADES_PATH = PROJECT_DIR / "data" / "politica" / "apoyo_bancos_novedades.json"   # no hay detector mientras estén fuera
APOYO_BANCOS_CAMARAS: tuple = ()


def apoyo_bancos_serie() -> list:
    """Saldo de los bancos con la misma cuenta que los demás sectores. Con
    `APOYO_BANCOS_CAMARAS` vacío no hay casos computables y levanta ValueError:
    no hay serie que publicar."""
    return _apoyo_saldo_serie(APOYO_BANCOS_CODIFICACION_PATH, APOYO_BANCOS_CAMARAS,
                              APOYO_BANCOS_NOVEDADES_PATH, "apoyo_bancos")


def detectar_novedades_empresarias() -> dict:
    """Comunicados nuevos de UIA y AEA, pendientes de codificar.

    El detector no clasifica (ADR-0149); sus pendientes cortan la serie del
    indicador (ADR-0310). Cada comunicado se avisa una sola
    vez: los ya codificados en `apoyo_empresario_codificacion.json` entran como
    revisados de arranque, y los nuevos quedan en `pendientes` hasta que alguien
    los saque.
    """
    try:
        store = json.loads(APOYO_NOVEDADES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        store = {}
    revisadas = store.setdefault("revisadas", {})
    pendientes = store.setdefault("pendientes", {})
    for clave in _apoyo_ya_codificados():
        revisadas.setdefault(clave, {"origen": "codificacion ADR-0148"})

    session = requests.Session()
    session.headers.update(HTTP_HEADERS)
    nuevas, vistos = 0, 0
    firmas_codificadas = _apoyo_firmas_codificadas()

    def anotar(c: dict) -> None:
        nonlocal nuevas, vistos
        vistos += 1
        clave = f"{c['camara']}|{c['id']}"
        if clave in revisadas:
            return
        firma = (c.get("fecha", ""), _apoyo_clave_aea("", c.get("titulo", "")))
        if firma in firmas_codificadas:
            revisadas[clave] = {"fecha": c["fecha"], "titulo": c["titulo"][:160],
                                "origen": "migración de URL; ya codificado"}
            return
        revisadas[clave] = {"fecha": c["fecha"], "titulo": c["titulo"][:160]}
        pendientes[clave] = {**c, "postura": None, "destinatario": None,
                             "nota": "sin codificar — ver apoyo_empresario_reglas.json"}
        nuevas += 1

    respondieron = 0
    try:
        omitidos = {k.split("|", 1)[1] for k in revisadas if k.startswith("UIA|")}
        for c in _uia_comunicados(session, omitidos):
            anotar(c)
        respondieron += 1
    except Exception as e:
        print(f"  [WARN] apoyo/UIA: {e}")

    try:
        for c in _aea_comunicados(session):
            anotar(c)
        respondieron += 1
    except Exception as e:
        print(f"  [WARN] apoyo/AEA: {e}")

    # Sólo una corrida en la que respondieron las DOS cámaras comprueba que el
    # inventario está completo (ADR-0310). Si una se cae, se conserva la fecha
    # anterior y la serie deja de avanzar pasado ese mes: un pendiente que no se
    # pudo ver no puede quedar fuera del saldo como si no existiera.
    verificado = (store.get("_meta") or {}).get("inventario_verificado")
    if respondieron == 2:
        verificado = date.today().isoformat()

    store["_meta"] = {
        "descripcion": ("Comunicados nuevos de UIA y AEA pendientes de codificar "
                        "(ADR-0149). Detección automática; la postura y el "
                        "destinatario los asigna una persona con las reglas de "
                        "apoyo_empresario_reglas.json. Los pendientes cortan la serie "
                        "del indicador en el mes anterior al más viejo, y "
                        "`inventario_verificado` es la última corrida en la que "
                        "respondieron las dos cámaras (ADR-0310). Sacar de "
                        "'pendientes' lo ya codificado."),
        "fuentes": {"UIA": UIA_NOVEDADES_URL, "AEA": AEA_PRENSA_URL},
        "ultima_corrida": date.today().isoformat(),
        "inventario_verificado": verificado,
        "comunicados_vistos": vistos,
        "nuevos_en_la_corrida": nuevas,
    }
    APOYO_NOVEDADES_PATH.parent.mkdir(parents=True, exist_ok=True)
    APOYO_NOVEDADES_PATH.write_text(
        json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8")

    # Una cámara que responde y no publica pasa las dos guardas de ADR-0310.
    # Va DESPUÉS de escribir el store, y AISLADA: si esta guarda se cae no puede
    # llevarse el aviso de pendientes que el llamador manda después (hallazgo 5 de
    # la revisión adversarial). Y su propia caída se avisa, porque una guarda que
    # no pudo mirar no es una guarda que no encontró nada.
    try:
        for cam in _avisar_camara_muda():
            print(f"  [i] cámaras: aviso de {cam} — ver ADR-0332")
    except Exception as e:                                  # noqa: BLE001
        print(f"  [WARN] guarda de cámara muda caída: {e}")
        try:
            from cotejo_manual import registrar
            registrar("apoyo_empresario", "guarda de cámara muda caída",
                      f"La guarda que detecta si una cámara dejó de publicar falló con "
                      f"«{e}», así que esta corrida NO vigiló el silencio de ninguna "
                      f"cámara. No es lo mismo que «ninguna está muda». Ver ADR-0332.",
                      AEA_PRENSA_URL)
        except Exception:                                   # noqa: BLE001
            pass  # si ni el aviso se puede registrar, queda el WARN de arriba
    return store


# ── Detector de novedades judiciales de la CSJN (ADR-0140) ──────────────────
# Qué es y qué NO es: es un AVISO, no un contador. El endpoint abierto de la
# Secretaría de Jurisprudencia devuelve como máximo 10 registros por consulta y
# no pagina (verificado: jtStartIndex/jtPageSize, start/length y pagina no hacen
# efecto), así que con él no se puede construir una serie. Lo que sí puede es
# garantizar que no se escape un fallo relevante entre corrida y corrida. Mismo
# patrón que el detector de privatizaciones de ADR-0129: elimina el riesgo de
# omisión, no el juicio del analista.
#
# El buscador COMPLETO (fallos 1994-2026, con la casilla «Sentencias que
# declaran Inconstitucionalidad», búsqueda por partes y sentido del
# pronunciamiento) está detrás de CAPTCHA y no se toca. Ver ADR-0140 y el mapa
# de acceso en data/politica/csjn_jurisprudencia_mapa_de_acceso.json.
CSJN_SJ_BASE = "https://sjconsulta.csjn.gov.ar/sjconsulta"

# Términos que se barren. No pretenden ser exhaustivos: son las puertas de
# entrada a los tres fenómenos que el aporte externo pidió seguir.
CSJN_TERMINOS = (
    "inconstitucionalidad",
    "medida cautelar",
    "estado nacional",
    "amparo",
)

# El Estado como parte en la carátula. Deliberadamente amplio: un detector que
# sobre-avisa cuesta un vistazo del analista; uno que sub-avisa pierde el fallo
# y nadie se entera. Las formas salen de carátulas reales del propio endpoint
# ("EN-M ECONOMIA Y OTRO c/ BUNGE ARGENTINA SA", "SANTA CRUZ, PROVINCIA DE c/
# ESTADO NACIONAL", "BAEZ, CARMEN ALICIA c/ SECRETARIA NACIONAL...").
_CSJN_ESTADO = re.compile(
    r"\bEN\s*-|\bE\.\s?N\.|ESTADO\s+NACIONAL|PODER\s+EJECUTIVO|"
    r"\bANSES\b|\bAFIP\b|\bARCA\b|\bDGI\b|\bDGA\b|"
    r"MINISTERIO\s+DE|SECRETARIA\s+(?:DE|NACIONAL)|ADMINISTRACION\s+FEDERAL",
    re.I,
)


def _csjn_sesion() -> requests.Session:
    """Sesión con la cookie que el endpoint JSON exige (la entrega el GET previo)."""
    s = requests.Session()
    s.headers.update({**HTTP_HEADERS, "X-Requested-With": "XMLHttpRequest",
                      "Referer": f"{CSJN_SJ_BASE}/novedades/consulta.html"})
    s.get(f"{CSJN_SJ_BASE}/novedades/consulta.html", timeout=HTTP_TIMEOUT)
    return s


def _csjn_buscar(texto: str, session: requests.Session) -> list[dict]:
    """Consulta el módulo de novedades. Devuelve a lo sumo 10 registros."""
    r = session.post(f"{CSJN_SJ_BASE}/novedades/buscar.html",
                     data={"texto": texto}, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    payload = r.json()
    if payload.get("Result") != "OK":
        raise ValueError(f"CSJN respondió {payload.get('Result')}: "
                         f"{str(payload.get('Message'))[:80]}")
    return payload.get("Records") or []


def _csjn_fuero(identificador: str) -> str:
    """Prefijo del expediente: CAF = Contencioso Administrativo Federal, etc."""
    partes = (identificador or "").strip().split()
    return partes[0] if partes else ""


def detectar_novedades_judiciales(terminos: tuple[str, ...] = CSJN_TERMINOS) -> dict:
    """Fallos nuevos de la CSJN que declaran inconstitucionalidad o tienen al
    Estado como parte.

    NO puntúa, NO produce serie y NO alimenta ningún índice: el endpoint abierto
    topea en 10 registros por consulta (ADR-0140). Cada `idAnalisis` se evalúa
    una sola vez y queda anotado en `revisadas`; los que pasan el filtro van a
    `pendientes` para que el analista los lea. Sacar de `pendientes` lo revisado.
    """
    try:
        store = json.loads(CSJN_NOVEDADES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        store = {}
    revisadas = store.setdefault("revisadas", {})
    pendientes = store.setdefault("pendientes", {})

    session = _csjn_sesion()
    nuevas, vistos = 0, 0
    for termino in terminos:
        try:
            registros = _csjn_buscar(termino, session)
        except Exception as e:
            print(f"  [WARN] csjn/novedades '{termino}': {e}")
            continue
        for reg in registros:
            vistos += 1
            id_analisis = str(reg.get("idAnalisis") or "").strip()
            if not id_analisis or id_analisis in revisadas:
                continue
            caratula = (reg.get("caratula") or "").strip()
            inconstitucional = reg.get("inconstitucional") is True
            estado_parte = bool(_CSJN_ESTADO.search(caratula))
            # el fallo publicado es inmutable: se evalúa una vez y el veredicto
            # queda cacheado, pase o no el filtro
            revisadas[id_analisis] = {"fecha": reg.get("fecha", ""),
                                      "termino": termino,
                                      "marcado": inconstitucional or estado_parte}
            if not (inconstitucional or estado_parte):
                continue
            motivos = []
            if inconstitucional:
                motivos.append("declara inconstitucionalidad")
            if estado_parte:
                motivos.append("el Estado es parte")
            pendientes[id_analisis] = {
                "fecha": reg.get("fecha", ""),
                "fuero": _csjn_fuero(reg.get("identificadorExpediente", "")),
                "expediente": reg.get("identificadorExpediente", ""),
                "caratula": caratula,
                "materia": reg.get("materia", ""),
                "titulo": (reg.get("titulo") or "")[:300],
                "inconstitucional": inconstitucional,
                "sentencia_arbitraria": reg.get("sentenciaArbitraria") is True,
                "motivos": motivos,
                "url": f"{CSJN_SJ_BASE}/fallos/getSintesisAnalisis.html"
                       f"?idAnalisis={id_analisis}",
            }
            nuevas += 1

    store["_meta"] = {
        "descripcion": ("Fallos de la CSJN que declaran inconstitucionalidad o "
                        "tienen al Estado como parte. Detección automática; la "
                        "lectura y la clasificación las hace el analista "
                        "(ADR-0140). NO es un contador: el endpoint abierto "
                        "topea en 10 registros por consulta y no pagina. Sacar "
                        "de 'pendientes' lo ya revisado."),
        "fuente": f"{CSJN_SJ_BASE}/novedades/buscar.html",
        "ultima_corrida": date.today().isoformat(),
        "registros_vistos_en_la_corrida": vistos,
        "nuevas_en_la_corrida": nuevas,
    }
    CSJN_NOVEDADES_PATH.parent.mkdir(parents=True, exist_ok=True)
    CSJN_NOVEDADES_PATH.write_text(
        json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8")
    return store


def _jus_registros_conciliados():
    """Ajustes trazables y fecha límite de la revisión de fuentes."""
    carpeta = PROJECT_DIR / "data" / "politica"
    return (json.loads((carpeta / "cobertura_judicial_movimientos.json").read_text(encoding="utf-8")),
            json.loads((carpeta / "cobertura_judicial_bajas.json").read_text(encoding="utf-8")))


# Cuántos días antes de que G2b corte la publicación se avisa que la
# conciliación judicial hay que renovarla revisando las fuentes.
JUDICIAL_AVISO_DIAS_ANTES = 5


def _tope_judicial() -> int:
    raiz = str(Path(__file__).resolve().parents[1])
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    from config import dias_sin_fetch_tolerados
    return dias_sin_fetch_tolerados("cobertura_judicial")


def _avisar_vencimiento_judicial(corte: str) -> None:
    raiz = str(Path(__file__).resolve().parents[1])
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    from config import dias_sin_fetch_tolerados
    from cotejo_manual import registrar
    tope = dias_sin_fetch_tolerados("cobertura_judicial")
    dias_sin_fetch = (date.today() - date.fromisoformat(corte)).days
    restantes = tope - dias_sin_fetch
    if restantes > JUDICIAL_AVISO_DIAS_ANTES:
        return
    plazo = (f"vence en {restantes + 1} días" if restantes > 0 else
             "vence mañana" if restantes == 0 else f"venció hace {-restantes} días")
    registrar("cobertura_judicial", f"conciliación revisada al {corte}",
              f"La conciliación judicial {plazo}: lleva {dias_sin_fetch} días sin fetch y el gate "
              f"G2b corta la publicación cuando supera {tope}. Renovarla verificando las fuentes reales: CSV de "
              "designaciones y renuncias del Ministerio de Justicia, Boletín Oficial y Consejo "
              "de la Magistratura; incorporar los movimientos y bajas nuevos y recién entonces "
              "fechar revisado_hasta y revisado_el en data/politica/cobertura_judicial_*.json. "
              "No adelantar la fecha sin revisar.",
              JUS_API)


def cobertura_judicial_serie() -> tuple[dict, dict]:
    """Estimación mensual de títulos cubiertos en el universo fijo del padrón.

    La foto original se conserva. Las bajas omitidas corrigen el ancla y los
    movimientos netos reconstruyen ambos lados de ella, sin contar traslados
    ni renovaciones como nuevas coberturas. No certifica toma de posesión.
    """
    from cobertura_judicial import conciliar_bajas, conciliar_movimientos, reconstruir_meses

    padron = _jus_csv(JUS_PADRON_Q)
    habilitados = [f for f in padron
                   if (f.get("organo_habilitado") or "").strip().upper() == "SI"]
    if not habilitados:
        raise ValueError("padrón sin cargos habilitados")
    if any((f.get("cargo_vacante") or "").strip().upper() not in {"SI", "NO"}
           for f in habilitados):
        raise ValueError("padrón con vacancia desconocida")
    total = len(habilitados)
    vac_p = sum((f.get("cargo_vacante") or "").strip().upper() == "SI" for f in habilitados)
    fecha_padron = _jus_fecha_padron()
    registro, bajas = _jus_registros_conciliados()
    if registro["fecha_padron"] != fecha_padron:
        raise ValueError("El nuevo padrón requiere conciliar nuevamente los ajustes judiciales")
    hasta = min(date.today().isoformat(), registro["revisado_hasta"], bajas["revisado_el"])
    if hasta < fecha_padron:
        raise ValueError("Revisión judicial anterior al padrón")
    base = []
    for consulta, campo, tipo, delta in (
            (JUS_DESIGNACIONES_Q, "fecha_desginacion", "designacion", 1),
            (JUS_RENUNCIAS_Q, "fecha_renuncia", "renuncia", -1)):
        for fila in _jus_csv(consulta):
            if (fila.get("cargo_tipo") or "").strip() != "Juez":
                continue
            if not _jus_es_movimiento_del_universo(fila, campo):
                continue
            fecha = (fila.get(campo) or "").strip()
            date.fromisoformat(fecha)
            if fecha < "2023-12-01" or fecha > hasta:
                continue
            norma = re.search(r"(\d+/\d{4})", fila.get("norma_numero") or "")
            if not norma:
                raise ValueError("Movimiento judicial sin norma identificable")
            base.append({"norma": norma.group(1), "tipo": tipo, "fecha": fecha, "delta": delta})
    movimientos = conciliar_movimientos(base, registro["movimientos"])
    eventos, correcciones = conciliar_bajas(padron, fecha_padron, bajas["eventos"])
    movimientos += [dict(e, norma="baja:" + e["persona"], delta=-1) for e in eventos]
    ancla = total - vac_p - len(correcciones)
    meses = reconstruir_meses(total, ancla, fecha_padron, movimientos, hasta)
    ultimo = meses[max(meses)]
    posteriores = [e for e in movimientos if fecha_padron < e["fecha"] <= hasta]
    composicion = {c: sum(f.get("cargo_cobertura") == c for f in habilitados)
                   for c in ("Titular", "Subrogante", "Sin subrogante designado")}
    return {ym: x["valor"] for ym, x in meses.items()}, {
        "total_cargos": total, "vacantes_padron": vac_p, "fecha_padron": fecha_padron,
        "composicion": composicion, "fecha_corte": ultimo["corte"],
        "cargos_con_juez": ultimo["cubiertos"], "ancla_corregida": ancla,
        "correcciones_padron": len(correcciones),
        "designaciones": sum(e["delta"] for e in posteriores if e["tipo"] == "designacion"),
        "renuncias": -sum(e["delta"] for e in posteriores if e["tipo"] == "renuncia"),
        "otras_bajas": -sum(e["delta"] for e in posteriores
                           if e["tipo"] in {"remocion", "fallecimiento"}),
        "limites": registro["limites"], "revisado_hasta": hasta}


def _jus_fecha_padron() -> str:
    """Fecha de corte del padrón, leída del nombre del recurso
    (`...-jueces-20260605.csv`)."""
    r = requests.get(JUS_API, params={"q": JUS_PADRON_Q, "rows": 5},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    for paquete in r.json()["result"]["results"]:
        if not paquete.get("title", "").lower().startswith(JUS_PADRON_Q.split(" de ")[0].lower()):
            continue
        for recurso in paquete.get("resources", []):
            if recurso.get("format", "").upper() != "CSV":
                continue
            m = re.search(r"(20\d{2})(\d{2})(\d{2})\.csv", recurso.get("url", ""))
            if m:
                return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    raise ValueError("no se pudo leer la fecha del padrón")


def fetch_cobertura_judicial() -> dict | None:
    """Cobertura estimada, con ancla original, correcciones y flujos separados.

    La integración requiere acuerdo del Senado; no se atribuye exclusivamente
    al Ejecutivo. La tarjeta y la historia comparten el cálculo (ADR-0298).
    """
    try:
        serie, meta = cobertura_judicial_serie()
        ym = max(serie)
        total = meta["total_cargos"]
        numerador = meta["cargos_con_juez"]
        comp = meta["composicion"]
        titular = comp.get("Titular", 0)
        subrog = comp.get("Subrogante", 0)
        sin_nadie = comp.get("Sin subrogante designado", 0)
        padron_con_juez = total - meta["vacantes_padron"]
        _avisar_vencimiento_judicial(meta["fecha_corte"])
        return {
            "valor":          serie[ym],
            # La serie viaja con la card: descargar_series la toma de acá en vez
            # de volver a bajar los CSV de Justicia. Si datos.jus respondía en un
            # paso y no en el otro, card y serie quedaban desparejas y G3 cortaba
            # la publicación (12-dic-2026, dos corridas seguidas).
            "serie_reconstruida": {k: serie[k] for k in sorted(serie)},
            "unidad":         "% estimado de cargos con juez designado",
            "fuente":         "Ministerio de Justicia — padrón de magistrados, "
                              "designaciones y renuncias; Boletín Oficial y Consejo de la Magistratura",
            "fecha_dato":     f"{ym}-01",
            # Vencida = pasó el tope que el gate G2b tolera sin fetch, no "pasó un
            # día": la revisión es manual y antes sólo estaba fresca el día exacto.
            "desactualizado": (date.today() - date.fromisoformat(meta["fecha_corte"])).days
                              > _tope_judicial(),
            # El corte de la conciliación no avanza por releer sus archivos.
            "obtenido_en": meta["fecha_corte"],
            "estimado": True,
            "limites_metodologicos": meta["limites"],
            # numerador, denominador y corte DEL VALOR publicado
            "cargos_con_juez": numerador,
            "cargos_totales":  total,
            "fecha_corte":     meta["fecha_corte"],
            # la foto de la que parte, con su propia fecha
            "fecha_padron":       meta["fecha_padron"],
            "padron_con_juez":    meta["ancla_corregida"],
            "padron_con_juez_original": padron_con_juez,
            "correcciones_padron": meta["correcciones_padron"],
            "otras_bajas_desde_padron": meta["otras_bajas"],
            "padron_titular":     titular,
            "padron_subrogante":  subrog,
            "padron_sin_cubrir":  sin_nadie,
            # el inventario que explica la distancia entre las dos fechas
            "designaciones_desde_padron": meta["designaciones"],
            "renuncias_desde_padron":     meta["renuncias"],
            "detalle_txt": (
                f"Cobertura estimada: {numerador} de {total} cargos al {meta['fecha_corte']}. "
                f"Padrón original al {meta['fecha_padron']}: {padron_con_juez} no vacantes; "
                f"menos {meta['correcciones_padron']} bajas omitidas en esa foto = "
                f"{meta['ancla_corregida']}. Después: +{meta['designaciones']} altas netas, "
                f"−{meta['renuncias']} renuncias y −{meta['otras_bajas']} otras bajas. "
                "Traslados y renovaciones no suman una nueva cobertura. "
                "Universo fijo; no certifica juras ni exhaustividad de fallecimientos. "
                + " ".join(meta["limites"])),
        }
    except Exception as e:
        _warn("cobertura_judicial", e)
        return None


# ── Bloque judicial y producción legislativa (ADR-0168) ──────────────────────
#
# Los cuatro indicadores que ADR-0166 desbloqueó al fijar la orientación. Tres
# leen el relevamiento ya versionado y uno consulta la fuente en vivo; cuál es
# cuál está declarado en cada colector, porque un store curado que nunca se
# refresca es un indicador viejo sin que ningún gate lo note.

CAUTELARES_PATH  = PROJECT_DIR / "data" / "politica" / "cautelares_saij_relevamiento.json"
CSJN_FUENTES_PATH = PROJECT_DIR / "data" / "politica" / "correccion_fuentes_judicial_empresario.json"


def _leer_store(path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _leyes_sancionadas_complementarias() -> list[dict]:
    path = Path(__file__).resolve().parents[1] / "data/politica/leyes_sancionadas_complementarias.json"
    registro = json.loads(path.read_text(encoding="utf-8"))
    if date.fromisoformat(registro["revisado_en"]) > date.today():
        raise ValueError("revisión de leyes complementarias futura")
    return registro["leyes"]


def _leyes_fechadas(filas: list[dict]) -> list[tuple[str, date]]:
    """Une ley y expediente verificado, sin duplicar una incorporación tardía."""
    if not filas:
        raise ValueError("leyes-sancionadas vacío")
    from cotejo_manual import aplicar_correcciones_sancion, revisar_fechas_sancion
    filas = aplicar_correcciones_sancion(filas)
    revisar_fechas_sancion(filas, HCDN_CKAN + "?resource_id=" + HCDN_LEYES_SANC_RID)
    filas = [*filas, *_leyes_sancionadas_complementarias()]
    aliases = {}
    def referencias(fila):
        out = []
        for campo, prefijo, patron in (
            ("EXPEDIENTE_INICIAL", "exp:", r"\d{4}-(?:S|D|PE|JGM)-\d{4}"),
            ("PROYECTO_ID", "proyecto:", r"HCDN\d+"),
        ):
            valor = str(fila.get(campo) or "").strip().upper()
            if re.fullmatch(patron, valor):
                out.append(prefijo + valor)
        return out
    for fila in filas:
        ley = str(fila.get("LEY") or "").strip()
        if ley.isdigit():
            for ref in referencias(fila):
                if ref in aliases and aliases[ref] != ley:
                    raise ValueError("un expediente identifica dos números de ley")
                aliases[ref] = ley
    leyes: dict[str, set[date]] = {}
    validas = []
    for fila in filas:
        ley = str(fila.get("LEY") or "").strip()
        refs = referencias(fila)
        if not ley and not (refs and (any(r in aliases for r in refs)
                                      or fila.get("sancion_definitiva_verificada") is True)):
            # CKAN publica la sanción antes de numerarla (ADR-0308): SÓLO la fila sin
            # número (vacía) se deja afuera. Una LEY presente pero no numérica
            # ("S/N", "27.001") es dato corrupto y cae al error de abajo.
            print(f"  [WARN] produccion_legislativa: fila sin ley ni expediente verificado, "
                  f"excluida (sanción {str(fila.get('SANCION_DEFINITIVA', ''))[:10]}, "
                  f"expediente {fila.get('EXPEDIENTE_INICIAL')!r}, proyecto {fila.get('PROYECTO_ID')!r})")
            continue
        validas.append(fila)
    filas = validas
    for fila in filas:
        ley = str(fila.get("LEY") or "").strip()
        refs = referencias(fila)
        numeros = {aliases[ref] for ref in refs if ref in aliases}
        if ley.isdigit():
            identidad = "ley:" + ley
        elif not ley and refs and (numeros or fila.get("sancion_definitiva_verificada") is True):
            # Sin número, la fila vale si su sanción está verificada o si su
            # expediente ya pertenece a una ley numerada: CKAN publica la
            # sanción antes que el número (27.824/27.825, ADR-0308).
            if len(numeros) > 1:
                raise ValueError("sanción complementaria con identidades contradictorias")
            identidad = "ley:" + next(iter(numeros)) if numeros else refs[0]
        else:
            raise ValueError("leyes-sancionadas sin ley o expediente verificado válido")
        fecha = date.fromisoformat(str(fila.get("SANCION_DEFINITIVA", ""))[:10])
        if fecha > date.today():
            raise ValueError("leyes-sancionadas con fecha futura")
        leyes.setdefault(identidad, set()).add(fecha)
    if not leyes:
        raise ValueError("leyes-sancionadas vacío")
    if any(len({(f.year, f.month) for f in fechas}) > 1 for fechas in leyes.values()):
        raise ValueError("una ley tiene fechas de sanción en distintos meses")
    return [(ley, f) for ley, fechas in leyes.items() for f in fechas]


def _leyes_vetadas_totalmente(registro: dict | None = None) -> set[str]:
    """Identidades («ley:27756») de las leyes que el Ejecutivo vetó en su
    totalidad, según el registro de derrotas legislativas (ADR-0377). Entran
    también las que el Congreso después insistió: el Gobierno no las aceptó
    (ADR-0398). Los vetos parciales no: la ley se promulgó. Sin registro no hay
    conteo — contar las vetadas sin avisar inflaría el indicador."""
    registro = registro if registro is not None else _cargar_derrotas_registro()
    if registro is None:
        raise ValueError(f"registro de vetos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
    out = set()
    for v in registro.get("vetos", []):
        if v.get("tipo") != "total":
            continue
        numero = re.sub(r"\D", "", str(v.get("proyecto") or ""))
        if not numero:
            raise ValueError(f"veto total sin número de ley: {v!r}")
        out.add("ley:" + numero)
    return out


def _produccion_legislativa_mensual(leyes: list[tuple[str, date]],
                                    vetadas: set[str] | frozenset = frozenset()) -> dict[str, int]:
    """Doce meses calendarios completos, excluido el mes en curso (ADR-0306),
    sin las leyes vetadas en su totalidad (ADR-0398)."""
    leyes = [(ley, fecha) for ley, fecha in leyes if ley not in vetadas]
    hoy = date.today()
    cur = date(2023, 12, 1)
    serie: dict[str, int] = {}
    while cur < date(hoy.year, hoy.month, 1):
        siguiente = date(cur.year + (cur.month // 12), (cur.month % 12) + 1, 1)
        inicio = date(siguiente.year - 1, siguiente.month, 1)
        serie[cur.strftime("%Y-%m")] = len({
            ley for ley, fecha in leyes if inicio <= fecha < siguiente
        })
        cur = siguiente
    return serie


def produccion_legislativa_serie() -> dict[str, int]:
    """Leyes con sanción definitiva en la ventana móvil de 12 meses, por mes,
    sin las que el Ejecutivo vetó en su totalidad (ADR-0398).

    EN VIVO contra el CKAN de HCDN, el mismo recurso que ya usa
    eficacia_legislativa (ADR-0062). Se cuenta el TOTAL, sin mirar de dónde
    nace el expediente: el cociente de origen se mueve por el denominador
    (ADR-0137) y por eso lo que puntúa es este número (ADR-0168).
    """
    return _produccion_legislativa_mensual(_leyes_produccion()[0], _leyes_vetadas_totalmente())


def _leyes_produccion() -> tuple[list[tuple[str, date]], str]:
    """(leyes con su sanción, fuente). Del catálogo de Diputados y, si no
    responde por red, de la base abierta de InfoLeg (ADR-0435), que da la misma
    serie mes por mes (verificado el 16-nov-2026, dic-2023 a oct-2026)."""
    try:
        return (_leyes_fechadas(_hcdn_paginate(HCDN_LEYES_SANC_RID)),
                "Cámaras de Diputados y Senadores — catálogos, boletines parlamentarios y Boletín Oficial")
    except requests.RequestException as e:
        print(f"  [WARN] produccion_legislativa: CKAN de Diputados sin respuesta ({e}); "
              "se usa la base abierta de InfoLeg")
        import infoleg_abierto
        return (infoleg_abierto.leyes_sancionadas(),
                "InfoLeg — base abierta de normativa nacional (datos.jus.gob.ar)")


def fetch_produccion_legislativa() -> dict | None:
    """Cuántas leyes que el Gobierno acepta —sanciona sin vetarlas en su
    totalidad— sanciona el Congreso en 12 meses (ADR-0168/0398)."""
    try:
        leyes, fuente = _leyes_produccion()
        vetadas = _leyes_vetadas_totalmente()
        serie = _produccion_legislativa_mensual(leyes, vetadas)
        ym = max(serie)
        valor = serie[ym]
        vetadas_ventana = (_produccion_legislativa_mensual(leyes)[ym] - valor)
        ultima = max(fecha for _, fecha in leyes).isoformat()
        historicas = len({ley for ley, fecha in leyes if 2008 <= fecha.year <= 2025})
        return {
            "valor": valor,
            "vetadas_excluidas_12m": vetadas_ventana,
            "unidad": "leyes sancionadas (12m)",
            "fuente": fuente,
            "fecha_dato": f"{ym}-01",
            "desactualizado": False,
            "ultima_sancion_registrada": ultima,
            "referencia_temporal": "12 meses calendarios completos según el catálogo consultado",
            "detalle_txt": (
                f"{valor} leyes distintas en los 12 meses completos hasta {ym}, "
                f"sin las vetadas en su totalidad ({vetadas_ventana} en la ventana). "
                f"Última sanción registrada: {ultima}; la consulta no certifica "
                f"que el catálogo contenga todas las sanciones posteriores. "
                f"Catálogo más complementos documentados: {historicas} leyes distintas de 2008-2025 "
                f"({historicas / 18:.1f} por año). El umbral de diseño se mantiene en 74."),
        }
    except Exception as e:
        _warn("produccion_legislativa", e)
        return None


def fetch_judicializacion() -> dict | None:
    """Densidad cautelar en jurisdicción Federal + Nacional (ADR-0135/0168).

    EN VIVO contra SAIJ (ADR-0170). El relevamiento versionado queda como
    contraste: la consulta automatizada lo reproduce exacto en 10 de sus 11
    años, y el único que difiere es el año en curso, donde el vivo es el fresco.
    """
    try:
        puntos = judicializacion_serie()
        anio = max(puntos)
        rango = f"fecha-rango:[{anio}0101 TO {anio}1231]"
        crudo = [_saij_federal_y_nacional(f'(texto:"medida cautelar" AND {rango})'),
                 _saij_federal_y_nacional(f"({rango})")]
        return {
            "valor": puntos[anio],
            "unidad": "% de sumarios con medida cautelar",
            "fuente": "Sistema Argentino de Información Jurídica (SAIJ) — buscador de jurisprudencia (Federal + Nacional)",
            "fecha_dato": f"{anio}-01-01",
            "desactualizado": False,
            "detalle_txt": (
                f"{crudo[0]} de {crudo[1]} sumarios de jurisdicción federal y "
                f"nacional publicados en {anio} mencionan una medida cautelar. "
                f"Se publica la proporción y no el conteo porque el volumen que "
                f"la base publica varía por razones editoriales."),
        }
    except Exception as e:
        _warn("judicializacion", e)
        return None


def fetch_velocidad_resolucion() -> dict | None:
    """Expedientes resueltos sobre ingresados en la CSJN (ADR-0139/0168).

    Lee el relevamiento versionado. La fuente son los tableros estáticos y el
    anuario de la Corte, que no admiten consulta automática (ADR-0140): el
    refresco es anual y manual, y está declarado.
    """
    try:
        h = _leer_store(CSJN_FUENTES_PATH)["velocidad_de_resolucion"]["serie_historica_completa"]
        tasas = h["tasa_resolucion_pct"]
        anio = max(tasas)
        return {
            "valor": tasas[anio],
            "unidad": "% de expedientes resueltos sobre ingresados",
            "fuente": "Corte Suprema de Justicia de la Nación (CSJN) — anuario estadístico (sistema de gestión judicial)",
            # Cierre del año de referencia, como iaf_transferencias: el dato
            # describe el año completo, no su primer día.
            "fecha_dato": f"{anio}-12-31",
            "desactualizado": False,
            "detalle_txt": (
                f"En {anio} la Corte resolvió {h['resueltos'][anio]:,} expedientes "
                f"sobre {h['ingresos'][anio]:,} ingresados. Por encima de 100% "
                f"descarga atraso; por debajo lo acumula."
            ).replace(",", "."),
        }
    except Exception as e:
        _warn("velocidad_resolucion", e)
        return None


def fetch_paralisis_denuncias() -> dict | None:
    """Sesiones de las comisiones de Acusación y Disciplina en 12m (ADR-0134/0168).

    EN VIVO contra la API del sitio del Consejo (ADR-0170/0268). Mide AMBAS
    comisiones sobre un inventario de reuniones, no sobre una forma de slug.
    """
    try:
        inventario = _consejo_inventario_sesiones()
        puntos = _paralisis_serie_desde_eventos(inventario, date.today())
        ym = max(puntos)
        mes_fin = date(int(ym[:4]), int(ym[5:7]), 1)
        indice_desde = mes_fin.year * 12 + (mes_fin.month - 1) - 11
        desde = date(
            indice_desde // 12, indice_desde % 12 + 1, 1,
        ).isoformat()
        hasta = date(
            int(ym[:4]) + (int(ym[5:7]) // 12),
            (int(ym[5:7]) % 12) + 1,
            1,
        ).isoformat()
        eventos_12m = [e for e in inventario if desde <= e["fecha"] < hasta]
        return {
            "valor": puntos[ym],
            "unidad": "sesiones de las comisiones de control (12m)",
            "fuente": "Consejo de la Magistratura — archivo de notas de las comisiones",
            "fecha_dato": f"{ym}-01",
            "desactualizado": False,
            "sesiones_12m": eventos_12m,
            "criterio_conjuntas": (
                "Cada comisión que sesiona aporta un evento, aunque la nota agrupe "
                "varias comisiones o documente una sesión conjunta; fecha y comisión "
                "se deduplican. Las audiencias no cuentan."),
            "detalle_txt": (
                f"{puntos[ym]} sesiones de las comisiones de Acusación y Disciplina "
                f"en los últimos 12 meses, incluidas ordinarias, extraordinarias y "
                f"las publicadas junto con otras comisiones; las audiencias no cuentan "
                f"(rango de la serie: "
                f"{min(puntos.values())} a {max(puntos.values())}, promedio "
                f"{round(sum(puntos.values())/len(puntos), 1)})."),
        }
    except Exception as e:
        _warn("paralisis_denuncias", e)
        return None



# ── Automatización de las dos fuentes judiciales (ADR-0170) ──────────────────

SAIJ_BUSQUEDA = "https://www.saij.gob.ar/busqueda"
CONSEJO_WP    = "https://consejomagistratura.gov.ar/index.php/wp-json/wp/v2"
CONSEJO_CATS  = {"acusacion": 129, "disciplina": 130}
_RE_SESION    = re.compile(
    r"sesion[oó]?-?(?:la|las)?-?comisi[oó]n-de-(acusacion|disciplina)-(\d+)")


def _texto_consejo(valor: str) -> str:
    """Texto comparable de un título/cuerpo de WordPress.

    Los títulos alternan tildes, entidades HTML y etiquetas. La clasificación
    se hace sobre lenguaje institucional explícito, no sobre un slug concreto.
    """
    texto = BeautifulSoup(unescape(str(valor or "")), "html.parser").get_text(" ")
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip().lower()


def _clasificar_sesion_consejo(post: dict, comision: str) -> str | None:
    """Clasifica una nota si documenta una sesión de la comisión indicada.

    La categoría de WordPress delimita el universo, pero también contiene
    audiencias y noticias del Jurado. Por eso se exige evidencia de reunión en
    título o cuerpo. Las audiencias se excluyen: son actos dentro de una causa,
    no sesiones de comisión. En cambio se incluyen sesiones extraordinarias,
    reuniones cubiertas junto a otras comisiones y notas cuyo título destaca
    el resultado sustantivo; todas responden a la pregunta publicada —cuántas
    veces sesionó la comisión— aunque el slug no tenga un número.
    """
    slug = _texto_consejo(post.get("slug", "")).replace(" ", "-")
    titulo = _texto_consejo((post.get("title") or {}).get("rendered", ""))
    cuerpo = _texto_consejo((post.get("content") or {}).get("rendered", ""))
    objetivo = f"comision de {comision}"

    # Las notas de audiencia pueden recordar una sesión anterior en el cuerpo;
    # esa mención no convierte a la audiencia en una nueva sesión.
    if "audiencia" in titulo or slug.startswith("audiencia-"):
        return None

    numerada = _RE_SESION.search(slug)
    if numerada and numerada.group(1) == comision:
        return "ordinaria_numerada"

    titulo_declara_comision = objetivo in titulo or (
        "sesionaron las comisiones" in titulo and comision in titulo)
    titulo_declara_reunion = any(
        marca in titulo for marca in ("sesion", "reunion")
    )

    # Evidencia explícita en el cuerpo para las noticias que titulan con el
    # dictamen o la remoción y no con la reunión (06-08-2025, 17-03-2026 y
    # 28-05-2026). El fallback exige un verbo institucional que atribuya la
    # reunión a la comisión, o una marca temporal inequívoca antes del nombre;
    # así una noticia que sólo recuerda una sesión pasada no cuenta.
    cuerpo_declara_reunion = bool(
        re.search(
            rf"{objetivo}.{{0,180}}(?:celebro|realizo|llevo (?:a cabo|adelante)|"
            rf"sesiono|se reunio).{{0,140}}(?:sesion|reunion)",
            cuerpo,
        )
        or re.search(
            rf"(?:sesion|reunion) (?:del dia de hoy|de hoy).{{0,180}}{objetivo}",
            cuerpo,
        )
    )

    if not ((titulo_declara_comision and titulo_declara_reunion)
            or cuerpo_declara_reunion):
        return None
    if "extraordinaria" in titulo or "sesion extraordinaria" in cuerpo:
        return "extraordinaria"
    if "continuacion" in titulo:
        return "continuacion"
    if "comisiones" in titulo or "plenario y la comision" in titulo:
        return "publicacion_agrupada"
    if "sesion" not in titulo:
        return "resultado_sustantivo"
    return "sesion"


def _saij_federal_y_nacional(consulta: str) -> int:
    """Suma de sumarios en jurisdicción Federal + Nacional para una consulta.

    El conteo sale de la faceta 'Jurisdicción' de `categoriesResultList`, no de
    `totalSearchResults`, que viene topeado por el pageSize — la corrección que
    el relevamiento de ADR-0135 le hizo a ADR-0131.
    """
    r = requests.get(SAIJ_BUSQUEDA,
                     params={"o": 0, "p": 1, "f": "Jurisdicción", "r": consulta},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    cats = r.json()["searchResults"]["categoriesResultList"]
    hijos = {c["facetName"]: c["facetHits"] for c in cats[0]["facetChildren"]}
    return hijos.get("Federal", 0) + hijos.get("Nacional", 0)


def judicializacion_serie() -> dict[str, float]:
    """Densidad cautelar anual: % de sumarios con 'medida cautelar' sobre el
    total, ambos en jurisdicción Federal + Nacional (ADR-0135).

    EN VIVO contra SAIJ. Se publica la proporción y no el conteo porque el
    volumen que la base publica varía por razones editoriales: el conteo crudo
    va de 69 (2016) a 350 (2021) sin que las cautelares se hayan quintuplicado.
    """
    serie: dict[str, float] = {}
    for anio in range(2016, date.today().year + 1):
        rango = f"fecha-rango:[{anio}0101 TO {anio}1231]"
        num = _saij_federal_y_nacional(f'(texto:"medida cautelar" AND {rango})')
        den = _saij_federal_y_nacional(f"({rango})")
        if den:
            serie[str(anio)] = round(100.0 * num / den, 2)
    if not serie:
        raise ValueError("SAIJ no devolvió ningún año con denominador")
    return serie


def _consejo_inventario_sesiones() -> list[dict]:
    """Inventario deduplicado de sesiones publicadas por el Consejo.

    La unidad es una sesión de una comisión. Si una nota documenta reuniones
    de varias comisiones, cada comisión objetivo aporta un evento; si las dos
    comisiones objetivo aparecen en la misma nota, aporta dos. Varias notas de
    la misma comisión y fecha se deduplican porque describen una sola reunión.
    """
    candidatos: list[dict] = []
    for comision, cat in CONSEJO_CATS.items():
        pagina = 1
        while True:
            r = requests.get(f"{CONSEJO_WP}/posts",
                             params={"categories": cat, "per_page": 100,
                                     "page": pagina,
                                     "_fields": "id,date,slug,link,title,content"},
                             headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            if r.status_code != 200:
                r.raise_for_status()
            lote = r.json()
            if not lote:
                break
            for p in lote:
                # WordPress puede asignar una nota conjunta a una sola de las
                # categorías. El contenido, no la taxonomía editorial, define
                # qué comisión sesionó; el deduplicador absorbe los posts que
                # sí estén presentes en ambas categorías.
                for comision_documentada in CONSEJO_CATS:
                    if comision_documentada != comision:
                        titulo = _texto_consejo(
                            (p.get("title") or {}).get("rendered", ""),
                        )
                        objetivo = f"comision de {comision_documentada}"
                        objetivo_en_titulo = objetivo in titulo or (
                            "sesionaron las comisiones" in titulo
                            and comision_documentada in titulo
                        )
                        if not objetivo_en_titulo:
                            continue
                    tipo = _clasificar_sesion_consejo(p, comision_documentada)
                    if tipo:
                        candidatos.append({
                            "fecha": p["date"][:10],
                            "comision": comision_documentada,
                            "post_id": p.get("id"),
                            "slug": p.get("slug", ""),
                            "url": p.get("link", ""),
                            "tipo": tipo,
                        })
            total_paginas_txt = getattr(r, "headers", {}).get("X-WP-TotalPages")
            llego_al_final = (
                pagina >= int(total_paginas_txt)
                if total_paginas_txt is not None
                else len(lote) < 100
            )
            if llego_al_final:
                break
            pagina += 1

    # El blog puede asignar una misma nota a más de una categoría o republicar
    # el resultado de una reunión. La clave fecha+comisión representa la unidad
    # estadística y evita contar dos veces el mismo encuentro.
    por_reunion: dict[tuple[str, str], dict] = {}
    prioridad = {
        "ordinaria_numerada": 5,
        "resultado_sustantivo": 4,
        "sesion": 3,
        "extraordinaria": 2,
        "continuacion": 2,
        "publicacion_agrupada": 1,
    }
    for evento in candidatos:
        clave = (evento["fecha"], evento["comision"])
        anterior = por_reunion.get(clave)
        if anterior is None or prioridad[evento["tipo"]] > prioridad[anterior["tipo"]]:
            por_reunion[clave] = evento
    out = sorted(por_reunion.values(), key=lambda e: (e["fecha"], e["comision"]))
    if not out:
        raise ValueError("el archivo del Consejo no devolvió sesiones identificables")
    return out


def _consejo_sesiones() -> list[tuple[str, str, int | None]]:
    """Vista compatible del inventario: (fecha, comisión, número si existe)."""
    out = []
    for evento in _consejo_inventario_sesiones():
        m = _RE_SESION.search(evento["slug"])
        out.append((evento["fecha"], evento["comision"], int(m.group(2)) if m else None))
    return out


def _paralisis_serie_desde_eventos(eventos: list[dict], hoy: date) -> dict[str, int]:
    """Construye la serie mensual desde un inventario ya deduplicado."""
    fechas = sorted(e["fecha"] for e in eventos)
    serie: dict[str, int] = {}
    cur = date(2023, 12, 1)
    while cur <= hoy:
        # Ventana de 12 meses CALENDARIO terminada en el mes informado: desde
        # el primer día de once meses atrás hasta el último del mes corriente.
        indice_ini = cur.year * 12 + (cur.month - 1) - 11
        ini = date(indice_ini // 12, indice_ini % 12 + 1, 1)
        sig = date(cur.year + (cur.month // 12), (cur.month % 12) + 1, 1)
        serie[f"{cur.year}-{cur.month:02d}"] = sum(
            1 for f in fechas if ini.isoformat() <= f < sig.isoformat())
        cur = sig
    return serie


def paralisis_denuncias_serie() -> dict[str, int]:
    """Sesiones de Acusación y Disciplina en la ventana móvil de 12 meses.

    EN VIVO contra la API del sitio del Consejo. Se suman las dos comisiones:
    cada una por separado sesiona pocas veces al año —Disciplina, ocho veces en
    cuatro años— y una serie sobre una sola quedaría dominada por el ruido de
    un evento aislado (ADR-0168).
    """
    return _paralisis_serie_desde_eventos(
        _consejo_inventario_sesiones(), date.today())

# ── Colectores manuales ───────────────────────────────────────────────────────

def load_manuales() -> dict:
    if not MANUALES_PATH.exists():
        return {}
    with open(MANUALES_PATH, encoding="utf-8") as f:
        data = json.load(f)
    data.pop("_meta", None)
    return data


def fetch_manual(nombre: str, stale_days: int = STALE_MANUAL_DAYS) -> dict | None:
    manuales = load_manuales()
    entry = manuales.get(nombre)
    if entry is None:
        _warn(nombre, f"No encontrado en {MANUALES_PATH}")
        return None
    if entry.get("valor") is None:
        _warn(nombre, "valor = null en manuales.json")
        return None

    dias = _days_old(str(entry.get("fecha_dato", "")))
    return {
        **entry,
        "desactualizado": dias > stale_days,
    }


# ── Score ─────────────────────────────────────────────────────────────────────

def indice_rice(afirmativos: int, negativos: int) -> float | None:
    """Índice de Rice de cohesión (0-100): |afirm-neg|/(afirm+neg) * 100.
    Ausentes/abstenciones ya excluidos por el caller (no forman parte de la
    votación dividida). None si no hubo votos afirmativos ni negativos del
    bloque en esa acta (no aporta información de cohesión)."""
    total = afirmativos + negativos
    if total == 0:
        return None
    return round(abs(afirmativos - negativos) / total * 100.0, 2)


# Bloque propio de LLA en Diputados/Senado. Excluye DELIBERADAMENTE aliados
# ambiguos (ej. "Fuerzas del Cielo - Espacio Liberal F.C.E.") que no son el
# bloque propio — sumarlos infla artificialmente la cohesión medida.
BLOQUES_LLA = {"la libertad avanza", "libertad avanza"}


def es_bloque_lla(nombre_bloque: str) -> bool:
    return nombre_bloque.strip().lower() in BLOQUES_LLA


# ── Bloque del senador A LA FECHA de la votación (ADR-0400) ───────────────────
#
# El portal del Senado muestra en TODAS las actas el bloque ACTUAL de cada
# senador, no el que tenía el día en que votó: Luis Juez figura como La
# Libertad Avanza en las actas de 2024, cuando era del bloque PRO; Paoltroni
# figura en LLA en los quince meses en que estuvo expulsado. El registro
# versionado de pases corrige eso para cohesion_bloque (Senado),
# alineamiento_senadores_prov y votos_sobre_bancas (Senado). Un senador que no
# figura en el registro conserva el bloque que publica el acta. Diputados no lo
# necesita: el PDF de cada acta trae el bloque del día.
PASES_SENADORES_PATH = PROJECT_DIR / "data" / "politica" / "pases_senadores.json"
_PASES_SENADORES_MEMO: dict | None = None


def _clave_senador(nombre: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", nombre or "")
                         if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_tildes).strip().upper()


def cargar_pases_senadores(path: Path | None = None) -> dict:
    """{clave del senador: [(desde, hasta | None, bloque)]} desde el registro.
    Memoizado para la ruta por defecto; un registro ausente o roto es un error
    (sin él el bloque del Senado vuelve a ser el del portal, en silencio)."""
    global _PASES_SENADORES_MEMO
    if path is None and _PASES_SENADORES_MEMO is not None:
        return _PASES_SENADORES_MEMO
    datos = json.loads((path or PASES_SENADORES_PATH).read_text(encoding="utf-8-sig"))
    pases: dict = {}
    for p in datos["pases"]:
        pases.setdefault(_clave_senador(p["senador"]), []).append(
            (p["desde"], p.get("hasta"), p["bloque"]))
    if path is None:
        _PASES_SENADORES_MEMO = pases
    return pases


def bloque_senador_vigente(nombre: str, bloque_acta: str, fecha, pases: dict | None = None) -> str:
    """Bloque del senador el día `fecha` (date, datetime o 'YYYY-MM-DD'): el del
    tramo del registro de pases que la contiene, o el del acta si el senador no
    está en el registro o ningún tramo cubre la fecha."""
    if pases is None:
        pases = cargar_pases_senadores()
    tramos = pases.get(_clave_senador(nombre))
    if not tramos:
        return bloque_acta
    f = fecha.strftime("%Y-%m-%d") if hasattr(fecha, "strftime") else str(fecha)[:10]
    for desde, hasta, bloque in tramos:
        if desde <= f and (hasta is None or f <= hasta):
            return bloque
    return bloque_acta


def filas_senado_a_la_fecha(filas: list[dict], fecha, pases: dict | None = None) -> list[dict]:
    """Las filas de un acta del Senado con el bloque vigente a `fecha`."""
    if pases is None:
        pases = cargar_pases_senadores()
    return [{**f, "bloque": bloque_senador_vigente(f.get("nombre", ""), f["bloque"], fecha, pases)}
            for f in filas]


# ── Votaciones divididas (ADR-0401) ───────────────────────────────────────────
#
# cohesion_bloque promedia sólo las votaciones DIVIDIDAS: aquellas en que el
# lado perdedor de la cámara (el menor entre afirmativos y negativos) tuvo al
# menos UMBRAL_MINORIA_DIVIDIDA % de los votos emitidos (afirmativos +
# negativos). Una votación casi unánime no pone a prueba la disciplina del
# bloque y empujaba el promedio contra 100.
UMBRAL_MINORIA_DIVIDIDA = 10.0


def minoria_votacion(filas: list[dict]) -> float | None:
    """% de los votos emitidos (afirmativos + negativos) del lado perdedor de
    TODA la cámara en el acta. None si nadie votó por sí o por no."""
    afirm = sum(1 for f in filas if f["voto"] == "AFIRMATIVO")
    neg = sum(1 for f in filas if f["voto"] == "NEGATIVO")
    if afirm + neg == 0:
        return None
    return round(min(afirm, neg) / (afirm + neg) * 100.0, 2)


def es_votacion_dividida(minoria: float | None) -> bool:
    return minoria is not None and minoria >= UMBRAL_MINORIA_DIVIDIDA


def _minoria_acta_senado(html: str, filas: list[dict]) -> float | None:
    """Minoría de un acta del Senado sobre los 72: _parsear_acta descarta a
    quien figura con el bloque en blanco, que igual vota; _vsb_filas_senado no.
    Si la página no trae esa tabla, sobre las filas ya leídas."""
    return minoria_votacion(_vsb_filas_senado(html) or filas)


# Versión del detalle por acta que cachea descargar_series (cohesión de las dos
# cámaras y alineamiento): la 2 trae el bloque del Senado a la fecha (ADR-0400)
# y la minoría de cada votación (ADR-0401). Un año cerrado cacheado con otra
# versión se vuelve a pedir.
VERSION_DETALLE_ACTAS = 2


_RE_REDIRECT_ACTA = re.compile(r"redirectActa\((\d+),\s*(\d+),\s*'([^']*)'\)")
_RE_DISPLAY_NONE   = re.compile(r"display\s*:\s*none")  # el sitio real usa "display: none" (con
                                                          # espacio) — confirmado vía snapshot de
                                                          # Wayback Machine (ene-2026) del listado
                                                          # real de votaciones.hcdn.gob.ar; el
                                                          # substring "display:none" sin espacio
                                                          # (supuesto inicial del fixture) no
                                                          # matchea contra la marca real.

def _descubrir_actas(session: requests.Session, anio: int):
    """POST a /votaciones/search por año -> [{id, slug, fecha}] de cada acta
    nominal encontrada. Cada fila del listado trae la fecha en un
    <span style="display: none">YYYYMMDD</span> y el link de detalle en un
    onclick=redirectActa(id, ?, 'slug') — se emparejan por fila (no por regex
    global sobre toda la página) para no desalinear fecha/acta.
    Nota: en el sitio real (confirmado vía snapshot archivado) el 3er argumento
    de redirectActa (slug) viene SIEMPRE vacío ('') — no es un bug de parseo,
    es el dato real; no asumir slugs legibles aguas abajo.
    None si el request en sí falló (distinto de 'sin actas ese año' = [])."""
    try:
        r = session.post(f"{HCDN_VOTACIONES_BASE}/votaciones/search",
                          data={"anoSearch": str(anio)}, timeout=HTTP_TIMEOUT)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    actas = []
    vistos = set()
    for fila in soup.select("tr"):
        m = _RE_REDIRECT_ACTA.search(str(fila))
        span_fecha = fila.find("span", style=lambda s: s and _RE_DISPLAY_NONE.search(s))
        if not m or span_fecha is None:
            continue
        id_acta, _, slug = m.groups()
        if id_acta in vistos:
            continue
        try:
            fecha = datetime.strptime(span_fecha.get_text(strip=True), "%Y%m%d")
        except ValueError:
            continue
        vistos.add(id_acta)
        actas.append({"id": id_acta, "slug": slug, "fecha": fecha})
    return actas


# DORMIDO desde 2026-07-09 (ADR-0040): _descubrir_actas/_url_acta/_parsear_acta
# construían el listado vía la SPA de votaciones.hcdn.gob.ar, bloqueada por
# anti-bot (ADR-0037) -- fetch_cohesion_bloque ya no los llama, usa el
# endpoint PDF directo (_descubrir_actas_diputados_pdf y compañía, más abajo).
# Se conservan sin borrar (mismo criterio que las bandas de
# gobernadores_alineamiento): si el endpoint PDF alguna vez deja de andar,
# es la referencia de qué ya se probó del lado de la SPA.
def _url_acta(acta: dict) -> str:
    """Construye la URL de detalle de una acta. En producción el slug viene
    VACÍO en el 100% de las filas observadas (Tarea 4, HTML real archivado
    2026-01-15) — con slug vacío la URL real es /votacion/{id} (confirmado
    contra un snapshot real de Wayback Machine, id 5840, status 200), NO
    /votacion//{id}. Se soporta igual el caso con slug por si la fuente
    cambia en el futuro."""
    if acta.get("slug"):
        return f"/votacion/{acta['slug']}/{acta['id']}"
    return f"/votacion/{acta['id']}"


def _parsear_acta(html: str) -> list[dict]:
    """Parsea el HTML de una acta de votación nominal de Diputados ->
    [{nombre, bloque, provincia, voto}]. Ignora filas sin las columnas esperadas.

    Estructura REAL confirmada (Tarea 5, snapshot real de Wayback Machine
    2026-01-15, acta id 5840, tabla #myTable con 257 filas = las 257 bancas
    de la Cámara): cada fila tiene 6 <td> — foto (índice 0, sin texto),
    DIPUTADO/nombre (1), BLOQUE (2), PROVINCIA (3), "¿CÓMO VOTÓ?"/voto (4,
    anidado en un <span class="label ..."> dentro de <center>, no como texto
    directo del <td>), "¿QUÉ DIJO?" (5). La fila de <thead> tiene solo <th>
    (0 <td>) y queda afuera sola por el chequeo de longitud.

    Esto reemplaza la suposición original de 3 columnas
    (`<td>nombre</td><td class="ocultar">bloque</td><td>voto</td>`) que
    JAMÁS fue observada en vivo para Diputados (era inferencia por analogía
    con Senado y con el scraper de terceros Como_voto) — el HTML real de Diputados no
    tiene ninguna clase "ocultar" (0 ocurrencias en la página real).
    get_text(strip=True) extrae igual el voto aunque esté anidado en <span>.

    Senado, cotejo nominal 8-sep-2026: tabla #tabla con cinco columnas
    (foto, senador, bloque, provincia, voto), 72 filas por acta. Comparte los
    índices 1..4 que utiliza este parser; no es una tabla de tres columnas.

    parser="html.parser" (stdlib): lxml NO está en requirements.txt y
    rompería en CI (confirmado en la Tarea 4; mismo parser que ya usa
    fetch_cepa_movilizacion)."""
    soup = BeautifulSoup(html, "html.parser")
    filas = []
    for tr in soup.select("table tr"):
        celdas = tr.find_all("td")
        if len(celdas) < 5:
            continue
        nombre = celdas[1].get_text(strip=True)
        bloque = celdas[2].get_text(strip=True)
        provincia = celdas[3].get_text(strip=True)
        voto = celdas[4].get_text(strip=True).upper()
        if not nombre or not bloque:
            continue
        filas.append({"nombre": nombre, "bloque": bloque, "provincia": provincia, "voto": voto})
    return filas


# ── Diputados vía PDF directo (desbloquea ADR-0037, ver ADR-0040) ────────────
#
# votaciones.hcdn.gob.ar/pdf/acta/{id} sirve el PDF de cada acta SIN pasar
# por la SPA bloqueada -- verificado en vivo 2026-07-09: HTTP 200 directo,
# sin JS, sin anti-bot. El id es un contador GLOBAL secuencial (no por
# período): actas consecutivas de una misma sesión tienen ids consecutivos
# (confirmado: 5955-5959 son 5 votaciones de la sesión del 24-jun-2026); no
# hay listado público de ids↔fecha, así que el rango se descubre caminando
# el propio endpoint.
# Desde ~21-oct-2026 el sitio es estático: el PDF vive en /pdf/acta/{id}.pdf (sin
# la extensión da 404) y sólo quedan publicadas las actas desde el 6-feb-2025
# (id 5567); las anteriores devuelven 404 y sólo sobreviven en los cachés
# permanentes del repo. Con la ruta vieja el recorrido entero daba "sin actas".
_DIPUTADOS_ACTA_PDF_PATH = "/pdf/acta/{id}.pdf"
_DIPUTADOS_VOTOS_VALIDOS = {"AFIRMATIVO", "NEGATIVO", "ABSTENCION", "AUSENTE"}
_DIPUTADOS_UMBRAL_COLUMNA = 15.0   # puntos pdfplumber: separa columnas (~50-120pt) de palabras dentro de una columna (~2pt)


def _parsear_acta_diputados_pdf(contenido: bytes) -> list[dict]:
    """Parsea el PDF de una acta de votación nominal de Diputados (endpoint
    directo) -> [{nombre, bloque, provincia, voto}].

    El PDF no tiene una tabla con bordes que pdfplumber pueda detectar como
    tal (extract_tables() solo encuentra el bloque de metadata/encabezado,
    no la lista de votantes). Se agrupan palabras por fila (mismo `top`,
    redondeado a 1 decimal). Las filas con cuatro columnas bien separadas
    permiten inferir los inicios de columna de esa página. Luego se usan
    esas posiciones para todas las filas: un bloque largo puede dejar menos
    de 15 puntos antes de la provincia y no debe perderse por ese motivo.

    El título decorativo ("Honorable Cámara...") y la fila de encabezados de
    columna vienen con cada CARÁCTER duplicado (fuente en negrita simulada
    del generador de PDF) -- no se intenta arreglar eso, esas filas no
    forman 4 columnas limpias y quedan afuera solas. La línea de metadata
    repetida en cada página ("Acta Nº... Fecha:... Hora:...") SÍ arma 4
    columnas por casualidad -- se filtra exigiendo que la última columna sea
    un voto válido (_DIPUTADOS_VOTOS_VALIDOS), no por posición de página."""
    from statistics import median
    import argentinadatos_diputados as ad
    if isinstance(contenido, ad.ActaAD):
        return ad.filas(contenido.acta)

    filas = []
    paginas = []          # (renglones, inicios) de cada página
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        for pagina in pdf.pages:
            por_fila = {}
            for palabra in pagina.extract_words():
                clave = round(palabra["top"], 1)
                por_fila.setdefault(clave, []).append(palabra)
            renglones = []
            inicios = []
            for _, palabras in sorted(por_fila.items()):
                palabras.sort(key=lambda p: p["x0"])
                renglones.append(palabras)
                columnas, actual = [], [palabras[0]["text"]]
                posiciones = [palabras[0]["x0"]]
                for anterior, palabra in zip(palabras, palabras[1:]):
                    if palabra["x0"] - anterior["x1"] > _DIPUTADOS_UMBRAL_COLUMNA:
                        columnas.append(" ".join(actual))
                        actual = [palabra["text"]]
                        posiciones.append(palabra["x0"])
                    else:
                        actual.append(palabra["text"])
                columnas.append(" ".join(actual))
                if len(columnas) == 4 and columnas[-1].upper() in _DIPUTADOS_VOTOS_VALIDOS:
                    inicios.append(posiciones)
            paginas.append((renglones, inicios))
    # Una página sin ninguna fila de cuatro columnas limpias (p. ej. sólo las
    # abstenciones de bloques de nombre largo, que el acta agrupa en página
    # propia) toma las columnas del resto del acta, que son las mismas en todas
    # las páginas. Antes se salteaba entera y se perdían esos votos (acta 5894).
    todos = [p for _, inicios in paginas for p in inicios]
    if todos:
        limites_acta = [median(p[i] for p in todos) - 0.5 for i in (1, 2, 3)]
        for renglones, inicios in paginas:
            limites = ([median(p[i] for p in inicios) - 0.5 for i in (1, 2, 3)]
                       if inicios else limites_acta)
            for palabras in renglones:
                if palabras[-1]["text"].upper() not in _DIPUTADOS_VOTOS_VALIDOS:
                    continue
                # El voto es siempre la última palabra: su columna va centrada,
                # así que dónde empieza depende del largo de la palabra
                # (ABSTENCION arranca antes que NEGATIVO) y no sirve de límite.
                columnas = [[], [], []]
                for palabra in palabras[:-1]:
                    columna = sum(palabra["x0"] >= limite for limite in limites[:2])
                    columnas[columna].append(palabra["text"])
                if not all(columnas):
                    continue
                nombre, bloque, provincia = (" ".join(c) for c in columnas)
                voto = palabras[-1]["text"].upper()
                filas.append({"nombre": nombre, "bloque": bloque, "provincia": provincia, "voto": voto})
    return filas


def _diputados_acta_fecha(contenido: bytes) -> datetime | None:
    """Extrae la fecha ('Fecha: DD/MM/YYYY') del encabezado de metadata del
    PDF de una acta -- esa línea extrae limpia (sin duplicado de carácter),
    a diferencia del título decorativo."""
    import argentinadatos_diputados as ad
    if isinstance(contenido, ad.ActaAD):
        f = ad.fecha_local(contenido.acta)
        return datetime(f.year, f.month, f.day)
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        texto = pdf.pages[0].extract_text() or ""
    m = re.search(r"Fecha:\s*(\d{2}/\d{2}/\d{4})", texto)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%d/%m/%Y")
    except ValueError:
        return None


# Sentinelas del walk de actas de Diputados: un 404 genuino es un hueco de
# id (tolerable, la numeración puede saltearse) -- un fallo transitorio (red,
# 403 agotado, 5xx) NO es un hueco, y el backfill anual no debe congelar un
# año como "cerrado" si alguna acta falló por esto (quedaría un agujero
# permanente en la serie histórica y en la reconstrucción del ITCP).
_ACTA_NO_EXISTE = object()
_ACTA_FALLO = object()


# Cuántas actas de Diputados fallaron en esta corrida y cuántas líneas se
# imprimieron: con el endpoint caído un recorrido de cientos de ids imprimiría
# cientos de líneas iguales, así que se detalla a las primeras y el resto se
# resume al final (`_resumen_fallos_actas_diputados`).
_FALLOS_ACTAS_DIPUTADOS: dict = {"total": 0}
_MAX_AVISOS_ACTA = 3


def _avisar_fallo_acta_diputados(id_acta: int) -> None:
    _FALLOS_ACTAS_DIPUTADOS["total"] += 1
    if _FALLOS_ACTAS_DIPUTADOS["total"] > _MAX_AVISOS_ACTA:
        return
    url = _ULTIMO_FALLO_HTTP.get("url") or (
        HCDN_VOTACIONES_BASE + _DIPUTADOS_ACTA_PDF_PATH.format(id=id_acta))
    motivo = _ULTIMO_FALLO_HTTP.get("motivo") or "sin respuesta"
    print(f"[WARN] {CINTURON}.desafios_legislativos: acta {id_acta} de Diputados inaccesible — "
          f"{url} → {motivo}")


def _resumen_fallos_actas_diputados() -> None:
    n = _FALLOS_ACTAS_DIPUTADOS["total"]
    if n:
        print(f"[WARN] {CINTURON}.desafios_legislativos: {n} descarga(s) de actas de Diputados "
              f"fallaron en esta corrida (detalle de las primeras {_MAX_AVISOS_ACTA} arriba)")


def _diputados_acta_pdf(session: requests.Session, id_acta: int):
    """GET pausado del PDF de una acta puntual. Devuelve los bytes del PDF,
    `_ACTA_NO_EXISTE` si el servidor respondió 404 (hueco de id genuino), o
    `_ACTA_FALLO` si el request falló de forma transitoria (error de red,
    403 agotado, 5xx) -- los callers que cachean por año necesitan la
    distinción para no congelar un fallo como si fuera un hueco."""
    _registrar_fallo_http(None, None)
    path = _DIPUTADOS_ACTA_PDF_PATH.format(id=id_acta)
    r = _paced_get(session, HCDN_VOTACIONES_BASE, path, aceptar_404=True)
    if r is None:
        alternativa = _acta_diputados_argentinadatos(id_acta)
        if alternativa is not None:
            return alternativa
        _avisar_fallo_acta_diputados(id_acta)
        return _ACTA_FALLO
    if r.status_code == 404:
        return _ACTA_NO_EXISTE
    return r.content


def _acta_diputados_argentinadatos(id_acta: int):
    """El acta desde ArgentinaDatos cuando el sitio de la Cámara no la da
    (ADR-0434): `ActaAD` si existe, `_ACTA_NO_EXISTE` si ArgentinaDatos tiene
    la numeración y ese id no está (hueco o todavía no hubo esa votación), None
    si ArgentinaDatos tampoco responde."""
    import argentinadatos_diputados as ad
    try:
        acta = ad.buscar_acta(id_acta)
        maximo = ad.maximo_id()
    except (requests.RequestException, ValueError) as e:
        print(f"  [WARN] acta {id_acta} de Diputados: ArgentinaDatos tampoco responde ({e})")
        return None
    if acta is not None:
        return ad.ActaAD(acta)
    return _ACTA_NO_EXISTE if maximo else None


# Caché PERMANENTE por acta (id -> {fecha, rice}): a diferencia de los
# stores "por año" de Senado/alineamiento (donde el año en curso se
# re-pide siempre porque pueden aparecer actas nuevas), acá el caché es a
# nivel de ACTA INDIVIDUAL -- una vez publicada, un acta nunca cambia de
# fecha ni de resultado, así que cachearla para siempre es seguro y barato.
# Sin este caché, cada corrida (live O backfill) volvía a descargar y
# parsear el mismo PDF de siempre -- hallazgo real 2026-07-09: sin caché,
# el backfill anual completo (4 años) tardó ~35 minutos extra en el
# pipeline; con caché, cada acta se descarga una sola vez en la vida del
# proyecto, sea cual sea cuántas veces se llame a fetch_cohesion_bloque o
# fetch_cohesion_bloque_diputados_actas_anio después.
DIPUTADOS_COHESION_CACHE_PATH = Path(__file__).resolve().parents[1] / "data" / "politica" / "cohesion_bloque_diputados_actas_cache.json"


def _cargar_cache_cohesion_diputados() -> dict:
    try:
        return json.loads(DIPUTADOS_COHESION_CACHE_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}


# Minoría de cada acta de Diputados ya cacheada antes de ADR-0401, cuando la
# caché por acta guardaba sólo el Rice: id -> % del lado perdedor de la cámara.
# Sale de los PDF de cada acta (los anteriores al 6-feb-2025, que el portal ya no
# sirve, desde su copia en el Internet Archive). Las actas nuevas guardan la
# minoría en la caché misma. Un acta sin minoría en ninguno de los dos lados no
# entra al promedio de votaciones divididas.
DIPUTADOS_MINORIA_SEMILLA_PATH = (Path(__file__).resolve().parents[1] / "data" / "politica"
                                  / "cohesion_bloque_diputados_minoria.json")
_MINORIAS_SEMILLA_MEMO: dict | None = None


def _minorias_diputados_semilla() -> dict:
    global _MINORIAS_SEMILLA_MEMO
    if _MINORIAS_SEMILLA_MEMO is None:
        try:
            datos = json.loads(DIPUTADOS_MINORIA_SEMILLA_PATH.read_text(encoding="utf-8-sig"))
            _MINORIAS_SEMILLA_MEMO = datos.get("minorias", {})
        except (OSError, json.JSONDecodeError):
            _MINORIAS_SEMILLA_MEMO = {}
    return _MINORIAS_SEMILLA_MEMO


def _guardar_cache_cohesion_diputados(cache: dict) -> None:
    DIPUTADOS_COHESION_CACHE_PATH.write_text(
        json.dumps(cache, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _acta_diputados_cacheada(session: requests.Session, id_acta: int, cache: dict) -> dict | None:
    """{"fecha": datetime, "rice": float | None} de una acta, mirando
    primero `cache` (dict mutable id-str -> {"fecha": "YYYY-MM-DD", "rice":
    float | None}) antes de pedir red. Si no está cacheada, descarga+parsea
    y la agrega a `cache`, persistiendo a disco DE INMEDIATO (no al final
    del walk que la llama) -- un backfill completo camina cientos de ids a
    ~0,3s/request (varios minutos reales), y si se corta a mitad de camino
    (timeout de CI, corrida manual interrumpida) el trabajo ya hecho no
    puede perderse: la próxima corrida debe retomar desde donde quedó, no
    desde cero. Se cachea SIEMPRE que se pudo leer la fecha, con rice=None
    cuando el bloque LLA no aporta señal (empate o sin presentes), para que
    un walk repetido nunca vuelva a descargar la misma acta. None si la
    acta no existe (404, hueco de id genuino); `_ACTA_FALLO` si no se pudo
    interpretar su fecha o la descarga falló (red, 403 agotado) --
    el backfill anual usa la distinción para no cachear un
    año con agujeros. Ninguno de esos casos se cachea."""
    clave = str(id_acta)
    if clave in cache:
        entrada = cache[clave]
        minoria = entrada.get("minoria", _minorias_diputados_semilla().get(clave))
        return {"fecha": datetime.strptime(entrada["fecha"], "%Y-%m-%d"), "rice": entrada["rice"],
                "minoria": minoria}
    contenido = _diputados_acta_pdf(session, id_acta)
    if contenido is _ACTA_FALLO:
        return _ACTA_FALLO
    if contenido is _ACTA_NO_EXISTE:
        return None
    if contenido is None:
        return _ACTA_FALLO
    fecha = _diputados_acta_fecha(contenido)
    if fecha is None:
        from cotejo_manual import fecha_acta_verificada, registrar
        verificada = fecha_acta_verificada(id_acta)
        if verificada is None:
            registrar("cohesion_bloque", f"acta {id_acta}",
                      "El PDF del acta no trae una fecha legible y sin fecha no acredita "
                      "cobertura: el walk queda incompleto y bloqueo_sostenido y "
                      "desafios_legislativos no se refrescan. Cotejar la fecha en la página de "
                      "votaciones de Diputados y documentarla con su fuente en "
                      "data/politica/actas_diputados_fechas_verificadas.json; no se estima.",
                      HCDN_VOTACIONES_BASE + _DIPUTADOS_ACTA_PDF_PATH.format(id=id_acta))
            return _ACTA_FALLO
        fecha = datetime(verificada.year, verificada.month, verificada.day)
    filas = _parsear_acta_diputados_pdf(contenido)
    afirm = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "AFIRMATIVO")
    neg = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "NEGATIVO")
    rice = indice_rice(afirm, neg)
    minoria = minoria_votacion(filas)
    cache[clave] = {"fecha": fecha.strftime("%Y-%m-%d"), "rice": rice, "minoria": minoria}
    _guardar_cache_cohesion_diputados(cache)
    return {"fecha": fecha, "rice": rice, "minoria": minoria}


# El avance de _diputados_acta_id_maximo tolera huecos de numeración: la
# numeración real de actas NO es contigua — 101 huecos internos en el caché
# 4694..5959, con anchos de hasta 202 ids (4897→5100; luego 72, 35, 34, 33)
# y verificado EN VIVO 2026-07-11 que esos rangos devuelven 404 real, no un
# PDF sin fecha. "Primer 404 = final" perdía toda acta nueva publicada
# después de un hueco. El margen dobla el hueco máximo observado; el costo
# (~450 probeos pacientes al agotar la búsqueda) se paga UNA vez por proceso
# gracias a la memoización de abajo.
_MARGEN_HUECOS_ID = 450
_TOPE_AVANCE_ID = 2000

# Memo por PROCESO del id máximo descubierto: politica.py (card live) y
# descargar_series.py (4 backfills anuales) llaman al descubrimiento varias
# veces por corrida — el máximo no cambia dentro de un mismo proceso, y sin
# memo el probeo terminal de ~450 requests se pagaría por cada llamada. Solo
# se memoiza un resultado exitoso (int): un None (fallo transitorio) debe
# reintentar en la próxima llamada.
_ID_MAXIMO_MEMO: dict = {}

# Persistencia del descubrimiento por DÍA: el cron corre politica.py y
# descargar_series.py como PROCESOS separados en el mismo job, así que el
# memo de proceso no evita pagar dos veces el probeo terminal (~450 requests
# ≈ 2-3 min cada uno) — y el job ya roza su timeout (corridas reales de
# 19m32s/20m2s contra una cota de 20). Solo se persiste un descubrimiento
# EXITOSO y con fecha: al día siguiente se re-descubre (la numeración
# avanza), y un None o una exploración parcial nunca se persisten.
DIPUTADOS_ID_MAXIMO_STORE = Path(__file__).resolve().parents[1] / "data" / "politica" / "id_maximo_diputados.json"


def _hoy_buenos_aires() -> str:
    """Fecha calendario de referencia del proyecto (ART, UTC-3 fijo, sin
    horario de verano) como YYYY-MM-DD. El runner del cron vive en UTC: con
    datetime.now() a secas, un workflow_dispatch entre 00:00 y 02:59 UTC
    (todavía el día ANTERIOR en Argentina) sellaría el store con la fecha
    UTC nueva y el cron de las 03:00 UTC reutilizaría ese máximo sin
    redescubrir (hallazgo de octava pasada de revisión). Fallback a la hora
    local de la máquina si la base de zonas horarias no está disponible
    (Windows sin el paquete tzdata)."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def _acta_o_cacheada(session: requests.Session, id_acta: int, cache: dict):
    """Como _diputados_acta_pdf, pero un fallo de red sobre un acta que ya está
    en el caché permanente cuenta como existente: el acta se leyó antes, así que
    existe. Nov-2026: la 6026 daba ReadTimeout desde CI y, sin el máximo,
    votos_sobre_bancas no leía nada aunque el acta estuviera cacheada. Un 404
    sigue mandando (un id corrupto en el caché no se inventa como acta)."""
    contenido = _diputados_acta_pdf(session, id_acta)
    if contenido is _ACTA_FALLO and str(id_acta) in cache:
        return b"%PDF"
    return contenido


def _diputados_acta_id_maximo(session: requests.Session, desde_id: int = 5959,
                              tolerar_fallo_al_avanzar: bool = False) -> int | None:
    """Encuentra el id de acta más reciente disponible, caminando desde
    `desde_id` (semilla conocida: 5959 = 24-jun-2026, verificado en vivo
    2026-07-09). Si la semilla ya no existe (quedó vieja), retrocede de a
    50 hasta encontrar un id válido; desde ahí avanza de a uno tolerando
    hasta _MARGEN_HUECOS_ID ids consecutivos sin acta (la numeración real
    tiene huecos, ver arriba) antes de dar por encontrado el máximo.

    None si ni retrocediendo se encuentra un id válido, si CUALQUIER probeo
    falla de forma transitoria (_ACTA_FALLO: con un fallo en el medio no se
    puede saber dónde termina la numeración, y un máximo subestimado haría
    que el walk anual cachee un año sin sus actas de arriba), o si el avance
    supera _TOPE_AVANCE_ID ids nuevos (endpoint patológico que responde 200
    a cualquier id).

    El punto de partida efectivo es el MAYOR entre `desde_id` (semilla
    estática de respaldo) y el id más alto ya presente en el caché por acta:
    así el arranque, el probeo y su tope acompañan el crecimiento real de la
    numeración. Con la semilla fija sola, cada corrida re-descargaba todos
    los ids posteriores a la semilla y, con el paso de las sesiones, el
    flujo normal habría alcanzado el tope y devuelto None para siempre
    (hallazgo de cuarta pasada de revisión).

    Caso extremo documentado: si la numeración avanzara más de
    _TOPE_AVANCE_ID ids sin que ninguna corrida lo registre (colector caído
    por meses), el descubrimiento devolvería None con WARN y haría falta
    subir la semilla estática a mano."""
    if "valor" in _ID_MAXIMO_MEMO:
        return _ID_MAXIMO_MEMO["valor"]
    hoy_str = _hoy_buenos_aires()
    try:
        store = json.loads(DIPUTADOS_ID_MAXIMO_STORE.read_text(encoding="utf-8-sig"))
        if store.get("descubierto") == hoy_str and isinstance(store.get("maximo"), int):
            # Descubrimiento de HOY hecho por otro proceso de la misma
            # corrida (o una corrida manual previa del día): se reusa. Las
            # actas se publican con rezago, así que congelar el máximo por
            # un día calendario no pierde nada en la práctica.
            _ID_MAXIMO_MEMO["valor"] = store["maximo"]
            return store["maximo"]
    except (OSError, json.JSONDecodeError):
        pass
    cache = _cargar_cache_cohesion_diputados()
    ultimo_conocido = max((int(k) for k in cache if str(k).isdigit()), default=0)
    arranques = [max(desde_id, ultimo_conocido)]
    if arranques[0] > desde_id:
        # Respaldo: el máximo cacheado no se valida contra nada, así que una
        # entrada corrupta/manual con un id inverosímilmente alto agotaría el
        # retroceso sin tocar el rango real. En ese caso se reintenta UNA vez
        # desde la semilla estática, en vez de devolver None para siempre
        # (el caché persistente impediría la recuperación automática).
        arranques.append(desde_id)
    actual = 0
    for arranque in arranques:
        actual = arranque
        intentos = 0
        while actual > 0:
            contenido = _acta_o_cacheada(session, actual, cache)
            if contenido is _ACTA_FALLO:
                return None
            if isinstance(contenido, bytes):
                break
            actual -= 50
            intentos += 1
            if intentos > 200:   # ~10000 ids de margen -- corta un loop patológico
                actual = 0
                break
        if actual > 0:
            break
    if actual <= 0:
        return None

    maximo = actual
    sonda = actual
    huecos_seguidos = 0
    while huecos_seguidos < _MARGEN_HUECOS_ID:
        sonda += 1
        if sonda - actual > _TOPE_AVANCE_ID:
            print(f"  [WARN] _diputados_acta_id_maximo: más de {_TOPE_AVANCE_ID} ids nuevos "
                  f"desde {actual} -- sospechoso, no se determina el máximo")
            return None
        contenido = _acta_o_cacheada(session, sonda, cache)
        if contenido is _ACTA_FALLO:
            if tolerar_fallo_al_avanzar:
                # Nov-2026: desde CI el servidor de Diputados se cuelga con ids
                # que todavía no existen (desde la Mac contesta 404 al instante).
                # Para votos_sobre_bancas, que cachea acta por acta, alcanza con
                # el máximo leído: un acta nueva entra la noche en que conteste.
                # No se memoiza ni se persiste, así la próxima corrida reintenta.
                print(f"  [WARN] _diputados_acta_id_maximo: el acta {sonda} no contestó; "
                      f"se toma {maximo} como la más reciente")
                return maximo
            return None
        if isinstance(contenido, bytes):
            maximo = sonda
            huecos_seguidos = 0
        else:
            huecos_seguidos += 1
    _ID_MAXIMO_MEMO["valor"] = maximo
    try:
        DIPUTADOS_ID_MAXIMO_STORE.parent.mkdir(parents=True, exist_ok=True)
        DIPUTADOS_ID_MAXIMO_STORE.write_text(json.dumps(
            {"maximo": maximo, "sondeado_hasta": sonda, "descubierto": hoy_str},
            indent=2), encoding="utf-8")
    except OSError:
        pass   # persistencia best-effort: el memo del proceso igual sirve
    return maximo


def fetch_cohesion_bloque_diputados_actas_anio(anio: int) -> list | None:
    """Detalle CRUDO de cohesión por acta de Diputados de TODO el año dado
    (sin recortar por ventana de días), vía el endpoint PDF directo --
    mismo shape que fetch_cohesion_bloque_senado_actas_anio (Senado):
    [{"fecha": "YYYY-MM-DD", "rice": float}, ...], una fila por acta con
    señal (votos del bloque LLA, no empatados). Existe para el backfill
    mensual (descargar_series.py) con el mismo patrón que Senado.

    A diferencia de Senado (que tiene un listado liviano por año), acá no
    hay forma de pedir "solo este año" -- camina hacia atrás desde el id
    más reciente HOY, así que llamar esta función para 2023..2026 en
    cualquier orden vuelve a caminar por los años ya vistos en llamadas
    anteriores. Eso es barato gracias a _acta_diputados_cacheada (caché
    PERMANENTE por acta, ver ahí) -- cada acta se descarga una sola vez,
    las siguientes veces que el walk la vuelve a pisar es solo un lookup
    de diccionario.

    Si la descarga de ALGUNA acta falla de forma transitoria (_ACTA_FALLO,
    distinto de un hueco de id genuino), devuelve None (detalle incompleto):
    el caller cachea años cerrados como inmutables y un año con agujeros
    contaminaría la serie histórica para siempre. El caché por acta igual
    retiene lo ya descargado, así que la corrida siguiente solo paga las
    actas que faltan."""
    MARGEN_SALIDA = 5
    session = _hcdn_votaciones_session()
    id_maximo = _diputados_acta_id_maximo(session)
    if id_maximo is None:
        return None

    cache = _cargar_cache_cohesion_diputados()
    detalle = []
    fallidas = 0
    fuera_de_anio_seguidas = 0
    id_actual = id_maximo
    while id_actual > 0 and fuera_de_anio_seguidas < MARGEN_SALIDA:
        entrada = _acta_diputados_cacheada(session, id_actual, cache)
        id_actual -= 1
        if entrada is _ACTA_FALLO:
            # fallo transitorio: el acta existe pero no se pudo leer AHORA.
            # No se puede saber de qué año es, así que el resultado completo
            # queda incompleto -- se termina el walk igual (para aprovechar
            # el caché por acta de lo que sí se pudo leer) pero se devuelve
            # None: el caller NO debe congelar este año con un agujero.
            fallidas += 1
            continue
        if entrada is None:
            continue   # hueco de id genuino (404) o sin fecha -- no cuenta como "fuera de año"
        if entrada["fecha"].year > anio:
            continue   # todavía viajando desde HOY hacia el año pedido -- no cuenta como salida
        if entrada["fecha"].year < anio:
            fuera_de_anio_seguidas += 1
            continue
        fuera_de_anio_seguidas = 0
        if entrada["rice"] is not None:
            detalle.append({"fecha": entrada["fecha"].strftime("%Y-%m-%d"), "rice": entrada["rice"],
                            "minoria": entrada.get("minoria"), "v": VERSION_DETALLE_ACTAS})

    if fallidas:
        print(f"  [WARN] cohesion_bloque_diputados_actas_anio {anio}: "
              f"{fallidas} actas con descarga fallida -- detalle incompleto, no se devuelve")
        return None
    return detalle


def fetch_cohesion_bloque(anio: int | None = None, dias_ventana: int = 90) -> dict | None:
    """Cohesión del bloque LLA en Diputados: índice de Rice promedio sobre
    las actas nominales DIVIDIDAS (la minoría de la cámara tuvo al menos
    UMBRAL_MINORIA_DIVIDIDA % de los votos, ADR-0401) con votos de LLA de los
    últimos `dias_ventana` días.

    Desde 2026-07-09 (ADR-0040) usa el endpoint PDF directo
    (votaciones.hcdn.gob.ar/pdf/acta/{id}), NO la SPA bloqueada por
    anti-bot (ADR-0037) que usaban _descubrir_actas/_url_acta/_parsear_acta
    (dormidas más arriba). No hay listado id↔fecha para este endpoint, así
    que camina hacia atrás desde el id más reciente descargando cada acta
    -- se corta a los MARGEN_SALIDA actas seguidas fuera de la ventana en
    vez de solo por fecha de la última, para tolerar algún id fuera de
    orden sin perder actas más viejas que sí caen en la ventana.

    `anio`/`dias_ventana=366` para backfill de un año pasado usan
    fetch_cohesion_bloque_diputados_actas_anio + descargar_series (mismo
    patrón que cohesion_bloque_senado) -- ESTA función solo sirve bien el
    caso live (año en curso, ventana de 90 días); para años pasados
    `_diputados_acta_id_maximo` seguiría ancladando al id de HOY, no al de
    fin de `anio`, así que no se soporta acá.

    Desde 2026-07-09 usa la caché permanente por acta
    (_acta_diputados_cacheada) en vez de descargar cada acta sin registro:
    en una corrida repetida (cron nocturno incluido) solo las actas nuevas
    desde la última corrida pagan una descarga real.

    Devuelve None SOLO si no se pudo determinar el id más reciente (el
    endpoint en sí falló) — 'sin votos en la ventana' (receso legislativo)
    es un resultado válido con valor=None pero corrida_exitosa_en seteado."""
    anio = anio or datetime.now().year
    session = _hcdn_votaciones_session()
    id_maximo = _diputados_acta_id_maximo(session)
    if id_maximo is None:
        print(f"[WARN] {CINTURON}.desafios_legislativos: no se pudo determinar el acta más "
              f"reciente de Diputados (ver líneas anteriores); el recorrido no corre")
        return None

    # Referencia SIEMPRE a medianoche: el backfill mensual ancla sus ventanas
    # a medianoche del fin de mes, y con la hora del día incluida una acta
    # fechada exactamente `dias_ventana` días atrás quedaba fuera de la card
    # pero dentro de la serie (borde inconsistente entre las dos vistas).
    hoy = datetime.now()
    referencia = (datetime(hoy.year, hoy.month, hoy.day)
                  if anio == hoy.year else datetime(anio, 12, 31))
    limite = referencia - timedelta(days=dias_ventana)

    MARGEN_SALIDA = 5
    cache = _cargar_cache_cohesion_diputados()
    detalle = []
    fuera_de_ventana_seguidas = 0
    id_actual = id_maximo
    recorrido_completo = True
    while id_actual > 0 and fuera_de_ventana_seguidas < MARGEN_SALIDA:
        entrada = _acta_diputados_cacheada(session, id_actual, cache)
        id_actual -= 1
        if entrada is _ACTA_FALLO:
            recorrido_completo = False
        if entrada is None or entrada is _ACTA_FALLO:
            # hueco en la numeración, PDF ilegible o fallo transitorio -- el
            # valor live es best-effort (se recalcula entero cada corrida,
            # no se congela), así que acá el fallo solo se saltea.
            continue
        if entrada["fecha"] > referencia:
            continue
        if entrada["fecha"] < limite:
            fuera_de_ventana_seguidas += 1
            continue
        fuera_de_ventana_seguidas = 0
        if entrada["rice"] is not None and es_votacion_dividida(entrada.get("minoria")):
            detalle.append((entrada["fecha"], entrada["rice"]))

    fecha_max = max((f for f, _ in detalle), default=None)
    return {
        "valor": round(sum(r for _, r in detalle) / len(detalle), 1) if detalle else None,
        "unidad": ("% cohesión (índice de Rice), promedio de las votaciones divididas (la minoría "
                   "tuvo al menos 10 % de los votos) de los últimos 90 días"),
        "fuente": "Votaciones nominales de la Cámara de Diputados — elaboración CIGOB",
        "fecha_dato": fecha_max.strftime("%Y-%m-%d") if fecha_max else None,
        "n_actas": len(detalle),
        "corrida_exitosa_en": datetime.now().strftime("%Y-%m-%d"),
        "recorrido_completo": recorrido_completo,
        "desactualizado": False,
    }


_RE_DETALLE_ACTA_SENADO = re.compile(r"/votaciones/detalleActa/(\d+)")


def _descubrir_actas_senado(session: requests.Session, anio: int):
    """POST a /votaciones/actas (listado con fecha en <span style="display:none">
    YYYYMMDD</span> y link <a href="/votaciones/detalleActa/{id}">) ->
    [{id, fecha}] del año dado. Estructura confirmada en vivo (Senado, HTML
    server-side, sin headless browser). parser="html.parser": lxml no está en
    requirements.txt (Tarea 4 del plan de cohesion_bloque). Reusa
    _RE_DISPLAY_NONE (mismo plan, Tarea 4) en vez de un match exacto de
    "display:none" — la Tarea 4 confirmó que el HTML real de HCDN usa
    "display: none" CON espacio; dado que Senado es la misma familia de sitios
    de gobierno, no asumir que acá sí será sin espacio sin verificarlo en vivo
    (ver Step de verificación más abajo).

    FIX (auditoría 2026-07-08): un GET plano a esta URL siempre devuelve el
    listado del año EN CURSO -- el filtro `fecha.year != anio` de abajo
    descartaba todo cuando `anio` era un año pasado, y el backfill
    'funcionaba' produciendo 1 solo punto real (el año en curso). Verificado
    en vivo: el sitio acepta POST con busqueda_actas[anio]=<año> y devuelve el
    listado real de ESE año (26 actas en 2023, 91 en 2024, 95 en 2025, sin
    bloqueo anti-bot, a diferencia de HCDN Diputados)."""
    r = _paced_post(session, SENADO_BASE, "/votaciones/actas",
                     data={"busqueda_actas[anio]": str(anio)})
    if r is None:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    actas = []
    vistos = set()
    for fila in soup.select("tr"):
        link = fila.find("a", href=_RE_DETALLE_ACTA_SENADO)
        span_fecha = fila.find("span", style=lambda s: s and _RE_DISPLAY_NONE.search(s))
        if link is None or span_fecha is None:
            continue
        m = _RE_DETALLE_ACTA_SENADO.search(link["href"])
        if not m:
            continue
        id_acta = m.group(1)
        try:
            fecha = datetime.strptime(span_fecha.get_text(strip=True), "%Y%m%d")
        except ValueError:
            continue
        if fecha.year != anio or id_acta in vistos:
            continue
        vistos.add(id_acta)
        actas.append({"id": id_acta, "fecha": fecha})
    return actas


def _descubrir_actas_senado_ventana(session, limite: datetime, referencia: datetime):
    """Actas de TODOS los años que cruza la ventana [limite, referencia],
    sin repetidas. Antes la card pedía sólo las del año de `anio`, y entre
    enero y marzo la ventana de 90 días se cortaba el 1 de enero mientras la
    serie histórica (que junta todos los años) seguía mirando diciembre.
    None si falla el listado de cualquiera de los años."""
    actas, vistos = [], set()
    for a in range(limite.year, referencia.year + 1):
        parte = _descubrir_actas_senado(session, a)
        if parte is None:
            return None
        for acta in parte:
            if acta["id"] not in vistos:
                vistos.add(acta["id"])
                actas.append(acta)
    return actas


def fetch_cohesion_bloque_senado(anio: int | None = None, dias_ventana: int = 90) -> dict | None:
    """Cohesión del bloque LLA en el Senado — mismo índice de Rice que
    fetch_cohesion_bloque, indicador COMPLEMENTARIO (otra cámara, otra
    composición de bloque): nunca reemplaza al de Diputados.

    La ventana de recencia se ancla a HOY para el año en curso, y al 31 de
    diciembre de `anio` para años pasados (backfill) — mismo fix aplicado en
    fetch_cohesion_bloque (Tarea 6, cross-fix del plan de Diputados): anclar
    siempre a datetime.now() hacía el backfill de años pasados estructuralmente
    imposible (hallazgo de revisión de esta tarea, mismo bug reintroducido por
    el brief)."""
    anio = anio or datetime.now().year
    session = _hcdn_votaciones_session()

    # Referencia SIEMPRE a medianoche: el backfill mensual ancla sus ventanas
    # a medianoche del fin de mes, y con la hora del día incluida una acta
    # fechada exactamente `dias_ventana` días atrás quedaba fuera de la card
    # pero dentro de la serie (borde inconsistente entre las dos vistas).
    hoy = datetime.now()
    referencia = (datetime(hoy.year, hoy.month, hoy.day)
                  if anio == hoy.year else datetime(anio, 12, 31))
    limite = referencia - timedelta(days=dias_ventana)
    actas = _descubrir_actas_senado_ventana(session, limite, referencia)
    if actas is None:
        return None
    detalle = []
    for acta in actas:
        if not limite <= acta["fecha"] <= referencia:
            continue
        r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
        if r is None:
            return None  # Una lectura parcial no es una actualización del indicador.
        filas = _parsear_acta(r.text)
        if not filas:
            return None  # HTTP 200 sin votos tampoco acredita una lectura completa.
        minoria = _minoria_acta_senado(r.text, filas)
        filas = filas_senado_a_la_fecha(filas, acta["fecha"])   # ADR-0400
        afirm = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "AFIRMATIVO")
        neg = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "NEGATIVO")
        rice = indice_rice(afirm, neg)
        if rice is not None:
            detalle.append({"fecha": acta["fecha"].strftime("%Y-%m-%d"), "rice": rice, "minoria": minoria})
    # Misma agregación que la serie histórica (ADR-0401: sólo votaciones divididas).
    agregado = _agregar_cohesion_ventana(detalle, referencia, dias_ventana)

    return {
        "valor": agregado["valor"] if agregado else None,
        "unidad": ("% cohesión (índice de Rice, Senado), promedio de las votaciones divididas "
                   "(la minoría tuvo al menos 10 % de los votos) de los últimos 90 días"),
        "fuente": "Votaciones nominales del Senado — elaboración CIGOB",
        "fecha_dato": agregado["fecha_dato"] if agregado else None,
        "n_actas": agregado["n_actas"] if agregado else 0,
        "corrida_exitosa_en": datetime.now().strftime("%Y-%m-%d"),
        "desactualizado": False,
    }


def fetch_cohesion_bloque_senado_actas_anio(anio: int) -> list | None:
    """Detalle CRUDO de cohesión por acta de TODO el año dado (sin recortar
    por ventana de días): [{"fecha": "YYYY-MM-DD", "rice": float}, ...], una
    fila por acta con señal (votos AFIRMATIVO/NEGATIVO del bloque LLA, no
    empatados). Mismo criterio que fetch_alineamiento_senadores_actas_anio:
    factorizada de fetch_cohesion_bloque_senado sin modificarla (el valor
    live sigue pidiendo solo las actas dentro de su ventana de 90 días) --
    existe para el backfill mensual (descargar_series.fetch_cohesion_bloque_senado_mensual),
    que necesita derivar múltiples ventanas de 90 días sin re-scrapear el
    Senado por cada mes.

    Si el detalle de ALGUNA acta del listado falla, devuelve None (detalle
    incompleto): el caller cachea años cerrados como inmutables y un año
    con agujeros contaminaría la serie histórica para siempre."""
    session = _hcdn_votaciones_session()
    actas = _descubrir_actas_senado(session, anio)
    if actas is None:
        return None
    detalle = []
    fallidas = 0
    for acta in actas:
        r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
        if r is None:
            # Cada acta viene del listado oficial del año: su detalle DEBE
            # existir, así que esto es un fallo transitorio, no un hueco.
            fallidas += 1
            continue
        filas = _parsear_acta(r.text)
        if not filas:
            fallidas += 1
            continue
        minoria = _minoria_acta_senado(r.text, filas)
        filas = filas_senado_a_la_fecha(filas, acta["fecha"])   # ADR-0400
        afirm = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "AFIRMATIVO")
        neg = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "NEGATIVO")
        rice = indice_rice(afirm, neg)
        if rice is not None:
            detalle.append({"fecha": acta["fecha"].strftime("%Y-%m-%d"), "rice": rice,
                            "minoria": minoria, "v": VERSION_DETALLE_ACTAS})
    if fallidas:
        print(f"  [WARN] cohesion_bloque_senado_actas_anio {anio}: "
              f"{fallidas} actas con detalle fallido -- detalle incompleto, no se devuelve")
        return None
    return detalle


def _agregar_cohesion_ventana(detalle: list[dict], referencia: datetime, dias_ventana: int) -> dict | None:
    """Agrega el detalle crudo por acta (fetch_cohesion_bloque_senado_actas_anio,
    de uno o más años) dentro de la ventana [referencia − dias_ventana,
    referencia] y devuelve {valor, fecha_dato, n_actas}, o None si ninguna
    acta cae en la ventana. Misma fórmula que fetch_cohesion_bloque_senado
    (promedio simple del índice de Rice entre las actas con señal) --
    factorizada acá para que el backfill mensual pueda recalcularla para
    cada fin de mes sin duplicar la matemática ni volver a pedir red.
    Sólo entran las votaciones divididas (ADR-0401): una fila sin minoría
    (detalle de antes de esa versión) no entra."""
    limite = referencia - timedelta(days=dias_ventana)
    indices = []
    fecha_max = None
    for fila in detalle:
        fecha = datetime.strptime(fila["fecha"], "%Y-%m-%d")
        if fecha < limite or fecha > referencia:
            continue
        if not es_votacion_dividida(fila.get("minoria")):
            continue
        indices.append(fila["rice"])
        fecha_max = fecha if fecha_max is None else max(fecha_max, fecha)
    if not indices:
        return None
    return {
        "valor": round(sum(indices) / len(indices), 1),
        "fecha_dato": fecha_max.strftime("%Y-%m-%d"),
        "n_actas": len(indices),
    }


def _alineamiento_por_provincia(filas: list[dict]) -> dict:
    """Dada la lista de filas de UNA acta (nombre/bloque/provincia/voto),
    devuelve {provincia: (coincidencias, total)} solo para las provincias que
    tienen AL MENOS 1 senador no-LLA en esa acta. La posición del oficialismo
    en esa acta es el voto mayoritario de los senadores del bloque LLA
    (cualquier provincia); si LLA no tiene votos claros (empate o sin
    senadores LLA presentes) esa acta no aporta señal, se devuelve {}."""
    afirm_lla = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "AFIRMATIVO")
    neg_lla = sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "NEGATIVO")
    if afirm_lla == neg_lla:
        return {}
    posicion_lla = "AFIRMATIVO" if afirm_lla > neg_lla else "NEGATIVO"

    resultado = {}
    for f in filas:
        if es_bloque_lla(f["bloque"]) or f["voto"] not in ("AFIRMATIVO", "NEGATIVO"):
            continue
        coincide, total = resultado.get(f["provincia"], (0, 0))
        resultado[f["provincia"]] = (coincide + (1 if f["voto"] == posicion_lla else 0), total + 1)
    return resultado


def fetch_alineamiento_senadores_prov(anio: int | None = None, dias_ventana: int = 90) -> dict | None:
    """% de votos de senadores NO-LLA que coincide con la posición del
    bloque LLA en el Senado, agregado por provincia y promediado entre
    provincias con al menos 1 senador no-LLA (las 100% LLA se excluyen --
    su "alineamiento" con LLA es tautológico, no aporta señal).

    Reemplaza a gobernadores_alineamiento (placeholder manual congelado
    desde 2026-04, sin fuente automatizable encontrada tras 2 rondas de
    investigación). CAVEAT HONESTO: mide comportamiento de voto de
    SENADORES, no la postura pública del gobernador (Poder Ejecutivo
    provincial) -- un senador no depende del gobernador de turno. Es la
    mejor señal automatizable disponible hoy (2026-07-08), no una medición
    directa -- mismo tipo de proxy que adhesion_reformas_provincial/RIGI.

    Misma ventana/ancla que fetch_cohesion_bloque_senado (hoy para año en
    curso, 31-dic para backfill). El bloque de cada senador es el vigente a la
    fecha de la votación (registro de pases, ADR-0400), no el que muestra hoy
    el portal."""
    anio = anio or datetime.now().year
    session = _hcdn_votaciones_session()

    # Referencia SIEMPRE a medianoche (ver fetch_cohesion_bloque_senado).
    hoy = datetime.now()
    referencia = (datetime(hoy.year, hoy.month, hoy.day)
                  if anio == hoy.year else datetime(anio, 12, 31))
    limite = referencia - timedelta(days=dias_ventana)
    actas = _descubrir_actas_senado_ventana(session, limite, referencia)
    if actas is None:
        return None
    detalle = []
    for acta in actas:
        if not limite <= acta["fecha"] <= referencia:
            continue
        r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
        if r is None:
            return None  # Conserva el último dato mediante el caller, sin sesgar el universo.
        filas = _parsear_acta(r.text)
        if not filas:
            return None
        resultado_acta = _alineamiento_por_provincia(filas_senado_a_la_fecha(filas, acta["fecha"]))
        if resultado_acta:
            detalle.append({"fecha": acta["fecha"].strftime("%Y-%m-%d"),
                            "provincias": {p: list(ct) for p, ct in resultado_acta.items()}})
    # Misma agregación que la serie histórica.
    agregado = _agregar_alineamiento_ventana(detalle, referencia, dias_ventana)

    return {
        "valor": agregado["valor"] if agregado else None,
        "unidad": "% votos de senadores no-LLA alineados con LLA, por provincia",
        "fuente": "Votaciones nominales del Senado — elaboración CIGOB",
        "fecha_dato": agregado["fecha_dato"] if agregado else None,
        "n_provincias": agregado["n_provincias"] if agregado else 0,
        "corrida_exitosa_en": datetime.now().strftime("%Y-%m-%d"),
        "desactualizado": False,
    }


def fetch_alineamiento_senadores_actas_anio(anio: int) -> list | None:
    """Detalle CRUDO de alineamiento por acta de TODO el año dado (sin
    recortar por ventana de días): [{"fecha": "YYYY-MM-DD", "provincias":
    {provincia: [coincide, total]}}, ...], una fila por acta CON señal (las
    actas donde el bloque LLA queda empatado no aportan fila).

    A diferencia de fetch_alineamiento_senadores_prov (que recorta por
    dias_ventana ANTES de pedir el detalle de cada acta, para no gastar
    requests de más en la corrida diaria), acá se pide el año COMPLETO de
    una sola pasada. Existe para el backfill mensual
    (descargar_series.fetch_alineamiento_senadores_prov_mensual): con el
    detalle crudo cacheado por año se pueden derivar múltiples ventanas de
    90 días (una por fin de mes) sin volver a scrapear el Senado por cada
    mes — sólo tiene sentido llamarla para años YA cerrados (o, para el año
    en curso, sabiendo que se re-pide entera en cada corrida, igual que el
    resto de las series de Senado).

    Si el detalle de ALGUNA acta del listado falla, devuelve None (detalle
    incompleto): el caller cachea años cerrados como inmutables y un año
    con agujeros contaminaría la serie histórica para siempre."""
    session = _hcdn_votaciones_session()
    actas = _descubrir_actas_senado(session, anio)
    if actas is None:
        return None
    detalle = []
    fallidas = 0
    for acta in actas:
        r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
        if r is None:
            # Cada acta viene del listado oficial del año: su detalle DEBE
            # existir, así que esto es un fallo transitorio, no un hueco.
            fallidas += 1
            continue
        filas = _parsear_acta(r.text)
        if not filas:
            fallidas += 1
            continue
        resultado_acta = _alineamiento_por_provincia(filas_senado_a_la_fecha(filas, acta["fecha"]))
        if resultado_acta:
            detalle.append({
                "fecha": acta["fecha"].strftime("%Y-%m-%d"),
                "provincias": {p: list(ct) for p, ct in resultado_acta.items()},
                "v": VERSION_DETALLE_ACTAS,
            })
    if fallidas:
        print(f"  [WARN] alineamiento_senadores_actas_anio {anio}: "
              f"{fallidas} actas con detalle fallido -- detalle incompleto, no se devuelve")
        return None
    return detalle


def _agregar_alineamiento_ventana(detalle: list[dict], referencia: datetime, dias_ventana: int) -> dict | None:
    """Agrega el detalle crudo por acta (fetch_alineamiento_senadores_actas_anio,
    de uno o más años) dentro de la ventana [referencia − dias_ventana,
    referencia] y devuelve {valor, fecha_dato, n_provincias}, o None si
    ninguna acta cae en la ventana. Misma fórmula que
    fetch_alineamiento_senadores_prov (promedio simple entre provincias con
    señal) — factorizada acá para que el backfill mensual pueda recalcularla
    para cada fin de mes sin duplicar la matemática ni volver a pedir red."""
    limite = referencia - timedelta(days=dias_ventana)
    acumulado = {}
    fecha_max = None
    for fila in detalle:
        fecha = datetime.strptime(fila["fecha"], "%Y-%m-%d")
        if fecha < limite or fecha > referencia:
            continue
        for provincia, (coincide, total) in fila["provincias"].items():
            c0, t0 = acumulado.get(provincia, (0, 0))
            acumulado[provincia] = (c0 + coincide, t0 + total)
        fecha_max = fecha if fecha_max is None else max(fecha_max, fecha)
    if not acumulado:
        return None
    ratios_por_provincia = [c / t for c, t in acumulado.values() if t > 0]
    return {
        "valor": round(100 * sum(ratios_por_provincia) / len(ratios_por_provincia), 1),
        "fecha_dato": fecha_max.strftime("%Y-%m-%d"),
        "n_provincias": len(acumulado),
    }


# ── MAGyP — adhesión provincial al RIGI ──────────────────────────────────────

ADHESION_COMPLEMENTARIAS_PATH = PROJECT_DIR / "data/politica/adhesion_reformas_complementarias.json"


ADHESION_VERIFICACION_PATH = PROJECT_DIR / "output/cache/adhesion_reformas_verificacion.json"
ADHESION_REVERIFICAR_DIAS = 30


def _firma_complementaria(entrada: dict) -> str:
    import hashlib
    base = json.dumps([entrada["fuente"], entrada["fecha"], entrada["comprobar_textos"]],
                      ensure_ascii=False)
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _verificacion_fresca(sello) -> bool:
    """Un sello futuro o malformado cuenta como vencido: se vuelve a verificar."""
    try:
        dias = (date.today() - date.fromisoformat(sello)).days
    except (TypeError, ValueError):
        return False
    return 0 <= dias < ADHESION_REVERIFICAR_DIAS


def _rigi_complementarias_verificadas() -> set[str]:
    """Adhesiones omitidas por MAGyP, comprobadas en sus leyes (ADR-0304).

    Si un original no puede verificarse, falla la consulta completa: nunca
    transforma un registro parcial en una baja de adhesiones.
    """
    import unicodedata
    def texto(s):
        return " ".join(unicodedata.normalize("NFKC", s).casefold().split())
    registro = json.loads(ADHESION_COMPLEMENTARIAS_PATH.read_text(encoding="utf-8-sig"))
    try:
        guardadas = json.loads(ADHESION_VERIFICACION_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        guardadas = {}
    provincias = set()
    for nombre, entrada in registro.items():
        if nombre.startswith("_"):
            continue
        fecha = date.fromisoformat(entrada["fecha"])
        if fecha > date.today():
            continue
        patrones = entrada["comprobar_textos"]
        if not patrones or not all(isinstance(x, str) and x.strip() for x in patrones):
            raise ValueError(f"RIGI: falta evidencia normativa de {nombre}")
        firma = _firma_complementaria(entrada)
        previa = guardadas.get(nombre)
        if not (isinstance(previa, dict) and previa.get("firma") == firma):
            previa = None  # registro editado: lo guardado ya no vale
        if previa and _verificacion_fresca(previa.get("verificado_en")):
            provincias.add(nombre)
            continue
        try:
            r = requests.get(entrada["fuente"], headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
        except requests.RequestException as e:
            if not previa:
                raise
            print(f"  [WARN] adhesion_reformas_provincial: no se pudo re-verificar {nombre} "
                  f"({type(e).__name__}); se usa la verificación del {previa.get('verificado_en')}")
            provincias.add(nombre)
            continue
        original = texto(BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True))
        if not all(texto(x) in original for x in patrones):
            raise ValueError(f"RIGI: el original de {nombre} no confirma la adhesión")
        guardadas[nombre] = {"firma": firma, "verificado_en": date.today().isoformat(),
                             "textos_confirmados": len(patrones)}
        provincias.add(nombre)
    if guardadas:
        try:
            ADHESION_VERIFICACION_PATH.parent.mkdir(parents=True, exist_ok=True)
            ADHESION_VERIFICACION_PATH.write_text(
                json.dumps(guardadas, ensure_ascii=False, indent=2, sort_keys=True),
                encoding="utf-8")
        except OSError as e:
            print(f"  [WARN] adhesion_reformas_provincial: no se guardó la verificación ({e})")
    return provincias


def _provincias_adheridas_rigi() -> set[str] | None:
    """Jurisdicciones de MAGyP y leyes complementarias del RIGI (ADR-0304).
    Devuelve None si falla una fuente; no certifica ausencia de derogaciones.
    parser="html.parser" (stdlib, lxml no está en requirements.txt — ver
    Tarea 4 del plan de cohesion_bloque): el sitio fuente tiene un <tr> vacío
    malformado que con html.parser produce una fila SANTA CRUZ duplicada
    (confirmado en vivo en la investigación previa) — no requiere lxml para
    resolverlo, el resultado ya es un `set()`, así que agregar el mismo
    nombre dos veces es un no-op y el conteo final no se infla. Factorizada
    de fetch_adhesion_reformas_provincial (que solo necesita el conteo) para
    que descargar_series.fetch_adhesion_reformas_provincial_serie pueda
    cruzar los NOMBRES contra las fechas de adhesión investigadas a mano
    (data/politica/adhesion_reformas_provincial_fechas.json, ADR-0044)."""
    try:
        r = requests.get(MAGYP_RIGI_URL, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    provincias = set()
    for fila in soup.select("table tr"):
        celdas = fila.find_all("td")
        if len(celdas) < 2:
            continue
        provincia = celdas[0].get_text(strip=True)
        if provincia:
            provincias.add(provincia.upper())
    if not provincias:
        return None
    # CABA puede aparecer con su nombre completo cuando el catálogo se corrija.
    for alias in ("CIUDAD AUTÓNOMA DE BUENOS AIRES", "CIUDAD AUTONOMA DE BUENOS AIRES"):
        if alias in provincias:
            provincias.remove(alias)
            provincias.add("CABA")
    try:
        provincias.update(_rigi_complementarias_verificadas())
    except Exception as e:
        _warn("adhesion_reformas_provincial", e)
        return None
    if len(provincias) > 24:
        return None
    return provincias


def fetch_adhesion_reformas_provincial() -> dict | None:
    """% de jurisdicciones (sobre 24) adheridas formalmente al RIGI (Título VII,
    Ley 27.742) — MAGyP y leyes complementarias. Mide adhesión a un régimen puntual, NO
    alineamiento político general — no reemplaza a gobernadores_alineamiento."""
    provincias = _provincias_adheridas_rigi()
    if not provincias:
        return None
    return {
        "valor": round(len(provincias) / 24.0 * 100.0, 1),
        "unidad": "% de jurisdicciones (sobre 24) adheridas al RIGI",
        "fuente": "Ministerio de Agricultura, Ganadería y Pesca (MAGyP) — catálogo de adhesiones · leyes provinciales complementarias verificadas",
        "fecha_dato": datetime.now().strftime("%Y-%m-%d"),
        "n_provincias": len(provincias),
        "jurisdicciones": sorted(provincias),
        "detalle_txt": (
            f"{len(provincias)} de 24 jurisdicciones con adhesión formal documentada. "
            "Catálogo MAGyP complementado con leyes publicadas de Santa Fe y CABA, "
            "omitidas en esa tabla al 8-sep-2026. No mide inversiones realizadas "
            "ni certifica ausencia de cambios normativos posteriores."),
        "desactualizado": False,
    }


# ── Derrotas legislativas del Ejecutivo (vetos insistidos + decretos caídos) ──
#
# Indicador de conteo absoluto en ventana móvil de 12 meses (ADR-0046): cuántas
# veces el Congreso le volteó una norma al Ejecutivo en el recinto. Dos familias
# de eventos, las dos únicas derrotas legislativas TERMINALES del régimen:
#   (a) veto insistido: ambas cámaras insisten con 2/3 (art. 83 CN) y la ley se
#       promulga pese al veto — se detecta vía InfoLeg (el proyecto vetado
#       aparece publicado como Ley con fecha POSTERIOR al decreto de veto);
#   (b) decreto rechazado: una cámara rechaza un DNU/decreto delegado bajo la
#       ley 26.122 — se detecta vía las actas del Senado (título con la fórmula
#       estable "en los términos de la ley 26.122"; en esas actas se vota la
#       VALIDEZ del decreto, así que gana NEGATIVO = rechazo, verificado contra
#       los 8 casos reales 2024-2025).
# Cada norma cuenta UNA vez, fechada en el mes de la derrota consumada
# (insistencia de la segunda cámara / primer rechazo en recinto). El estado
# vive en DERROTAS_EVENTOS_PATH (semilla histórica verificada a mano +
# detección incremental); la serie mensual se deriva determinísticamente del
# registro en descargar_series.fetch_derrotas_legislativas_mensual().
#
# Limitación declarada (ficha): la detección automática de decretos mira solo
# el Senado — un rechazo que ocurra primero en Diputados se registra recién
# con el voto del Senado (o a mano en el registro); en los 32 meses de la
# semilla eso habría corrido la fecha de los 5 decretos de ago-2025 apenas
# dos semanas, sin cambiar ningún conteo mensual publicado salvo el de agosto.

_DERROTAS_FRASES_VETO = (
    # Frases EXACTAS (entre comillas dobles: sin comillas InfoLeg hace OR de
    # palabras y devuelve miles de resultados) que cubren las 3 variantes de
    # sumario observadas en los 10 vetos reales dic-2023→jul-2026, con 0
    # falsos positivos y 0 falsos negativos (verificado en vivo 2026-07-09).
    '"observase en su totalidad"',
    '"observa en su totalidad"',
    '"promulgacion parcial"',
)
_RE_VERNORMA = re.compile(r"verNorma\.do\?(?:[^\"']*?&)?id=(\d+)")
_RE_DECRETO_ITEM = re.compile(r"Decreto\s+(\d+)\s*/\s*(\d{4})", re.IGNORECASE)
_RE_PROYECTO_LEY = re.compile(r"\b(2[5-9])\.?(\d{3})\b")
# Número de decreto en el título de un acta del Senado ("… Nº 340/25 …"). El
# prefijo Nº/N° es obligatorio a propósito: sin él matchearía el expediente
# ("PE-44/25-DC") que acompaña al título en el listado.
_RE_DECRETO_TITULO = re.compile(r"N[º°]\s*(\d+)\s*/\s*(\d{2,4})")
_MESES_INFOLEG = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
                  "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}
_RE_FECHA_INFOLEG = re.compile(r"(\d{1,2})-([a-z]{3})-(\d{4})", re.IGNORECASE)
_DERROTAS_PAUSA_INFOLEG = 1.5   # segundos entre POSTs a InfoLeg (mismo pacing
                                # probado en vivo sin bloqueo, 2026-07-09)


def _cargar_derrotas_registro() -> dict | None:
    """Registro de eventos (DERROTAS_EVENTOS_PATH) o None si falta/ilegible.
    utf-8-sig: tolera el BOM de editores/PowerShell de Windows (mismo criterio
    que cargar_ajustes)."""
    try:
        registro = json.loads(DERROTAS_EVENTOS_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(registro, dict) or "vetos" not in registro or "decretos" not in registro:
        return None
    return registro


def _guardar_derrotas_registro(registro: dict) -> None:
    DERROTAS_EVENTOS_PATH.write_text(
        json.dumps(registro, indent=2, ensure_ascii=False), encoding="utf-8")


def _infoleg_abrir_sesion() -> tuple:
    """(session, action_url) para postear a buscarNormas.do — misma mecánica
    de sesión que fetch_ratio_dnu (GET al home para el jsessionid + action URL
    del formulario)."""
    session = requests.Session()
    r = session.get(INFOLEG_HOME, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    m = re.search(r'action="(/infolegInternet/[^"]+)"', r.text)
    if not m:
        raise ValueError("No se encontró la URL del formulario InfoLeg")
    return session, "https://servicios.infoleg.gob.ar" + m.group(1)


def _infoleg_buscar(session: requests.Session, action_url: str, *, tipo: str,
                    texto: str = "", numero: str = "",
                    desde: date | None = None, hasta: date | None = None) -> str:
    """POST a buscarNormas.do dentro de la sesión y devuelve el HTML del
    listado. Valida que la página sea un resultado real (con conteo
    "Encontradas: N" o el texto de cero resultados) — cualquier otra cosa es
    un fallo de la fuente, no "0 vetos". Pacing fijo antes de cada POST."""
    time.sleep(_DERROTAS_PAUSA_INFOLEG)
    data = {
        "tipoNorma": tipo,
        "numero": numero,
        "anioSancion": "",
        "dependencia": "",
        "diaPubDesde": f"{desde.day:02d}" if desde else "",
        "mesPubDesde": f"{desde.month:02d}" if desde else "",
        "anioPubDesde": str(desde.year) if desde else "",
        "diaPubHasta": f"{hasta.day:02d}" if hasta else "",
        "mesPubHasta": f"{hasta.month:02d}" if hasta else "",
        "anioPubHasta": str(hasta.year) if hasta else "",
        "texto": texto,
    }
    r = session.post(action_url, data=data, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    if "Encontradas" not in r.text and "No se encontraron normas" not in r.text:
        raise _infoleg_sin_listado(r.text, f"tipo={tipo}, texto={texto!r}, numero={numero!r}")
    return r.text


def _fecha_infoleg(texto: str) -> str | None:
    """'12-sep-2025' (formato del listado InfoLeg) → '2025-09-12'."""
    m = _RE_FECHA_INFOLEG.search(texto)
    if not m:
        return None
    mes = _MESES_INFOLEG.get(m.group(2).lower())
    if not mes:
        return None
    return f"{m.group(3)}-{mes:02d}-{int(m.group(1)):02d}"


def _parsear_listado_infoleg(html: str) -> list[dict]:
    """Filas del listado de resultados de buscarNormas.do:
    [{infoleg_id, norma, fecha_pub, sumario}]. Cada resultado es un <tr> con 3
    <td> (número/dependencia con link a verNorma.do, fecha de publicación,
    descripción); el link "Ver Norma y Textos Resaltados" repite el id en la
    misma fila y se deduplica. Página sin resultados → [] (sin error: la
    validación de que la página es un listado real vive en _infoleg_buscar)."""
    soup = BeautifulSoup(html, "html.parser")
    items, vistos = [], set()
    for fila in soup.select("tr"):
        link = fila.find("a", href=_RE_VERNORMA)
        if link is None:
            continue
        m = _RE_VERNORMA.search(link["href"])
        celdas = fila.find_all("td")
        if not m or len(celdas) < 3:
            continue
        iid = m.group(1)
        if iid in vistos:
            continue
        vistos.add(iid)
        items.append({
            "infoleg_id": iid,
            "norma": re.sub(r"\s+", " ", celdas[0].get_text(" ", strip=True)),
            "fecha_pub": _fecha_infoleg(celdas[1].get_text(" ", strip=True)),
            "sumario": re.sub(r"\s+", " ", celdas[2].get_text(" ", strip=True)),
        })
    return items


def _proyectos_de_sumario(sumario: str) -> list[str]:
    """Números de proyecto de ley del sumario de un decreto de veto,
    normalizados con punto de miles ("27794"/"27.794" → "27.794"). Soporta el
    caso multiproyecto (el decreto 534/2025 vetó tres leyes de una vez)."""
    return sorted({f"{m.group(1)}.{m.group(2)}" for m in _RE_PROYECTO_LEY.finditer(sumario)})


def _derrotas_detectar_vetos(session, action_url, registro: dict) -> None:
    """Detecta decretos de veto (observación total/parcial) nuevos vía las 3
    frases exactas y los agrega al registro con insistencia_completa=null.
    Muta `registro` en memoria; el caller persiste al final si todo salió bien."""
    conocidos = {v["proyecto"] for v in registro["vetos"]}
    for frase in _DERROTAS_FRASES_VETO:
        html = _infoleg_buscar(session, action_url, tipo="2", texto=frase,
                               desde=date(2023, 12, 1), hasta=date.today())
        for item in _parsear_listado_infoleg(html):
            m = _RE_DECRETO_ITEM.search(item["norma"])
            proyectos = _proyectos_de_sumario(item["sumario"])
            if not m or not item["fecha_pub"] or not proyectos:
                continue
            decreto = f"{m.group(1)}/{m.group(2)}"
            es_parcial = "PROMULGACION PARCIAL" in item["sumario"].upper()
            for proyecto in proyectos:
                if proyecto in conocidos:
                    continue
                conocidos.add(proyecto)
                registro["vetos"].append({
                    "proyecto": proyecto,
                    "tema": item["sumario"][:200],
                    "decreto": decreto,
                    "infoleg_id_decreto": int(item["infoleg_id"]),
                    "fecha_veto": item["fecha_pub"],
                    "tipo": "parcial" if es_parcial else "total",
                    "insistencia_completa": None,
                    "fuente_insistencia": None,
                    "detalle": "Detectado automáticamente en InfoLeg.",
                })


def _derrotas_detectar_insistencias(session, action_url, registro: dict) -> None:
    """Verifica si algún veto aún no insistido flipeó: el proyecto vetado
    aparece publicado como Ley en InfoLeg con fecha POSTERIOR al decreto de
    veto (una ley publicada el MISMO día es la promulgación parcial del propio
    decreto, no una insistencia — caso real 27.739). Se re-chequean TODOS los
    vetos sin insistencia, estén o no en ventana: media insistencia pendiente
    (27.790/27.794) no caduca y puede completarse en cualquier momento; el
    evento nuevo se fecharía en el mes del flip, no en el del veto. La fecha
    usada es la de publicación en el B.O. (proxy de la insistencia de la
    segunda cámara: rezago observado 18-19 días, mismo mes en los 3 casos
    reales de 2025 — limitación declarada en la ficha)."""
    for veto in registro["vetos"]:
        if veto.get("insistencia_completa"):
            continue   # inmutable: una insistencia consumada no se des-consuma
        numero = veto["proyecto"].replace(".", "")
        html = _infoleg_buscar(session, action_url, tipo="1", numero=numero)
        for item in _parsear_listado_infoleg(html):
            if item["fecha_pub"] and item["fecha_pub"] > veto["fecha_veto"]:
                veto["insistencia_completa"] = item["fecha_pub"]
                veto["fuente_insistencia"] = ("fecha de publicación en el B.O. de la ley "
                                              "insistida (InfoLeg, detección automática)")
                break


def _actas_senado_26122(session: requests.Session, anio: int):
    """[{id, fecha, titulo}] de las actas del Senado del año cuyo título
    contiene la fórmula estable "en los términos de la ley 26.122" (presente
    en los 8 tratamientos reales de decretos 2024-2025 y ausente en los falsos
    amigos: mociones de orden, el decreto simple 681/25, la reforma de la
    propia ley). Mismo POST/parseo de filas que _descubrir_actas_senado, pero
    conservando el texto de la fila (el título de la votación).
    None si el request falló (distinto de 'sin actas con match' = [])."""
    r = _paced_post(session, SENADO_BASE, "/votaciones/actas",
                    data={"busqueda_actas[anio]": str(anio)})
    if r is None:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    actas, vistos = [], set()
    for fila in soup.select("tr"):
        link = fila.find("a", href=_RE_DETALLE_ACTA_SENADO)
        span_fecha = fila.find("span", style=lambda s: s and _RE_DISPLAY_NONE.search(s))
        if link is None or span_fecha is None:
            continue
        m = _RE_DETALLE_ACTA_SENADO.search(link["href"])
        if not m:
            continue
        id_acta = m.group(1)
        try:
            fecha = datetime.strptime(span_fecha.get_text(strip=True), "%Y%m%d")
        except ValueError:
            continue
        if fecha.year != anio or id_acta in vistos:
            continue
        titulo = re.sub(r"\s+", " ", fila.get_text(" ", strip=True))
        # el texto de la fila arrastra la fecha oculta y el bloque "Ver
        # Expedientes ..." del listado — se recorta lo segundo para guardar
        # un título legible (la fecha oculta no molesta al filtro)
        titulo = titulo.split("Ver Expedientes")[0].strip()
        if "26.122" not in titulo:
            continue
        vistos.add(id_acta)
        actas.append({"id": id_acta, "fecha": fecha, "titulo": titulo})
    return actas


def _clave_decreto_de_titulo(titulo: str) -> str | None:
    """'… Decreto … Nº 340/25 …' → '340/2025' (clave normalizada del registro).
    None si el título no trae un número con prefijo Nº/N° (se avisa y se deja
    para revisión manual — no se adivina)."""
    m = _RE_DECRETO_TITULO.search(titulo)
    if not m:
        return None
    numero, anio = m.group(1), m.group(2)
    if len(anio) == 2:
        anio = f"20{anio}"
    return f"{int(numero)}/{anio}"


def _tipo_decreto_de_titulo(titulo: str) -> str:
    t = titulo.lower()
    if "facultades delegadas" in t:
        return "delegado"
    if "necesidad" in t and "urgencia" in t:
        return "DNU"
    return "decreto"


def _derrotas_detectar_decretos(registro: dict) -> None:
    """Detecta tratamientos nuevos de decretos bajo la ley 26.122 en el recinto
    del Senado (año en curso + anterior; las actas ya procesadas quedan en
    actas_senado_vistas y no se re-piden). En estas actas se vota la VALIDEZ
    del decreto: gana NEGATIVO = rechazo (dirección verificada contra los 8
    casos reales 2024-2025; una votación sin votos A/N registrados es un acta
    anulada y se ignora). Decretos anteriores a 2023 (la bicameral a veces
    trata decretos viejos de gestiones anteriores, caso 829/19 en 2024) quedan
    fuera de alcance. Muta `registro`; el caller persiste al final."""
    session = _hcdn_votaciones_session()
    vistos = registro.setdefault("actas_senado_vistas", {})
    hoy = date.today()
    for anio in sorted({hoy.year - 1, hoy.year}):
        actas = _actas_senado_26122(session, anio)
        if actas is None:
            raise ValueError(f"listado de actas del Senado {anio} inaccesible")
        for acta in actas:
            if acta["id"] in vistos:
                continue
            clave = _clave_decreto_de_titulo(acta["titulo"])
            if clave is None:
                # no se marca vista: el aviso se repite cada corrida hasta que
                # alguien resuelva el caso a mano (preferible a perder una
                # derrota en silencio)
                print(f"[WARN] {CINTURON}.derrotas_legislativas: acta {acta['id']} con fórmula "
                      f"26.122 pero sin número de decreto legible — revisar a mano: {acta['titulo'][:140]}")
                continue
            if int(clave.split("/")[1]) < 2023:
                vistos[acta["id"]] = f"{clave}: decreto de gestión anterior — fuera de alcance (dic-2023→)"
                continue
            r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
            if r is None:
                raise ValueError(f"detalleActa {acta['id']} del Senado inaccesible")
            filas = _parsear_acta(r.text)
            afirm = sum(1 for f in filas if f["voto"] == "AFIRMATIVO")
            neg = sum(1 for f in filas if f["voto"] == "NEGATIVO")
            if afirm == 0 and neg == 0:
                vistos[acta["id"]] = f"{clave}: votación sin votos registrados (anulada/rehecha) — sin efecto"
                continue
            if neg > afirm:
                entry = next((d for d in registro["decretos"] if d.get("clave") == clave), None)
                if entry is None:
                    entry = {"clave": clave, "etiqueta": f"Decreto {clave}",
                             "tipo": _tipo_decreto_de_titulo(acta["titulo"]),
                             "tema": acta["titulo"], "publicado_bo": None, "rechazos": [],
                             "estado": "rechazado por el Senado",
                             "detalle": "Detectado automáticamente en las actas del Senado."}
                    registro["decretos"].append(entry)
                fecha = acta["fecha"].strftime("%Y-%m-%d")
                if not any(rz.get("camara") == "Senado" and rz.get("fecha") == fecha
                           for rz in entry["rechazos"]):
                    entry["rechazos"].append({"fecha": fecha, "camara": "Senado",
                                              "acta": acta["id"],
                                              "votos": f"{neg} rechazo - {afirm} validez"})
                vistos[acta["id"]] = f"{clave}: RECHAZO ({neg}-{afirm})"
            else:
                vistos[acta["id"]] = f"{clave}: aprobación/validez ({afirm}-{neg}) — no es derrota"


def _derrotas_eventos(registro: dict) -> list[dict]:
    """Eventos de derrota consumada derivados del registro, cada norma UNA vez:
    [{fecha, tipo: veto_insistido | decreto_rechazado, nombre}] ascendente.
    Veto → fecha de la insistencia completa; decreto → fecha del PRIMER rechazo
    en recinto (el segundo consuma la derogación pero es la misma derrota)."""
    eventos = []
    for v in registro.get("vetos", []):
        if v.get("insistencia_completa"):
            eventos.append({"fecha": v["insistencia_completa"], "tipo": "veto_insistido",
                            "nombre": f"ley {v['proyecto']}"})
    for d in registro.get("decretos", []):
        fechas = [rz["fecha"] for rz in d.get("rechazos", []) if rz.get("fecha")]
        if fechas:
            eventos.append({"fecha": min(fechas), "tipo": "decreto_rechazado",
                            "nombre": d.get("etiqueta") or d.get("clave", "?")})
    return sorted(eventos, key=lambda e: e["fecha"])


def _derrotas_conteo_12m(eventos: list[dict], referencia: date) -> tuple:
    """(total, n_vetos, n_decretos, fecha_ultimo_evento) en la ventana de los
    12 meses calendario que terminan en el mes de `referencia` (inclusive) —
    misma ventana con la que descargar_series deriva la serie mensual, así
    card y serie cuentan igual."""
    meses = referencia.year * 12 + (referencia.month - 1)
    desde = meses - 11
    ym_desde = f"{desde // 12}-{desde % 12 + 1:02d}"
    ym_hasta = f"{referencia.year}-{referencia.month:02d}"
    en_ventana = [e for e in eventos if ym_desde <= e["fecha"][:7] <= ym_hasta]
    n_vetos = sum(1 for e in en_ventana if e["tipo"] == "veto_insistido")
    ultimo = max((e["fecha"] for e in en_ventana), default=None)
    return len(en_ventana), n_vetos, len(en_ventana) - n_vetos, ultimo


def _derrotas_detalle_txt(n_vetos: int, n_decretos: int) -> str:
    """Detalle legible de la card ("valor usado" del modal, vía publicar.py)."""
    if n_vetos == 0 and n_decretos == 0:
        return ("sin derrotas legislativas en los últimos 12 meses "
                "(ni vetos insistidos ni decretos rechazados en el recinto)")
    txt_vetos = (f"{n_vetos} veto{'s' if n_vetos != 1 else ''} "
                 f"insistido{'s' if n_vetos != 1 else ''} por el Congreso")
    txt_decretos = (f"{n_decretos} decreto{'s' if n_decretos != 1 else ''} "
                    f"rechazado{'s' if n_decretos != 1 else ''} en el recinto")
    return f"{txt_vetos} + {txt_decretos} en los últimos 12 meses"


def fetch_derrotas_legislativas() -> dict | None:
    """
    Derrotas legislativas del Ejecutivo en los últimos 12 meses: vetos
    insistidos por ambas cámaras + decretos (DNU/delegados) rechazados por al
    menos una cámara bajo la ley 26.122. Conteo absoluto, cada norma una vez,
    fechada en el mes de la derrota consumada. Menor = mejor.

    Fuentes: InfoLeg (decretos de veto + leyes promulgadas por insistencia,
    misma sesión que fetch_ratio_dnu) y actas de votación del Senado (misma
    mecánica de POST paginado que cohesion_bloque_senado). El estado vive en
    DERROTAS_EVENTOS_PATH; la corrida hace detección INCREMENTAL (≈5 POSTs a
    InfoLeg + 1-2 al Senado por corrida) y solo persiste el registro si las
    tres etapas llegaron a las fuentes — un fallo degrada al caché del
    snapshot anterior (desactualizado=True), sin corromper el registro.
    """
    try:
        registro = _cargar_derrotas_registro()
        if registro is None:
            raise ValueError(f"registro de eventos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
        session, action_url = _infoleg_abrir_sesion()
        _derrotas_detectar_vetos(session, action_url, registro)
        _derrotas_detectar_insistencias(session, action_url, registro)
        _derrotas_detectar_decretos(registro)
        registro.setdefault("_meta", {})["actualizado"] = str(date.today())
        _guardar_derrotas_registro(registro)

        eventos = _derrotas_eventos(registro)
        total, n_vetos, n_decretos, ultimo = _derrotas_conteo_12m(eventos, date.today())
        return {
            "valor": total,
            "n_vetos_12m": n_vetos,
            "n_decretos_12m": n_decretos,
            "n_eventos_historico": len(eventos),
            "ultimo_evento": ultimo,
            "detalle_txt": _derrotas_detalle_txt(n_vetos, n_decretos),
            "unidad": "Derrotas del Ejecutivo en el recinto, últimos 12 meses (vetos insistidos + decretos rechazados)",
            "fuente": "InfoLeg (vetos e insistencias) + actas de votación del Senado (decretos, ley 26.122) — elaboración CIGOB",
            "fecha_dato": str(date.today()),
            "desactualizado": False,
        }

    except Exception as e:
        _warn("derrotas_legislativas", str(e))
        return None

# ── Bloqueo sostenido (ADR-0069) ──────────────────────────────────────────────
#
# bloqueo_sostenido = % de normas propias DESAFIADAS en el recinto que el
# Ejecutivo mantuvo en pie, ventana de 12 meses calendario (la misma de
# derrotas_legislativas). Es el espejo de derrotas: aquél cuenta las derrotas
# consumadas en términos absolutos y nunca acredita los bloqueos GANADOS (los
# vetos sostenidos de sep/oct-2024 no puntúan en ningún lado); éste mide la
# TASA de supervivencia sobre el total de desafíos votados.
#
# Comparte el registro versionado de eventos (DERROTAS_EVENTOS_PATH) y sus
# detecciones ya existentes (vetos por InfoLeg, insistencias completas por
# B.O., rechazos de decretos por actas del Senado — fetch_derrotas_legislativas
# corre ANTES en el mismo main()) y le suma la detección de los DESAFÍOS:
#
#   * Diputados (clasificador de actas PDF, ids del caché permanente de
#     cohesión): una insistencia de veto se reconoce en dos formatos reales
#     — desde 2025, motivo "INSISTENCIA PROYECTO DE LEY 27.791." (la ley
#     directa, sin lookup); en 2024, motivo "EXPTE. N-PE-AAAA" a secas con
#     mayoría "Dos tercios" (el expediente del MENSAJE del PE que comunicó
#     el veto — se mapea a la ley vetada buscando ese expediente en
#     proyectos-parlamentarios del CKAN: TIPO "MENSAJE" con "OBSERVA" en el
#     título, verificado contra 0015-PE-2024→27.756 y 0017-PE-2024→27.757).
#     Las HABILITACIONES de tratamiento (2/3 procesal previo, mismo
#     expediente) se excluyen por palabra clave: en la sesión del
#     20-ago-2025 la habilitación de la 27.791 salió AFIRMATIVA y la
#     insistencia real NEGATIVA — confundirlas invierte el registro. El
#     "Resultado de Votación" impreso en el PDF decide (ya incorpora la
#     regla de los 2/3): NEGATIVO = insistencia rechazada (veto sostenido),
#     AFIRMATIVO = la cámara insistió (la caída solo se consuma con la
#     segunda cámara, vía InfoLeg como siempre). Una votación de decreto se
#     reconoce por motivo "DECRETO […] N° X/AA" o "DNU X/AAAA"; la moción
#     estándar de la bicameral es el RECHAZO (AFIRMATIVO lo consuma —
#     dirección verificada contra los 7 casos reales de Diputados
#     2024-2025), y un motivo con "APRUEBA"/"VALIDEZ" (dictamen de
#     aprobación, caso real DNU 179/2025 del FMI) queda PENDIENTE con
#     aviso: la dirección es ambigua y no se adivina. Solo se anotan
#     votaciones sobre decretos YA presentes en el registro (detección del
#     Senado o semilla): un número que el registro no conoce puede ser un
#     decreto simple fuera de la ley 26.122 (caso real 681/25) y queda
#     pendiente para triage manual.
#
#   * Senado (listado anual de actas, misma mecánica que las 26.122): las
#     insistencias se titulan "Insistencia …" — se excluyen las
#     habilitaciones de tratamiento sobre tablas — y casi siempre traen el
#     número de ley en el título (27.793/27.794/27.795/27.796 verificados);
#     un título sin número matcheable avisa en cada corrida hasta resolverse
#     a mano (caso real: 27.790 Bahía Blanca, resuelto en la semilla).
#     Insistió = afirmativos ≥ 2/3 de los votos emitidos (art. 83 CN).
#
# El avance por Diputados es un watermark por id de acta
# (registro["actas_diputados_bloqueo"]["clasificadas_hasta_id"]): cada acta
# se descarga y clasifica UNA vez en la vida del proyecto (las anteriores a
# la gestión ni se descargan: la fecha ya está en el caché de cohesión); las
# ambiguas quedan en "pendientes" y se reintentan/avisan en cada corrida.
# Limitaciones declaradas (ficha): el universo de ids es el caché del walk
# de cohesión (un acta publicada hoy se clasifica cuando el walk nocturno la
# cachea), y un mes sin desafíos votados en la ventana no genera dato — el
# motor renormaliza, igual que veto_quorum entre períodos.

_RE_EXPTE_PE_MOTIVO = re.compile(r"\bEXPTE\.?\s*0*(\d{1,4})-PE-(\d{4})\b", re.IGNORECASE)
_RE_DECRETO_MOTIVO = re.compile(
    r"(?:DECRETO(?:\s+DE\s+(?:NECESIDAD\s+Y\s+URGENCIA|FACULTADES\s+DELEGADAS))?\s*N\s*[º°]\s*"
    r"|DNU\s+)(\d{1,4})\s*/\s*(\d{2,4})\b", re.IGNORECASE)
_BLOQUEO_ERA_DESDE = "2023-12-10"   # asunción — actas anteriores ni se descargan


def _dedup_tokens_dobles(texto: str) -> str:
    """'MMááss ddee llaa mmiittaadd' → 'Más de la mitad'. La negrita simulada del
    generador de PDF duplica CADA carácter dentro de cada palabra (los
    espacios quedan simples); solo se colapsa un token si viene entero en
    pares, para no romper palabras legítimas con letras dobles."""
    def _colapsar(tok: str) -> str:
        if len(tok) >= 2 and len(tok) % 2 == 0 and all(
                tok[i] == tok[i + 1] for i in range(0, len(tok), 2)):
            return tok[::2]
        return tok
    return " ".join(_colapsar(t) for t in texto.split())


def _parsear_encabezado_acta_diputados(contenido: bytes) -> dict | None:
    """{fecha ("YYYY-MM-DD"), motivo, mayoria, resultado, votos_txt} del
    encabezado de la página 1 del PDF de un acta de Diputados. El motivo son
    las líneas entre la línea de sesión ("143° - Período … Reunión") y la
    línea "Acta Nº …" (títulos largos ocupan más de una línea y se unen);
    mayoría y resultado vienen con carácter duplicado y se normalizan token a
    token. None si falta algún campo (acta ilegible para clasificar)."""
    import argentinadatos_diputados as ad
    if isinstance(contenido, ad.ActaAD):
        a = contenido.acta
        return {"fecha": ad.fecha_local(a).strftime("%Y-%m-%d"),
                "motivo": (a.get("titulo") or "").strip(),
                "mayoria": " ".join(x for x in (a.get("tipoMayoria"), a.get("baseMayoria")) if x),
                "resultado": (a.get("resultado") or "").upper(),
                "votos_txt": (f"{a['votosAfirmativos']} afirmativos - {a['votosNegativos']} negativos - "
                              f"{a['abstenciones']} abst.")}
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        texto = pdf.pages[0].extract_text() or ""
    m_fecha = re.search(r"Fecha:\s*(\d{2}/\d{2}/\d{4})", texto)
    m_mayoria = re.search(r"Tipo Mayor[íi]a:\s*(.+?)\s*Miembros", texto)
    m_resultado = re.search(r"Resultado de Votaci[óo]n:\s*(\S+)", texto)
    lineas = [l.strip() for l in texto.split("\n")]
    ini = next((i for i, l in enumerate(lineas) if re.search(r"\d+°\s*-\s*Per[íi]odo", l)), None)
    fin = next((i for i, l in enumerate(lineas) if re.match(r"Acta\s*N", l)), None)
    if not (m_fecha and m_mayoria and m_resultado) or ini is None or fin is None or fin <= ini:
        return None
    try:
        fecha = datetime.strptime(m_fecha.group(1), "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None
    votos = {}
    for campo in ("Afirmativos", "Negativos", "Abstenciones"):
        m = re.search(rf"{campo}\s+(\d+)", texto)
        votos[campo] = int(m.group(1)) if m else None
    votos_txt = (f"{votos['Afirmativos']} afirmativos - {votos['Negativos']} negativos - "
                 f"{votos['Abstenciones']} abst.") if None not in votos.values() else None
    return {
        "fecha": fecha,
        "motivo": " ".join(lineas[ini + 1:fin]).strip(),
        "mayoria": _dedup_tokens_dobles(m_mayoria.group(1)),
        "resultado": _dedup_tokens_dobles(m_resultado.group(1)).upper(),
        "votos_txt": votos_txt,
    }


def _mensaje_pe_a_leyes(numero: int, anio: str) -> list[str] | None:
    """Leyes observadas por el MENSAJE del PE con expediente NNNN-PE-AAAA
    (dataset proyectos-parlamentarios del CKAN): ['27.756', …]. Lista vacía
    si el expediente existe pero no es un mensaje de veto (tratado, proyecto
    del PE, etc. — la votación 2/3 era otra cosa); None si el CKAN no
    devolvió ninguna fila para el expediente (no se puede clasificar)."""
    expte = f"{numero:04d}-PE-{anio}"
    filas = _hcdn_paginate(HCDN_PROYECTOS_RID, q=expte)
    encontrado = False
    leyes: set[str] = set()
    for r in filas:
        if str(r.get("EXP_DIPUTADOS", "")).strip() != expte:
            continue
        encontrado = True
        if str(r.get("TIPO", "")).strip().upper() != "MENSAJE":
            continue
        titulo = str(r.get("TITULO", ""))
        if "OBSERVA" not in titulo.upper():
            continue
        leyes.update(f"{m.group(1)}.{m.group(2)}" for m in _RE_PROYECTO_LEY.finditer(titulo))
    if not encontrado:
        return None
    return sorted(leyes)


def _bloqueo_clasificar_acta_diputados(session, registro: dict, id_acta: int) -> tuple:
    """Clasifica UNA acta de Diputados para bloqueo_sostenido, mutando el
    registro si produce un evento. Devuelve (resuelta, nota): resuelta=False
    deja el acta en pendientes (se reintenta y avisa en cada corrida);
    nota=None es un acta sin interés (solo avanza el watermark). Levanta
    ValueError ante un fallo transitorio de descarga (el caller corta el
    walk y reintenta mañana desde el watermark)."""
    contenido = _diputados_acta_pdf(session, id_acta)
    if contenido is _ACTA_FALLO:
        raise ValueError(f"acta {id_acta} de Diputados inaccesible (fallo transitorio)")
    if contenido is _ACTA_NO_EXISTE:
        return True, None   # hueco de numeración genuino
    enc = _parsear_encabezado_acta_diputados(contenido)
    if enc is None:
        return True, "encabezado ilegible — sin motivo/mayoría/resultado parseable"
    if enc["fecha"] < _BLOQUEO_ERA_DESDE:
        return True, None
    motivo_u = enc["motivo"].upper()

    # Las HABILITACIONES de tratamiento son la moción procesal previa (2/3
    # sobre el mismo expediente del mensaje del PE) — NO son la insistencia:
    # en la sesión del 20-ago-2025 la habilitación de la 27.791 salió
    # AFIRMATIVA (159-75, acta 5736) y la insistencia real fue NEGATIVA
    # (160-83, acta 5737). Confundirlas invierte el resultado registrado.
    if "HABILITACI" in motivo_u or "SOBRE TABLAS" in motivo_u:
        return True, None

    # ── votación de decreto (validez/rechazo, ley 26.122) ────────────────
    m_dec = _RE_DECRETO_MOTIVO.search(enc["motivo"])
    if m_dec:
        anio_dec = m_dec.group(2)
        if len(anio_dec) == 2:
            anio_dec = f"20{anio_dec}"
        clave = f"{int(m_dec.group(1))}/{anio_dec}"
        entry = next((d for d in registro["decretos"] if d.get("clave") == clave), None)
        if entry is None:
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} de Diputados vota el "
                  f"decreto {clave} que el registro no conoce (¿decreto simple fuera de la "
                  f"26.122? ¿el Senado aún no lo trató?) — pendiente de triage manual")
            return False, f"decreto {clave} desconocido para el registro"
        ya = any(x.get("camara") == "Diputados" and x.get("fecha") == enc["fecha"]
                 for x in entry.get("rechazos", []) + entry.get("sostenimientos", []))
        if ya:
            return True, f"{clave}: votación ya reflejada en el registro"
        if "APRUEBA" in motivo_u or "VALIDEZ" in motivo_u:
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} de Diputados sobre el "
                  f"decreto {clave} parece un dictamen de APROBACIÓN (dirección de la moción "
                  f"ambigua) — pendiente de triage manual: {enc['motivo'][:140]}")
            return False, f"decreto {clave}: posible dictamen de aprobación"
        # moción estándar de la bicameral: se vota el RECHAZO del decreto
        if enc["resultado"] == "AFIRMATIVO":
            entry["rechazos"].append({"fecha": enc["fecha"], "camara": "Diputados",
                                      "acta": str(id_acta), "votos": enc["votos_txt"]})
            return True, f"{clave}: RECHAZO de Diputados ({enc['votos_txt']})"
        entry.setdefault("sostenimientos", []).append({
            "fecha": enc["fecha"], "camara": "Diputados", "acta": str(id_acta),
            "votos": enc["votos_txt"], "tipo": "rechazo_fracasado"})
        return True, f"{clave}: rechazo FRACASADO en Diputados ({enc['votos_txt']}) — decreto en pie"

    # ── insistencia de veto, formato 2025+: la ley en el motivo ───────────
    # "INSISTENCIA PROYECTO DE LEY 27.791." (actas 5735/5737/5762/5766) —
    # asociación directa, sin CKAN. El resultado impreso ya incorpora la
    # regla de los 2/3 (la 27.791 salió NEGATIVO con 160-83, 65,8% > mitad
    # pero < 2/3).
    m_ley = _RE_PROYECTO_LEY.search(enc["motivo"])
    if "INSISTENCIA" in motivo_u and m_ley:
        ley = f"{m_ley.group(1)}.{m_ley.group(2)}"
        veto = next((v for v in registro["vetos"] if v.get("proyecto") == ley), None)
        if veto is None:
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} insiste la ley {ley} "
                  f"pero el registro no tiene ese veto — pendiente de triage manual")
            return False, f"insistencia sobre veto no registrado ({ley})"
        if any(iv.get("camara") == "Diputados" and iv.get("fecha") == enc["fecha"]
               for iv in veto.get("insistencias_votadas", [])):
            return True, f"{ley}: insistencia ya reflejada en el registro"
        resultado = "insistio_camara" if enc["resultado"] == "AFIRMATIVO" else "insistencia_rechazada"
        veto.setdefault("insistencias_votadas", []).append({
            "fecha": enc["fecha"], "camara": "Diputados", "resultado": resultado,
            "fuente": f"acta {id_acta} votaciones.hcdn.gob.ar ({enc['resultado']}, "
                      f"{enc['votos_txt']})"})
        legible = "la cámara INSISTIÓ" if resultado == "insistio_camara" else "insistencia rechazada (veto sostenido)"
        return True, f"{ley}: {legible} ({enc['votos_txt']})"

    # ── insistencia de veto, formato 2024: solo el expediente del mensaje ─
    # Actas 5354/5400: motivo "EXPTE. 15-PE-2024" a secas, mayoría 2/3 — se
    # mapea a la ley vetada vía el mensaje del PE en el CKAN. RESTRINGIDO a
    # 2024 a propósito: desde 2025 este formato es el de las habilitaciones
    # (ya excluidas por palabra clave), así que un expediente pelado con 2/3
    # en 2025+ es un formato inesperado y queda pendiente, no se adivina.
    m_pe = _RE_EXPTE_PE_MOTIVO.search(enc["motivo"])
    if m_pe and "tercios" in enc["mayoria"].lower() and "MOCION" not in motivo_u \
            and "MOCIÓN" not in motivo_u:
        if enc["fecha"] >= "2025-01-01":
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} ({enc['fecha']}) con "
                  f"2/3 sobre {m_pe.group(0)} sin palabra clave — formato inesperado, "
                  f"pendiente de triage manual: {enc['motivo'][:120]}")
            return False, f"2/3 sobre {m_pe.group(0)} sin palabra clave (formato inesperado)"
        leyes = _mensaje_pe_a_leyes(int(m_pe.group(1)), m_pe.group(2))
        if leyes is None:
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} (2/3 sobre "
                  f"{m_pe.group(0)}) sin fila en el CKAN — pendiente de triage manual")
            return False, f"expediente {m_pe.group(0)} sin fila en el CKAN"
        if not leyes:
            return True, None   # 2/3 sobre un expediente PE que no es mensaje de veto
        if len(leyes) > 1:
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} — el mensaje "
                  f"{m_pe.group(0)} observa varias leyes ({', '.join(leyes)}), no se puede "
                  f"atribuir la insistencia sola — pendiente de triage manual")
            return False, f"mensaje multiproyecto ({', '.join(leyes)})"
        ley = leyes[0]
        veto = next((v for v in registro["vetos"] if v.get("proyecto") == ley), None)
        if veto is None:
            print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {id_acta} insiste la ley {ley} "
                  f"pero el registro no tiene ese veto — pendiente de triage manual")
            return False, f"insistencia sobre veto no registrado ({ley})"
        if any(iv.get("camara") == "Diputados" and iv.get("fecha") == enc["fecha"]
               for iv in veto.get("insistencias_votadas", [])):
            return True, f"{ley}: insistencia ya reflejada en el registro"
        resultado = "insistio_camara" if enc["resultado"] == "AFIRMATIVO" else "insistencia_rechazada"
        veto.setdefault("insistencias_votadas", []).append({
            "fecha": enc["fecha"], "camara": "Diputados", "resultado": resultado,
            "fuente": f"acta {id_acta} votaciones.hcdn.gob.ar ({enc['resultado']}, "
                      f"{enc['votos_txt']})"})
        legible = "la cámara INSISTIÓ" if resultado == "insistio_camara" else "insistencia rechazada (veto sostenido)"
        return True, f"{ley}: {legible} ({enc['votos_txt']})"

    return True, None


def _bloqueo_clasificar_diputados(registro: dict) -> None:
    """Clasificación incremental de las actas de Diputados: procesa en orden
    ascendente los ids del caché de cohesión posteriores al watermark, más
    los pendientes de corridas anteriores. Persiste el registro cada 25 actas
    (el backfill inicial camina ~430 PDFs a 0,3s c/u y no debe perder el
    progreso si se corta — mismo criterio crash-safe que
    _acta_diputados_cacheada). Un fallo transitorio corta el walk con aviso:
    el watermark queda en el último id resuelto y mañana se retoma."""
    session = _hcdn_votaciones_session()
    cache = _cargar_cache_cohesion_diputados()
    estado = registro.setdefault(
        "actas_diputados_bloqueo", {"clasificadas_hasta_id": 0, "pendientes": {}})
    pendientes = estado.setdefault("pendientes", {})
    notas = estado.setdefault("notas", {})
    watermark = int(estado.get("clasificadas_hasta_id") or 0)
    fechas_cache = {int(k): (v.get("fecha") or "") for k, v in cache.items()
                    if str(k).isdigit() and isinstance(v, dict)}
    nuevos = sorted(i for i in fechas_cache if i > watermark)
    retries = sorted(int(i) for i in pendientes if str(i).isdigit())
    procesadas = 0
    try:
        for id_acta in retries + nuevos:
            es_nuevo = id_acta > watermark
            if es_nuevo and fechas_cache.get(id_acta, "") < _BLOQUEO_ERA_DESDE:
                watermark = id_acta   # anterior a la gestión: ni se descarga
                continue
            try:
                resuelta, nota = _bloqueo_clasificar_acta_diputados(session, registro, id_acta)
            except Exception as e:
                # transitorio (PDF inaccesible, CKAN caído): cortar acá — el
                # watermark queda en el último id resuelto y mañana se retoma
                print(f"  [WARN] bloqueo_sostenido: {e} — el walk corta acá y reintenta mañana")
                raise RuntimeError(f"clasificación de Diputados incompleta en acta {id_acta}") from e
            if resuelta:
                pendientes.pop(str(id_acta), None)
                if nota:
                    notas[str(id_acta)] = nota
            else:
                pendientes[str(id_acta)] = nota or "pendiente de triage manual"
            if es_nuevo:
                watermark = id_acta
            procesadas += 1
            if procesadas % 25 == 0:
                estado["clasificadas_hasta_id"] = watermark
                _guardar_derrotas_registro(registro)
    finally:
        estado["clasificadas_hasta_id"] = watermark


def _actas_senado_insistencias(session: requests.Session, anio: int):
    """[{id, fecha, titulo}] de las actas del Senado del año cuyo título es
    una INSISTENCIA de veto (palabra "insistencia", excluyendo las
    habilitaciones de tratamiento sobre tablas — que son la moción procesal
    previa, no la insistencia misma). Mismo POST/parseo que
    _actas_senado_26122. None si el request falló."""
    r = _paced_post(session, SENADO_BASE, "/votaciones/actas",
                    data={"busqueda_actas[anio]": str(anio)})
    if r is None:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    actas, vistos = [], set()
    for fila in soup.select("tr"):
        link = fila.find("a", href=_RE_DETALLE_ACTA_SENADO)
        span_fecha = fila.find("span", style=lambda s: s and _RE_DISPLAY_NONE.search(s))
        if link is None or span_fecha is None:
            continue
        m = _RE_DETALLE_ACTA_SENADO.search(link["href"])
        if not m:
            continue
        id_acta = m.group(1)
        try:
            fecha = datetime.strptime(span_fecha.get_text(strip=True), "%Y%m%d")
        except ValueError:
            continue
        if fecha.year != anio or id_acta in vistos:
            continue
        titulo = re.sub(r"\s+", " ", fila.get_text(" ", strip=True))
        titulo = titulo.split("Ver Expedientes")[0].strip()
        t = titulo.lower()
        if not re.search(r"\binsistencia\b", t) or "sobre tablas" in t or "habilitaci" in t:
            continue
        vistos.add(id_acta)
        actas.append({"id": id_acta, "fecha": fecha, "titulo": titulo})
    return actas


def _bloqueo_detectar_insistencias_senado(registro: dict) -> None:
    """Detecta insistencias de veto votadas en el recinto del Senado (desde
    2024, backfill inherente: las actas ya vistas quedan en
    actas_senado_insistencia_vistas y no se re-piden). Insistió = afirmativos
    ≥ 2/3 de los votos emitidos (art. 83 CN). Un título sin número de ley
    matcheable avisa en cada corrida hasta resolverse a mano en la semilla
    (caso real 27.790 Bahía Blanca). Muta `registro`; el caller persiste."""
    session = _hcdn_votaciones_session()
    vistos = registro.setdefault("actas_senado_insistencia_vistas", {})
    for anio in range(2024, date.today().year + 1):
        actas = _actas_senado_insistencias(session, anio)
        if actas is None:
            raise ValueError(f"listado de actas del Senado {anio} inaccesible")
        for acta in actas:
            if acta["id"] in vistos:
                continue
            m = _RE_PROYECTO_LEY.search(acta["titulo"])
            if not m:
                # no se marca vista: el aviso se repite cada corrida hasta que
                # alguien la resuelva a mano (mismo criterio que las 26.122
                # sin número de decreto legible)
                print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {acta['id']} del Senado es "
                      f"una insistencia sin número de ley legible — revisar a mano: "
                      f"{acta['titulo'][:140]}")
                continue
            ley = f"{m.group(1)}.{m.group(2)}"
            veto = next((v for v in registro["vetos"] if v.get("proyecto") == ley), None)
            if veto is None:
                print(f"[WARN] {CINTURON}.bloqueo_sostenido: acta {acta['id']} del Senado "
                      f"insiste la ley {ley} pero el registro no tiene ese veto — revisar a mano")
                continue
            r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
            if r is None:
                raise ValueError(f"detalleActa {acta['id']} del Senado inaccesible")
            filas = _parsear_acta(r.text)
            afirm = sum(1 for f in filas if f["voto"] == "AFIRMATIVO")
            neg = sum(1 for f in filas if f["voto"] == "NEGATIVO")
            if afirm == 0 and neg == 0:
                vistos[acta["id"]] = f"{ley}: votación sin votos registrados (anulada/rehecha) — sin efecto"
                continue
            fecha = acta["fecha"].strftime("%Y-%m-%d")
            if not any(iv.get("camara") == "Senado" and iv.get("fecha") == fecha
                       for iv in veto.get("insistencias_votadas", [])):
                resultado = "insistio_camara" if afirm >= 2 * neg else "insistencia_rechazada"
                veto.setdefault("insistencias_votadas", []).append({
                    "fecha": fecha, "camara": "Senado", "resultado": resultado,
                    "fuente": f"acta {acta['id']} senado.gob.ar ({afirm}-{neg})"})
            vistos[acta["id"]] = f"{ley}: insistencia votada ({afirm}-{neg})"


def _bloqueo_desafios(registro: dict) -> list[dict]:
    """Normas DESAFIADAS en el recinto, una fila por norma:
    [{nombre, fecha_desafio, fecha_caida | None}] ascendente por desafío.
    Veto: desafiado desde su primera insistencia votada (o desde la
    insistencia completa, si el registro no tiene la votación — defensivo);
    caído en la insistencia completa. Decreto: desafiado desde su primera
    votación en el recinto (rechazo o sostenimiento); caído cuando rechaza
    la SEGUNDA cámara distinta (ley 26.122, art. 24 — el rechazo de una sola
    cámara deja la norma en pie, caso real DNU 70/2023)."""
    out = []
    for v in registro.get("vetos", []):
        fechas = [iv["fecha"] for iv in v.get("insistencias_votadas", []) if iv.get("fecha")]
        if v.get("insistencia_completa"):
            fechas.append(v["insistencia_completa"])
        if not fechas:
            continue
        out.append({"nombre": f"ley {v['proyecto']}", "fecha_desafio": min(fechas),
                    "fecha_caida": v.get("insistencia_completa")})
    for d in registro.get("decretos", []):
        fechas = ([rz["fecha"] for rz in d.get("rechazos", []) if rz.get("fecha")]
                  + [s["fecha"] for s in d.get("sostenimientos", []) if s.get("fecha")])
        if not fechas:
            continue
        caida, camaras = None, set()
        for rz in sorted(d.get("rechazos", []), key=lambda r: r.get("fecha") or ""):
            if not rz.get("fecha"):
                continue
            camaras.add(rz.get("camara"))
            if len(camaras) >= 2:
                caida = rz["fecha"]
                break
        out.append({"nombre": d.get("etiqueta") or d.get("clave", "?"),
                    "fecha_desafio": min(fechas), "fecha_caida": caida})
    return sorted(out, key=lambda e: e["fecha_desafio"])


def _bloqueo_tasa_12m(desafios: list, referencia: date):
    """(pct_sostenidas, n_desafiadas, n_caidas, ultimo_desafio) en la ventana
    de los 12 meses calendario que terminan en el mes de `referencia` —
    misma ventana que _derrotas_conteo_12m, así card y serie cuentan igual.
    La caída se evalúa AL CIERRE de `referencia` (estado histórico
    reproducible: un punto ya publicado no cambia porque la norma cayera
    después). None si no hubo desafíos en la ventana (sin denominador no hay
    tasa — el motor renormaliza)."""
    meses = referencia.year * 12 + (referencia.month - 1)
    desde = meses - 11
    ym_desde = f"{desde // 12}-{desde % 12 + 1:02d}"
    ym_hasta = f"{referencia.year}-{referencia.month:02d}"
    corte = referencia.isoformat()
    en_ventana = [e for e in desafios if ym_desde <= e["fecha_desafio"][:7] <= ym_hasta
                  and e["fecha_desafio"] <= corte]
    if not en_ventana:
        return None
    caidas = sum(1 for e in en_ventana if e["fecha_caida"] and e["fecha_caida"] <= corte)
    n = len(en_ventana)
    return (round((n - caidas) / n * 100.0, 1), n, caidas,
            max(e["fecha_desafio"] for e in en_ventana))


# ── desafios_legislativos sin las actas de Diputados: tramo PROVISORIO ───────
#
# El recorrido de actas de Diputados (PDFs de votaciones.hcdn.gob.ar) falla
# desde los runners de CI y anda desde la Mac; desde el 31-jul-2026 eso dejaba
# a `desafios_legislativos` sin calcular (la compuerta de `main` exigía el
# recorrido completo), aunque Senado e InfoLeg —de donde sale el resto del
# registro— responden bien. La regla de qué cuenta como desafío NO cambia
# (`_bloqueo_desafios`): una insistencia de veto votada o un decreto puesto a
# votación bajo la ley 26.122. Lo que cambia es de dónde se sabe, para el
# tramo posterior a la última acta de Diputados que se pudo clasificar:
#
#   * Se detectan, en el temario de cada sesión de Diputados de ese tramo
#     (www.hcdn.gob.ar, mismo host del índice que ya lee `veto_quorum` desde
#     CI), los ítems que tratan una insistencia de veto o un DNU de la 26.122.
#   * Sólo cuenta si la sesión se realizó (su página trae la versión taquigráfica;
#     el temario se publica antes) y el diario nombra la norma, y una vez por
#     norma. El índice tiene que incluir la sesión del corte.
#   * Cada uno entra como DESAFÍO (se llevó al recinto: eso es lo que cuenta
#     este indicador, "sin importar cómo termine") pero NUNCA como caída: sin el
#     acta no se sabe el resultado, y declarar una caída sin verla sería
#     inventarla. Es el único dato provisorio: `caidas_12m` y
#     `sostenidas_12m` de la corrida pueden estar sub/sobre-contadas en esos
#     ítems hasta que el acta se pueda leer.
#   * El registro en disco NO se toca con ellos: cuando el acta vuelve a ser
#     legible, el clasificador normal los registra con su resultado real y el
#     provisorio desaparece solo (se deduplica por cámara + fecha).
#   * Si el índice o el temario de una sesión del tramo no se pueden leer, no
#     se acredita nada: se devuelve None y rige el cache del snapshot anterior.

_RE_TEMARIO_INICIO_ITEM = re.compile(
    r"(?m)^(?=\d{1,5}-[A-Z]{1,4}-\d{4}\b|PE\s+\d+/\d+\b)")
_RE_TEMARIO_DNU = re.compile(
    r"(?:DECRETO(?:\s+DE\s+NECESIDAD\s+Y\s+URGENCIA)?|DNU)\s*(?:N\s*[º°O.]*\s*)?"
    r"(\d{1,4})\s*/\s*(\d{2,4})\b")
_RE_TEMARIO_VETO_TOTAL = re.compile(r"\bOBSERVA\s+TOTALMENTE\b|\bINSISTIR\s+EN\b")
_RE_TEMARIO_LEY_VETADA = re.compile(r"\b(2[5-9])\.?(\d{3})\b")


def _plano_mayusculas(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[ \t]+", " ", sin_tildes.upper())


def _temario_pdf_desde_sesion_html(html: str) -> str | None:
    """Texto del temario de una sesión de Diputados. La página de la sesión trae
    el PDF del temario embebido en base64 (`var pdl = "…"`); None si la sesión
    no tiene temario publicado (p. ej. la página existe pero aún no lo cargaron)."""
    m = re.search(r'var pdl = "([^"]+)"', html)
    if not m:
        return None
    import base64
    pdf = base64.b64decode(re.sub(r"\s+", "", m.group(1)))
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return "\n".join(pg.extract_text() or "" for pg in doc.pages)


def _normas_desafiadas_en_temario(texto: str) -> list[dict]:
    """[{"tipo": "decreto", "clave": "70/2023"} | {"tipo": "veto", "ley": "27.793"}]
    de los ítems del temario que traen al recinto una norma del Ejecutivo.

    Mismo criterio que el clasificador de actas: un DNU cuenta si el ítem es el
    de la bicameral/ley 26.122 (los proyectos de resolución que sólo declaran
    la nulidad de un decreto NO son su votación), y se omite el que parece una
    aprobación (dirección de la moción ambigua: queda para triage, como en las
    actas). Un veto cuenta si el ítem es la comunicación de la observación
    TOTAL ("se observa totalmente y se devuelve…") o "insistir en la sanción
    original"; las observaciones parciales no."""
    out, vistos = [], set()
    for item in _RE_TEMARIO_INICIO_ITEM.split(_plano_mayusculas(texto)):
        txt = re.sub(r"\s+", " ", item)
        if _RE_TEMARIO_VETO_TOTAL.search(txt):
            m = _RE_TEMARIO_LEY_VETADA.search(txt.split("REGISTRAD")[-1])
            if m and "HABILITACI" not in txt and "SOBRE TABLAS" not in txt:
                clave = ("veto", f"{m.group(1)}.{m.group(2)}")
                if clave not in vistos:
                    vistos.add(clave)
                    out.append({"tipo": "veto", "ley": clave[1]})
            continue
        if "BICAMERAL" in txt or "26122" in txt or "26.122" in txt:
            m = _RE_TEMARIO_DNU.search(txt)
            if not m:
                continue
            if "APRUEBA" in txt or "VALIDEZ" in txt:
                print(f"[WARN] {CINTURON}.desafios_legislativos: el temario trae el decreto "
                      f"{m.group(1)}/{m.group(2)} con aire de dictamen de APROBACIÓN — "
                      f"no se cuenta en el tramo provisorio (triage manual)")
                continue
            anio = m.group(2)
            anio = f"20{anio}" if len(anio) == 2 else anio
            clave = ("decreto", f"{int(m.group(1))}/{anio}")
            if clave not in vistos:
                vistos.add(clave)
                out.append({"tipo": "decreto", "clave": clave[1]})
    return out


def _corte_actas_diputados(registro: dict) -> str:
    """Fecha (YYYY-MM-DD) hasta la cual las actas de Diputados están
    clasificadas en el registro: la del acta del watermark en el caché
    permanente. Sin dato, la era de la gestión (se revisa todo el tramo)."""
    estado = registro.get("actas_diputados_bloqueo", {})
    wm = str(int(estado.get("clasificadas_hasta_id") or 0))
    entrada = _cargar_cache_cohesion_diputados().get(wm)
    if isinstance(entrada, dict) and entrada.get("fecha"):
        return entrada["fecha"]
    return _BLOQUEO_ERA_DESDE


def _texto_diario_taquigrafico(url: str) -> str:
    """Texto de la versión taquigráfica (diario de sesiones) de una reunión."""
    r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    with pdfplumber.open(io.BytesIO(r.content)) as doc:
        return "\n".join(pg.extract_text() or "" for pg in doc.pages)


def _fecha_ya_votada_en_diputados(entry: dict, campos: tuple, fecha: str) -> bool:
    return any(x.get("camara") == "Diputados" and x.get("fecha") == fecha
               for campo in campos for x in entry.get(campo, []))


_RE_DIARIO_URL = re.compile(r"https?://[^\"'\s]*dtaquigrafos/diarios/[^\"'\s]+\.pdf")


def _diario_url_desde_sesion_html(html: str) -> str | None:
    """URL de la versión taquigráfica de la sesión. Sólo existe cuando la sesión
    se realizó: el temario, en cambio, se publica antes (la del 15-oct-2026 ya lo
    tenía el 10-oct). None = no hay prueba de que la sesión haya ocurrido."""
    m = _RE_DIARIO_URL.search(html)
    return m.group(0) if m else None


def _norma_figura_en_diario(norma: dict, texto: str) -> bool:
    """¿El diario de sesiones nombra la norma? Un ítem del temario puede quedar
    sin tratar (la ley 27.790 figuró el 20-ago-2025 y Diputados nunca la trató)."""
    if norma["tipo"] == "decreto":
        num, anio = norma["clave"].split("/")
        patron = rf"(?<![\d./]){int(num)}\s*/\s*(?:20)?{anio[-2:]}\b"
    else:
        patron = rf"(?<!\d){norma['ley'].replace('.', r'\.?')}(?!\d)"
    return re.search(patron, texto) is not None


def _norma_ya_desafiada(registro: dict, norma: dict) -> bool:
    """¿El registro ya la cuenta como desafiada (p. ej. por el Senado)? Entonces
    el temario no agrega un desafío: `valor` cuenta normas, no apariciones."""
    if norma["tipo"] == "decreto":
        entry = next((d for d in registro["decretos"] if d.get("clave") == norma["clave"]), None)
        return bool(entry) and bool(_bloqueo_desafios({"decretos": [entry]}))
    entry = next((v for v in registro["vetos"] if v.get("proyecto") == norma["ley"]), None)
    return bool(entry) and bool(_bloqueo_desafios({"vetos": [entry]}))


def _desafios_provisorios_diputados(registro: dict, hoy: date | None = None
                                    ) -> tuple[list[dict], list[dict]]:
    """Desafíos del tramo sin acta legible (ver bloque de comentario arriba):
    ([{"tipo", "clave"|"ley", "fecha", "sesion"}], sesiones_sin_confirmar).
    Una norma cuenta sólo si la sesión se realizó (tiene versión taquigráfica) y
    el diario la nombra; una por norma. Levanta si no puede acreditar el tramo
    (índice que no llega al corte, temario o diario ilegible): sin eso, un cero
    no probaría nada."""
    hoy = hoy or date.today()
    corte = _corte_actas_diputados(registro)
    indice = _sesiones_diputados_registros()
    # el índice tiene que llegar hasta el acta del corte; si no, está truncado
    # y un tramo vacío sería un artefacto
    if corte == _BLOQUEO_ERA_DESDE:
        ancla = any(r["fecha"] <= corte for r in indice)
    else:
        # Una sesión que pasa la medianoche fecha sus últimas actas al día
        # siguiente: la del 21-oct-2026 cerró con actas del 22 y el índice la
        # lista el 21, así que el ancla exacta no aparecía nunca y el tramo
        # sin actas no corría (7 al 13-nov-2026). Vale la sesión del corte o
        # la de la víspera.
        vispera = (date.fromisoformat(corte) - timedelta(days=1)).isoformat()
        ancla = any(r["fecha"] in (corte, vispera) for r in indice)
    if not ancla:
        raise ValueError(f"el índice de sesiones no incluye la sesión del corte ({corte}): "
                         f"no cubre el tramo sin actas")
    candidatas = [r for r in indice
                  if r["fecha"] >= corte and r["fecha"] <= hoy.isoformat()
                  and not r["en_minoria"]]
    provisorios, sin_confirmar, vistas = [], [], set()
    for ses in candidatas:
        r = requests.get(ses["url"], headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        texto = _temario_pdf_desde_sesion_html(r.text)
        if texto is None:
            raise ValueError(f"la sesión del {ses['fecha']} ({ses['url']}) no tiene temario "
                             f"legible: no se acredita el tramo sin actas")
        normas = _normas_desafiadas_en_temario(texto)
        diario_url = _diario_url_desde_sesion_html(r.text)
        if diario_url is None:
            if normas:
                sin_confirmar.append(ses)
            continue
        diario = _texto_diario_taquigrafico(diario_url) if normas else ""
        for norma in normas:
            clave = norma.get("clave") or norma["ley"]
            if clave in vistas or _norma_ya_desafiada(registro, norma):
                continue
            if norma["tipo"] == "veto" and not any(
                    v.get("proyecto") == norma["ley"] for v in registro["vetos"]):
                print(f"[WARN] {CINTURON}.desafios_legislativos: el temario del "
                      f"{ses['fecha']} trae el veto de la ley {norma['ley']} que el "
                      f"registro no conoce — no se cuenta (triage manual)")
                continue
            if not _norma_figura_en_diario(norma, diario):
                continue
            vistas.add(clave)
            provisorios.append({**norma, "fecha": ses["fecha"], "sesion": ses["url"]})
    return provisorios, sin_confirmar


def _registro_con_provisorios(registro: dict, provisorios: list[dict]) -> dict:
    """Copia del registro con los desafíos provisorios agregados como votación
    de Diputados SIN resultado conocido: cuentan como desafío (primera votación
    en el recinto) y no como caída (la caída exige rechazo o insistencia
    completa, que sólo el acta puede probar). No muta el original."""
    import copy
    reg = copy.deepcopy(registro)
    for p in provisorios:
        if p["tipo"] == "decreto":
            entry = next((d for d in reg["decretos"] if d.get("clave") == p["clave"]), None)
            if entry is None:
                entry = {"clave": p["clave"], "etiqueta": f"DNU {p['clave']}", "tipo": "DNU",
                         "rechazos": [], "sostenimientos": []}
                reg["decretos"].append(entry)
            entry.setdefault("sostenimientos", []).append({
                "fecha": p["fecha"], "camara": "Diputados", "tipo": "provisorio_sin_acta"})
        else:
            entry = next(v for v in reg["vetos"] if v.get("proyecto") == p["ley"])
            entry.setdefault("insistencias_votadas", []).append({
                "fecha": p["fecha"], "camara": "Diputados", "resultado": "provisorio_sin_acta"})
    return reg


def fetch_desafios_legislativos_sin_actas() -> dict | None:
    """`desafios_legislativos` cuando las actas de Diputados no se pudieron
    recorrer (ver el bloque de comentario de arriba). Refresca antes lo que sí
    llega —insistencias del Senado— y arma el resultado con el tramo provisorio
    marcado en el propio dato (`provisorio`, `provisorio_n`) y en el texto."""
    try:
        registro = _cargar_derrotas_registro()
        if registro is None:
            raise ValueError(f"registro de eventos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
        try:
            _bloqueo_detectar_insistencias_senado(registro)
        finally:
            _guardar_derrotas_registro(registro)
        provisorios, sin_confirmar = _desafios_provisorios_diputados(registro)
        resultado = fetch_desafios_legislativos(
            registro=_registro_con_provisorios(registro, provisorios))
        if resultado is None:
            return None
        resultado["provisorio"] = True
        resultado["provisorio_n"] = len(provisorios)
        resultado["fuente"] = ("Actas de votación del Senado + InfoLeg (vetos e insistencias) + "
                               "temario y versión taquigráfica de las sesiones de Diputados "
                               "(tramo sin actas) — elaboración CIGOB")
        resultado["provisorio_normas"] = [
            f"{p.get('clave') or 'ley ' + p['ley']} ({p['fecha']})" for p in provisorios]
        aviso = ("Provisorio: las actas de Diputados no pudieron leerse en esta corrida; "
                 + (f"{len(provisorios)} desafío(s) salen del temario de las sesiones "
                    f"({', '.join(resultado['provisorio_normas'])}) y no se cuentan como "
                    f"caídas hasta verificar el acta."
                    if provisorios else
                    "no hay veto ni DNU confirmado en el tramo sin acta.")
                 + (f" {len(sin_confirmar)} sesión(es) con veto o DNU en el temario siguen "
                    f"sin versión taquigráfica y no se cuentan hasta confirmarlas."
                    if sin_confirmar else ""))
        resultado["detalle_txt"] = f"{resultado['detalle_txt'].rstrip('.')}. {aviso}"
        for p in provisorios:
            print(f"[WARN] {CINTURON}.desafios_legislativos: desafío PROVISORIO "
                  f"{p.get('clave') or 'ley ' + p['ley']} en la sesión del {p['fecha']} "
                  f"(temario; acta de Diputados no leída)")
        return resultado
    except Exception as e:
        _warn("desafios_legislativos", f"tramo sin actas no acreditado ({e})")
        return None


def resolver_desafios_legislativos(resultado_bloqueo: dict | None,
                                   registro_actualizado: bool) -> dict | None:
    """Compuerta de `main`: con el bloqueo calculado (actas de Diputados
    completas) rige el camino de siempre; si no, y mientras el registro de
    eventos (Senado + InfoLeg) esté al día, el camino sin actas."""
    if resultado_bloqueo is not None:
        return fetch_desafios_legislativos()
    if registro_actualizado:
        return fetch_desafios_legislativos_sin_actas()
    return None


def fetch_desafios_legislativos(registro: dict | None = None) -> dict | None:
    """
    Cuántas normas propias del Ejecutivo fueron DESAFIADAS en el recinto en los
    últimos 12 meses calendario (insistencias de veto votadas + decretos puestos
    a votación bajo la ley 26.122). Menor = mejor: mide con qué frecuencia el
    Congreso decide dar la pelea, sin importar cómo termine.

    Reemplaza a `derrotas_legislativas` en el índice (ADR-0089), que salía del
    mismo registro de eventos y correlacionaba **−0,984** con la tasa de
    bloqueo. Desde mar-2025 los dos son, mes a mes, literalmente el mismo
    número: 16 lecturas consecutivas en que las derrotas igualan exactamente a
    las normas caídas del denominador del bloqueo.

    No es una identidad algebraica —difieren en 12 meses de 2024— porque cuentan
    la caída distinto: para las derrotas, que una cámara rechace un decreto ya
    es una derrota política; para el bloqueo, la norma cae recién cuando la
    rechaza la SEGUNDA cámara (ley 26.122, art. 24). El DNU 70/2023 es el caso
    testigo: el Ejecutivo perdió la votación y conservó la norma. Ambas
    lecturas son correctas, pero en el régimen actual convergieron.

    El par (desafíos, tasa) es en cambio la descomposición del fenómeno en sus
    dos preguntas —cuánto lo confrontan y cuánto aguanta— y baja el
    acoplamiento a −0,828. No lo elimina: la ventana tiene ~10 eventos y
    ninguna descomposición de un conjunto tan chico queda independiente.

    Las derrotas se siguen relevando y quedan a la vista como dato dentro de la
    card de bloqueo (`caidas_12m`); lo que sale es su puntaje propio.

    ADR-0330: cuando la ventana de 12 meses queda en cero (`n == 0`), el
    `detalle_txt` deja de leerse como ausencia de dato — cero desafíos es la
    señal más fuerte de gobernabilidad legislativa que este par puede dar, no
    "no pasó nada" — y agrega, del registro histórico completo (no de un
    número fijo), qué proporción sobrevivió las veces que sí hubo desafío.
    Reemplaza a `bloqueo_sostenido`, que hasta entonces cargaba ese dato y
    salió del índice y del tablero por enmudecer justo en este caso.
    """
    try:
        if registro is None:
            registro = _cargar_derrotas_registro()
        if registro is None:
            raise ValueError(f"registro de eventos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
        # No reclasifica: corre después de fetch_bloqueo_sostenido, que ya dejó
        # el registro actualizado. Leer y contar, nada más.
        desafios = _bloqueo_desafios(registro)
        tasa = _bloqueo_tasa_12m(desafios, date.today())
        # Un conteo puede ser cero aunque la razón no tenga denominador.
        _pct, n, caidas, ultimo = tasa if tasa is not None else (None, 0, 0, None)
        if n == 0:
            hist_n = len(desafios)
            hist_caidas = sum(1 for e in desafios if e["fecha_caida"])
            if hist_n:
                hist_pct = round((hist_n - hist_caidas) / hist_n * 100.0, 1)
                cm = lambda x: str(x).replace(".", ",")
                detalle_txt = (
                    "Ninguna norma del Ejecutivo fue desafiada en el recinto en los "
                    "últimos 12 meses — cero desafíos es la señal, no un dato "
                    f"faltante. Cuando los hubo (histórico completo: {hist_n} normas "
                    f"desde marzo de 2024), el {cm(hist_pct)}% siguió en pie "
                    f"({hist_n - hist_caidas} de {hist_n})."
                )
            else:
                detalle_txt = ("Ninguna norma del Ejecutivo fue desafiada en el recinto "
                               "en los últimos 12 meses — cero desafíos es la señal, no "
                               "un dato faltante.")
        else:
            detalle_txt = (f"{n} normas propias desafiadas en el recinto en los últimos 12 meses "
                           f"({caidas} cayeron, {n - caidas} siguen en pie)")
        return {
            "valor":          float(n),
            "caidas_12m":     caidas,
            "sostenidas_12m": n - caidas,
            "ultimo_desafio": ultimo,
            "unidad":         "normas del Ejecutivo desafiadas en el recinto, últimos 12 meses",
            "fuente":         ("Actas de votación de Diputados y Senado + InfoLeg "
                               "(vetos e insistencias) — elaboración CIGOB"),
            "fecha_dato":     str(date.today()),
            "desactualizado": False,
            "detalle_txt": detalle_txt,
        }
    except Exception as e:
        _warn("desafios_legislativos", str(e))
        return None


# ── Insistencias sobre vetos y rechazos de decretos (ADR-0377) ─────────────
# Reemplazan a `veto_quorum` y `desafios_legislativos` (reunión del 26-oct-2026:
# «están mal formuladas»). Salen del MISMO registro versionado que ya actualiza
# fetch_derrotas_legislativas, así que no piden red: leen y cuentan. Las dos
# cuentan sólo lo CONSUMADO en las dos cámaras —la ley promulgada por
# insistencia (art. 83 CN) y el decreto derogado por el rechazo de la segunda
# cámara (ley 26.122, art. 24)—, en la ventana de 12 meses calendario que
# termina en el mes de referencia (la misma que _bloqueo_tasa_12m).

def _fecha_segunda_insistencia(veto: dict) -> str:
    """Fecha de la insistencia de la segunda cámara (ADR-0377).

    `insistencia_completa` es la publicación de la ley en el Boletín cuando la
    detecta la corrida (`_derrotas_detectar_insistencias`), que llega semanas
    después del voto: la 27.795 y la 27.796 se insistieron el 2-oct-2025 y se
    publicaron el 21. Si las dos cámaras tienen su voto de insistencia
    registrado, decide el de la segunda; si no, queda la publicación
    (ADR-0410)."""
    votos = [iv for iv in veto.get("insistencias_votadas") or []
             if iv.get("resultado") == "insistio_camara" and iv.get("fecha")]
    primeras = [min(iv["fecha"] for iv in votos if iv.get("camara") == c)
                for c in ("Diputados", "Senado")
                if any(iv.get("camara") == c for iv in votos)]
    if len(primeras) == 2 and max(primeras) <= veto["insistencia_completa"]:
        return max(primeras)
    return veto["insistencia_completa"]


def _insistencias_completas(registro: dict) -> list[dict]:
    """Vetos con insistencia consumada en las dos cámaras: [{nombre, fecha}],
    fechados en la insistencia de la segunda cámara."""
    return sorted(({"nombre": f"ley {v['proyecto']} ({v.get('tema', '')})",
                    "fecha": _fecha_segunda_insistencia(v)}
                   for v in registro.get("vetos", []) if v.get("insistencia_completa")),
                  key=lambda e: e["fecha"])


def _decretos_derogados(registro: dict) -> list[dict]:
    """Decretos de la ley 26.122 (DNU y delegados) rechazados por las dos
    cámaras, fechados en el rechazo de la segunda: [{nombre, fecha}]."""
    out = []
    for d in registro.get("decretos", []):
        camaras = set()
        for rz in sorted(d.get("rechazos", []), key=lambda r: r.get("fecha") or ""):
            if not rz.get("fecha"):
                continue
            camaras.add(rz.get("camara"))
            if len(camaras) >= 2:
                out.append({"nombre": f"{d.get('etiqueta') or d.get('clave', '?')} ({d.get('tema', '')})",
                            "fecha": rz["fecha"]})
                break
    return sorted(out, key=lambda e: e["fecha"])


def _eventos_12m(eventos: list[dict], referencia: date) -> list[dict]:
    """Eventos de los 12 meses calendario que terminan en el mes de
    `referencia`, sin pasar de la fecha de referencia."""
    meses = referencia.year * 12 + (referencia.month - 1)
    desde = meses - 11
    ym_desde = f"{desde // 12}-{desde % 12 + 1:02d}"
    ym_hasta = f"{referencia.year}-{referencia.month:02d}"
    corte = referencia.isoformat()
    return [e for e in eventos
            if ym_desde <= e["fecha"][:7] <= ym_hasta and e["fecha"] <= corte]


def serie_eventos_12m(eventos: list[dict], desde: str = "2023-12",
                      hasta: date | None = None) -> dict:
    """{YYYY-MM: conteo 12m} evaluado al cierre de cada mes, desde `desde`."""
    hasta = hasta or date.today()
    out = {}
    anio, mes = map(int, desde.split("-"))
    while (anio, mes) <= (hasta.year, hasta.month):
        ultimo = (date(anio + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)
                  if (anio, mes) != (hasta.year, hasta.month) else hasta)
        out[f"{anio}-{mes:02d}"] = float(len(_eventos_12m(eventos, ultimo)))
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return out


def _fecha_dmy(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def _conteo_eventos(nombre: str, eventos: list[dict], unidad: str,
                    que: str) -> dict:
    en_ventana = _eventos_12m(eventos, date.today())
    n = len(en_ventana)
    if n:
        detalle_txt = (f"{n} en los últimos 12 meses: "
                       + "; ".join(f"{e['nombre']}, {_fecha_dmy(e['fecha'])}" for e in en_ventana) + ".")
    else:
        ultimo = eventos[-1] if eventos else None
        detalle_txt = (f"Ninguna en los últimos 12 meses: cero es la señal, no un dato faltante."
                       + (f" La última fue {ultimo['nombre']}, el {_fecha_dmy(ultimo['fecha'])}." if ultimo else ""))
    return {
        "valor":          float(n),
        "unidad":         unidad,
        "fuente":         ("Actas de votación de Diputados y Senado + InfoLeg — "
                           "elaboración CIGOB"),
        "fecha_dato":     str(date.today()),
        "desactualizado": False,
        "detalle_txt":    detalle_txt,
        "eventos_12m":    en_ventana,
        "total_mandato":  len(eventos),
        "que":            que,
    }


def fetch_insistencias_vetos(registro: dict | None = None) -> dict | None:
    """Vetos del Ejecutivo a los que el Congreso les insistió con los dos
    tercios de las dos cámaras (ley promulgada por insistencia), 12 meses.
    Menor = mejor (ADR-0377)."""
    try:
        registro = registro if registro is not None else _cargar_derrotas_registro()
        if registro is None:
            raise ValueError(f"registro de eventos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
        return _conteo_eventos("insistencias_vetos", _insistencias_completas(registro),
                               "vetos insistidos por las dos cámaras, últimos 12 meses",
                               "insistencias")
    except Exception as e:
        _warn("insistencias_vetos", str(e))
        return None


def fetch_rechazos_decretos(registro: dict | None = None) -> dict | None:
    """Decretos de necesidad y urgencia y delegados derogados por el rechazo
    de las dos cámaras (ley 26.122), 12 meses. Menor = mejor (ADR-0377)."""
    try:
        registro = registro if registro is not None else _cargar_derrotas_registro()
        if registro is None:
            raise ValueError(f"registro de eventos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
        return _conteo_eventos("rechazos_decretos", _decretos_derogados(registro),
                               "decretos derogados por las dos cámaras, últimos 12 meses",
                               "rechazos")
    except Exception as e:
        _warn("rechazos_decretos", str(e))
        return None


def fetch_bloqueo_sostenido() -> dict | None:
    """
    % de normas propias desafiadas en el recinto (insistencias de veto
    votadas + validez/rechazo de decretos bajo la ley 26.122) que el
    Ejecutivo mantuvo en pie, últimos 12 meses calendario. Mayor = mejor:
    es la capacidad de bloqueo (el tercio del art. 83 CN + la vigencia de
    los decretos), el recurso de poder central de un Ejecutivo sin mayoría.

    Corre DESPUÉS de fetch_derrotas_legislativas (que actualiza vetos,
    insistencias completas y rechazos del Senado en el registro compartido)
    y de fetch_cohesion_bloque (cuyo walk deja las actas nuevas de Diputados
    en el caché permanente que este clasificador usa como universo de ids).
    La clasificación de Diputados persiste su progreso de forma incremental
    (watermark) aunque la corrida falle después; un fallo en el listado del
    Senado degrada la card al caché del snapshot anterior, sin corromper el
    registro.
    """
    try:
        registro = _cargar_derrotas_registro()
        if registro is None:
            raise ValueError(f"registro de eventos ausente o ilegible ({DERROTAS_EVENTOS_PATH})")
        try:
            _bloqueo_clasificar_diputados(registro)
            _bloqueo_detectar_insistencias_senado(registro)
        finally:
            # el progreso de clasificación ya hecho es conocimiento válido
            # (cada acta clasificada es un hecho inmutable): se persiste
            # aunque una etapa posterior haya fallado
            _guardar_derrotas_registro(registro)

        desafios = _bloqueo_desafios(registro)
        tasa = _bloqueo_tasa_12m(desafios, date.today())
        if tasa is None:
            if registro.get("actas_diputados_bloqueo", {}).get("pendientes"):
                raise ValueError("sin tasa y con actas pendientes: no se acredita universo vacío")
            return {
                "valor": None,
                "estado": "sin_universo",
                "desafiadas_12m": 0,
                "caidas_12m": 0,
                "sostenidas_12m": 0,
                "unidad": "% de normas desafiadas en el recinto que siguen en pie, últimos 12 meses",
                "fuente": "Actas de votación de Diputados y Senado + InfoLeg — elaboración CIGOB",
                "fecha_dato": str(date.today()),
                "desactualizado": False,
                "detalle_txt": ("No hubo normas desafiadas en la ventana de doce meses. "
                                "Sin denominador no hay tasa de bloqueo: no se asigna cero ni "
                                "se conserva una tasa de otra ventana. El peso se redistribuye "
                                "entre los componentes observados de la dimensión legislativa."),
            }
        pct, n, caidas, ultimo = tasa
        pendientes = registro.get("actas_diputados_bloqueo", {}).get("pendientes", {})
        return {
            "valor": pct,
            "desafiadas_12m": n,
            "caidas_12m": caidas,
            "sostenidas_12m": n - caidas,
            "ultimo_desafio": ultimo,
            "pendientes_triage": len(pendientes),
            "detalle_txt": (f"{n - caidas} de {n} normas desafiadas en el recinto siguen en pie "
                            f"(vetos con insistencia votada + decretos votados bajo la ley 26.122, "
                            f"últimos 12 meses)"),
            "unidad": "% de normas desafiadas en el recinto que siguen en pie, últimos 12 meses",
            "fuente": ("Actas de votación de Diputados y Senado + InfoLeg (vetos e insistencias) "
                       "— elaboración CIGOB"),
            "fecha_dato": str(date.today()),
            "desactualizado": False,
        }

    except Exception as e:
        _warn("bloqueo_sostenido", str(e))
        return None


# ── Rotación del gabinete (registro curado + detector de alerta InfoLeg) ─────
#
# Modelo semiautomático, mismo patrón que privatizaciones (ITCG) y
# adhesion_reformas_provincial: la FUENTE DE VERDAD es un registro curado
# versionado (data/politica/gabinete_salidas.json — cada salida con persona,
# cargo, mes de cese efectivo, decreto BO y clasificación), y un detector
# automático contra InfoLeg AVISA si aparece un decreto de renuncia
# ministerial que el registro no refleja — el detector nunca modifica el
# registro solo (distinguir eyección de pase lateral es una clasificación
# política que ningún regex hace: el Dto. 548/2026 acepta la renuncia de
# Adorni a JGM Y la de Santilli a Interior en el mismo acto, pero solo la
# primera es una salida del gabinete).
#
# El detector es de dos etapas porque el buscador de InfoLeg es OR sobre
# palabras (no frase ni AND: "acéptase la renuncia ministro" devuelve MÁS
# resultados que "renuncia" sola) y trunca la síntesis del listado a ~150
# caracteres, casi siempre antes del cargo. E1: listado mensual con
# texto="renuncia" + tipoNorma=2 (7-20 filas/mes). E2: para las filas cuyo
# resumen truncado arranca con tag de dependencia ministerial y contiene
# RENUNCIA (2-8/mes), detalle verNorma.do (cacheado en disco, patrón
# cohesion_bloque_diputados_actas_cache) y regex final de cargo sobre el
# resumen completo. Probado end-to-end sobre dic-2023→jul-2026: recall 11/11
# salidas reales, cero renuncias no-ministeriales filtradas (jueces,
# fiscales, embajadores y directorios quedan afuera por el tag de
# dependencia; los "ministros plenipotenciarios" del servicio exterior, por
# la exigencia de "MINISTR[OA] DE").

_GABINETE_INFOLEG_PAUSA = 1.6   # seg entre requests al buscador (detector)
_RE_GABINETE_TAG = re.compile(r"^(JEFATURA DE GABINETE DE MINISTROS|MINISTERIO DE[L]? )")
_RE_GABINETE_CARGO = re.compile(
    r"RENUNCIA PRESENTADA POR (?:LA|EL) ([^(]{3,80}?)\s*\(D\.?N\.?I[^)]*\)\s*"
    r"AL CARGO DE (JEFE DE GABINETE DE MINISTROS|JEFA DE GABINETE DE MINISTROS|"
    r"MINISTR[OA] DE[L]? [A-ZÑ ,]{3,70})")
_RE_GABINETE_DECRETO = re.compile(r"Decreto\s+(\d+)\s*/\s*(\d{4})")


def _norm_mayusculas(s: str) -> str:
    """Mayúsculas sin acentos (el HTML de InfoLeg mezcla ambas formas)."""
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).upper()


def cargar_gabinete_salidas() -> dict | None:
    """Registro curado de salidas de rango ministerial, o None si falta/roto."""
    try:
        return json.loads(GABINETE_SALIDAS_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None


def _indice_mes(ym: str) -> int | None:
    """'YYYY-MM' → meses desde el año 0 (para aritmética de ventanas)."""
    try:
        return int(ym[:4]) * 12 + (int(ym[5:7]) - 1)
    except (ValueError, TypeError):
        return None


def salidas_gabinete_ventana_12m(salidas: list, ym: str) -> list:
    """Salidas del registro cuyo mes de cese efectivo cae en la ventana de 12
    meses calendario que termina en `ym` (YYYY-MM, inclusive) — la métrica
    del indicador. Los movimientos laterales y las reestructuraciones de la
    Ley de Ministerios no están en `salidas` (viven en sus propias claves del
    registro), así que quedan excluidos por construcción."""
    fin = _indice_mes(ym)
    if fin is None:
        return []
    out = []
    for s in salidas:
        idx = _indice_mes(str(s.get("mes", "")))
        if idx is not None and fin - 11 <= idx <= fin:
            out.append(s)
    return out


def _cargar_cache_gabinete_decretos() -> dict:
    try:
        return json.loads(GABINETE_DECRETOS_CACHE_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}


def _guardar_cache_gabinete_decretos(cache: dict) -> None:
    GABINETE_DECRETOS_CACHE_PATH.write_text(
        json.dumps(cache, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _gabinete_sesion_infoleg():
    """(session, action_url) contra el buscador de InfoLeg — misma mecánica
    que fetch_ratio_dnu / gestion._infoleg_post (GET home → form action)."""
    session = requests.Session()
    r_home = session.get(INFOLEG_HOME, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r_home.raise_for_status()
    action_m = re.search(r'action="(/infolegInternet/[^"]+)"', r_home.text)
    if not action_m:
        raise ValueError("No se encontró la URL del formulario InfoLeg")
    time.sleep(_GABINETE_INFOLEG_PAUSA)
    return session, "https://servicios.infoleg.gob.ar" + action_m.group(1)


def _gabinete_parsear_filas(html: str) -> list:
    """Filas del listado de resultados de InfoLeg → [{id, decreto, descripcion}].
    La síntesis viene truncada a ~150 caracteres — solo sirve para el
    prefiltro de E2, nunca para clasificar."""
    filas = []
    for tr in re.findall(r"<tr[^>]*>.*?</tr>", html, re.S):
        m_id = re.search(r"verNorma\.do\?id=(\d+)", tr)
        if not m_id:
            continue
        celdas = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        limpio = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip() for c in celdas]
        titulo = limpio[0] if limpio else ""
        m_dec = _RE_GABINETE_DECRETO.search(titulo)
        filas.append({
            "id": m_id.group(1),
            "decreto": f"Decreto {m_dec.group(1)}/{m_dec.group(2)}" if m_dec else titulo[:40],
            "descripcion": limpio[-1] if len(limpio) >= 2 else "",
        })
    return filas


def _gabinete_listado_mes(session, action_url: str, anio: int, mes: int,
                           max_paginas: int = 4) -> list:
    """E1 del detector: decretos publicados en el mes con 'renuncia' en el
    texto (paginado con desplazamiento=AP, como el buscador real)."""
    ultimo_dia = calendar.monthrange(anio, mes)[1]
    data = {
        "tipoNorma": "2", "numero": "", "anioSancion": "", "dependencia": "",
        "diaPubDesde": "01", "mesPubDesde": f"{mes:02d}", "anioPubDesde": str(anio),
        "diaPubHasta": str(ultimo_dia), "mesPubHasta": f"{mes:02d}", "anioPubHasta": str(anio),
        "texto": "renuncia",
    }
    r = session.post(action_url, data=data, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    time.sleep(_GABINETE_INFOLEG_PAUSA)
    if re.search(r"No se encontraron normas", r.text, re.IGNORECASE):
        return []
    m = re.search(r"Encontradas?[:\s]+(\d+)", r.text, re.IGNORECASE)
    total = int(m.group(1)) if m else None
    filas = _gabinete_parsear_filas(r.text)
    pagina = 2
    while total and len(filas) < total and pagina <= max_paginas:
        rp = session.post(action_url, data={"desplazamiento": "AP", "irAPagina": str(pagina)},
                          headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        rp.raise_for_status()
        time.sleep(_GABINETE_INFOLEG_PAUSA)
        nuevas = _gabinete_parsear_filas(rp.text)
        if not nuevas:
            break
        filas.extend(nuevas)
        pagina += 1
    return filas


def _gabinete_resumen_norma(session, norma_id: str, cache: dict) -> str:
    """E2 del detector: el campo Resumen COMPLETO de verNorma.do (el listado
    lo trunca antes del cargo). Cacheado en disco de inmediato — una norma
    publicada no cambia, y el caché evita repagar los GET en cada corrida
    (mismo criterio que la caché permanente por acta de Diputados)."""
    if norma_id in cache:
        return cache[norma_id]
    r = session.get(f"https://servicios.infoleg.gob.ar/infolegInternet/verNorma.do?id={norma_id}",
                    headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    time.sleep(_GABINETE_INFOLEG_PAUSA)
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))
    m = re.search(r"Resumen:\s*(.*?)(?:Texto completo de la norma|Esta norma|$)", txt)
    resumen = _norm_mayusculas(m.group(1).strip()) if m else ""
    cache[norma_id] = resumen
    _guardar_cache_gabinete_decretos(cache)
    return resumen


def _detectar_salidas_gabinete_infoleg(meses_atras: int = 1) -> list | None:
    """Detector de alerta: renuncias a cargos de rango ministerial publicadas
    en el BO en el mes corriente y los `meses_atras` previos (el decreto puede
    llegar hasta ~40 días después del hecho político — caso Ferraro). Devuelve
    [{decreto, persona, cargo, mes_bo}] dedupeado (un mismo decreto puede
    repetir el párrafo de una renuncia en su resumen), o None si InfoLeg no
    respondió — el indicador NO depende de esto para publicar (el registro
    curado manda), solo para avisar."""
    try:
        session, action_url = _gabinete_sesion_infoleg()
    except Exception:
        return None
    hoy = date.today()
    meses = []
    anio, mes = hoy.year, hoy.month
    for _ in range(meses_atras + 1):
        meses.append((anio, mes))
        anio, mes = (anio - 1, 12) if mes == 1 else (anio, mes - 1)

    cache = _cargar_cache_gabinete_decretos()
    detecciones, vistos = [], set()
    for anio, mes in meses:
        try:
            filas = _gabinete_listado_mes(session, action_url, anio, mes)
        except Exception:
            return None   # listado caído: sin señal confiable, mejor no "detectar nada"
        for fila in filas:
            desc = _norm_mayusculas(fila["descripcion"])
            if not _RE_GABINETE_TAG.search(desc) or "RENUNCIA" not in desc:
                continue
            try:
                resumen = _gabinete_resumen_norma(session, fila["id"], cache)
            except Exception:
                continue   # un detalle caído no invalida el resto del barrido
            for m_c in _RE_GABINETE_CARGO.finditer(resumen):
                clave = (fila["decreto"], m_c.group(1).strip(), m_c.group(2).strip())
                if clave in vistos:
                    continue
                vistos.add(clave)
                detecciones.append({
                    "decreto": fila["decreto"],
                    "persona": m_c.group(1).strip().title(),
                    "cargo": m_c.group(2).strip(),
                    "mes_bo": f"{anio}-{mes:02d}",
                })
    return detecciones


def _gabinete_discrepancias(registro: dict, detecciones: list) -> list:
    """Detecciones cuyo decreto NO está citado en el registro curado (ni como
    salida ni como movimiento lateral): son las que exigen curaduría. Se
    compara por número de decreto (no por persona) para que una re-salida de
    una persona ya registrada también dispare la alerta."""
    texto_registro = json.dumps(registro, ensure_ascii=False)
    decretos_registrados = {f"Decreto {n}/{a}" for n, a
                            in _RE_GABINETE_DECRETO.findall(texto_registro)}
    return [d for d in detecciones if d["decreto"] not in decretos_registrados]


def fetch_rotacion_gabinete() -> dict | None:
    """Salidas de rango ministerial (jefe de Gabinete + ministros) acumuladas
    en la ventana móvil de 12 meses que termina en el mes corriente, desde el
    registro curado (menor = mejor). Cuenta salidas políticas Y estructurales
    (ceses por banca electoral) sin distinguir — la composición se publica
    como transparencia y los casos extremos se administran con el override
    del analista (ajustes_itcp.json). No cuenta pases laterales dentro del
    gabinete ni reestructuraciones de la Ley de Ministerios.

    fecha_dato = fecha del chequeo (hoy): el registro no "vence" por falta de
    eventos — el no-evento es dato (0 salidas ese mes) — y el guard real de
    frescura es el detector InfoLeg, que avisa si aparece un decreto de
    renuncia ministerial no registrado. La última salida queda en
    `ultima_salida` para la lectura fina."""
    registro = cargar_gabinete_salidas()
    if registro is None or not isinstance(registro.get("salidas"), list):
        _warn("rotacion_gabinete", f"registro curado ausente o ilegible ({GABINETE_SALIDAS_PATH.name})")
        return None

    ym = date.today().strftime("%Y-%m")
    en_ventana = salidas_gabinete_ventana_12m(registro["salidas"], ym)
    politicas = [s for s in en_ventana if s.get("clasificacion") == "salida_politica"]
    estructurales = [s for s in en_ventana if s.get("clasificacion") == "salida_estructural_electoral"]
    ultima = max(registro["salidas"], key=lambda s: str(s.get("mes", "")), default=None)

    if en_ventana:
        lista = ", ".join(f"{s['persona']} ({s['mes']})"
                          for s in sorted(en_ventana, key=lambda s: str(s.get("mes", ""))))
        detalle = (f"{len(en_ventana)} salidas en 12 meses = {len(politicas)} políticas · "
                   f"{len(estructurales)} por bancas electorales — {lista}")
    else:
        detalle = "0 salidas de rango ministerial en los últimos 12 meses"

    resultado = {
        "valor": len(en_ventana),
        "unidad": "salidas de rango ministerial (acumulado de 12 meses)",
        "fuente": "Decretos de designación y renuncia — Boletín Oficial (registro curado CIGOB)",
        "fecha_dato": str(date.today()),
        "desactualizado": False,
        "salidas_politicas": len(politicas),
        "salidas_estructurales": len(estructurales),
        "ultima_salida": (f"{ultima['persona']} — {ultima['cargo']} ({ultima['mes']})"
                          if ultima else None),
        "detalle_txt": detalle,
    }

    # Detector de alerta (no bloquea: si InfoLeg falla, el registro manda)
    try:
        detecciones = _detectar_salidas_gabinete_infoleg()
    except Exception as e:
        print(f"[WARN] {CINTURON}.rotacion_gabinete: detector InfoLeg falló ({e}) — "
              "se publica igual desde el registro curado")
        detecciones = None
    if detecciones is not None:
        discrepancias = _gabinete_discrepancias(registro, detecciones)
        for d in discrepancias:
            print(f"[ALERTA] {CINTURON}.rotacion_gabinete: {d['decreto']} (BO {d['mes_bo']}) "
                  f"acepta la renuncia de {d['persona']} al cargo de {d['cargo']} y NO figura "
                  f"en el registro curado — revisar data/politica/gabinete_salidas.json")
        if discrepancias:
            resultado["detector_decretos_sin_registrar"] = [
                f"{d['decreto']} — {d['persona']} ({d['cargo']})" for d in discrepancias]

    return resultado


UMBRAL_FRESCURA_COHESION = 10  # días SIN una corrida exitosa (no sin votos nuevos)


def _cohesion_desactualizada(cache_previo: dict | None, corrida_actual: dict | None,
                              umbral_dias: int = UMBRAL_FRESCURA_COHESION) -> bool:
    """True solo si no hubo NINGUNA corrida que haya llegado al sitio en los
    últimos `umbral_dias` días — nunca por ausencia de votos nuevos (el receso
    legislativo es normal y no debe marcarse como stale)."""
    if corrida_actual is not None:
        return False
    if cache_previo is None or not cache_previo.get("corrida_exitosa_en"):
        return True
    ultima = datetime.strptime(cache_previo["corrida_exitosa_en"], "%Y-%m-%d")
    return (datetime.now() - ultima).days > umbral_dias


def _es_cohesion_legado(anterior: dict) -> bool:
    """True si `anterior` (el cache previo de cohesion_bloque) tiene la forma
    VIEJA del placeholder manual (pre-scraper) — {"valor": 78, "estado":
    "placeholder", "unidad": "% votos en línea con la posición oficial del
    bloque LLA", ...} — en vez de la forma NUEVA que devuelve
    fetch_cohesion_bloque (índice de Rice real).

    El discriminador es la AUSENCIA de "n_actas": es una clave que solo la
    corrida del scraper nuevo pone (junto con "corrida_exitosa_en"); el
    placeholder manual nunca la tuvo. Ambas formas son números 0-100 con
    significados totalmente distintos (78 = "% de diputados alineados con la
    posición oficial" vs. índice de Rice real) — sin este chequeo, un cache
    viejo se arrastraría para siempre como si fuera un dato de Rice genuino
    (hallazgo de revisión externa, ver commit)."""
    return "n_actas" not in anterior


# Pesos por cámara del compuesto bicameral de cohesión (ADR-0048): el mismo
# ratio interno 65/35 ≈ 45/25 que las dos cámaras tenían como indicadores
# separados dentro de la dimensión (ADR-0036/0047). Renormaliza si una cámara
# no tiene dato — mismo criterio que la paramétrica ante faltantes.
COHESION_PESOS_CAMARAS = {"diputados": 0.65, "senado": 0.35}


# ── votos_sobre_bancas: votos ajenos con que se aprueban las leyes (ADR-0376) ─
#
# Por cada votación nominal EN GENERAL de un proyecto de LEY que sale
# AFIRMATIVA y en la que el bloque LLA votó a favor (más afirmativos que
# negativos dentro del bloque):
#
#     excedente = (votos AFIRMATIVO totales − bancas del bloque LLA en el acta)
#                 / bancas de la cámara × 100
#
# O sea: cuántos votos de otros bloques hicieron falta para aprobar, medidos
# como % de la cámara. Así puntuó hasta el 3-nov-2026 (12 meses, 65% Diputados
# + 35% Senado).
#
# Desde ADR-0423 (revisión de Luis del 3-nov) puntúa otra cosa sobre el mismo
# universo: cuántos DIPUTADOS votaron a favor, promedio de las votaciones del
# mes; un mes sin votaciones conserva el último. El Senado sale porque con
# mayoría absoluta el piso de votos ajenos ya caía en verde.
#
# "Bancas del bloque LLA" = todos los legisladores LISTADOS en el acta con
# bloque LLA, voten o estén ausentes. En Diputados el acta no lista a quien
# preside (256 filas de 257 bancas; Menem, LLA, figura como "sin votar"): su
# banca queda afuera del numerador y del bloque, y adentro del total de la
# cámara (257). En el Senado el acta lista a los 72.
VSB_ACTAS_PATH = PROJECT_DIR / "data" / "politica" / "votos_sobre_bancas_actas.json"
# Instalación del Congreso elegido en 2023: antes, LLA tenía 3 bancas en
# Diputados y ninguna en el Senado, y "el bloque propio" no era el oficialismo.
VSB_INICIO = date(2023, 12, 10)
VSB_BANCAS_CAMARA = {"diputados": 257, "senado": 72}
# Cuántos ids consecutivos sin acta se toleran caminando hacia atrás antes de
# dar por agotado el sitio de Diputados (la numeración tiene huecos de hasta 202).
VSB_MARGEN_HUECOS_DIPUTADOS = 450

_VSB_DIP_EXCLUIR = re.compile(
    r"PEDIDO DE INFORMES|INTERPELACI|COMISI[OÓ]N INVESTIGADORA|\bDNU\b|DECRETO|"
    r"CONCURSO P[UÚ]BLICO|HABILITACI[OÓ]N|MOCI[OÓ]N|APARTAMIENTO|PLAN DE LABOR|"
    r"INSISTENCIA|RECONSIDERACI")
_VSB_DIP_PARTICULAR = re.compile(
    r"\bT[IÍ]TULO\s+[IVXLC]+\b|\bCAP[IÍ]TULO\s+[IVXLC]+\b|\bARTS?\.\s*\d|"
    r"\bART[IÍ]CULOS?\s+\d|\bNUEVO ART|\bSECCI[OÓ]N\b|\bANEXO\b")
_VSB_DIP_GENERAL = re.compile(r"VOT(?:\.|ACI[OÓ]N)\s*EN\s*GRAL")
_VSB_DIP_ORDEN_DEL_DIA = re.compile(r"O\.\s*D\.\s*\d")
_VSB_SEN_EXCLUIR = re.compile(
    r"^(Moci[oó]n|Habilitaci[oó]n|Apartamiento|Cuesti[oó]n de privilegio|Acuerdos? para|"
    r"Pliego|Designaci[oó]n|Ratificaci[oó]n|Reconocimiento a la labor|Declaraci[oó]n con motivo)",
    re.IGNORECASE)
_VSB_SEN_ETAPAS_GENERALES = ("EN GENERAL", "EN GENERAL Y EN PARTICULAR", "")


def _quitar_duplicado(texto: str) -> str:
    """Los PDF de Diputados imprimen en 'negrita simulada' ciertos textos con
    cada carácter duplicado ('AAFFIIRRMMAATTIIVVOO'); si TODO el texto es así
    devuelve el original, si no lo deja como está."""
    if len(texto) >= 2 and len(texto) % 2 == 0 and texto[0::2] == texto[1::2]:
        return texto[0::2]
    return texto


def _normalizar_linea_pdf(linea: str) -> str:
    """Línea del PDF con cada palabra desduplicada por separado (los rótulos
    salen normales y los valores duplicados, en la misma línea)."""
    return " ".join(_quitar_duplicado(p) for p in linea.split())


def _cabecera_acta_diputados_pdf(contenido: bytes) -> dict | None:
    """Cabecera de un acta de Diputados (primera página del PDF): fecha, título
    de la votación, resultado, 'Miembros del Cuerpo' y total de afirmativos del
    encabezado. None si no se reconoce el formato."""
    import argentinadatos_diputados as ad
    if isinstance(contenido, ad.ActaAD):
        a = contenido.acta
        miembros = a.get("miembros") or ((a.get("presentes") or 0) + (a.get("ausentes") or 0)) or None
        return {"fecha": ad.fecha_local(a).strftime("%Y-%m-%d"),
                "titulo": (a.get("titulo") or "").strip(),
                "resultado": (a.get("resultado") or "").upper(),
                "bancas_camara": miembros,
                "afirmativos_encabezado": a.get("votosAfirmativos")}
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        texto = pdf.pages[0].extract_text() or ""
    lineas = [l.strip() for l in texto.split("\n") if l.strip()]
    norm = [_normalizar_linea_pdf(l) for l in lineas]
    i_acta = next((i for i, l in enumerate(norm) if re.match(r"Acta N", l)), None)
    if i_acta is None:
        return None
    i_periodo = next((i for i in range(i_acta) if re.search(r"Per[ií]odo", norm[i])), None)
    if i_periodo is None:
        return None
    titulo = " ".join(_quitar_duplicado(l) for l in lineas[i_periodo + 1:i_acta]).strip()
    cuerpo = "\n".join(norm)
    m_fecha = re.search(r"Fecha:\s*(\d{2}/\d{2}/\d{4})", cuerpo)
    m_res = re.search(r"Resultado de Votaci[oó]n:\s*(\S+)", cuerpo)
    m_mie = re.search(r"Miembros del Cuerpo:\s*(\d+)", cuerpo)
    m_afi = re.search(r"Afirmativos\s+\d+\s+\d+\s+\d+\s+(\d+)", cuerpo)
    if not (titulo and m_res):
        return None
    fecha = None
    if m_fecha:
        try:
            fecha = datetime.strptime(m_fecha.group(1), "%d/%m/%Y").strftime("%Y-%m-%d")
        except ValueError:
            fecha = None
    return {
        "fecha": fecha,
        "titulo": titulo,
        "resultado": m_res.group(1).upper(),
        "bancas_camara": int(m_mie.group(1)) if m_mie else None,
        "afirmativos_encabezado": int(m_afi.group(1)) if m_afi else None,
    }


def _vsb_conteos(filas: list[dict]) -> dict:
    """Conteos que usa el excedente, a partir de las filas del acta."""
    return {
        "n_filas": len(filas),
        "afirmativos": sum(1 for f in filas if f["voto"] == "AFIRMATIVO"),
        "bancas_lla": sum(1 for f in filas if es_bloque_lla(f["bloque"])),
        "lla_afirm": sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "AFIRMATIVO"),
        "lla_neg": sum(1 for f in filas if es_bloque_lla(f["bloque"]) and f["voto"] == "NEGATIVO"),
    }


def _vsb_titulo_diputados_es_ley_general(titulo: str) -> bool:
    """¿El título del acta de Diputados es una votación EN GENERAL de un
    proyecto de ley? El PDF no trae el tipo de proyecto, así que se decide por
    el título (ADR-0376): se acepta lo que dice 'VOT. EN GRAL.' y la
    votación única de un Orden del Día (sin capítulo/título/artículo en el
    rótulo), y se descartan mociones, habilitaciones, pedidos de informes,
    comisiones investigadoras, DNU, insistencias y las votaciones en particular."""
    t = (titulo or "").upper()
    if _VSB_DIP_EXCLUIR.search(t):
        return False
    if _VSB_DIP_GENERAL.search(t):
        return True
    return bool(_VSB_DIP_ORDEN_DEL_DIA.search(t)) and not _VSB_DIP_PARTICULAR.search(t)


def _vsb_entrada_senado_es_ley_general(e: dict) -> bool:
    """¿El acta del Senado es una votación EN GENERAL de un proyecto de ley?
    El Senado sí publica el tipo: la etapa ('EN GENERAL', 'EN GENERAL Y EN
    PARTICULAR' o ninguna cuando se vota en bloque) y la clave del expediente
    (sufijo -PL = proyecto de ley; -AC acuerdos, -PR resoluciones, -PD
    declaraciones). Sin expediente, sólo se acepta un Orden del Día que no sea
    designación, moción ni reconocimiento."""
    if e.get("etapa", "") not in _VSB_SEN_ETAPAS_GENERALES:
        return False
    if _VSB_SEN_EXCLUIR.match(e.get("titulo") or ""):
        return False
    expedientes = e.get("expedientes") or []
    if expedientes:
        return any(x.endswith("-PL") for x in expedientes)
    return bool(e.get("ods"))


# Tratados y convenios internacionales (decisión de Juan, 27-oct-2026): los manda el
# Ejecutivo pero se votan casi por unanimidad y no miden cuánto le cuesta al Gobierno
# aprobar su agenda. Regla sobre el título de la votación (sin tildes, en mayúsculas):
# un sustantivo de instrumento internacional Y una marca de contraparte internacional.
# Se exceptúan los acuerdos de agenda económica con acreedores u organismos financieros
# (p. ej. el acuerdo con acreedores de títulos de deuda): no se excluyen.
_VSB_TRATADO_FUERTE = re.compile(r"\b(?:TRATADOS?|CONVENCIONES?|PROTOCOLOS?)\b")
_VSB_TRATADO_DEBIL = re.compile(r"\b(?:CONVENIOS?|ACUERDOS?|ENMIENDAS?)\b|\bAC\.")
_VSB_TRATADO_CONTRAPARTE = re.compile(
    r"\bREPUBLICA\b|\bREP\.|\bGOBIERNO\b|MERCOSUR|UNION EUROPEA|EMIRATOS|INTERNACIONAL|"
    r"ORGANIZACION|\bE/|EEUU|WASHINGTON|SECRETARIA DEL CONVENIO|DOBLE IMPOSICION|"
    r"\bROMA\b|LIBRE COMERCIO|SERVICIOS AEREOS|EXTRADICION|ASISTENCIA JURIDICA|PESCA ILEGAL")
_VSB_TRATADO_INTERNO = re.compile(
    r"\bPROVINCIA DE\b|CIUDAD AUTONOMA|ESTADO NACIONAL|COLECTIVO|MUNICIPI")
_VSB_ACUERDO_ECONOMICO = re.compile(
    r"CONCILIACION|ACREEDOR|FONDO MONETARIO|\bFMI\b|BANCO MUNDIAL|BANCO INTERAMERICANO|"
    r"\bBID\b|\bCAF\b|PRESTAMO|DEUDA|FINANCIAMIENTO")


def _vsb_sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn").upper()


def _vsb_instrumento_internacional(t: str) -> bool:
    """t ya sin tildes y en mayúsculas. Tratado, convención o protocolo alcanzan por sí
    solos; convenio, acuerdo o enmienda necesitan una contraparte internacional en el
    título. Nada de esto vale si el título es de un convenio interno (provincias,
    Ciudad, Estado Nacional, convenios colectivos)."""
    if _VSB_TRATADO_INTERNO.search(t):
        return False
    return bool(_VSB_TRATADO_FUERTE.search(t)
                or (_VSB_TRATADO_DEBIL.search(t) and _VSB_TRATADO_CONTRAPARTE.search(t)))


def _vsb_es_acuerdo_economico(titulo: str) -> bool:
    """Instrumento internacional de agenda económica (acreedores, organismos
    financieros): NO se excluye como tratado, y se lista aparte."""
    t = _vsb_sin_tildes(titulo)
    return _vsb_instrumento_internacional(t) and bool(_VSB_ACUERDO_ECONOMICO.search(t))


def _vsb_es_tratado(titulo: str) -> bool:
    """¿La votación aprueba un tratado, convenio, protocolo o acuerdo internacional?"""
    t = _vsb_sin_tildes(titulo)
    return _vsb_instrumento_internacional(t) and not _VSB_ACUERDO_ECONOMICO.search(t)


def _vsb_en_universo(entrada: dict, camara: str) -> bool:
    """¿La votación entra al universo? No entra si no es una votación en
    general de una ley, no se aprobó, el bloque LLA no votó mayoritariamente a
    favor, o el acta no trae los conteos."""
    if entrada.get("resultado") != "AFIRMATIVO":
        return False
    if entrada.get("afirmativos") is None or entrada.get("bancas_lla") is None:
        return False
    if camara == "diputados":
        if not _vsb_titulo_diputados_es_ley_general(entrada.get("titulo", "")):
            return False
    elif not _vsb_entrada_senado_es_ley_general(entrada):
        return False
    if _vsb_es_tratado(entrada.get("titulo", "")):
        return False   # tratados y convenios internacionales: fuera del indicador
    if entrada.get("origen_pe") is not True:
        return False   # sólo cuentan las leyes cuyo proyecto mandó el Poder Ejecutivo (ADR-0376)
    return entrada["lla_afirm"] > entrada["lla_neg"]


def _vsb_excedente(entrada: dict, camara: str) -> float | None:
    """Excedente de UNA votación (votos ajenos como % de la cámara), o None si
    no entra al universo. Ya no puntúa (ADR-0423); se conserva como lectura
    de la votación."""
    if not _vsb_en_universo(entrada, camara):
        return None
    bancas = entrada.get("bancas_camara") or VSB_BANCAS_CAMARA[camara]
    return (entrada["afirmativos"] - entrada["bancas_lla"]) / bancas * 100.0


def votos_a_favor_diputados(actas: dict, referencia: date) -> dict | None:
    """Diputados que votaron a favor, promedio de las votaciones del universo
    del último mes con votaciones hasta `referencia` (ADR-0423, revisión de
    Luis del 3-nov-2026). Un mes sin votaciones —el receso incluido— conserva
    el valor del último mes que las tuvo. `actas` = id → entrada de Diputados.
    None si no hubo ninguna votación desde la instalación del Congreso."""
    desde = VSB_INICIO.isoformat()
    hasta = referencia.isoformat()
    por_mes: dict[str, list] = {}
    for entrada in actas.values():
        fecha = entrada.get("fecha") or ""
        if not desde <= fecha <= hasta or not _vsb_en_universo(entrada, "diputados"):
            continue
        por_mes.setdefault(fecha[:7], []).append((fecha, entrada["afirmativos"]))
    if not por_mes:
        return None
    mes = max(por_mes)
    votos = por_mes[mes]
    return {
        "valor": round(sum(v for _, v in votos) / len(votos), 1),
        "n_actas": len(votos),
        "mes_votacion": mes,
        "fecha_dato": max(f for f, _ in votos),
        "arrastrado": mes != hasta[:7],
    }


def votos_sobre_bancas_valor(cache: dict, referencia: date) -> dict | None:
    """Valor del indicador a la fecha `referencia` desde el caché de actas.
    Es la ÚNICA implementación del cálculo: la card es esto evaluado hoy y la
    serie mensual es esto evaluado en cada fin de mes (card y serie no pueden
    divergir, ADR-0088). Sólo Diputados desde ADR-0423: en el Senado, aprobar
    una ley ya exige un piso de votos ajenos por encima del verde."""
    return votos_a_favor_diputados(cache.get("diputados", {}), referencia)


# -- origen de la ley: sólo cuentan los proyectos del Poder Ejecutivo --------
#
# Decisión de Juan (27-oct-2026): las leyes de consenso (tratados, capitales
# nacionales, reconocimientos) inflaban el indicador. Cuenta una votación sólo si
# el proyecto de la ley lo mandó el Ejecutivo (expediente PE o JGM), en cada
# cámara donde se votó en general.
#
# - Senado: el acta trae las claves de expediente. Un proyecto del Ejecutivo que
#   entra por el Senado figura como `PE-159/25-PL`; uno que ya pasó por Diputados
#   figura como `CD-33/25-PL`, y su origen sale del catálogo de proyectos
#   parlamentarios de HCDN (el mismo de eficacia_legislativa), que registra el
#   expediente en cada cámara (`0033-CD-2025` junto a `0020-PE-2025`).
# - Diputados: el PDF no trae expediente, sólo «O.D. n». Se cruza el número de
#   Orden del Día con el dataset de dictámenes (el dictamen más reciente con ese
#   número anterior a la votación) y sus expedientes con el catálogo de proyectos.
#   Un acta sin número de Orden del Día no se puede cruzar y no cuenta.
_RE_VSB_EXPEDIENTE = re.compile(r"^([A-Z]+)-(\d+)/(\d{2})(?:-[A-Z]+)?$")
_RE_VSB_ORDEN_DEL_DIA = re.compile(r"O\.\s*D\.\s*(\d+)")


def _vsb_clave_expediente(texto: str) -> tuple | None:
    """('CD', 33, 2025) desde 'CD-33/25-PL' o desde '0033-CD-2025' (formato HCDN)."""
    texto = (texto or "").strip()
    m = _RE_VSB_EXPEDIENTE.match(texto)
    if m:
        return (m.group(1), int(m.group(2)), 2000 + int(m.group(3)))
    m = re.match(r"^(\d+)-([A-Z]+)-(\d{4})$", texto)
    if m:
        return (m.group(2), int(m.group(1)), int(m.group(3)))
    return None


def _vsb_indice_origen_pe() -> dict:
    """Índice de origen desde datos.hcdn.gob.ar: ids de proyectos de ley del
    Ejecutivo, sus claves de expediente en cada cámara y los dictámenes por
    número de Orden del Día. Levanta si el CKAN no responde."""
    raw = (_hcdn_paginate(HCDN_PROYECTOS_RID, q="-PE-") + _hcdn_paginate(HCDN_PROYECTOS_RID, q="-JGM-"))
    ids, claves = set(), set()
    for r in raw:
        if "PROYECTO DE LEY" not in str(r.get("TIPO", "")).upper():
            continue
        if not (_RE_PE_EXP.search(r.get("EXP_DIPUTADOS", "") or "")
                or _RE_PE_EXP.search(r.get("EXP_SENADO", "") or "")):
            continue
        ids.add(r["PROYECTO_ID"])
        # Sólo la clave con que el Senado numera el proyecto que viene de
        # Diputados (CD) —la del Ejecutivo se reconoce sola por su sigla—. Las
        # claves `S` que figuran del lado de Diputados son OTRA numeración (la de
        # su mesa de entradas): S-72/25 de Diputados no es el S-72/25 del Senado.
        k = _vsb_clave_expediente(r.get("EXP_SENADO"))
        if k and k[0] == "CD":
            claves.add(k)
    dictamenes: dict = {}
    vistos = set()
    for anio in range(VSB_INICIO.year - 1, date.today().year + 1):
        for r in _hcdn_paginate(HCDN_DICTAMENES_RID, q=str(anio)):
            if r["_id"] in vistos or "orden" not in str(r.get("TIPO", "")).lower():
                continue
            vistos.add(r["_id"])
            dictamenes.setdefault(int(r["NUMERO"]), []).append(
                (str(r.get("FECHA", ""))[:10], r["EXPEDIENTE"]))
    return {"ids": ids, "claves": claves, "dictamenes": dictamenes}


def _vsb_expedientes_de_od_senado(session, ods: list) -> list | None:
    """Claves de expediente (proyectos de ley) de los Órdenes del Día del Senado
    de un acta que no las trae: la página de cada OD las lista. None si falla."""
    out = []
    for od in ods:
        m = re.match(r"O\.D\.\s*(\d+)/(\d{4})", od)
        if not m:
            continue
        r = _paced_get(session, SENADO_BASE,
                       f"/parlamentario/parlamentaria/ordenDelDiaResultadoLink/{m.group(2)}/{m.group(1)}")
        if r is None:
            return None
        texto = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
        out += re.findall(r"\b[A-Z]{1,4}-\d+/\d{2}-PL\b", texto)
    return sorted(set(out))


def _vsb_origen_pe_senado(entrada: dict, indice: dict | None) -> bool | None:
    exps = [x for x in (entrada.get("expedientes") or entrada.get("expedientes_od") or [])
            if x.endswith("-PL")]
    claves = [_vsb_clave_expediente(x) for x in exps]
    if any(k and k[0] in ("PE", "JGM") for k in claves):
        return True
    if not exps:
        return False   # sin expediente no hay con qué cruzar
    if indice is None or indice.get("claves") is None:
        return None    # el buscador de Diputados no trae la numeración del Senado
    return any(k in indice["claves"] for k in claves if k and k[0] == "CD")


def _vsb_origen_pe_diputados(entrada: dict, indice: dict | None) -> bool | None:
    m = _RE_VSB_ORDEN_DEL_DIA.search(entrada.get("titulo", ""))
    if not m:
        return False   # sin número de Orden del Día no se puede cruzar
    if indice is None:
        return None
    # La numeración de los Órdenes del Día se reinicia con cada período: un
    # dictamen con ese número firmado más de un año antes es de otro período.
    piso = (date.fromisoformat(entrada["fecha"]) - timedelta(days=365)).isoformat()
    candidatos = [(f, e) for f, e in indice["dictamenes"].get(int(m.group(1)), [])
                  if piso <= f <= entrada["fecha"]]
    if not candidatos:
        return None    # el dictamen puede no estar cargado todavía: se reintenta
    ultima = max(f for f, _ in candidatos)
    return any(e in indice["ids"] for f, e in candidatos if f == ultima)


def _vsb_indice_origen_buscador(entradas: list[dict]) -> dict:
    """Índice de origen desde el buscador de proyectos de Diputados, sólo para
    las Órdenes del Día de estas actas (ADR-0432). Sin la numeración del Senado:
    las votaciones del Senado que la necesitan quedan pendientes."""
    import hcdn_buscador
    ods, anios = set(), []
    for e in entradas:
        m = _RE_VSB_ORDEN_DEL_DIA.search(e.get("titulo", ""))
        if m:
            ods.add(int(m.group(1)))
            anios.append(int(e["fecha"][:4]))
    if not ods:
        return {"ids": set(), "dictamenes": {}, "claves": None}
    return hcdn_buscador.indice_origen_por_od(ods, min(anios) - 1)


def _vsb_resolver_origen(cache: dict) -> bool:
    """Completa `origen_pe` (True/False, o None si todavía no se puede saber) en
    cada acta candidata del caché. El índice de origen se baja sólo si hace
    falta. True si no hubo fallo del CKAN."""
    pendientes = []
    for camara, f in (("diputados", _vsb_origen_pe_diputados), ("senado", _vsb_origen_pe_senado)):
        for e in cache[camara].values():
            if e.get("origen_pe") is not None or e.get("resultado") != "AFIRMATIVO":
                continue
            es_ley = (_vsb_titulo_diputados_es_ley_general(e.get("titulo", "")) if camara == "diputados"
                      else _vsb_entrada_senado_es_ley_general(e))
            if es_ley:
                pendientes.append((e, f))
    if not pendientes:
        return True
    indice, completo = None, True
    # Actas del Senado sin clave de expediente: se la pide a la página de su OD.
    session = None
    for e, f in pendientes:
        if f is _vsb_origen_pe_senado and not e.get("expedientes") and e.get("ods") \
                and "expedientes_od" not in e:
            session = session or _hcdn_votaciones_session()
            exps = _vsb_expedientes_de_od_senado(session, e["ods"])
            if exps is None:
                _VSB_FALLAS.append("no se pudo leer la Orden del Día de una votación del Senado")
                completo = False
            else:
                e["expedientes_od"] = exps
    if any(f(e, None) is None for e, f in pendientes):
        try:
            indice = _vsb_indice_origen_pe()
        except requests.RequestException as ex:
            # datos.hcdn.gob.ar caído desde el 4-nov-2026: las Órdenes del Día
            # de Diputados se resuelven con el buscador de proyectos (ADR-0432).
            print(f"  [WARN] votos_sobre_bancas: CKAN de Diputados sin respuesta ({ex}); "
                  "se usa el buscador de proyectos")
            try:
                indice = _vsb_indice_origen_buscador(
                    [e for e, f in pendientes if f is _vsb_origen_pe_diputados])
            except Exception as ex2:
                print(f"  [WARN] votos_sobre_bancas: no se pudo leer el catálogo de origen ({ex2})")
                _VSB_FALLAS.append(f"no se pudo leer el catálogo de origen ({ex2})")
                completo = False
        except Exception as ex:
            print(f"  [WARN] votos_sobre_bancas: no se pudo leer el catálogo de origen ({ex})")
            _VSB_FALLAS.append(f"no se pudo leer el catálogo de origen ({ex})")
            completo = False
    for e, f in pendientes:
        if f is _vsb_origen_pe_senado and not e.get("expedientes") and e.get("ods") \
                and "expedientes_od" not in e:
            continue   # no se pudo leer su OD: queda sin resolver y se reintenta
        e["origen_pe"] = f(e, indice)
    _vsb_guardar_cache(cache)
    return completo


# -- caché permanente por acta ----------------------------------------------

def _vsb_cargar_cache() -> dict:
    try:
        cache = json.loads(VSB_ACTAS_PATH.read_text(encoding="utf-8-sig"))
        if isinstance(cache, dict):
            return {"diputados": {}, "senado": {}, "diputados_ausentes": [], **cache}
    except (OSError, json.JSONDecodeError):
        pass
    return {"diputados": {}, "senado": {}, "diputados_ausentes": []}


def _vsb_guardar_cache(cache: dict) -> None:
    """Escribe de a una acta (atómico) para que un corte retome donde quedó."""
    VSB_ACTAS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = VSB_ACTAS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cache, indent=1, ensure_ascii=False, sort_keys=True),
                   encoding="utf-8")
    tmp.replace(VSB_ACTAS_PATH)


def _vsb_entrada_diputados(contenido: bytes) -> dict | None:
    """Entrada de caché de un acta de Diputados desde su PDF. Las filas (1,4 s
    de parseo) sólo se leen si el acta es candidata: aprobada y con título de
    votación en general de una ley. None si el PDF no se reconoce."""
    entrada = _cabecera_acta_diputados_pdf(contenido)
    if entrada is None:
        return None
    if entrada["resultado"] == "AFIRMATIVO" and _vsb_titulo_diputados_es_ley_general(entrada["titulo"]):
        entrada.update(_vsb_conteos(_parsear_acta_diputados_pdf(contenido)))
    return entrada


def _vsb_actualizar_diputados(cache: dict) -> bool:
    """Completa en `cache["diputados"]` las actas de Diputados publicadas.
    Camina hacia atrás desde el id máximo hasta el piso ya conocido (o hasta
    agotar VSB_MARGEN_HUECOS_DIPUTADOS ids seguidos sin acta, o 5 actas
    anteriores a la instalación del Congreso), saltea lo ya cacheado y guarda
    cada acta apenas la lee. True si no hubo ningún fallo transitorio."""
    session = _hcdn_votaciones_session()
    id_maximo = _diputados_acta_id_maximo(session, tolerar_fallo_al_avanzar=True)
    if id_maximo is None:
        return False
    actas = cache["diputados"]
    ausentes = set(cache.get("diputados_ausentes", []))
    piso = cache.get("diputados_piso")
    completo = True
    pendientes: list[int] = []
    huecos_seguidos = 0
    viejas_seguidas = 0
    id_actual = id_maximo
    while id_actual > 0 and (piso is None or id_actual >= piso):
        entrada = actas.get(str(id_actual))
        # Una acta candidata cacheada sin filas (criterio de título que cambió
        # después de leerla) se vuelve a leer.
        falta_leer = (entrada is not None and entrada.get("resultado") == "AFIRMATIVO"
                      and entrada.get("bancas_lla") is None
                      and _vsb_titulo_diputados_es_ley_general(entrada.get("titulo", "")))
        if entrada is None or falta_leer:
            if id_actual in ausentes:
                entrada = None
            elif len(pendientes) >= 3:
                # Cada id colgado cuesta 20 s: después de tres, el resto del
                # tramo sin cachear también queda para la próxima corrida.
                pendientes.append(id_actual)
                entrada = None
            else:
                contenido = _diputados_acta_pdf(session, id_actual)
                if contenido is _ACTA_FALLO:
                    # Nov-2026: desde CI el servidor se cuelga con los ids que no
                    # existen (desde la Mac dan 404 al instante). Un id que no
                    # contesta queda pendiente para la noche siguiente, con el mismo
                    # criterio que el máximo (decisión de Juan, 2-nov-2026); el piso
                    # no avanza mientras haya pendientes.
                    pendientes.append(id_actual)
                elif contenido is _ACTA_NO_EXISTE:
                    if id_actual < id_maximo - 30:   # las más recientes pueden publicarse después
                        ausentes.add(id_actual)
                        cache["diputados_ausentes"] = sorted(ausentes)
                else:
                    nueva = _vsb_entrada_diputados(contenido)
                    if nueva is None or nueva.get("fecha") is None:
                        print(f"  [WARN] votos_sobre_bancas: acta {id_actual} de Diputados sin "
                              f"cabecera o fecha legible -- se omite")
                        _VSB_FALLAS.append(f"acta {id_actual} de Diputados sin cabecera o fecha legible")
                        completo = False
                    else:
                        actas[str(id_actual)] = entrada = nueva
                        _vsb_guardar_cache(cache)
        huecos_seguidos = 0 if entrada is not None else huecos_seguidos + 1
        if entrada is not None:
            viejas_seguidas = viejas_seguidas + 1 if entrada["fecha"] < VSB_INICIO.isoformat() else 0
        if viejas_seguidas >= 5 or huecos_seguidos >= VSB_MARGEN_HUECOS_DIPUTADOS:
            break
        id_actual -= 1
    if pendientes:
        print(f"  [WARN] votos_sobre_bancas: {len(pendientes)} id(s) de Diputados no contestaron "
              f"y quedan para la próxima corrida ({', '.join(map(str, sorted(pendientes)))})")
    if completo and not pendientes and huecos_seguidos >= VSB_MARGEN_HUECOS_DIPUTADOS and actas:
        cache["diputados_piso"] = min(int(k) for k in actas)
    _vsb_guardar_cache(cache)
    return completo


def _parsear_cabecera_acta_senado(html: str) -> dict | None:
    """Cabecera de un acta del Senado (/votaciones/detalleActa/{id}): título,
    expedientes, órdenes del día, fecha, resultado y etapa ('EN GENERAL', 'EN
    PARTICULAR', 'OTRA', 'MOCIÓN DE ORDEN', ... o vacío si el acta no la
    declara) y los conteos del encabezado."""
    soup = BeautifulSoup(html, "html.parser")
    lineas = [l.strip() for l in soup.get_text("\n", strip=True).split("\n") if l.strip()]
    i = next((k for k, l in enumerate(lineas) if l.startswith("Acta Nro")), None)
    j = next((k for k in range(i or 0, len(lineas)) if lineas[k] == "Datos abiertos:"), None)
    if i is None or j is None:
        return None
    cab = lineas[i + 1:j]
    i_fecha = next((k for k, l in enumerate(cab) if re.fullmatch(r"\d{2}/\d{2}/\d{4}", l)), None)
    if i_fecha is None or i_fecha < 1:
        return None
    previo = cab[1:i_fecha]
    expedientes = [l for l in previo if re.fullmatch(r"[A-Z]{1,4}-\d+/\d{2}(-[A-Z]{1,3})?", l)]
    ods = [l for l in previo if l.startswith("O.D.")]
    resto = cab[i_fecha + 2:]   # tras la fecha viene la hora
    i_num = next((k for k, l in enumerate(resto) if l.isdigit()), len(resto))
    fijos, numeros = resto[:i_num], resto[i_num:]
    # Tras la hora vienen la mayoría exigida ('SIMPLE', 'DOS TERCIOS DE MIEMBROS
    # PRESENTES'…), el resultado ('AFIRMATIVO', 'NEGATIVO', 'EMPATE', 'CANCELADA
    # LEV.VOT.') y, si el acta la declara, la etapa.
    if len(fijos) < 2:
        return None
    i_res = 1
    etapa = fijos[2] if len(fijos) > 2 else ""
    conteos = {}
    for k in range(0, len(numeros) - 1, 2):
        conteos[numeros[k + 1]] = int(numeros[k])
    try:
        fecha = datetime.strptime(cab[i_fecha], "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None
    return {
        "fecha": fecha,
        "titulo": cab[0],
        "expedientes": expedientes,
        "ods": ods,
        "resultado": fijos[i_res].upper(),
        "etapa": etapa,
        "afirmativos_encabezado": conteos.get("AFIRMATIVOS"),
    }


# Versión del formato de las entradas del Senado en el caché: la 2 cuenta también a
# los senadores cuyo bloque figura en blanco en el acta (ver _vsb_filas_senado); la
# 3 cuenta las bancas de LLA con el bloque vigente a la fecha del acta (registro de
# pases, ADR-0400): el portal etiquetaba a Juez y a Álvarez Rivero como LLA desde
# 2024 y a Paoltroni también en los meses en que estuvo fuera del bloque.
VSB_VERSION_SENADO = 3


def _vsb_filas_senado(html: str) -> list[dict]:
    """Filas del acta del Senado como _parsear_acta, pero SIN descartar a quien
    figura con el bloque en blanco (Recalde, p. ej., en varias actas): para
    contar los votos afirmativos totales hay que contar a los 72."""
    soup = BeautifulSoup(html, "html.parser")
    filas = []
    for tr in soup.select("table tr"):
        celdas = tr.find_all("td")
        if len(celdas) < 5:
            continue
        nombre = celdas[1].get_text(strip=True)
        if not nombre:
            continue
        filas.append({"nombre": nombre, "bloque": celdas[2].get_text(strip=True),
                      "provincia": celdas[3].get_text(strip=True),
                      "voto": celdas[4].get_text(strip=True).upper()})
    return filas


def _vsb_actualizar_senado(cache: dict) -> bool:
    """Completa en `cache["senado"]` las actas del Senado desde la instalación
    del Congreso, año por año, usando el listado oficial. True si no hubo
    ningún fallo (listado o detalle)."""
    session = _hcdn_votaciones_session()
    actas = cache["senado"]
    completo = True
    for anio in range(VSB_INICIO.year, date.today().year + 1):
        listado = _descubrir_actas_senado(session, anio)
        if listado is None:
            _VSB_FALLAS.append(f"el Senado no devolvió el listado de actas de {anio}")
            completo = False
            continue
        for acta in listado:
            if acta["fecha"].date() < VSB_INICIO or (
                    acta["id"] in actas and actas[acta["id"]].get("v") == VSB_VERSION_SENADO):
                continue
            r = _paced_get(session, SENADO_BASE, f"/votaciones/detalleActa/{acta['id']}")
            filas = _vsb_filas_senado(r.text) if r is not None else []
            cab = _parsear_cabecera_acta_senado(r.text) if r is not None else None
            if not filas or cab is None:
                _VSB_FALLAS.append(f"acta {acta['id']} del Senado "
                                   + ("sin respuesta" if r is None else "ilegible"))
                completo = False
                continue
            actas[acta["id"]] = {**cab, **_vsb_conteos(filas_senado_a_la_fecha(filas, cab["fecha"])),
                                 "bancas_camara": len(filas), "v": VSB_VERSION_SENADO}
            _vsb_guardar_cache(cache)
    return completo


# Por qué quedó incompleta la última lectura. Sin esto, la serie fallaba con un
# «el fetcher no devolvió puntos» que el aviso de Slack leía como error de
# código, cuando era el catálogo de Diputados que no contestó (3-nov-2026).
_VSB_FALLAS: list[str] = []


def _vsb_incompleta() -> str:
    """El aviso de Slack calla un mensaje entero si suena a red: con una falla de
    red y otra que no lo es en la misma lectura, se nombra sólo la segunda (y se
    cuentan las de red sin sus palabras) para que no la tape."""
    from aviso_slack import RUIDO_DE_RED
    fallas = list(dict.fromkeys(_VSB_FALLAS)) or ["sin motivo registrado"]
    propias = [f for f in fallas if not RUIDO_DE_RED.search(f)]
    if propias and len(propias) < len(fallas):
        n = len(fallas) - len(propias)
        propias.append(f"y {n} descarga{'s' if n > 1 else ''} sin respuesta")
    return "lectura de actas incompleta: " + "; ".join(propias or fallas)


def votos_sobre_bancas_actualizar() -> tuple[dict, bool]:
    """(caché al día, completo). `completo` = ninguna descarga falló; con
    False el caller no debe presentar el resultado como una lectura entera
    (el motivo queda en `_vsb_incompleta()`)."""
    _VSB_FALLAS.clear()
    cache = _vsb_cargar_cache()
    ok_dip = _vsb_actualizar_diputados(cache)
    # El Senado se sigue guardando como archivo, pero desde ADR-0423 no
    # puntúa: si falla, no frena la lectura de Diputados (Codex, 4-nov-2026).
    _vsb_actualizar_senado(cache)
    ok_ori = _vsb_resolver_origen(cache)
    return cache, ok_dip and ok_ori


_MESES_TXT = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
              "septiembre", "octubre", "noviembre", "diciembre")


def _vsb_detalle(valor: dict) -> str:
    anio, mes = valor["mes_votacion"].split("-")
    cuando = f"{_MESES_TXT[int(mes) - 1]} de {anio}"
    n = valor["n_actas"]
    txt = (f"Promedio de diputados a favor en {n} {'votaciones' if n != 1 else 'votación'} de ley "
           f"de {cuando}. Mayoría absoluta: 129 de 257.")
    if valor["arrastrado"]:
        txt += (" Desde entonces no hubo votaciones de ley del Poder Ejecutivo en "
                "Diputados: se conserva el valor de la última.")
    return txt


def fetch_votos_sobre_bancas() -> dict | None:
    """Card de votos_sobre_bancas (ADR-0376): el compuesto evaluado hoy. None
    si la lectura de actas quedó incompleta o no hay ninguna votación del
    universo en la ventana (el caller arrastra el último valor y lo marca)."""
    try:
        cache, completo = votos_sobre_bancas_actualizar()
        if not completo:
            _warn("votos_sobre_bancas", f"{_vsb_incompleta()} -- se conserva el último valor")
            return None
        valor = votos_sobre_bancas_valor(cache, date.today())
        if valor is None:
            raise ValueError("sin votaciones del universo en Diputados desde la instalación del Congreso")
        # Codex, 27-oct-2026: una ley aprobada cuyo origen todavía no se pudo
        # resolver (el dictamen de Diputados se carga con rezago) no entra al
        # promedio, pero tampoco se esconde: la tarjeta dice cuántas faltan.
        desde = (date.today() - timedelta(days=365)).isoformat()
        sin_origen = sorted(
            e.get("fecha", "") for e in cache.get("diputados", {}).values()
            if isinstance(e, dict) and e.get("resultado") == "AFIRMATIVO"
            and "origen_pe" in e and e["origen_pe"] is None and e.get("fecha", "") >= desde)
        detalle = _vsb_detalle(valor)
        if sin_origen:
            detalle += (f" Hay {len(sin_origen)} votaciones de ley de los últimos 12 meses "
                        "en Diputados (la más reciente del " + _fecha_dmy(sin_origen[-1]) + ") cuyo origen "
                        "todavía no se pudo confirmar; no entran al promedio hasta que se "
                        "confirme, y entonces el valor puede cambiar.")
        return {
            "valor": valor["valor"],
            "unidad": "diputados a favor",
            "fuente": "Votaciones nominales de Diputados — elaboración CIGOB",
            # Evaluado HOY con la lectura de actas completa: un mes sin
            # votaciones conserva el último valor por regla (ADR-0423), así
            # que el dato está al día; la fecha de la votación va aparte.
            "fecha_dato": date.today().isoformat(),
            "ultima_votacion_incluida": valor["fecha_dato"],
            "mes_votacion": valor["mes_votacion"],
            "n_actas": valor["n_actas"],
            "corrida_exitosa_en": datetime.now().strftime("%Y-%m-%d"),
            "desactualizado": False,
            "detalle_txt": detalle,
            "sin_origen_resuelto": len(sin_origen),
        }
    except Exception as e:
        _warn("votos_sobre_bancas", str(e))
        return None


def votos_sobre_bancas_serie() -> list:
    """Serie mensual [[YYYY-MM-DD, diputados]] desde dic-2023: el valor
    evaluado en cada fin de mes (y hoy). Es el mismo cálculo que la card."""
    cache, completo = votos_sobre_bancas_actualizar()
    if not completo:
        raise ValueError(_vsb_incompleta())
    out = []
    for fin in _fines_de_mes_politica(date(2023, 12, 1), date.today()):
        valor = votos_sobre_bancas_valor(cache, fin)
        if valor is not None:
            out.append([fin.isoformat(), valor["valor"]])
    return out


def _fines_de_mes_politica(desde: date, hasta: date) -> list:
    """Fines de mes entre `desde` y `hasta` más `hasta` mismo (igual que
    descargar_series._fines_de_mes(incluir_hoy=True), que no se importa acá
    para no cruzar dependencias)."""
    puntos = []
    anio, mes = desde.year, desde.month
    while True:
        fin = date(anio, mes, calendar.monthrange(anio, mes)[1])
        if fin > hasta:
            break
        puntos.append(fin)
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    if not puntos or puntos[-1] != hasta:
        puntos.append(hasta)
    return puntos


def componer_cohesion_bloque(dip: dict | None, sen: dict | None) -> dict | None:
    """Card compuesta bicameral de cohesión del bloque LLA (ADR-0048,
    revisión editorial CIGOB 2026-07-10): un solo indicador en lugar de las
    dos cards por cámara. Rice de Diputados 65% + Rice del Senado 35%,
    renormalizado sobre las cámaras con dato. Los componentes por cámara
    quedan en la card (mismo patrón que el Fondo de Cese en gestión) y son
    la fuente del carry-forward por cámara de la próxima corrida
    (_anterior_camara los lee de vuelta)."""
    camaras = {"diputados": dip, "senado": sen}
    con_dato = {c: e for c, e in camaras.items()
                if e is not None and e.get("valor") is not None}
    if not con_dato:
        return None
    peso_total = sum(COHESION_PESOS_CAMARAS[c] for c in con_dato)
    valor = round(sum(e["valor"] * COHESION_PESOS_CAMARAS[c]
                      for c, e in con_dato.items()) / peso_total, 1)
    fechas = [e["fecha_dato"] for e in con_dato.values() if e.get("fecha_dato")]
    return {
        "valor": valor,
        "unidad": ("% cohesión (índice de Rice bicameral: Diputados 65% + Senado 35%, "
                   "promedio de las votaciones divididas —la minoría tuvo al menos 10 % de "
                   "los votos— de los últimos 90 días)"),
        "fuente": "Votaciones nominales de Diputados y Senado — elaboración CIGOB",
        "fecha_dato": max(fechas) if fechas else None,
        "n_actas": sum(e.get("n_actas") or 0 for e in con_dato.values()),
        # desactualizado solo si TODAS las cámaras que aportan están
        # desactualizadas: con una cámara fresca el compuesto tiene
        # información nueva (la composición por cámara queda visible abajo).
        "desactualizado": all(e.get("desactualizado") for e in con_dato.values()),
        "componentes": {
            c: {k: e.get(k) for k in ("valor", "fecha_dato", "n_actas",
                                       "corrida_exitosa_en", "desactualizado")}
            for c, e in camaras.items() if e is not None
        },
    }


def _anterior_camara(indicadores_anteriores: dict, camara: str) -> dict | None:
    """Último dato conocido de una cámara para el carry-forward del compuesto.
    Forma nueva: dentro de "componentes" de la card compuesta. Formas de
    migración (cache anterior a ADR-0048): cohesion_bloque era la card de
    Diputados sola y cohesion_bloque_senado la del Senado."""
    comp = indicadores_anteriores.get("cohesion_bloque")
    if comp is not None and isinstance(comp.get("componentes"), dict):
        return comp["componentes"].get(camara)
    if camara == "diputados":
        return comp
    return indicadores_anteriores.get("cohesion_bloque_senado")


def _entrada_camara(resultado: dict | None, anterior: dict | None) -> tuple:
    """(entrada, corrida_ok) por cámara para el compuesto — las MISMAS tres
    ramas que tenían las dos cards separadas: corrida con votos nuevos /
    corrida exitosa sin votos en la ventana (receso: se reusa el último valor
    sin marcarlo desactualizado) / sin corrida (cache, con el chequeo de
    staleness de _cohesion_desactualizada). corrida_ok = la corrida de HOY
    llegó al sitio (insumo del conteo de frescura del colector)."""
    if resultado is not None and resultado.get("valor") is not None:
        return resultado, True
    if resultado is not None and anterior is not None:
        return ({**anterior, "desactualizado": False,
                 "corrida_exitosa_en": resultado["corrida_exitosa_en"]}, True)
    if anterior is not None:
        return ({**anterior,
                 "desactualizado": _cohesion_desactualizada(anterior, resultado)}, False)
    return None, resultado is not None


def _valor_itcp(nombre: str, entry: dict):
    """Valor a puntuar en el ITCP para un indicador ya fresco/cacheado.

    protestas_caba es la ÚNICA excepción: puntúa sobre "var_vs_2023" (% de
    variación de eventos ACLED en CABA contra la base 2023), NO sobre "valor"
    (el conteo crudo de eventos acumulado 12 meses, que gestion.fetch_protestas_caba
    devuelve y que puede estar en cientos — ver docstring de itcp.BANDAS_ITCP).
    Cualquier otro indicador puntúa directo sobre su propio "valor"."""
    if nombre == "protestas_caba":
        return entry.get("var_vs_2023")
    if nombre == "ratio_dnu" and entry.get("metodo") != METODO_RATIO_DNU:
        return None   # calculado con otra definición (ADR-0415): no puntúa
    return entry.get("valor")


def _arrastre(nombre: str, anterior: dict) -> dict | None:
    """Lo que se conserva de la corrida anterior cuando el fetch falla.

    Un `ratio_dnu` guardado con el método previo (sin la marca de ADR-0415)
    no se arrastra: None, y el indicador queda sin dato —sin tarjeta y fuera
    del índice, que renormaliza— igual que uno que nunca se pudo calcular,
    hasta que haya un cálculo con la regla nueva. Una tarjeta con valor que no
    puntúa rompería la coherencia tarjetas = componentes del índice."""
    if nombre == "ratio_dnu" and anterior.get("metodo") != METODO_RATIO_DNU:
        print(f"[WARN] {CINTURON}.ratio_dnu: el valor guardado ({anterior.get('valor')}) es del "
              f"método anterior a ADR-0415 (contaba los tratados); queda sin dato hasta un cálculo nuevo")
        return None
    return {**anterior, "desactualizado": True}


def _resultado_utilizable(nombre: str, resultado: dict | None) -> bool:
    """True si el resultado de un fetcher tiene el valor que efectivamente se
    usa en el ITCP para `nombre` (vía _valor_itcp), no solo un "valor" crudo
    presente. Cierra un borde latente (auditoría 2026-07-08): protestas_caba
    puntúa sobre var_vs_2023; si var_vs_2023 fuera None con "valor" presente
    (base_2023 == 0), el indicador se contaría como fresco sin aportar
    realmente al índice. Para el resto de los indicadores es equivalente a
    `resultado.get("valor") is not None` (_valor_itcp devuelve "valor" directo)."""
    return resultado is not None and _valor_itcp(nombre, resultado) is not None


def calcular_itcp_cinturon(indicadores: dict) -> dict | None:
    """ITCP 0-100 (ver scripts/itcp.py) sobre los indicadores del índice, a
    partir de valores YA PERSISTIDOS (fetch fresco del colector o
    cache["indicadores"] existente) — no depende de red. Extraída de main()
    para que generar_informe.py pueda recomputar el ITCP con el itcp.py
    vigente sin volver a pegarle a InfoLeg/HCDN/etc."""
    ajustes = itcp.cargar_ajustes(AJUSTES_ITCP_PATH, datetime.now().strftime("%Y-%m"))
    valores = {}
    for nombre, entry in indicadores.items():
        valor = _valor_itcp(nombre, entry)
        if valor is not None:
            valores[nombre] = valor
    return itcp.calcular_itcp(valores, ajustes)


def _anotar_indicadores_itcp(indicadores: dict, resultado: dict | None) -> None:
    """Marca cada indicador con su rol en el ITCP: los del índice llevan
    puntaje, dimensión y peso efectivo; el resto queda como contexto (mismo
    patrón que gestion.anotar_indicadores para el ITCG). Desde ADR-0048 el
    ITCP tiene contexto declarado (itcp.INDICADORES_CONTEXTO:
    rotacion_gabinete y protestas_caba — se publican, no puntúan); sus bandas
    siguen en itcp.BANDAS_ITCP como referencia histórica, por eso el
    override explícito después del fallback (mismo esquema que macro/ITCM)."""
    por_indicador = {}
    if resultado:
        for dkey, dim in resultado["dimensiones"].items():
            for ikey, info in dim["indicadores"].items():
                por_indicador[ikey] = {
                    "en_indice": True,
                    "dimension": dkey,
                    "puntaje_itcp": info["puntaje_aplicado"],
                    "puntaje_banda": info["puntaje_banda"],
                    "peso_efectivo": info["peso_efectivo"],
                }
    for nombre, ind in indicadores.items():
        if ind.get("estado") == "sin_universo":
            for campo in list(ind):
                if campo.startswith("puntaje_") or campo == "peso_efectivo":
                    ind.pop(campo)
            ind["en_indice"] = False
            ind["dimension"] = "poder_legislativo"
            continue
        if nombre in por_indicador:
            ind.update(por_indicador[nombre])
        else:
            ind["en_indice"] = nombre in itcp.BANDAS_ITCP  # del índice pero sin dato
            if nombre in itcp.INDICADORES_CONTEXTO or nombre in itcp.INDICADORES_SUSPENDIDOS:
                ind["en_indice"] = False


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    cache_anterior         = load_cache()
    indicadores_anteriores = cache_anterior.get("indicadores", {})

    frescos: dict = {}
    frescos_count = 0
    registro_eventos_actualizado = False

    # Detector de postura empresaria (ADR-0149), ANTES de los colectores: sus
    # pendientes cortan la serie de apoyo_empresario (ADR-0310), y la card y
    # `descargar_series` tienen que ver el mismo inventario. Corrido al final,
    # como estaba, un comunicado nuevo cortaba la serie esa noche y la card
    # recién la siguiente, y el gate G3 las encontraba distintas.
    try:
        pend = detectar_novedades_empresarias().get("pendientes", {})
        if pend:
            print(f"  [i] cámaras: {len(pend)} comunicado(s) sin codificar "
                  f"→ data/politica/apoyo_empresario_novedades.json")
            avisar_apoyo_pendientes(pend)
    except Exception as e:
        print(f"  [WARN] detector de postura empresaria no corrió ({e})")

    # Mismo orden y mismo motivo para el comercio (ADR-0380).
    try:
        pend_c = detectar_novedades_comercio().get("pendientes", {})
        if pend_c:
            print(f"  [i] comercio: {len(pend_c)} comunicado(s) sin codificar "
                  f"→ data/politica/apoyo_camaras_novedades.json")
            avisar_apoyo_comercio_pendientes(pend_c)
    except Exception as e:
        print(f"  [WARN] detector de postura del comercio no corrió ({e})")

    # Mismo orden y mismo motivo para el campo (ADR-0384).
    try:
        pend_k = detectar_novedades_campo().get("pendientes", {})
        if pend_k:
            print(f"  [i] campo: {len(pend_k)} comunicado(s) sin codificar "
                  f"→ data/politica/apoyo_campo_novedades.json")
            avisar_apoyo_campo_pendientes(pend_k)
    except Exception as e:
        print(f"  [WARN] detector de postura del campo no corrió ({e})")

    # Mismo orden y mismo motivo para AFAC (industria) y la construcción (ADR-0391).
    try:
        pend_i = detectar_novedades_industria().get("pendientes", {})
        if pend_i:
            print(f"  [i] industria (AFAC): {len(pend_i)} comunicado(s) sin codificar "
                  f"→ data/politica/apoyo_industria_novedades.json")
            avisar_apoyo_industria_pendientes(pend_i)
    except Exception as e:
        print(f"  [WARN] detector de postura de AFAC no corrió ({e})")
    try:
        pend_o = detectar_novedades_construccion().get("pendientes", {})
        if pend_o:
            print(f"  [i] construcción: {len(pend_o)} comunicado(s) sin codificar "
                  f"→ data/politica/apoyo_construccion_novedades.json")
            avisar_apoyo_construccion_pendientes(pend_o)
    except Exception as e:
        print(f"  [WARN] detector de postura de la construcción no corrió ({e})")

    colectores = [
        ("ratio_dnu",                     fetch_ratio_dnu),
        ("brecha_obra_publica",           fetch_brecha_obra_publica),
        ("apoyo_empresario",              fetch_apoyo_empresario),
        ("apoyo_comercio",                fetch_apoyo_comercio),
        ("apoyo_campo",                   fetch_apoyo_campo),
        ("apoyo_construccion",            fetch_apoyo_construccion),
        ("conflictividad_nacional",      fetch_conflictividad_nacional),
        ("jornadas_individuales_no_trabajadas_12m",
                                             fetch_jornadas_individuales_no_trabajadas),
        ("movilizacion_cepa",             fetch_cepa_movilizacion),
        ("iaf_transferencias",            fetch_iaf_transferencias),
        ("transferencias_no_automaticas", fetch_transferencias_no_automaticas),
        ("eficacia_legislativa",          fetch_eficacia_legislativa),
        ("veto_quorum",                   fetch_veto_quorum),
        ("comisiones_caidas",             fetch_comisiones_caidas),
        ("adhesion_reformas_provincial",  fetch_adhesion_reformas_provincial),
        ("derrotas_legislativas",         fetch_derrotas_legislativas),
        ("rotacion_gabinete",             fetch_rotacion_gabinete),
        ("protestas_caba",                fetch_protestas_caba),
        ("votos_sobre_bancas",            fetch_votos_sobre_bancas),
    ]

    for nombre, fetcher in colectores:
        # Cuánto tarda cada colector, para que el log de GitHub diga cuál se
        # come el presupuesto del script: desde el 23-nov se corta a los 10 min
        # todas las noches y desde la Mac no se reproduce (12-dic-2026).
        _t0 = time.monotonic()
        resultado = fetcher()
        print(f"  [TIEMPO] {nombre}: {time.monotonic() - _t0:.0f}s", flush=True)
        if nombre == "derrotas_legislativas":
            registro_eventos_actualizado = _resultado_utilizable(nombre, resultado)
        if _resultado_utilizable(nombre, resultado):
            if nombre in {"conflictividad_nacional", "protestas_caba"} and resultado.get("desactualizado"):
                frescos[nombre] = resultado
            else:
                frescos[nombre] = _sellar(resultado)
                frescos_count += 1
        elif nombre in indicadores_anteriores:
            arrastrado = _arrastre(nombre, indicadores_anteriores[nombre])
            if arrastrado is not None:
                frescos[nombre] = arrastrado

    # Compuesto bicameral de cohesión (ADR-0048): una sola card desde las dos
    # corridas por cámara. Cada cámara conserva sus tres ramas de fallback
    # (fresco / receso / cache) vía _entrada_camara; el compuesto cuenta como
    # fresco solo si AMBAS corridas llegaron a su sitio — con una sola cámara
    # fresca el valor sale igual (renormalizado) pero el exit code del
    # colector reporta frescura mixta, como cuando eran dos cards.
    resultado_cohesion = fetch_cohesion_bloque()
    anterior_dip = _anterior_camara(indicadores_anteriores, "diputados")
    if anterior_dip is not None and _es_cohesion_legado(anterior_dip):
        # Cache heredado del viejo placeholder manual (78, "% votos alineados
        # con la posición oficial") — NO es un dato de Rice genuino, tratarlo
        # como ausente para no corromper el ITCP con un valor de significado
        # distinto (hallazgo de revisión externa).
        anterior_dip = None
    entrada_dip, dip_ok = _entrada_camara(resultado_cohesion, anterior_dip)

    resultado_cohesion_senado = fetch_cohesion_bloque_senado()
    anterior_sen = _anterior_camara(indicadores_anteriores, "senado")
    entrada_sen, sen_ok = _entrada_camara(resultado_cohesion_senado, anterior_sen)

    compuesto_cohesion = componer_cohesion_bloque(entrada_dip, entrada_sen)
    if compuesto_cohesion is not None:
        frescos["cohesion_bloque"] = _sellar(compuesto_cohesion)
        if dip_ok and sen_ok:
            frescos_count += 1

    # bloqueo_sostenido corre DESPUÉS de cohesión a propósito (ADR-0069): su
    # clasificador usa como universo de ids el caché de actas de Diputados
    # que el walk de cohesión acaba de refrescar, y el registro de eventos
    # que fetch_derrotas_legislativas (en la lista de arriba) ya actualizó.
    resultado_bloqueo = (fetch_bloqueo_sostenido()
                        if registro_eventos_actualizado and dip_ok
                        and resultado_cohesion.get("recorrido_completo", True) else None)
    if _resultado_utilizable("bloqueo_sostenido", resultado_bloqueo):
        frescos["bloqueo_sostenido"] = _sellar(resultado_bloqueo)
        frescos_count += 1
    elif resultado_bloqueo is not None and resultado_bloqueo.get("estado") == "sin_universo":
        frescos["bloqueo_sostenido"] = _sellar(resultado_bloqueo)
        frescos_count += 1
    elif "bloqueo_sostenido" in indicadores_anteriores:
        frescos["bloqueo_sostenido"] = {**indicadores_anteriores["bloqueo_sostenido"],
                                        "desactualizado": True}

    # desafios_legislativos sale del MISMO registro y la MISMA ventana que el
    # bloqueo (ADR-0089): corre inmediatamente después para que ambos vean el
    # registro en idéntico estado. Son numerador y denominador de la misma
    # razón —desafiadas y sostenidas—, así que leerlos en momentos distintos
    # los haría inconsistentes entre sí.
    # Sólo se declara el conteo actual si terminó la consulta compartida.
    # Un registro guardado parcialmente no prueba ausencia de desafíos nuevos.
    _resumen_fallos_actas_diputados()
    resultado_desafios = resolver_desafios_legislativos(resultado_bloqueo,
                                                         registro_eventos_actualizado)
    if _resultado_utilizable("desafios_legislativos", resultado_desafios):
        frescos["desafios_legislativos"] = _sellar(resultado_desafios)
        frescos_count += 1
    elif "desafios_legislativos" in indicadores_anteriores:
        frescos["desafios_legislativos"] = {**indicadores_anteriores["desafios_legislativos"],
                                            "desactualizado": True}

    # ADR-0377: insistencias y rechazos leen el mismo registro, ya actualizado
    # por fetch_derrotas_legislativas. Si esa actualización falló, el conteo
    # sale del registro versionado y se marca desactualizado: no se puede
    # afirmar que no hubo eventos nuevos.
    for nombre, fetcher in (("insistencias_vetos", fetch_insistencias_vetos),
                            ("rechazos_decretos", fetch_rechazos_decretos)):
        resultado = fetcher()
        if _resultado_utilizable(nombre, resultado):
            if registro_eventos_actualizado:
                frescos[nombre] = _sellar(resultado)
                frescos_count += 1
            else:
                frescos[nombre] = {**resultado, "desactualizado": True}
        elif nombre in indicadores_anteriores:
            frescos[nombre] = {**indicadores_anteriores[nombre], "desactualizado": True}

    # ADR-0168: los tres de comportamiento judicial + la producción legislativa.
    for _clave, _fn in (("produccion_legislativa", fetch_produccion_legislativa),
                        ("judicializacion", fetch_judicializacion),
                        ("velocidad_resolucion", fetch_velocidad_resolucion),
                        ("paralisis_denuncias", fetch_paralisis_denuncias)):
        _res = _fn()
        if _resultado_utilizable(_clave, _res):
            frescos[_clave] = _sellar(_res)
            frescos_count += 1
        elif _clave in indicadores_anteriores:
            frescos[_clave] = {**indicadores_anteriores[_clave], "desactualizado": True}

    resultado_judicial = fetch_cobertura_judicial()
    if _resultado_utilizable("cobertura_judicial", resultado_judicial):
        if resultado_judicial.get("desactualizado"):
            frescos["cobertura_judicial"] = resultado_judicial
        else:
            frescos["cobertura_judicial"] = _sellar(resultado_judicial)
            frescos_count += 1
    elif "cobertura_judicial" in indicadores_anteriores:
        frescos["cobertura_judicial"] = {**indicadores_anteriores["cobertura_judicial"],
                                         "desactualizado": True}

    # Detector de novedades judiciales (ADR-0140). No produce indicador ni
    # entra en `frescos`: sólo actualiza el registro de fallos a revisar. Va
    # envuelto porque no debe poder tumbar el colector — si la CSJN no
    # responde, lo que se pierde es un aviso, no un dato del índice.
    try:
        pendientes = detectar_novedades_judiciales().get("pendientes", {})
        if pendientes:
            print(f"  [i] CSJN: {len(pendientes)} fallo(s) pendientes de revisar "
                  f"→ data/politica/csjn_novedades.json")
    except Exception as e:
        print(f"  [WARN] detector de novedades judiciales no corrió ({e})")


    # alineamiento_senadores_prov comparte el mismo contrato de retorno que
    # cohesion_bloque_senado (misma sesión/descubrimiento de actas de Senado):
    # dict con "valor": None (no None a secas) cuando la corrida llegó al
    # sitio pero no hubo actas nominales en la ventana de recencia (receso
    # legislativo normal). Mismo bloque dedicado que cohesion_bloque_senado
    # en vez de la lista plana de colectores, para no marcar "desactualizado"
    # solo por ausencia de votos nuevos (reutiliza _cohesion_desactualizada,
    # que es un chequeo de staleness genérico, no específico de cohesión).
    resultado_alineamiento = fetch_alineamiento_senadores_prov()
    anterior_alineamiento = indicadores_anteriores.get("alineamiento_senadores_prov")
    # Sello `obtenido_en` (ADR-0191) como el resto de las cards: el 5 y el
    # 7-nov-2026 el Senado cortó la conexión a los runners, la card salió con el
    # valor de la víspera SIN sello, el gate la tomó por fresca y su diferencia
    # con la serie (que recalcula la ventana de 90 días desde el caché de actas)
    # cortó la publicación de todo el Monitor. Llegar al sitio sin votos en la
    # ventana sí cuenta como descarga (receso, no fuente caída).
    if resultado_alineamiento is not None and resultado_alineamiento.get("valor") is not None:
        frescos["alineamiento_senadores_prov"] = _sellar(resultado_alineamiento)
        frescos_count += 1
    elif resultado_alineamiento is not None and anterior_alineamiento is not None:
        frescos["alineamiento_senadores_prov"] = _sellar({
            **anterior_alineamiento,
            "desactualizado": False,
            "corrida_exitosa_en": resultado_alineamiento["corrida_exitosa_en"],
        })
        frescos_count += 1
    elif anterior_alineamiento is not None:
        # Carry-forward: conserva el sello viejo. Las cards de antes de este
        # arreglo no lo tienen; su última llegada al sitio es corrida_exitosa_en.
        sello_previo = (anterior_alineamiento.get("obtenido_en")
                        or (f"{anterior_alineamiento['corrida_exitosa_en']}T00:00:00"
                            if anterior_alineamiento.get("corrida_exitosa_en") else None))
        frescos["alineamiento_senadores_prov"] = {
            **anterior_alineamiento,
            "obtenido_en": sello_previo,
            "desactualizado": _cohesion_desactualizada(anterior_alineamiento, resultado_alineamiento),
        }

    resultado_itcp = calcular_itcp_cinturon(frescos)
    score = itcp.tension_de_itcp(resultado_itcp["valor"]) if resultado_itcp else 5.0
    _anotar_indicadores_itcp(frescos, resultado_itcp)

    payload = {
        "cinturon":     CINTURON,
        "generated_at": datetime.now().isoformat(),
        "score":        score,
        "itcp":         resultado_itcp,
        "indicadores":  frescos,
    }

    if frescos:
        save_cache(payload)
        total = len(INDICADORES_ESPERADOS)
        print(f"[OK] {CINTURON}: score={score} frescos={frescos_count}/{total}")

    if frescos_count == len(INDICADORES_ESPERADOS):
        sys.exit(0)
    elif frescos_count > 0:
        sys.exit(1)
    else:
        sys.exit(2)


if __name__ == "__main__":
    _instalar_corte_hcdn()
    main()
