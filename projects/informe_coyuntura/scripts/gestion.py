"""
Colector Cinturón Gestión — CIGOB
Mide la brecha entre lo PROMETIDO y lo EJECUTADO de la agenda de reformas
(dic-2023–). Puntúa con el ITCG (Índice de Tensión del Cinturón de Gestión,
paramétrica CIGOB doc 260702, jul-2026): escala 0-100, 0 = promete pero no
ejecuta (cinturón apretado), 100 = agenda ejecutándose. La tensión 0-10 del
informe es (100 − ITCG) / 10. Bandas, dimensiones y pesos en scripts/itcg.py;
overrides del analista en data/gestion/ajustes_itcg.json.

CINCO DIMENSIONES (35/25/15/15/10):
  1. Reformas económicas — cepo_mulc (brecha CCL/mayorista, dolarapi),
     apertura_comercial (alícuota efectiva DEX+DIM/ICA, sin duplicar la brecha),
     desregulacion_normativa (fuente oficial y contraste de normas).
  2. Reforma del Estado — reduccion_estado (dotación APN, XLSX INDEC mensual),
     gasto_funcionamiento (IMIG salarios+otros, real vs mismo mes 2023),
     reestructuracion_organismos (suspendido; registro curado, ADR-0188).
     masa_salarial queda como insumo/contexto, no componente adicional.
  3. Reforma laboral — fal_modernizacion_laboral (Fondo de Asistencia Laboral:
     construcción normativa vigente, vigencia del régimen y registro CNV),
     siniestralidad_laboral (índice de incidencia de AT y EP de la SRT, ADR-0385)
     y juicios_trabajo_capital (Justicia del Trabajo, ADR-0365).
     litigiosidad_laboral (juicios SRT) se sigue calculando, pero no puntúa.
  4. Privatizaciones e inversión — privatizaciones (etapas 0-4 por empresa,
     store data/gestion/privatizaciones.json actualizado con el BO),
     rigi_inversiones (plataforma oficial, ADR-0011),
     concesiones_infraestructura (km adjudicados de la Red Federal de
     Concesiones: CONTRAT.AR + página oficial RFC, ADR-0016).
  5. Reforma social y orden — asistencia_directa (TDPS contra la ejecución
     presupuestaria real, API Presupuesto Abierto, ADR-0015),
     protocolo_antipiquetes (reducción de cortes en la Ciudad vs 2023, ADR-0408; anclajes anuales
     públicos de Diagnóstico Político y detector de publicaciones, ADR-0025),
     libertad_opcion_salud (derivación directa a prepagas inscriptas:
     padrones RNAS/RNEMP de la SSS, ADR-0016).

La selección y ponderación de componentes publicados se define en itcg.py.
El colector también conserva insumos y contexto que no puntúan: masa_salarial,
alertas_manifestacion y protestas_caba, entre otros. Los registros curados
requieren revisión humana aunque su lectura y sus detectores sean automáticos;
manuales.json sirve como fallback.

«AUTO» acá quiere decir que el colector busca el dato solo, sin entrada en
manuales.json. NO quiere decir que el valor avance sin una persona: varios de
estos indicadores detectan la novedad automáticamente y sólo incorporan lo que
alguien asentó o clasificó en el registro curado. Lo que la web declara sobre la
procedencia de cada dato sale de `METODO_OBTENCION_EXCEPCIONES` en publicar.py
(ADR-0234), que es el único lugar donde eso se define.

Nota INDEC www: el WAF de indec.gob.ar resetea el handshake TLS de Python
(fingerprinting del ClientHello); el fetch del XLSX cae a curl como fallback.
"""
import csv
import io
import os
import re
import sys
import calendar
import json
import subprocess
import requests

import datos_gob
import logging
import unicodedata
from datetime import datetime, date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent))

import itcg

try:  # BCRA con verify=False (cadena de certificados incompleta del BCRA)
    requests.packages.urllib3.disable_warnings()
except Exception:
    pass

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR           = Path(__file__).parent
PROJECT_DIR          = SCRIPT_DIR.parent
CACHE_PATH           = PROJECT_DIR / "output" / "cache" / "gestion.json"
MANUALES_PATH        = PROJECT_DIR / "data" / "gestion" / "manuales.json"
PRIVATIZACIONES_PATH = PROJECT_DIR / "data" / "gestion" / "privatizaciones.json"
AJUSTES_PATH         = PROJECT_DIR / "data" / "gestion" / "ajustes_itcg.json"
RIGI_FECHAS_PATH     = PROJECT_DIR / "data" / "gestion" / "rigi_fechas.json"
REESTRUCTURACION_NORMAS_PATH = (PROJECT_DIR / "data" / "gestion"
                                / "reestructuracion_organismos_normas.json")

# ── URLs ──────────────────────────────────────────────────────────────────────
DOLARAPI_URL        = "https://dolarapi.com/v1/dolares"
INDEC_SERIES_BASE   = "https://apis.datos.gob.ar/series/api/series/"
INFOLEG_HOME        = "https://servicios.infoleg.gob.ar/infolegInternet/"
INDEC_DOTACION_URL  = "https://www.indec.gob.ar/ftp/cuadros/economia/serie_dotacion_apn.xlsx"
BCRA_MONETARIAS_BASE = "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias"
RIGI_PORTAL_URL     = "https://www.argentina.gob.ar/economia/rigi"
# Plataforma oficial del RIGI (Min. Economía, jun-2026): el mapa interactivo se
# alimenta de un Google Sheet público. Lo leemos vía gviz CSV (sin auth).
# Pestañas: "dataset" (proyectos aprobados, fila por proyecto) · "evaluacion" (agregados).
RIGI_SHEET_ID       = "1eytHJrzUjIFOXI-P1Hx_wbmZiSqPxVle059Djdos6u8"
RIGI_SHEET_GVIZ     = "https://docs.google.com/spreadsheets/d/{sid}/gviz/tq?tqx=out:csv&sheet={tab}"
# ADR-0419: la vara del RIGI es la promesa de US$ 100.000 millones de inversión
# (Marcos, 3-nov-2026), no la cartera presentada. Se declara como convención.
RIGI_PROMESA_MUSD   = 100_000

# datos.gob.ar — series verificadas 2026-07-02 (último dato may-2026 salvo IPC)
IPC_ID              = "148.3_INIVELNAL_DICI_M_26"   # IPC nivel nacional (deflactor)
EXPO_ICA_ID         = "74.3_IET_0_M_16"             # ICA exportaciones totales (M USD)
IMPO_ICA_ID         = "74.3_IIT_0_M_25"             # ICA importaciones totales (M USD)
DEX_ID              = "142.3_DEREC_2001_M_20"       # Recaudación derechos de exportación (M ARS)
DIM_ID              = "142.3_DEREC_2001_M_26"       # Recaudación derechos de importación (M ARS)
REMUNERACIONES_ID   = "379.9_GTOS_CORR_017__49_26"  # AIF SPN: remuneraciones (M ARS, mensual)
FUNC_SALARIOS_ID    = "452.2_SALARIOSIOS_0_T_8_22"  # IMIG gastos de funcionamiento: salarios
FUNC_OTROS_ID       = "452.2_OTROS_GASTNTO_0_T_27_55"  # IMIG funcionamiento: otros gastos
BCRA_TC_MAYOR_ID    = 5                             # TC mayorista de referencia A3500 (ARS/USD)

HTTP_TIMEOUT = 60
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CIGOB-Monitor/1.0)"}

logging.basicConfig(level=logging.WARNING, format="%(message)s")

CINTURON = "gestion"
INDICADORES_ESPERADOS = [
    # D1 — Reformas económicas fundamentales
    "cepo_mulc", "apertura_comercial", "desregulacion_normativa",
    # D2 — Reforma del Estado
    "reduccion_estado", "gasto_funcionamiento", "masa_salarial",
    "reestructuracion_organismos",
    # D3 — Reforma laboral (FAL + siniestralidad SRT + juicios de la Justicia del Trabajo,
    # ADR-0365/0385; litigiosidad_laboral se sigue calculando pero no puntúa)
    "fal_modernizacion_laboral", "litigiosidad_laboral", "siniestralidad_laboral",
    "juicios_trabajo_capital",
    # D4 — Privatizaciones e inversión
    "privatizaciones", "rigi_inversiones", "concesiones_infraestructura",
    # D5 — Reforma social y orden (+ contexto: alertas GTFS-RT y protestas ACLED)
    "asistencia_directa", "protocolo_antipiquetes", "libertad_opcion_salud",
    "alertas_manifestacion", "protestas_caba",
]

# Calibración del proxy InfoLeg de disolución/cierre: 18 actos = avance 40%
# (validado con estimación manual, ver docstring original); 45 = plan completo.
#
# PROCEDENCIA DEL 45 (ADR-0185): se fijó en may-2026 (commit 43ff990) contra
# una estimación manual descripta EXPLÍCITAMENTE como "decretos de disolución/
# fusión de organismos" — un universo más amplio que el que la etiqueta
# pública describe desde ago-2026 (solo disolución/cierre). La búsqueda en
# InfoLeg, en cambio, siempre fue solo texto="disolucion".
#
# REVISADO ago-2026 (ADR-0185, no se cambia): se buscó un ancla mejor
# siguiendo el orden de ADR-0105 y ninguna sobrevivió al escrutinio — Ley
# Bases no fija una cifra objetivo (sólo excluye organismos de la
# disolución), el Ministerio de Desregulación no publica un contador de
# "organismos cerrados", y la única cifra de prensa ("~60 organismos a
# disolver", jul-2024) cuenta ORGANISMOS mientras este indicador cuenta
# NORMAS (una norma puede cerrar varios organismos: confirmado leyendo los
# 18 casos), así que emparejarlas mezclaría unidades. El 45 se mantiene
# como convención calibrada, ahora documentada en detalle en el ADR en vez
# de sólo declarada.
#
# EL NUMERADOR YA NO ES "18" (ADR-0188): la lectura caso por caso que dejó
# declarada ADR-0185 encontró que 7 de esos 18 hallazgos de texto no eran
# cierres vigentes de un organismo público — 3 por coincidencia léxica
# (derecho privado, obra social sindical, un producto de limpieza) y 4 por
# ser actos de los Decretos 461/2025 y 462/2025, rechazados por el Congreso
# en ago-2025 y abrogados. El 45 sigue siendo el denominador (no cambia); el
# numerador ahora es 11, contra REESTRUCTURACION_NORMAS_PATH — ver esa
# constante y fetch_reestructuracion_organismos().
ORGANISMOS_PLAN_TOTAL = 45


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_cache() -> dict:
    if CACHE_PATH.exists():
        with open(CACHE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(data: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def load_manuales() -> dict:
    if not MANUALES_PATH.exists():
        return {}
    with open(MANUALES_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def _warn(ind: str, err: Exception) -> None:
    print(f"[WARN] {CINTURON}.{ind}: {err}. Usando fallback.")


def _sellar(resultado: dict) -> dict:
    """Sella el momento en que este valor se obtuvo de la fuente en vivo (ADR-0191).

    Se aplica SOLO a resultados frescos. El carry-forward hace
    `{**anterior, "desactualizado": True}`, asi que arrastra el sello viejo
    intacto: es esa fecha que deja de moverse la que mide hace cuanto que la
    fuente no contesta. `fecha_dato` no sirve para eso — en las series anuales
    no se mueve aunque el fetch ande perfecto.
    """
    if resultado.get("desactualizado"):
        return dict(resultado)
    return {**resultado, "obtenido_en": datetime.now().isoformat(timespec="seconds")}


def _semilla_mas_nueva(manual: dict, prev: dict) -> bool:
    """¿La semilla declara un dato posterior al que tiene el cache? (ADR-0269)

    Las dos fechas son ISO (`YYYY-MM-DD` o `YYYY-MM`), así que alcanza con
    comparar los prefijos comunes: `2026-08` contra `2026-08-24` no decide
    nada y se resuelve como empate, que deja ganar al cache. Si a alguna de las
    dos le falta la fecha no hay comparación posible y también gana el cache.
    """
    a, b = str(manual.get("fecha_dato") or ""), str(prev.get("fecha_dato") or "")
    if not a or not b:
        return False
    n = min(len(a), len(b))
    return a[:n] > b[:n]


def _manual_entry(nombre: str, manuales: dict, cache_anterior: dict) -> dict | None:
    """Qué publica una card cuando su fuente no contesta (ADR-0269).

    El orden importa y durante meses estuvo al revés: primero el último valor
    que ALGUNA vez salió de la fuente en vivo, y sólo si no hay ninguno, la
    semilla escrita a mano en manuales.json. En los dos casos
    `desactualizado=True`, que es el badge honesto.

    `obtenido_en` es el discriminador: lo pone `_sellar` y sólo sobre lo que
    devolvió un colector (ADR-0191), así que separa "esto lo calculó el
    colector" de "esto lo tipeó una persona en manuales.json". No prueba que
    haya habido tráfico de red —hay colectores que calculan sobre un archivo
    curado del repo— y no hace falta que lo pruebe: lo que produce el colector
    sigue siendo mejor evidencia que la copia a mano de ese mismo número. El
    carry-forward lo arrastra intacto, que es lo que se quiere conservar.

    La semilla es para arrancar sin cache, no para corregir a la fuente: se
    escribe una vez y se queda quieta mientras el mundo se mueve. El
    29-ago-2026 `contratar.gob.ar` se cayó y la card de concesiones **retrocedió
    de 100% a 28,7%** —el valor de julio, cuando faltaban dos etapas por
    adjudicar— teniendo el 100% bueno en el cache de la noche anterior.

    **La excepción, y por qué existe**: si la semilla declara un `fecha_dato`
    MÁS NUEVO que el del cache, gana la semilla. Sin esa puerta, una
    recalibración de metodología quedaría bloqueada mientras la fuente esté
    caída: el cache sellado bajo la fórmula vieja le ganaría para siempre a la
    semilla corregida, que es exactamente el error que este ADR arregla, con
    los papeles invertidos.
    """
    prev = cache_anterior.get("indicadores", {}).get(nombre, {})
    m = manuales.get(nombre, {})
    if (prev.get("valor") is not None and prev.get("obtenido_en")
            and not _semilla_mas_nueva(m, prev)):
        return {**prev, "desactualizado": True}

    valor = m.get("valor", m.get("avance_pct"))   # compat con el formato viejo
    if valor is not None:
        return {
            "valor":          valor,
            "unidad":         m.get("unidad", ""),
            "fuente":         m.get("fuente", "manual"),
            "fecha_dato":     m.get("fecha_dato", ""),
            "estado":         m.get("estado", "manual"),
            "notas":          m.get("notas", ""),
            "desactualizado": True,
        }
    if prev and prev.get("valor") is not None:
        return {**prev, "desactualizado": True}
    return None


def _indec_serie(series_id: str, limit: int = 16) -> list:
    params = {"ids": series_id, "format": "json", "limit": limit, "sort": "desc"}
    r = datos_gob.get(INDEC_SERIES_BASE, params=params, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    import imig_hacienda   # resultado y gasto: la planilla de Economía llega antes (ADR-0443)
    import recaudacion_economia   # la recaudación del mes, también (ADR-0461)
    filas = imig_hacienda.con_planilla(series_id, r.json()["data"], limit)
    return recaudacion_economia.con_planilla(series_id, filas, limit)


def _indec_nivel_mensual(series_id: str, limit: int = 48) -> dict:
    """{YYYY-MM: valor} de una serie mensual de datos.gob.ar."""
    return {row[0][:7]: float(row[1]) for row in _indec_serie(series_id, limit=limit)
            if row[1] is not None}


def _infoleg_post(texto: str, tipo_norma: str, fecha_desde: tuple, fecha_hasta: tuple) -> int:
    """
    Sesión POST en InfoLeg con reintento automático (2 intentos).
    Retorna el conteo de normas encontradas.
    fecha_desde / fecha_hasta: (dia, mes, anio) como strings.
    """
    last_err = None
    for attempt in range(2):
        try:
            session = requests.Session()
            r_home = session.get(INFOLEG_HOME, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r_home.raise_for_status()

            action_m = re.search(r'action="(/infolegInternet/[^"]+)"', r_home.text)
            if not action_m:
                raise ValueError("No se encontró form action URL en InfoLeg home")
            action_url = "https://servicios.infoleg.gob.ar" + action_m.group(1)

            post_data = {
                "tipoNorma":    tipo_norma,
                "numero":       "",
                "anioSancion":  "",
                "dependencia":  "",
                "diaPubDesde":  fecha_desde[0],
                "mesPubDesde":  fecha_desde[1],
                "anioPubDesde": fecha_desde[2],
                "diaPubHasta":  fecha_hasta[0],
                "mesPubHasta":  fecha_hasta[1],
                "anioPubHasta": fecha_hasta[2],
                "texto":        texto,
            }
            r = session.post(action_url, data=post_data, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r.raise_for_status()

            if re.search(r"No se encontraron normas", r.text, re.IGNORECASE):
                return 0    # cero resultados es un dato, no un error (series al inicio del mandato)
            m = re.search(r"Encontradas?[:\s]+(\d+)", r.text, re.IGNORECASE)
            if not m:
                raise ValueError("Conteo no encontrado en respuesta InfoLeg")
            return int(m.group(1))
        except Exception as e:
            last_err = e
            if attempt == 0:
                print(f"[RETRY] infoleg texto='{texto}': {e}. Reintentando...")
    raise last_err


def _http_get_resiliente(url: str) -> bytes:
    """GET binario con fallback a curl: el WAF de indec.gob.ar (www) resetea el
    handshake TLS de Python (fingerprinting del ClientHello) pero acepta curl."""
    try:
        r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        return r.content
    except requests.exceptions.ConnectionError:
        out = subprocess.run(["curl", "-sS", "--fail", "-L", url],
                             capture_output=True, timeout=HTTP_TIMEOUT * 2)
        if out.returncode != 0:
            raise RuntimeError(f"curl fallback: {out.stderr.decode(errors='replace')[:200]}")
        return out.stdout


# ── D1: Reformas económicas fundamentales ─────────────────────────────────────

def fetch_cepo_mulc() -> dict | None:
    """
    Brecha CCL/mayorista como proxy del cepo corporativo (giro de dividendos, capitales).
    El mayorista (referencia A3500 del BCRA) es la tasa correcta para medir la brecha
    cambiaria: el "oficial" minorista ya incluye el spread del banco y subestima la brecha.
    Blue≈0% porque el cepo minorista se levantó (abr-2025); el CCL mide la restricción
    que persiste para empresas: repatriación de utilidades, acceso al MULC para capital.
    Doc 260702: brecha sostenida <10-15% = condiciones óptimas de unificación.
    """
    try:
        r = requests.get(DOLARAPI_URL, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        dolares = {d["casa"]: d for d in r.json()}
        ccl       = dolares.get("contadoconliqui", {}).get("venta")
        mayorista = dolares.get("mayorista",       {}).get("venta")
        if not ccl or not mayorista:
            raise ValueError("CCL o mayorista no encontrado en respuesta")
        import math
        from zoneinfo import ZoneInfo
        if not all(math.isfinite(float(v)) and float(v) > 0 for v in (ccl, mayorista)):
            raise ValueError("CCL y mayorista deben ser cotizaciones positivas y finitas")
        fechas = {}
        for casa in ("contadoconliqui", "mayorista"):
            fecha = datetime.fromisoformat(dolares[casa]["fechaActualizacion"].replace("Z", "+00:00"))
            if fecha.tzinfo is None:
                raise ValueError("cotización sin zona horaria")
            fechas[casa] = fecha.astimezone(ZoneInfo("America/Argentina/Buenos_Aires"))
        # La consulta no rejuvenece una cotización vieja. El corte conservador
        # es el día de la pata más antigua; ambas marcas quedan en el detalle.
        fecha_dato = min(fechas.values()).date().isoformat()
        brecha = round((float(ccl) - float(mayorista)) / float(mayorista) * 100.0, 2)
        return {
            "valor":          brecha,
            "unidad":         "% de brecha entre el contado con liquidación y el mayorista",
            "fuente":         "dolarapi.com (agregador privado) — contado con liquidación y mayorista (el mayorista replica la referencia oficial del Banco Central)",
            "fecha_dato":     fecha_dato,
            "cotizaciones": {
                "ccl": {"venta": float(ccl), "actualizado_en": fechas["contadoconliqui"].isoformat()},
                "mayorista": {"venta": float(mayorista), "actualizado_en": fechas["mayorista"].isoformat()},
            },
            "detalle_txt": (
                f"Contado con liquidación venta {float(ccl):.2f} ({fechas['contadoconliqui'].isoformat()}) / "
                f"mayorista venta {float(mayorista):.2f} ({fechas['mayorista'].isoformat()}). "
                "Corte: fecha de la cotización más antigua; no equivale a una medición de restricciones legales."
            ),
            "desactualizado": False,
        }
    except Exception as e:
        _warn("cepo_mulc", e)
        return None


def _tc_mayorista_promedio_por_mes(dias: int = 100) -> dict:
    """{YYYY-MM: TC A3500 promedio del mes} desde la API del BCRA (v4.0)."""
    desde = date.fromordinal(date.today().toordinal() - dias).isoformat()
    r = requests.get(f"{BCRA_MONETARIAS_BASE}/{BCRA_TC_MAYOR_ID}",
                     params={"desde": desde, "limit": 3000},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT, verify=False)
    r.raise_for_status()
    detalle = r.json()["results"][0]["detalle"]
    por_mes: dict = {}
    for d in detalle:
        por_mes.setdefault(d["fecha"][:7], []).append(float(d["valor"]))
    return {ym: sum(vs) / len(vs) for ym, vs in por_mes.items()}


# Ancla de la alícuota efectiva (ILCE, componente arancelario): 15% del
# intercambio total ≈ cierre comercial de hecho (0 puntos); 0% = libre comercio
# (100 puntos). Lineal entre ambos. Referencia: la alícuota argentina se movió
# en 4-8% del comercio total en 2016-2026 (ADR-0013).
ALICUOTA_CIERRE_PCT = 15.0


def _alicuota_mensual(dias: int | None = None) -> dict:
    """Mismos insumos, meses y cálculo para la tarjeta y la historia."""
    import ica
    dex = _indec_nivel_mensual(DEX_ID, limit=60)
    dim = _indec_nivel_mensual(DIM_ID, limit=60)
    expo = _indec_nivel_mensual(EXPO_ICA_ID, limit=60)
    impo = _indec_nivel_mensual(IMPO_ICA_ID, limit=60)
    original = ica.completar([[f'{m}-01', v] for m, v in expo.items()],
                            [[f'{m}-01', v] for m, v in impo.items()])
    comercio = {f[:7]: ex + im for f, ex, im in original['puntos']}
    tc = (_tc_mayorista_promedio_por_mes(dias=dias) if dias is not None
          else _tc_mayorista_promedio_por_mes())
    filas = {}
    for mes in sorted(set(dex) & set(dim) & set(comercio) & set(tc)):
        if comercio[mes] <= 0 or tc[mes] <= 0:
            continue
        recaudacion = (dex[mes] + dim[mes]) / tc[mes]
        filas[mes] = {'valor': round(100 * recaudacion / comercio[mes], 2),
                      'recaudacion_musd': recaudacion, 'comercio_musd': comercio[mes]}
    return {'mensual': filas, 'ica': original}


def fetch_apertura_comercial(brecha_pct: float | None = None) -> dict | None:
    """
    Alícuota efectiva del comercio exterior (ADR-0021): recaudación de
    derechos de importación (incluye tasa de estadística) + exportación
    (ARCA, en ARS → USD por el A3500
    promedio del mes) sobre el intercambio total del ICA (expo+impo, USD).
    Las anclas del ITCG representan la carga efectiva: este cociente no
    identifica por sí solo libre comercio ni cierre legal del intercambio.

    Historia: hasta jul-2026 este indicador era el ILCE (compuesto con la
    brecha cambiaria al 40%) — la brecha ya puntúa como indicador propio
    (cepo_mulc) y el compuesto la hacía pesar doble en la dimensión (doble
    conteo, ADR-0021). El canal verde aduanero (20% en el doc) sigue sin
    fuente pública estructurada. `brecha_pct` se acepta y se ignora
    (compatibilidad con el orquestador).
    """
    try:
        datos = _alicuota_mensual()
        if not datos['mensual']:
            raise ValueError("sin mes común entre recaudación DEX/DIM, ICA y TC A3500")
        ym = max(datos['mensual'])
        fila = datos['mensual'][ym]
        recaudacion_musd, comercio_musd = fila['recaudacion_musd'], fila['comercio_musd']
        miles = lambda x: f"{x:,.0f}".replace(",", ".")
        return {
            "valor":          fila['valor'],
            "unidad":         "% del intercambio (alícuota efectiva)",
            "fuente":         "Agencia de Recaudación y Control Aduanero (ARCA: derechos de exportación e importación) + Instituto Nacional de Estadística y Censos (INDEC: intercambio comercial) + Banco Central de la República Argentina (BCRA: dólar mayorista de referencia)",
            "fecha_dato":     f"{ym}-01",
            "desactualizado": not datos['ica']['consulta_oficial_exitosa'],
            "fuente_url": datos['ica']['url'],
            "advertencia_fuente": datos['ica']['advertencia'],
            "obtenido_en": datos['ica'].get('obtenido_en'),
            "detalle_txt": (f"US$ {miles(recaudacion_musd)} M recaudados por derechos de "
                            f"impo+expo y tasa de estadística sobre US$ {miles(comercio_musd)} M de intercambio "
                            f"({ym}) · canal aduanero sin fuente pública"),
        }
    except Exception as e:
        _warn("apertura_comercial", e)
        return None


# ── D1: desregulación — normas efectivamente derogadas (ADR-0096) ────────────
# La versión anterior contaba las normas cuyo TEXTO COMPLETO contenía la palabra
# "deroga", y trataba ese conteo como porcentaje de avance contra una meta
# interna de 100 normas. Dos problemas medidos el 2026-07-20:
#
#   1. Cerca de la mitad de lo que contaba no derogaba nada. La búsqueda de
#      InfoLeg matchea la palabra en cualquier parte del documento, incluidos
#      los considerandos que mencionan la derogación hecha por OTRA norma. Entre
#      lo contado había una resolución de Cancillería sobre un nombramiento
#      episcopal, que menciona un decreto derogado de la Sagrada Congregación
#      Consistorial.
#   2. El DNU 70/23 —que deroga 38 normas completas y modifica otras 32— pesaba
#      exactamente lo mismo que un decreto que elimina un trámite: uno.
#
# Ahora se cuentan NORMAS DEROGADAS, no actos derogatorios, y sólo si la
# derogación está en la parte dispositiva. El texto de una norma publicada es
# inmutable, así que el análisis de cada una se cachea para siempre y cada
# corrida sólo baja las nuevas.

INFOLEG_ANEXO = "https://servicios.infoleg.gob.ar/infolegInternet/anexos/{lo}-{hi}/{id}/norma.htm"
DESREG_STORE = PROJECT_DIR / "data" / "gestion" / "desregulacion_normas.json"

# ── Fuente oficial del indicador desde ADR-0125 ──────────────────────────────
# Ministerio de Desregulación y Transformación del Estado, informe mensual
# "Análisis de la desregulación implementada" (Unidad de Evaluación de Impacto).
# Cuenta normas de desregulación acumuladas desde el 10-dic-2023.
#
# Los nombres de archivo son IRREGULARES (_junio, _junio_1, _mayo_2026, _agos,
# _diciembre_enero, y un typo oficial en "analsisi"), así que los enlaces se
# resuelven leyendo la página — mismo patrón que las colocaciones de deuda en
# macro.py. Nunca construir la URL a mano.
DESREG_OFICIAL_PAGINA = "https://www.argentina.gob.ar/desregulacion/desregulacion-en-numeros"
DESREG_OFICIAL_STORE  = PROJECT_DIR / "data" / "gestion" / "desregulacion_oficial.json"

# El informe de abril-2026 es el último del formato con "Figura 1. Cantidad de
# normas de desregulación acumuladas": un gráfico de barras MENSUAL desde
# dic-2023. De ahí sale el backfill (ADR-0125). Es un documento publicado e
# inmutable, así que el resultado se cachea de forma permanente.
DESREG_INFORME_BACKFILL = "informe_analisis_de_la_desregulacion_implementada_abril.pdf"
DESREG_BACKFILL_DESDE   = "2023-12"

# Frontera entre considerandos y parte dispositiva. Todo lo que está antes es
# relato de antecedentes: ahí "deroga" habla de lo que hizo otro.
_DISPOSITIVA = re.compile(r"\b(RESUELVE|RESUELVEN|DECRETA|DECRETAN|DISPONE|DISPONEN)\s*:", re.I)
# Verbo derogatorio en forma imperativa/resolutiva (no "fue derogada por").
_VERBO_DEROGA = re.compile(r"[Dd]er[oó]g(?:ar|[uú]ese|an?se)|[Dd][eé]jan?se sin efecto", re.I)
# Lo que se deroga va desde una ley entera hasta "el punto 9) del apartado E)
# del artículo 20". Son objetos incommensurables, así que se separan: sólo se
# cuentan las normas COMPLETAS y las derogaciones parciales se relevan aparte,
# como contexto (ADR-0096). Si la cláusula empieza nombrando una parte, es
# parcial por más que después mencione la norma a la que pertenece.
_PARTE_DE_NORMA = re.compile(
    r"^\s*(?:el|la|los|las)?\s*"
    r"(art[ií]culos?|secci[oó]n|t[ií]tulos?|cap[ií]tulos?|puntos?|apartados?|incisos?|anexos?)",
    re.I)
# Identificador de norma: 20.680 · 20680 · 71/2020
_ID_NORMA = re.compile(
    r"(?:N[°ºo]?\.?\s*)((?:\d{1,2}\.\d{3}|\d{4,5})(?:/\d{2,4})?|\d{1,4}/\d{2,4})")
_CLAUSULA_DEROGA = re.compile(r"[Dd]er[oó]g(?:ar|[uú]ese|an?se)\s*,?\s*(.{0,220})")


def _desreg_cargar_store() -> dict:
    if DESREG_STORE.exists():
        try:
            return json.loads(DESREG_STORE.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {"_meta": {"descripcion":
             "Análisis por norma del indicador desregulacion_normativa (ADR-0096). "
             "El texto de una norma publicada no cambia, así que cada entrada se "
             "calcula una sola vez y se conserva. Sin esta caché cada corrida "
             "bajaría 60+ documentos de InfoLeg."},
            "normas": {}}


def _infoleg_buscar_mes(texto: str, anio: int, mes: int, session=None) -> list:
    """[(id, titulo)] de normas publicadas en ese mes cuyo texto contiene `texto`.

    Se enumera mes a mes y no de una sola vez porque el buscador no pagina de
    forma estable; con ventanas mensuales ningún mes supera una página
    (verificado sobre dic-2023 → jul-2026: máximo 5 resultados)."""
    from bs4 import BeautifulSoup
    ultimo = calendar.monthrange(anio, mes)[1]
    ses = session or requests.Session()
    r_home = ses.get(INFOLEG_HOME, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r_home.raise_for_status()
    m = re.search(r'action="(/infolegInternet/[^"]+)"', r_home.text)
    if not m:
        raise ValueError("InfoLeg: no se encontró la URL del formulario")
    url = "https://servicios.infoleg.gob.ar" + m.group(1)
    datos = {"tipoNorma": "", "numero": "", "anioSancion": "", "dependencia": "",
             "diaPubDesde": "01", "mesPubDesde": f"{mes:02d}", "anioPubDesde": str(anio),
             "diaPubHasta": f"{ultimo:02d}", "mesPubHasta": f"{mes:02d}",
             "anioPubHasta": str(anio), "texto": texto}
    r = ses.post(url, data=datos, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    vistos, out = [], set()
    for a in BeautifulSoup(r.text, "html.parser").find_all("a", href=True):
        g = re.search(r"verNorma\.do\?(?:resaltar=true&)?id=(\d+)", a["href"])
        if g and g.group(1) not in out:
            out.add(g.group(1))
            # el enlace trae el tipo y el número partidos por tabulaciones y
            # saltos; sin colapsar, el título sale ilegible
            titulo = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
            vistos.append((g.group(1), titulo[:180]))
    return vistos


def _infoleg_listar_deroga(anio: int, mes: int) -> list:
    """[(id, 'YYYY-MM-DD')] de normas del mes cuyo texto menciona 'deroga'."""
    return [(nid, f"{anio}-{mes:02d}-01")
            for nid, _titulo in _infoleg_buscar_mes("deroga", anio, mes)]


def _infoleg_analizar_norma(norma_id: str) -> dict:
    """{dispositiva, derogadas, listado} de una norma, desde su texto completo."""
    from bs4 import BeautifulSoup
    lo = (int(norma_id) // 5000) * 5000
    url = INFOLEG_ANEXO.format(lo=lo, hi=lo + 4999, id=norma_id)
    r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
    if r.status_code != 200:
        raise ValueError(f"texto no disponible (HTTP {r.status_code})")
    texto = re.sub(r"\s+", " ", BeautifulSoup(r.content, "html.parser").get_text(" ", strip=True))

    corte = _DISPOSITIVA.search(texto)
    cuerpo = texto[corte.end():] if corte else texto
    dispositiva = bool(_VERBO_DEROGA.search(cuerpo))

    completas, parciales = set(), 0
    if dispositiva:
        for m in _CLAUSULA_DEROGA.finditer(cuerpo):
            fragmento = m.group(1)
            if _PARTE_DE_NORMA.match(fragmento):
                parciales += 1
                continue
            ids = set(_ID_NORMA.findall(fragmento))
            if ids:
                completas |= ids
            else:
                # deroga algo sin identificador numérico (una sección de un
                # digesto, un régimen nombrado en prosa): cuenta como parcial
                parciales += 1
    return {"dispositiva": dispositiva,
            "derogadas": len(completas),
            "parciales": parciales,
            "listado": sorted(completas)}


_DESREG_MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
                 "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
                 "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}


def _mes_previo_ym(ym: str) -> str:
    """'2026-01' → '2025-12'. Aritmética de calendario, no de posición."""
    total = int(ym[:4]) * 12 + (int(ym[5:7]) - 1) - 1
    return f"{total // 12}-{total % 12 + 1:02d}"


def _desreg_oficial_store() -> dict:
    if DESREG_OFICIAL_STORE.exists():
        try:
            return json.loads(DESREG_OFICIAL_STORE.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {}


def _desreg_guardar_store(store: dict) -> None:
    DESREG_OFICIAL_STORE.parent.mkdir(parents=True, exist_ok=True)
    DESREG_OFICIAL_STORE.write_text(
        json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _desreg_informes_publicados() -> dict:
    """{nombre_archivo: url} de los informes enlazados hoy en la página oficial."""
    r = requests.get(DESREG_OFICIAL_PAGINA, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    out = {}
    for href in set(re.findall(r'href="([^"]*\.pdf[^"]*)"', r.text, re.I)):
        url = href if href.startswith("http") else "https://www.argentina.gob.ar" + href
        out[url.rsplit("/", 1)[-1]] = url
    return out


def _desreg_articulos_recientes(texto: str, periodo: str, total: int) -> dict:
    """Lee etiquetas impresas, sin inferir valores desde alturas de barras."""
    plano = re.sub(r"\s+", " ", texto.replace("ﬁ", "fi"))
    bloque = re.search(r"acumulados\.?\s*Últimos 3 meses\.?(.{0,250})", plano, re.I)
    if not bloque:
        return {}
    # El orden de extracción separa las cifras de sus rótulos; ambos deben
    # contener exactamente los tres meses consecutivos que termina la tapa.
    fragmento = re.split(r"Resolución|Decreto|EJEMPLOS|\b2\.", bloque.group(1), flags=re.I)[0]
    meses = re.findall(r"\b(" + "|".join(_DESREG_MESES) + r")\b", fragmento, re.I)
    valores = [int(n.replace(".", "")) for n in re.findall(r"(?<![\d+])\b\d{1,3}(?:\.\d{3})+\b", fragmento)]
    anterior = _mes_previo_ym(periodo)
    periodos = [_mes_previo_ym(anterior), anterior, periodo]
    if len(meses) != 3 or len(valores) != 3:
        return {}
    if [_DESREG_MESES[m.lower()] for m in meses] != [int(p[5:]) for p in periodos]:
        return {}
    if valores[-1] != total or valores != sorted(valores):
        return {}
    return dict(zip(periodos, valores))


def _desreg_sectores_de_bloques(bloques: list, normas: int | None) -> dict:
    """{sector: normas} de la tabla «Cantidad de normas de desregulación, por
    sector» (formato desde may-2026). Cada fila es un bloque con la cifra y otro
    con el rótulo a la misma altura. La tabla vale sólo si suma el total de
    normas del informe: si no, {} (la clasificación es del Ministerio y es
    complementaria, no puntúa)."""
    titulo = next((b for b in bloques if re.search(r"por sector", b[4], re.I)), None)
    if titulo is None or not normas:
        return {}
    debajo = [b for b in bloques if b[1] > titulo[3]]
    cifras = [b for b in debajo if re.fullmatch(r"\s*\d{1,4}\s*", b[4])]
    rotulos = [b for b in debajo if re.search(r"[A-Za-zÁÉÍÓÚáéíóú]", b[4])]
    sectores = {}
    for c in cifras:
        fila = [r for r in rotulos if abs(r[1] - c[1]) < 6 and r[0] > c[2]]
        if len(fila) != 1:
            return {}
        # el PDF trae «Finanzas y Mercado de CapitalesFinanzas»: una palabra
        # pegada al final sin espacio es un resto del maquetado
        rotulo = re.sub(r"(?<=[a-záéíóú])[A-ZÁÉÍÓÚ]\w*\s*$", "", fila[0][4].strip()).strip()
        sectores[rotulo] = int(c[4])
    if sum(sectores.values()) != normas:
        print(f"  [WARN] desregulación: los sectores suman {sum(sectores.values())} "
              f"y el informe dice {normas} normas; no se publica el desglose")
        return {}
    return dict(sorted(sectores.items(), key=lambda kv: -kv[1]))


def _desreg_sectores(blob: bytes, normas: int | None) -> dict:
    import fitz
    for pagina in fitz.open(stream=blob, filetype="pdf"):
        bloques = [list(b[:5]) for b in pagina.get_text("blocks")]
        if any(re.search(r"por sector", b[4], re.I) for b in bloques):
            return _desreg_sectores_de_bloques(bloques, normas)
    return {}


def _desreg_leer_informe(url: str) -> dict | None:
    """Período y cifras de portada de un informe. Cubre los DOS formatos.

    Hasta abr-2026 las cifras venían en prosa ("se registran N normas de
    desregulación que eliminan o modifican M normativas anteriores... un total
    de A artículos"); desde may-2026 vienen como fichas sueltas de portada.
    """
    from pypdf import PdfReader

    blob = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT).content
    texto = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(blob)).pages)
    plano = re.sub(r"[ \t\n]+", " ", texto)

    # El período sale de la FECHA DE CORTE ("al 31 de octubre de 2025"), no del
    # mes de portada: hay informes cuya portada dice "JUNIO 2025" pero cuyo
    # corte es el 4 de julio. Cuando el corte cae en los primeros días del mes,
    # el informe cubre hasta el cierre del mes ANTERIOR y se le asigna ése.
    meses = "|".join(_DESREG_MESES)
    corte = re.search(r"al\s+(\d{1,2})\s+de\s+(" + meses + r")\s+de\s+(20\d\d)",
                      plano, re.I)
    if corte:
        dia, anio = int(corte.group(1)), int(corte.group(3))
        mes = _DESREG_MESES[corte.group(2).lower()]
        if dia <= 7:
            mes -= 1
            if mes == 0:
                mes, anio = 12, anio - 1
        periodo = f"{anio}-{mes:02d}"
    else:
        m = re.search(r"\b(" + meses + r")\s+(?:de\s+)?(20\d\d)\b", plano, re.I)
        if not m:
            return None
        periodo = f"{m.group(2)}-{_DESREG_MESES[m.group(1).lower()]:02d}"

    def n(s):
        return int(s.replace(".", ""))

    prosa = re.search(
        r"se registran\s+([\d\.]+)\s+normas de desregulaci[oó]n\s+que\s+eliminan o "
        r"modifican\s+([\d\.]+)\s+normativas anteriores.{0,80}?total de\s+([\d\.]+)\s+art",
        plano, re.I | re.S)
    if prosa:
        normas, modif, arts = (n(prosa.group(i)) for i in (1, 2, 3))
    else:
        def cap(pat):
            mm = re.search(pat + r"\s*([\d\.]+)", plano, re.I)
            return n(mm.group(1)) if mm else None
        normas = cap(r"Normas de desregulaci[oó]n")
        modif  = cap(r"Normas modi[fﬁ]cadas o eliminadas")
        arts   = cap(r"Art[ií]culos modi[fﬁ]cados o eliminados")
        if not (normas and modif and arts):
            return None
    recientes = _desreg_articulos_recientes(texto, periodo, arts)
    if re.search(r"Últimos\s+3\s+meses", plano, re.I) and not recientes:
        raise ValueError("gráfico reciente de desregulación sin etiquetas compatibles")
    import hashlib
    return {"periodo": periodo, "normas": normas,
            "normas_afectadas": modif, "articulos": arts,
            "url": url, "sha256": hashlib.sha256(blob).hexdigest(),
            "articulos_recientes": recientes,
            "sectores": _desreg_sectores(blob, normas)}


def _desreg_backfill_grafico(url: str, ancla: int, figura: str = "Figura 1") -> dict:
    """Serie mensual desde dic-2023, medida sobre las barras de un gráfico
    acumulado del informe.

    El PDF trae las etiquetas del gráfico convertidas a curvas, así que el
    texto no se puede extraer — pero las barras son rectángulos vectoriales y
    su altura es proporcional al valor. Se calibra con el titular del propio
    informe, que es la última barra.

    `figura` elige cuál: la **Figura 1** son las normas de desregulación
    acumuladas (ADR-0125) y la **Figura 5**, los artículos modificados o
    eliminados acumulados (ADR-0143). En la página de la Figura 5 conviven dos
    gráficos —la 4 es la misma variable POR MES, no acumulada—, así que entre
    los grupos de barras de la página se toma el que es monótono creciente y
    tiene más barras.

    Es una reconstrucción por geometría y hay que tratarla como tal: el test
    `test_gestion_desregulacion` la contrasta contra los titulares de los otros
    informes, que son independientes del gráfico.
    """
    from collections import Counter

    import fitz

    blob = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT).content
    doc = fitz.open(stream=blob, filetype="pdf")
    for pagina in doc:
        txt = pagina.get_text() or ""
        if not (re.search(figura, txt, re.I) and re.search(r"acumulad", txt, re.I)):
            continue
        rects = [it[1] for d in pagina.get_drawings() for it in d["items"]
                 if it[0] == "re" and it[1].height > 1 and 3 < it[1].width < 60]
        if not rects:
            continue
        # una página puede traer más de un gráfico: se prueban todas las bases
        # y se elige el grupo acumulado (monótono) con más barras
        mejor = []
        for base, _ in Counter(round(r.y1, 1) for r in rects).most_common(4):
            barras = sorted((r for r in rects if abs(r.y1 - base) < 1.5 and r.height > 1.0),
                            key=lambda r: r.x0)
            alturas = [r.height for r in barras]
            monotona = all(b >= a - 0.5 for a, b in zip(alturas, alturas[1:]))
            if monotona and len(barras) > len(mejor):
                mejor, base_ok = barras, base
        if len(mejor) < 12:
            continue
        escala = ancla / (base_ok - mejor[-1].y0)
        anio, mes = int(DESREG_BACKFILL_DESDE[:4]), int(DESREG_BACKFILL_DESDE[5:7])
        serie = {}
        for r in mejor:
            serie[f"{anio}-{mes:02d}"] = round((base_ok - r.y0) * escala)
            mes += 1
            if mes > 12:
                anio, mes = anio + 1, 1
        return serie
    raise ValueError(f"no se encontró la {figura} en el informe de backfill")


#: métrica → (clave del informe, clave del backfill en el store, figura del PDF)
DESREG_METRICAS = {
    "normas":    ("normas",    "backfill_grafico",   "Figura 1"),
    "articulos": ("articulos", "backfill_articulos", "Figura 5"),
}


def desregulacion_oficial_serie(metrica: str = "articulos") -> dict:
    """{YYYY-MM: acumulado} desde dic-2023, según los informes del Ministerio.

    `metrica` elige qué se cuenta: **artículos** modificados o eliminados (lo
    que puntúa desde ADR-0143) o **normas** de desregulación (lo que puntuaba
    antes, hoy contexto de la card).

    Backfill desde el gráfico del informe de abril-2026 + el titular de cada
    informe posterior. La última edición puede revisar meses anteriores:
    sus etiquetas impresas prevalecen sobre los titulares de ediciones previas.
    """
    clave_informe, clave_store, figura = DESREG_METRICAS[metrica]
    store = _desreg_oficial_store()
    informes = store.setdefault("informes", {})
    disponibles = _desreg_informes_publicados()

    ultimo_cacheado = max((d["periodo"] for d in informes.values()), default="")
    for nombre, url in sorted(disponibles.items()):
        if nombre in informes and informes[nombre]["periodo"] != ultimo_cacheado:
            continue
        datos = _desreg_leer_informe(url)
        if datos:
            informes[nombre] = datos

    por_periodo = {d["periodo"]: d for d in informes.values()}

    backfill = store.get(clave_store)
    if not backfill:
        url = disponibles.get(DESREG_INFORME_BACKFILL)
        ancla = por_periodo.get("2026-04", {}).get(clave_informe)
        if url and ancla:
            backfill = _desreg_backfill_grafico(url, ancla, figura)
            store[clave_store] = backfill
    backfill = backfill or {}

    _desreg_guardar_store(store)

    serie = dict(backfill)
    for periodo, d in por_periodo.items():
        # el titular manda sobre el gráfico donde ambos existen: es el número
        # que el ministerio publicó en texto para ese mes
        if periodo > max(backfill, default="") and d.get(clave_informe):
            serie[periodo] = d[clave_informe]
    if metrica == "articulos":
        for d in sorted(informes.values(), key=lambda d: d["periodo"]):
            serie.update(d.get("articulos_recientes", {}))
    return dict(sorted(serie.items()))


def fetch_desregulacion_normativa() -> dict | None:
    """Normas de desregulación acumuladas desde el 10-dic-2023, según el
    Ministerio de Desregulación y Transformación del Estado (ADR-0125).

    Reemplaza al conteo propio sobre InfoLeg (ADR-0096). Lo que se gana es que
    el número deja de ser una construcción nuestra y pasa a ser el que publica
    el organismo responsable, verificable en su informe mensual. Lo que se
    pierde está declarado en la ficha: es el Gobierno midiendo su propio
    programa, y el criterio de qué norma cuenta como "de desregulación" es suyo.
    """
    try:
        serie = desregulacion_oficial_serie("articulos")
        if not serie:
            raise ValueError("sin informes oficiales legibles")
        periodo = max(serie)
        store = _desreg_oficial_store()
        ultimo = next((d for d in store.get("informes", {}).values()
                       if d["periodo"] == periodo), {})
        previo = serie.get(_mes_previo_ym(periodo))
        # el store se guarda con las claves ordenadas: el orden es de mayor a menor
        sectores = dict(sorted((ultimo.get("sectores") or {}).items(), key=lambda kv: -kv[1]))
        return {
            "valor":          float(serie[periodo]),
            "unidad":         "artículos de normas modificados o eliminados, "
                              "acumulados desde dic-2023",
            "fuente":         "Ministerio de Desregulación y Transformación del Estado — "
                              "Análisis de la desregulación implementada (informe mensual)",
            "fecha_dato":     f"{periodo}-01",
            "desactualizado": False,
            # contexto de la card: los otros dos números del mismo informe
            "normas_desregulacion": ultimo.get("normas"),
            "normas_afectadas": ultimo.get("normas_afectadas"),
            "alta_del_mes":   None if previo is None else serie[periodo] - previo,
            # clasificación complementaria del Ministerio (no puntúa, ADR-0363);
            # la ficha la muestra en su propia sección y el mensual la conserva
            "normas_por_sector": sectores or None,
            "detalle_txt": (
                f"{serie[periodo]:,} artículos modificados o eliminados desde el 10 de "
                f"diciembre de 2023".replace(",", ".")
                + ("" if previo is None else
                   f" ({serie[periodo] - previo:+d} en el mes)")
                + ("" if not ultimo.get("normas") else
                   f" · los produjeron {ultimo['normas']} normas de desregulación, "
                   f"que modificaron o eliminaron {ultimo.get('normas_afectadas')} "
                   f"normas anteriores")),
        }
    except Exception as e:
        _warn("desregulacion_normativa", e)
        return None


# ── D2: Reforma del Estado ────────────────────────────────────────────────────

_MESES_ES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
             "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}


def _parse_ym_celda(c) -> str | None:
    """'may-26 (i)' o datetime → 'YYYY-MM' (encabezados del XLSX del INDEC)."""
    if hasattr(c, "year") and hasattr(c, "month"):
        return f"{c.year}-{c.month:02d}"
    if isinstance(c, str):
        m = re.match(r"^([a-z]{3})-(\d{2})", c.strip().lower())
        if m and m.group(1) in _MESES_ES:
            return f"20{m.group(2)}-{_MESES_ES[m.group(1)]:02d}"
    return None


def dotacion_apn_series() -> dict:
    """{YYYY-MM: dotación APN} desde el XLSX oficial del INDEC ("Dotación de
    personal de la APN, empresas y sociedades", mensual, jul-2022–). Meses
    marcados "(i)" son imputados y se revisan hacia atrás en cada publicación.
    También la usa descargar_series.py para la serie histórica del indicador."""
    import openpyxl
    content = _http_get_resiliente(INDEC_DOTACION_URL)
    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    hoja = next(s for s in wb.sheetnames if "cuadro 1" in s.lower())
    ws = wb[hoja]
    filas = list(ws.iter_rows(values_only=True))

    header = None
    for fila in filas[:8]:
        parsed = [_parse_ym_celda(c) for c in fila]
        if sum(1 for p in parsed if p) >= 6:
            header = parsed
            break
    if header is None:
        raise ValueError("XLSX INDEC: fila de encabezados de meses no encontrada")

    # El cuadro 1 abre la dotación en tres filas que hay que distinguir
    # (ADR-0097): "Total" = "Administración pública nacional" + "Empresas y
    # sociedades". El indicador puntúa la SEGUNDA —la planta administrativa del
    # Ejecutivo, sin las empresas del Estado— y las otras dos se leen igual para
    # publicarlas como contexto: la revisión externa preguntó cuál de los tres
    # universos se estaba usando, y la respuesta merece estar a la vista.
    def _fila(*prefijos):
        for fila in filas:
            primera = str(fila[0] or "").strip().lower()
            if any(primera.startswith(p) for p in prefijos):
                return fila
        return None

    fila_apn = _fila("administración pública nacional", "administracion publica nacional")
    if fila_apn is None:
        raise ValueError("XLSX INDEC: fila 'Administración pública nacional' no encontrada")

    def _serie_de(fila):
        if fila is None:
            return {}
        return {ym: float(v) for ym, v in zip(header, fila)
                if ym and isinstance(v, (int, float))}

    serie = _serie_de(fila_apn)
    if "2023-12" not in serie:
        raise ValueError("XLSX INDEC: baseline dic-2023 ausente de la serie")
    serie["_empresas"] = _serie_de(_fila("empresas y sociedades"))
    serie["_total"] = _serie_de(_fila("total"))
    serie["_fuerzas"] = _dotacion_fuerzas(wb)
    return serie


# Las siete entidades de fuerzas armadas y de seguridad que informan al padrón
# (ADR-0128). Están DENTRO de la dotación APN que puntúa el indicador, cosa que
# la revisión externa preguntó y que no estaba escrita en ningún lado.
_ENTES_FUERZAS = ("estado mayor", "gendarmería nacional", "gendarmeria nacional",
                  "prefectura naval", "policía de seguridad aerop",
                  "policia de seguridad aerop")


def _dotacion_fuerzas(wb) -> dict:
    """{YYYY-MM: dotación de fuerzas armadas y de seguridad} desde la hoja de
    detalle por entidad.

    Se publica como CONTEXTO, no se descuenta: las fuerzas son parte del Estado
    y sacarlas del denominador sería una decisión editorial que hay que
    justificar aparte. Lo que hace falta es que se vea.

    La hoja de detalle va uno o dos meses ATRÁS del cuadro principal, así que
    esta serie termina antes que la del indicador — por eso se publica con su
    propia fecha y no se fuerza a coincidir.
    """
    hoja = next((s for s in wb.sheetnames if s.strip().lower() == "detalle2"), None)
    if hoja is None:
        return {}
    filas = list(wb[hoja].iter_rows(values_only=True))
    if len(filas) < 4:
        return {}
    meses = {j: ym for j, c in enumerate(filas[2])
             if (ym := _parse_ym_celda(c))}
    out = {}
    for f in filas[3:]:
        entidad = str(f[1] or "").strip().lower()
        if not any(k in entidad for k in _ENTES_FUERZAS):
            continue
        for j, ym in meses.items():
            if j < len(f) and isinstance(f[j], (int, float)):
                out[ym] = out.get(ym, 0.0) + float(f[j])
    return out


def fetch_reduccion_estado() -> dict | None:
    """
    Variación % de la dotación de la Administración Pública Nacional vs el
    baseline dic-2023 (inicio del mandato). Fuente: XLSX mensual oficial del
    INDEC + Secretaría de Transformación del Estado — la métrica insignia de
    la reforma (a diferencia de la serie SIPA, excluye provincias/municipios).
    Reducción = reforma ejecutándose (bandas en itcg.BANDAS_ITCG).
    """
    try:
        serie = dotacion_apn_series()
        empresas = serie.pop("_empresas", {})
        total = serie.pop("_total", {})
        fuerzas = serie.pop("_fuerzas", {})
        ult = max(serie)
        base = serie["2023-12"]
        var_pct = round((serie[ult] - base) / base * 100.0, 2)
        miles = lambda x: f"{x:,.0f}".replace(",", ".")

        def _var(otra):
            if otra.get(ult) and otra.get("2023-12"):
                return round((otra[ult] - otra["2023-12"]) / otra["2023-12"] * 100.0, 2)
            return None

        var_empresas, var_total = _var(empresas), _var(total)

        # Fuerzas armadas y de seguridad (ADR-0128): están DENTRO del número
        # que puntúa. Su hoja de detalle va uno o dos meses atrás del cuadro
        # principal, así que se compara en el último mes que ambas tienen —
        # comparar meses distintos daría una planta civil inventada.
        var_fuerzas = var_civil = fecha_fuerzas = None
        comunes = sorted(set(serie) & set(fuerzas))
        if comunes and "2023-12" in fuerzas:
            fu = comunes[-1]
            fecha_fuerzas = fu
            var_fuerzas = round(
                (fuerzas[fu] - fuerzas["2023-12"]) / fuerzas["2023-12"] * 100.0, 2)
            civ_b = serie["2023-12"] - fuerzas["2023-12"]
            civ_u = serie[fu] - fuerzas[fu]
            if civ_b:
                var_civil = round((civ_u - civ_b) / civ_b * 100.0, 2)

        return {
            "valor":          var_pct,
            "unidad":         "% de variación frente a diciembre de 2023 (dotación de la Administración Pública Nacional)",
            "fuente":         "Instituto Nacional de Estadística y Censos (INDEC) — Dotación de personal de la Administración Pública Nacional (mensual)",
            "fecha_dato":     f"{ult}-01",
            "desactualizado": False,
            "dotacion_actual": round(serie[ult]),
            "dotacion_dic23":  round(base),
            # Contexto declarado (ADR-0097): qué pasa si se mide el universo
            # completo. Las tres cifras son casi idénticas, así que la elección
            # de universo no cambia la lectura — y eso es justamente lo que
            # conviene mostrar.
            "var_empresas_publicas": var_empresas,
            "var_universo_completo": var_total,
            # ADR-0128: la revisión externa preguntó si el denominador incluye
            # fuerzas armadas y de seguridad. Sí las incluye —siete entes, ~10%
            # de la dotación— y se publica cuánto cambia la lectura sin ellas.
            "var_fuerzas_seguridad": var_fuerzas,
            "var_planta_civil": var_civil,
            "fecha_desglose_fuerzas": fecha_fuerzas,
            # Reordenado 2026-08-09: este texto es lo primero que se lee del
            # indicador (tile + modal, antes de abrir la ficha), y la versión
            # previa enterraba la inclusión de fuerzas armadas como TERCERA
            # cláusula de una oración larga que abría con la exclusión de
            # empresas. Es el mismo patrón por el que CIGOB, en una observación
            # sobre este indicador que después retiró (ver ADR pendiente de
            # revisión externa), creyó que las fuerzas también estaban
            # excluidas: leyó "sin contar empresas..." y no llegó a la cláusula
            # de fuerzas armadas, dos afirmaciones después. Ahora el alcance
            # (qué entra, qué no) es la PRIMERA cláusula tras el titular, y las
            # dos exclusiones/inclusiones van juntas y simétricas en vez de una
            # al principio y otra al final. ADR-0128 sigue siendo la fuente de
            # la decisión de fondo (no descontar fuerzas del denominador); esto
            # solo cambia el orden en que se lee, no el cálculo.
            "detalle_txt": (
                f"{miles(serie[ult])} agentes ({ult}) frente a {miles(base)} en diciembre de 2023"
                + ("" if var_civil is None and var_empresas is None else
                   " · universo: Administración Pública Nacional"
                   + ("" if var_civil is None else
                      ", INCLUYE fuerzas armadas y de seguridad (~10% de la dotación)")
                   + ("" if var_empresas is None else
                      ", NO incluye empresas del Estado"))
                + ("" if var_civil is None else
                   f" · fuerzas armadas y de seguridad se redujeron menos "
                   f"({str(var_fuerzas).replace('.', ',')}%): sin ellas, la planta "
                   f"civil varía {str(var_civil).replace('.', ',')}% "
                   f"(a {fecha_fuerzas})")
                + ("" if var_empresas is None or var_total is None else
                   f" · empresas del Estado varían "
                   f"{str(var_empresas).replace('.', ',')}% aparte; el universo "
                   f"completo varía {str(var_total).replace('.', ',')}%")),
        }
    except Exception as e:
        _warn("reduccion_estado", e)
        return None


def _var_real_vs_mismo_mes_2023(nominal: dict, ipc: dict) -> tuple:
    """Variación % REAL del último mes disponible vs el MISMO MES de 2023
    (aísla inflación y estacionalidad —aguinaldos— a la vez). Devuelve
    (var_pct, ym_ultimo, ym_base)."""
    comunes = sorted(set(nominal) & set(ipc))
    if not comunes:
        raise ValueError("sin meses comunes entre la serie nominal y el IPC")
    ym = comunes[-1]
    base_ym = f"2023-{ym[5:7]}"
    if base_ym not in nominal or base_ym not in ipc:
        raise ValueError(f"mes base {base_ym} ausente (serie o IPC)")
    real_t = nominal[ym] / ipc[ym]
    real_b = nominal[base_ym] / ipc[base_ym]
    return round((real_t / real_b - 1.0) * 100.0, 2), ym, base_ym


BASE_2023 = tuple(f"2023-{m:02d}" for m in range(1, 13))
_MES_NOMBRE = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
               "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _mes_largo(ym: str) -> str:
    return f"{_MES_NOMBRE[int(ym[5:7]) - 1]} de {ym[:4]}"


def _meses_previos(ym: str, n: int) -> list:
    """Los `n` meses que terminan en `ym`, ascendentes."""
    a, m = int(ym[:4]), int(ym[5:7])
    out = []
    for _ in range(n):
        out.append(f"{a:04d}-{m:02d}")
        a, m = (a - 1, 12) if m == 1 else (a, m - 1)
    return out[::-1]


GASTO_LIMITE_OBS = 500   # ~40 años mensuales: la base de 2023 siempre entra


def _var_real_12m_vs_2023(nominal: dict, ipc: dict, ym: str = None) -> tuple:
    """ADR-0414: variación % REAL del promedio de los 12 meses que terminan en
    `ym` (por defecto, el último común) contra el promedio de los 12 meses de
    2023 (enero a diciembre). Los dos lados traen los dos medios aguinaldos
    (junio y diciembre) en doce meses: la proporción es la misma y el
    aguinaldo se cancela. Exige los 24 meses (ventana y base) completos, sin
    rellenar nada.
    Devuelve (var_pct, ym_ultimo, ym_primero)."""
    comunes = sorted(set(nominal) & set(ipc))
    if not comunes:
        raise ValueError("sin meses comunes entre la serie nominal y el IPC")
    ym = ym or comunes[-1]
    ventana = _meses_previos(ym, 12)
    faltan = [m for m in ventana + list(BASE_2023) if m not in nominal or m not in ipc]
    if faltan:
        raise ValueError(f"faltan meses para la comparación: {faltan}")
    real = lambda m: nominal[m] / ipc[m]
    hoy = sum(real(m) for m in ventana) / 12
    base = sum(real(m) for m in BASE_2023) / 12
    return round((hoy / base - 1.0) * 100.0, 2), ym, ventana[0]


def fetch_masa_salarial() -> dict | None:
    """
    Masa salarial del Sector Público Nacional (AIF base caja: remuneraciones),
    variación REAL vs el mismo mes de 2023 (deflactada por IPC; comparar el
    mismo mes evita el sesgo del aguinaldo). Filtra el efecto de la inflación
    sobre plantas nominales: complementa a la dotación con el costo real.
    """
    try:
        nominal = _indec_nivel_mensual(REMUNERACIONES_ID, limit=48)
        ipc     = _indec_nivel_mensual(IPC_ID, limit=48)
        var_pct, ym, base_ym = _var_real_vs_mismo_mes_2023(nominal, ipc)
        infl = ipc[ym] / ipc[base_ym]
        return {
            "valor":          var_pct,
            "unidad":         f"% de variación real frente a {base_ym} (remuneraciones del sector público nacional)",
            "fuente":         "Secretaría de Hacienda, Administración de la Información Financiera (datos.gob.ar) + índice de precios al consumidor del Instituto Nacional de Estadística y Censos",
            "fecha_dato":     f"{ym}-01",
            "desactualizado": False,
            "detalle_txt":    (f"$ {nominal[ym]/1e6:,.2f} billones, base caja ({ym}) frente a "
                               f"$ {nominal[base_ym]/1e6:,.2f} billones ({base_ym}) · inflación del "
                               f"período ×{infl:,.1f}").replace(",", "@").replace(".", ",").replace("@", "."),
        }
    except Exception as e:
        _warn("masa_salarial", e)
        return None


def fetch_gasto_funcionamiento() -> dict | None:
    """
    Gasto de funcionamiento del Estado nacional (IMIG: salarios + otros gastos
    de funcionamiento), variación REAL del promedio de los últimos 12 meses
    contra el promedio de los 12 meses de 2023 (ADR-0414; antes, el último mes
    contra el mismo mes de 2023). Mide la
    magnitud fiscal del aparato administrativo aislada de la inflación —
    distingue achicamiento real de licuación nominal.

    NO excluye personal de FFAA/seguridad (CIGOB, ago-2026, pidió evaluarlo).
    Investigado a fondo y RECHAZADO, no sólo "no investigado" (ADR-0187,
    2026-08-09): FUNC_SALARIOS_ID/FUNC_OTROS_ID vienen del IMIG (datos.gob.ar,
    catálogo "sspm", dataset 452), agregado del Sector Público Nacional No
    Financiero sin columna de jurisdicción — no se puede filtrar por
    FFAA/seguridad DENTRO de esta fuente.

    La alternativa evaluada (SIDIF de Presupuesto Abierto, la misma API de
    fetch_asistencia_directa(), con jurisdiccion_id: Defensa=45, Seguridad=41)
    reprodujo el 44% de Defensa+Seguridad sobre el gasto en personal —no es
    artefacto de consulta, se verificó sin duplicación entre agrupamientos y
    descartando pensiones (dominan las fuerzas activas, no los institutos de
    retiro)— pero el universo NO reconcilia con el IMIG: SIDIF (incisos 1+2+3,
    sin excluir nada) capta sólo ~80% del total IMIG en 2024 y 2025 por igual,
    y la serie mensual de variación real que SIDIF produciría correlaciona
    apenas r=0,42 con la que hoy publica este indicador (diferencia media 5,5
    pp, máxima 16,4 pp, ene-2025 a jun-2026). Migrar de fuente sin resolver esa
    discrepancia mezclaría el efecto de excluir FFAA/seguridad (~6 pp, medido
    aparte) con el ruido de cambiar de fuente (~5,5 pp) en un número que nadie
    podría después desenredar. Ver ADR-0187 para las cifras completas y las
    condiciones bajo las que esto se puede reabrir.
    """
    try:
        # la base es fija (2023): se pide la serie larga para que el límite de
        # observaciones recientes nunca la deje afuera (hallazgo de Codex)
        salarios = _indec_nivel_mensual(FUNC_SALARIOS_ID, limit=GASTO_LIMITE_OBS)
        otros    = _indec_nivel_mensual(FUNC_OTROS_ID, limit=GASTO_LIMITE_OBS)
        ipc      = _indec_nivel_mensual(IPC_ID, limit=GASTO_LIMITE_OBS)
        comunes  = set(salarios) & set(otros)
        total    = {ym: salarios[ym] + otros[ym] for ym in comunes}
        var_pct, ym, desde = _var_real_12m_vs_2023(total, ipc)
        return {
            "valor":          var_pct,
            "unidad":         "% de variación real: promedio de los últimos 12 meses frente al promedio de 2023",
            "fuente":         "Secretaría de Hacienda — informe mensual de ingresos y gastos del sector público nacional (planilla de Economía, historia vía datos.gob.ar) + índice de precios al consumidor del Instituto Nacional de Estadística y Censos",
            "fecha_dato":     f"{ym}-01",
            "desactualizado": False,
            "detalle_txt":    (f"Promedio mensual de {_mes_largo(desde)} a {_mes_largo(ym)} contra el "
                               "de enero a diciembre de 2023, descontada la inflación"),
        }
    except Exception as e:
        _warn("gasto_funcionamiento", e)
        return None


def _reestructuracion_normas_clasificadas() -> dict:
    """Registro CURADO caso por caso (ADR-0188): {id InfoLeg: {estado, motivo,
    detalle, ...}}. El colector solo LEE este archivo — nunca lo escribe.
    Clasificar una norma ("¿es un cierre vigente de un organismo público?") es
    juicio del analista, el mismo criterio con el que privatizaciones.json y
    privatizaciones_fechas.json tampoco los toca el colector."""
    try:
        return json.loads(REESTRUCTURACION_NORMAS_PATH.read_text(
            encoding="utf-8-sig")).get("normas", {})
    except (OSError, json.JSONDecodeError):
        return {}


def serie_reestructuracion_vigentes() -> list:
    """Serie mensual del conteo ACUMULADO de cierres VIGENTES al fin de cada
    mes, desde dic-2023. [[YYYY-MM-01, count]].

    Vive acá, y no en descargar_series, porque el filtro del registro curado
    tiene que ser UNO SOLO. Cuando el numerador de la card pasó a contar los
    11 cierres vigentes (ADR-0188) pero la serie siguió contando las 18
    menciones crudas de InfoLeg, el gate G3 —que compara la card contra el
    último punto de la serie— marcó 24,4 % contra 40,0 %. Dos caminos de
    código contando la misma cosa divergen apenas uno cambia.

    Mismo criterio que la card, incluido el de las normas sin clasificar: no
    cuentan hasta que alguien las revise.
    """
    clasificadas = _reestructuracion_normas_clasificadas()
    hoy = date.today()
    session = requests.Session()
    anio, mes = 2023, 12
    vistas, acumulado, out = set(), 0, []
    while (anio, mes) <= (hoy.year, hoy.month):
        for norma_id, _titulo in _infoleg_buscar_mes("disolucion", anio, mes,
                                                     session=session):
            if norma_id in vistas:
                continue
            vistas.add(norma_id)
            if (clasificadas.get(norma_id) or {}).get("estado") == "vigente":
                acumulado += 1
        out.append([f"{anio}-{mes:02d}-01", acumulado])
        mes += 1
        if mes == 13:
            mes, anio = 1, anio + 1
    return out


def fetch_reestructuracion_organismos() -> dict | None:
    """
    Avance de la disolución o cierre de organismos del aparato estatal — NO
    fusión, transformación ni centralización (ADR-0185: CIGOB pidió precisar
    que se mide solo esto, "lo demás es difuso y no puede registrarse caso por
    caso"). DNU 70/23 no aparece en búsqueda de texto libre (no indexado); los
    documentos capturados son actos POSTERIORES al megadecreto.

    ADR-0188: la búsqueda de texto ("disolucion") por sí sola CONTAMINA el
    conteo — de los primeros 18 hallazgos, 3 no hablaban de un organismo
    público (coincidencia léxica: derecho societario privado, una obra social
    sindical, un producto de limpieza) y 4 eran actos de los Decretos
    461/2025 y 462/2025, rechazados por el Congreso y abrogados — esos
    organismos siguen existiendo. Por eso InfoLeg queda solo como
    DESCUBRIMIENTO (mismo patrón mes a mes que desregulacion_normativa y
    privatizaciones/novedades, `_infoleg_buscar_mes`): cada norma que
    encuentra se contrasta contra el registro curado de
    REESTRUCTURACION_NORMAS_PATH, caso por caso:
      - "vigente"  → cuenta.
      - "excluido" → no cuenta; el registro trae motivo + detalle, auditable.
      - ausente    → todavía nadie la clasificó: NO cuenta (más seguro que
        sumarla sin revisar, que es exactamente el defecto que este ADR
        corrige) y la corrida lo avisa en vez de sumarla o descartarla en
        silencio (mismo principio que "el detector avisa, no clasifica" de
        detectar_novedades_privatizaciones, ADR-0129).
    """
    try:
        clasificadas = _reestructuracion_normas_clasificadas()
        hoy = date.today()
        anio, mes = 2023, 12
        session = requests.Session()
        vigentes, excluidas, sin_clasificar, vistas = [], [], [], set()
        while (anio, mes) <= (hoy.year, hoy.month):
            for norma_id, titulo in _infoleg_buscar_mes("disolucion", anio, mes, session=session):
                if norma_id in vistas:
                    continue
                vistas.add(norma_id)
                entrada = clasificadas.get(norma_id)
                if entrada is None:
                    sin_clasificar.append({"id": norma_id, "titulo": titulo,
                                            "periodo": f"{anio}-{mes:02d}"})
                elif entrada.get("estado") == "vigente":
                    vigentes.append(norma_id)
                else:
                    excluidas.append({"id": norma_id, "titulo": titulo, **entrada})
            mes += 1
            if mes == 13:
                mes = 1
                anio += 1

        if sin_clasificar:
            print(f"[WARN] gestion.reestructuracion_organismos: "
                  f"{len(sin_clasificar)} norma(s) de InfoLeg sin clasificar en "
                  f"{REESTRUCTURACION_NORMAS_PATH.name}, no cuentan hasta revisión "
                  "caso por caso: " +
                  "; ".join(f"{n['id']} ({n['titulo']})" for n in sin_clasificar))

        count = len(vigentes)
        avance = round(min(100.0, count * 100.0 / ORGANISMOS_PLAN_TOTAL), 1)
        return {
            "valor":          avance,
            "unidad":         "% de avance (proxy InfoLeg, caso por caso)",
            "fuente":         "InfoLeg — Ministerio de Justicia (base de normas nacionales)",
            "fecha_dato":     hoy.isoformat(),
            "desactualizado": False,
            "conteo_normas":  count,
            # ADR-0188: exclusiones auditables (motivo + detalle, ver el
            # registro curado) y avisos de hallazgos nuevos sin clasificar.
            "excluidas":      excluidas,
            "sin_clasificar": sin_clasificar,
            "detalle_txt": (
                f"{count} actos de disolución o cierre de organismos desde diciembre de 2023 "
                f"({ORGANISMOS_PLAN_TOTAL} = plan completo)"
                + (f" · {len(excluidas)} excluidos por falso positivo o por revertidos "
                   "por el Congreso" if excluidas else "")
                + (f" · {len(sin_clasificar)} sin clasificar todavía, no cuentan"
                   if sin_clasificar else "")),
        }
    except Exception as e:
        _warn("reestructuracion_organismos", e)
        return None


# ── D3: Reforma laboral ───────────────────────────────────────────────────────

CNV_FCI_URL = "https://www.cnv.gov.ar/SitioWeb/FondosComunesInversion/GetFCIPorTipo"
SRT_JUICIOS_URL = "https://www.srt.gob.ar/estadisticas/litigiosidad/series/Juicios%20-%20Total%20Sistema.xlsx"

# Escala del componente de adopción financiera del Fondo de Cese/FAL: la RG
# CNV 1071/2025 (art. 2) obliga a incluir "Cese Laboral" en la denominación
# de los PICs del régimen Ley Bases; la Ley 27.802 renombró el instrumento a
# "Fondo de Asistencia Laboral" — el detector busca ambas denominaciones.
# 10 fondos/fideicomisos registrados ≈ adopción financiera plena (provisional
# hasta que exista patrimonio consultable — ver ADR-0013).
FCI_CESE_PLENO = 10

# Cobertura del FAL vía BOLETÍN OFICIAL (ADR-0068, reemplaza la consulta por
# "fondo de cese laboral" desde dic-2023): esa frase era indistinguible del
# régimen de la CONSTRUCCIÓN (Ley 22.250, llamado así desde 1980) — 7-8
# menciones/año ANTES de la reforma vs 8,1/año después, señal neta nula; la
# serie que "crecía" era ruido de fondo acumulado. La Ley 27.802
# (Modernización Laboral, publicada mar-2026; Dto. 408/2026 reglamentó)
# renombró el instrumento a "Fondo de Asistencia Laboral" (FAL, Título II;
# entra en vigencia el 1-dic-2026 según el art. 27 del Dto. 408/2026, en la
# redacción del Dto. 1228/2026): se
# cuenta esa frase DESDE la publicación de la ley — el corte de fecha elimina
# el ruido pre-creación (verificado: 1 mención espuria en ene-2026 queda
# afuera). Hasta nov-2026 la cobertura mide andamiaje normativo; la adopción
# financiera (CNV) está diferida por norma, por eso es 0.
# Pleno = 420 menciones acumuladas ≈ un año de negociación colectiva donde
# ~1 de cada 5 homologaciones incorpora el FAL (el MTEySS homologa ~2.000
# convenios y acuerdos/año, serie 2008-2022; las cláusulas de crisis
# llegaron al 42% anual en 2020-21 — techo empírico de difusión de una
# cláusula nueva). Provisional hasta que exista serie MTEySS de
# homologaciones con FAL.
BO_BUSQUEDA_URL = "https://www.boletinoficial.gob.ar/busquedaAvanzada/realizarBusqueda"
FAL_BO_TEXTO = "fondo de asistencia laboral"
FAL_BO_DESDE = "01/03/2026"           # publicación de la Ley 27.802
FAL_BO_MENCIONES_PLENO = 420


def _bo_conteo(texto: str, desde: str = "10/12/2023", hasta: str | None = None) -> int:
    """Conteo de normas de la Primera Sección del Boletín Oficial que
    contienen `texto` (todas las palabras, sin stemming) en el rango de
    fechas. Endpoint público sin sesión: POST con `params` JSON mínimo; el
    total viene en content.cantidad_result_seccion (por sección, rango
    completo — no por página)."""
    params = {
        "texto": texto,
        "fechaDesde": desde,
        "fechaHasta": hasta or date.today().strftime("%d/%m/%Y"),
        "todasLasPalabras": True,
        "seccion": [1],
        "tipoBusqueda": "Avanzada",
        "numeroPagina": 1,
    }
    r = requests.post(BO_BUSQUEDA_URL,
                      data={"params": json.dumps(params), "array_volver": "[]"},
                      headers=HTTP_HEADERS, timeout=60)
    r.raise_for_status()
    d = r.json()
    if d.get("error"):
        raise ValueError(f"BO búsqueda error={d.get('error')}: {d.get('mensajes')}")
    return int((d.get("content", {}).get("cantidad_result_seccion") or {}).get("1", 0))


def _cnv_registro_fci() -> list:
    """Registro completo de FCI de la CNV (POST JSON, sin auth). Verificado
    2026-07: 1.656 fondos."""
    r = requests.post(CNV_FCI_URL, json={}, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    fondos = r.json()
    if not isinstance(fondos, list) or not fondos:
        raise ValueError("registro CNV de FCI vacío o con formato inesperado")
    return fondos


def _cnv_fondos_fal(fondos: list) -> int:
    """Fondos registrados en CNV bajo la denominación del régimen de la Ley
    27.802: 'ASISTENCIA LABORAL'.

    ADR-0228: esta es la que PUNTÚA, y por eso NO incluye 'CESE'. El "fondo de
    cese laboral" es el régimen homónimo de la industria de la construcción
    (Ley 22.250, nombre desde la Ley 25.371) — la misma contaminación que
    ADR-0068 sacó de la consulta al Boletín Oficial y que quedó viva acá. Un
    fondo de la construcción que se registre mañana valdría treinta puntos del
    indicador sin tener nada que ver con el FAL. El conteo ancho sigue existiendo
    y viaja en la card como contexto.

    También cuenta la sigla FAL como palabra suelta: los fondos que anunciaron
    los bancos se llaman «Pionero FAL Liquidez», «Superfondo Reserva FAL», y la
    RG CNV 1167/2026 exige identificar el régimen en la denominación, no la
    frase «Asistencia Laboral». Sin esto, el día que existan no se verían."""
    return sum(1 for f in fondos if _ES_FONDO_FAL.search(str(f.get("Text", "")).upper()))


_ES_FONDO_FAL = re.compile(r"ASISTENCIA LABORAL|\bFAL\b")


def _cnv_fondos_cese(fondos: list) -> int:
    """Conteo ANCHO, de contexto: 'CESE' (RG 1071/2025, régimen Ley Bases) o
    'ASISTENCIA LABORAL' (FAL, Ley 27.802). Verificado 2026-07: 0 bajo
    cualquiera de las dos denominaciones; el cero es un dato duro, no un
    faltante."""
    return sum(1 for f in fondos
               if any(t in str(f.get("Text", "")).upper()
                      for t in ("CESE", "ASISTENCIA LABORAL")))


FAL_HITOS_PATH = PROJECT_DIR / "data" / "gestion" / "fal_hitos.json"

# ADR-0228: el indicador vuelve a medir si la reforma RIGE, no si se DICTÓ.
#
# ADR-0142 lo había reducido a contar los dos actos fundamentales —Ley 27.802 y
# Decreto 408/2026— con 50 puntos cada uno, por decisión editorial y a propuesta
# de la revisión externa del cinturón, que sostenía que sancionar y reglamentar
# "agota el cumplimiento de la promesa del Gobierno" hasta la vigencia. El costo
# estaba declarado y era grave: los dos actos ya habían ocurrido, no se deshacen,
# y el indicador quedaba clavado en 100 para siempre — contra ADR-0042.
#
# Lo que cambió no es el criterio editorial sino la evidencia. Tres terceros
# independientes dicen que en política laboral argentina "dictada" y "rige" son
# estados distintos, y que la diferencia es justo lo que este indicador borraba:
#
#   · Base de desregulaciones de Chequeado y elDiarioAR (FOPEA, dic-2025): de
#     las 160 normas analizadas, las 12 del sector Trabajo y Seguridad Social
#     están calificadas de impacto NULO, las 12 — es el capítulo laboral del
#     DNU 70/2023, frenado en sede judicial. Ningún otro sector se acerca.
#   · Heritage, subíndice Labor Freedom de Argentina: 53,5 (Índice 2024, datos
#     pre-gestión) → 55,2 (2025) → 53,5 (2026). Variación neta cero en tres
#     ediciones.
#   · La propia Ley 27.802: suspendida con efecto general entre el 30-mar y el
#     23-abr-2026 por la cautelar de "CGTRA c/ Estado Nacional", que alcanzaba
#     expresamente a los artículos del FAL. La acción de fondo sigue abierta.
#
# El indicador viejo publicaba 100 durante los 24 días en que la ley que crea el
# Fondo estaba judicialmente suspendida, y su serie era monótona por diseño: no
# tenía forma de bajar. Ahora puntúa en tres etapas —construcción normativa
# VIGENTE, régimen en vigencia y adopción efectiva— y cada una es un hecho
# fechado y verificable.
FAL_ACTOS_FUNDAMENTALES = (
    ("Ley 27.802", "Congreso de la Nación — Ley de Modernización Laboral que instaura el FAL"),
    ("Decreto 408/2026", "Poder Ejecutivo Nacional — reglamentación del Título II (FAL)"),
)

# Pesos de las tres etapas (ADR-0228). Son una convención declarada, igual que
# el 40/20/40 de ADR-0098 y el 100/0/0 de ADR-0142:
#   0,50 construcción  los dos actos siguen siendo la mayor parte del indicador
#                      —el editor tiene razón en que son el grueso de lo que el
#                      Gobierno podía hacer— pero ya no son TODO, porque un acto
#                      que no rige no es la promesa cumplida.
#   0,20 vigencia      mismo peso que le dio ADR-0098. Es un hecho fechado y es
#                      un hecho de gestión: el propio decreto reglamentario
#                      difirió el arranque cinco meses, del 1-jun al 1-nov-2026, y el
#                      1228/2026 lo volvió a correr, al 1-dic-2026.
#   0,30 adopción      menos que el 0,40 de ADR-0098, porque aquella etapa se
#                      apoyaba en un pleno provisorio (420 menciones del BO,
#                      ADR-0068) y ésta se apoya en un hecho duro y binario.
#
# ADR-0370 (2026-10-26): propuesta de Marcos, decidida por Juan. La
# construcción pasa a CINCO hitos de 18 % cada uno —los dos actos
# fundamentales (que siguen contando sólo si no están suspendidos), la RG CNV
# 1167/2026, la RG ARCA 5907/2026 y la oferta de los bancos— y suman 90 %. El
# 10 % restante es la adopción: el primer FAL inscripto en la CNV, que sólo
# puede ocurrir desde el 1-dic-2026. La entrada en vigencia deja de pesar por
# sí misma (se sigue informando): la adopción ya la presupone.
FAL_HITOS_OPERATIVOS = (
    ("Resolución General 1167/2026", "Comisión Nacional de Valores — reglamenta los productos de inversión colectiva del FAL"),
    ("Resolución General 5907/2026", "Agencia de Recaudación y Control Aduanero — recaudación y derivación de los aportes"),
    ("Oferta bancaria", "Bancos que ofrecen el producto a las empresas"),
)
FAL_PESO_HITO = 0.18
FAL_PESO_CONSTRUCCION = FAL_PESO_HITO * (len(FAL_ACTOS_FUNDAMENTALES) + len(FAL_HITOS_OPERATIVOS))
FAL_PESO_VIGENCIA = 0.0
FAL_PESO_ADOPCION = 0.10


def _fal_suspendido(hitos: dict, norma: str, en_fecha: str) -> dict | None:
    """La suspensión judicial con efecto general vigente sobre `norma` en
    `en_fecha`, o None. `hasta` en null = sigue suspendida."""
    for s in ((hitos.get("judicial") or {}).get("suspensiones") or []):
        if s.get("norma") != norma:
            continue
        desde, hasta = s.get("desde"), s.get("hasta")
        if desde and desde <= en_fecha and (not hasta or en_fecha < hasta):
            return s
    return None


def fal_estado_actos(hitos: dict, en_fecha: str) -> list:
    """Estado de cada acto fundamental a una fecha: dictado, suspendido, vigente.

    Un acto CUENTA sólo si está dictado y no suspendido. Es toda la corrección
    de ADR-0228 y vive acá para que la card y la serie usen la misma regla — la
    forma en que ADR-0098 y ADR-0142 se desincronizaron dos veces."""
    por_norma = {h.get("norma"): h for h in (hitos.get("construccion") or [])}
    out = []
    for norma, descripcion in FAL_ACTOS_FUNDAMENTALES:
        fecha_acto = (por_norma.get(norma) or {}).get("fecha")
        dictado = bool(fecha_acto and fecha_acto <= en_fecha)
        susp = _fal_suspendido(hitos, norma, en_fecha) if dictado else None
        out.append({
            "norma": norma,
            "descripcion": descripcion,
            "fecha": fecha_acto,
            "dictado": dictado,
            "suspendido": bool(susp),
            "suspension": ({"desde": susp["desde"], "hasta": susp.get("hasta"),
                            "organo": susp.get("organo"),
                            "alcance": susp.get("alcance")} if susp else None),
            "vigente": dictado and not susp,
        })
    return out


def fal_estado_operativos(hitos: dict, en_fecha: str) -> list:
    """Los tres hitos operativos de ADR-0370: cuentan si están fechados en el
    registro y la fecha ya pasó. No llevan control judicial propio: dependen
    de la ley y del decreto, que sí lo tienen."""
    por_norma = {h.get("norma"): h for h in (hitos.get("construccion") or [])}
    out = []
    for norma, descripcion in FAL_HITOS_OPERATIVOS:
        fecha = (por_norma.get(norma) or {}).get("fecha")
        out.append({"norma": norma, "descripcion": descripcion, "fecha": fecha,
                    "dictado": bool(fecha and fecha <= en_fecha)})
    return out


def fal_indice(hitos: dict, en_fecha: str, fondos_fal: int) -> tuple:
    """Índice 0-100 del FAL a una fecha, y sus tres etapas.

    construcción = actos fundamentales VIGENTES / 2
    vigencia     = 1 si el régimen ya rige y ningún acto está suspendido
    adopción     = 1 si existe al menos un FAL registrado en la CNV

    Devuelve (indice, actos, etapas)."""
    actos = fal_estado_actos(hitos, en_fecha)
    operativos = fal_estado_operativos(hitos, en_fecha)
    n_hitos = len(actos) + len(operativos)
    cumplidos = (sum(1 for a in actos if a["vigente"])
                 + sum(1 for o in operativos if o["dictado"]))
    construccion = cumplidos / n_hitos
    fundamentales = all(a["vigente"] for a in actos)
    fecha_vigencia = (hitos.get("vigencia") or {}).get("fecha", "9999-12-31")
    vigencia = 1.0 if (en_fecha >= fecha_vigencia and fundamentales) else 0.0
    # La adopción presupone el régimen vigente: antes del 1-dic-2026 un fondo
    # inscripto no puede operar (Codex, 26-oct; la serie ya lo forzaba a cero).
    adopcion = 1.0 if (fondos_fal > 0 and en_fecha >= fecha_vigencia) else 0.0
    indice = round(100.0 * (FAL_PESO_CONSTRUCCION * construccion
                            + FAL_PESO_VIGENCIA * vigencia
                            + FAL_PESO_ADOPCION * adopcion), 1)
    return indice, actos, {"construccion": construccion,
                           "hitos_cumplidos": cumplidos,
                           "hitos_totales": n_hitos,
                           "operativos": operativos,
                           "vigencia": vigencia,
                           "adopcion": adopcion,
                           "fecha_vigencia": fecha_vigencia}


def fetch_fal_modernizacion_laboral() -> dict | None:
    """
    Avance del Fondo de Asistencia Laboral (Ley 27.802) medido por lo que RIGE,
    no por lo que se dictó (ADR-0228):

        0,50 · construcción normativa vigente  (Ley 27.802 · Decreto 408/2026,
                                                cada uno vale la mitad, y sólo
                                                mientras no estén suspendidos)
        0,20 · régimen en vigencia             (1-dic-2026, art. 27 del decreto, Dto. 1228/2026)
        0,30 · adopción efectiva               (≥1 FAL registrado en la CNV)

    QUÉ CAMBIÓ Y POR QUÉ. Reemplaza al conteo de actos de ADR-0142, que valía
    100 y puntuaba 100 porque los dos actos ya habían ocurrido y no podían
    deshacerse. Esa versión no tenía forma de representar el hecho central del
    período que decía medir: **la ley que crea el Fondo estuvo suspendida con
    efecto general entre el 30-mar y el 23-abr-2026** y su
    inconstitucionalidad todavía se discute. Publicaba cien mientras un juez la
    tenía frenada.

    Es el mismo error de categoría de ADR-0218 —un indicador que no mide lo que
    su nombre dice— en su versión más cara: «modernización laboral» puntuando el
    máximo porque se firmaron dos papeles.

    Todo lo que se relevaba como contexto se sigue relevando: menciones del FAL
    en el Boletín Oficial y el conteo ancho de fondos de cese en la CNV. Lo que
    entró al puntaje es el conteo ESTRECHO —sólo «asistencia laboral»—, porque
    un fondo de la industria de la construcción no es adopción del FAL.
    """
    try:
        hitos = json.loads(FAL_HITOS_PATH.read_text(encoding="utf-8-sig"))
        hoy_iso = date.today().isoformat()
        revisiones = {
            k: date.fromisoformat(hitos['_meta'][k]).isoformat()
            for k in ('revision_normativa_en', 'revision_judicial_en')
        }
        if any(f > hoy_iso for f in revisiones.values()):
            raise ValueError('FAL: fecha de revisión futura')

        fondos = _cnv_registro_fci()
        n_fal, n_cese = _cnv_fondos_fal(fondos), _cnv_fondos_cese(fondos)

        indice, actos, etapas = fal_indice(hitos, hoy_iso, n_fal)
        vigentes = [a for a in actos if a["vigente"]]
        suspendidos = [a for a in actos if a["suspendido"]]

        # ── Contexto: se releva pero NO puntúa ──────────────────────────────
        menciones = None
        cobertura_txt = ""
        try:
            menciones = _bo_conteo(FAL_BO_TEXTO, desde=FAL_BO_DESDE)
            cobertura_txt = f"{menciones} menciones del Fondo de Asistencia Laboral en el Boletín Oficial desde marzo de 2026"
        except Exception as e:
            _warn("fal cobertura BO (contexto, no puntúa)", e)

        fondo = ((hitos.get("judicial") or {}).get("_meta") or {}).get("causa_de_fondo") or {}
        litigio_abierto = (fondo.get("estado") == "en trámite")

        return {
            "valor":          indice,
            "unidad":         "Índice 0–100 (FAL: cinco hitos de construcción y adopción)",
            "fuente":         "InfoLeg y Boletín Oficial — Ley 27.802, Decreto 408/2026, RG CNV 1167/2026 y RG ARCA 5907/2026 · oferta de los bancos · estado judicial de la Ley 27.802 · CNV (registro de FCI)",
            "fecha_dato":     hoy_iso,
            "referencia_temporal": "evaluación con registros de distintas fechas",
            "evaluado_en": hoy_iso,
            "consulta_cnv_en": hoy_iso,
            **revisiones,
            "desactualizado": False,
            "actos":          actos,
            "actos_vigentes": len(vigentes),
            "actos_totales":  len(actos),
            "etapas":         etapas,
            "componentes":    {
                "ley_27802": 100.0 if actos[0]["vigente"] else 0.0,
                "decreto_408_2026": 100.0 if actos[1]["vigente"] else 0.0,
                "rg_cnv_1167": 100.0 if etapas["operativos"][0]["dictado"] else 0.0,
                "rg_arca_5907": 100.0 if etapas["operativos"][1]["dictado"] else 0.0,
                "oferta_bancaria": 100.0 if etapas["operativos"][2]["dictado"] else 0.0,
                "adopcion": 100.0 * etapas["adopcion"],
            },
            "fal_cnv_registrados":  n_fal,
            "vigencia_desde":       etapas["fecha_vigencia"],
            "regimen_vigente":      bool(etapas["vigencia"]),
            "litigio_de_fondo_abierto": litigio_abierto,
            "causa_de_fondo":       fondo.get("caratula"),
            # contexto, no puntúa
            "fci_cese_registrados": n_cese,
            "menciones_bo":         menciones,
            "detalle_txt": (
                f"Evaluación al {hoy_iso}; consulta CNV de esa fecha. "
                f"Revisión normativa del {revisiones['revision_normativa_en']} y "
                f"judicial del {revisiones['revision_judicial_en']}; "
                "la descarga CNV no actualiza esas revisiones. "
                f"Según el registro curado: {len(vigentes)} de {len(actos)} actos fundamentales vigentes"
                + (" (" + " · ".join(f"{a['norma']} {a['fecha']}" for a in vigentes) + ")"
                   if vigentes else "")
                + ("".join(f" · {a['norma']} SUSPENDIDA por "
                           f"{(a['suspension'] or {}).get('organo', 'la Justicia')} "
                           f"desde {(a['suspension'] or {}).get('desde')}"
                           for a in suspendidos))
                + f" · {etapas['hitos_cumplidos']} de {etapas['hitos_totales']} hitos de construcción"
                + "".join(f" · {o['norma']} {o['fecha']}" for o in etapas["operativos"] if o["dictado"])
                + (" · régimen VIGENTE" if etapas["vigencia"] else
                   f" · el régimen entra en vigencia el {etapas['fecha_vigencia']}")
                + f" · {n_fal} fondos de asistencia laboral registrados en CNV"
                + (" · la inconstitucionalidad de la ley todavía se discute en "
                   f"«{fondo.get('caratula')}»" if litigio_abierto else "")
                + f" · contexto: {n_cese} fondos de cese en CNV"
                + (f" · {cobertura_txt}" if cobertura_txt else "")),
        }
    except Exception as e:
        _warn("fal_modernizacion_laboral", e)
        return None


def _juicios_variacion_24m(serie: dict, mes: str) -> tuple:
    """Variación y sumas de dos años móviles completos, sin comprimir huecos."""
    import math
    meses = [mes]
    for _ in range(23):
        meses.append(_mes_previo_ym(meses[-1]))
    valores = [serie.get(m) for m in meses]
    if any(not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
           for v in valores):
        raise ValueError('SRT: se requieren 24 meses consecutivos con valores válidos')
    actual, anterior = sum(valores[:12]), sum(valores[12:])
    if anterior == 0:
        raise ValueError('SRT: período base sin juicios')
    return round((actual / anterior - 1) * 100, 1), actual, anterior


def fetch_litigiosidad_laboral() -> dict | None:
    """
    Variación % de los juicios laborales del sistema de riesgos del trabajo
    (SRT), acumulado 12 meses vs los 12 previos. SUSPENDIDO desde ADR-0385: se
    sigue calculando pero no puntúa ni se publica; lo reemplaza
    `siniestralidad_laboral`, que mide los accidentes y enfermedades que
    registra el sistema y no los juicios que generan.
    """
    try:
        import openpyxl
        content = _http_get_resiliente(SRT_JUICIOS_URL)
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        hoja = next(s for s in wb.sheetnames if "TOTAL" in s.upper())
        filas = list(wb[hoja].iter_rows(values_only=True))

        meses_es = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
                    "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}
        header = next(f for f in filas
                      if sum(1 for c in f if isinstance(c, str) and re.match(r"^[A-Za-z]{3}-\d{4}$", c.strip())) > 20)
        fila_total = next(f for f in filas
                          if isinstance(f[0], str) and f[0].lower().startswith("total de juicios"))

        serie = {}
        for h, v in zip(header, fila_total):
            if isinstance(h, str) and re.match(r"^[A-Za-z]{3}-\d{4}$", h.strip()):
                mes, anio = h.strip().split("-")
                try:
                    serie[f"{anio}-{meses_es[mes.lower()]:02d}"] = float(v)
                except (ValueError, TypeError, KeyError):
                    continue
        yms = sorted(serie)
        if len(yms) < 24:
            raise ValueError("serie SRT demasiado corta para 12m vs 12m")
        var, ult12, prev12 = _juicios_variacion_24m(serie, yms[-1])
        return {
            "valor":          var,
            "unidad":         "% variación de juicios del sistema de riesgos del trabajo (12 meses frente a los 12 meses previos)",
            "fuente":         "Superintendencia de Riesgos del Trabajo (SRT) — Serie histórica de litigiosidad",
            "fecha_dato":     f"{yms[-1]}-01",
            "desactualizado": False,
            "juicios_12m":    round(ult12),
            "detalle_txt":    f"{round(ult12):,} juicios en 12 meses (hasta {yms[-1]}) frente a {round(prev12):,} previos".replace(",", "."),
        }
    except Exception as e:
        _warn("litigiosidad_laboral", e)
        return None


# ADR-0385: siniestralidad laboral registrada en el sistema de riesgos del
# trabajo. Reemplaza a `litigiosidad_laboral` (juicios del sistema) con el mismo
# 25 % de Reforma laboral: Marcos pidió medir la siniestralidad, no los juicios.
#
# Dos publicaciones de la SRT, con una cuenta común:
#   · Informe provisorio de accidentabilidad laboral (PDF, trimestral, ACUMULADO
#     del año): sale unos tres meses después del cierre y se publica SIEMPRE en
#     la misma URL, que se sobrescribe. Por eso cada corrida guarda en el store
#     la edición que lee, con los tres años de su Cuadro 1: la fuente no
#     conserva su propia historia.
#   · Serie histórica de indicadores de AT y EP (Excel, Revisión 4): un punto
#     por año, con el índice de incidencia ya calculado por la SRT.
# El indicador es la variación % del índice de incidencia (casos de AT y EP con
# días de baja o secuelas, sin in itinere, por mil personas cubiertas, total del
# sistema) del período acumulado contra el MISMO período del año anterior.
SRT_PROVISORIO_URL = ("https://www.srt.gob.ar/estadisticas/datos-provisorios/"
                      "Informe%20provisorio%20de%20accidentabilidad%20laboral.pdf")
SRT_SERIE_ATEP_URL = ("https://www.srt.gob.ar/estadisticas/series/acc/"
                      "Serie_historica-Indicadores_de_ATEP_UP-TCP-Rev4.xlsx")
SRT_SINIESTRALIDAD_PATH = PROJECT_DIR / "data" / "gestion" / "srt_siniestralidad.json"

_MESES_ES_NOMBRE = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
                    "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
                    "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_SRT_NUM = r"\d{1,3}(?:\.\d{3})*"
# Nueve cifras al final de la línea; algunas filas traen un trozo del rótulo
# antes («Casos mortales 253 6 259 …») y otras no.
_SRT_FILA_9 = re.compile(rf"(?<![\d.])((?:{_SRT_NUM}\s+){{8}}{_SRT_NUM})\s*$")
# Diferencia máxima, en puntos porcentuales, entre la variación que el propio
# informe imprime en su Cuadro 2 (redondeada a un decimal) y la que sale de los
# números del Cuadro 1.
_SRT_TOL_CUADRO2 = 0.15


def _srt_entero(txt: str) -> int:
    return int(txt.replace(".", ""))


def _srt_terna(fila: list, tol: int = 0) -> dict:
    """[unidades productivas, casas particulares, total] con la suma verificada.
    Los CASOS suman exacto; las PERSONAS CUBIERTAS son promedios redondeados
    cada uno por su lado y pueden diferir en 1 (enero-junio de 2024: 9.716.834 +
    532.197 = 10.249.031, el informe imprime 10.249.030), de ahí `tol`."""
    up, cp, total = fila
    if abs(up + cp - total) > tol:
        raise ValueError(f"SRT: unidades productivas ({up}) + casas particulares "
                         f"({cp}) no suman el total ({total})")
    return {"unidades": up, "casas": cp, "total": total}


def srt_parsear_provisorio(texto: str) -> dict:
    """Lee el Cuadro 1 del informe provisorio de la SRT (texto ya extraído).

    Falla EN VOZ ALTA (ValueError) si no encuentra el período, las filas, si
    unidades productivas + casas particulares no suman el total en alguna
    columna, o si la variación que el informe imprime en su Cuadro 2 no coincide
    con la que sale de los números: un PDF con otro diseño no puede producir un
    valor que parezca bueno. Devuelve
    {"anio", "hasta_mes", "periodo_txt", "elaboracion", "anios": {año: {...}}}.
    """
    lineas = [l.strip() for l in texto.splitlines()]
    plano = re.sub(r"\s+", " ", texto)

    # Período: «Enero a junio de 2024, 2025 y 2026» en el título del Cuadro 1.
    m = re.search(r"Cuadro 1\..{0,400}?Enero a ([a-záéíóú]+) de (\d{4}), (\d{4}) y (\d{4})",
                  plano, re.I)
    if not m:
        raise ValueError("SRT: no encuentro el período en el título del Cuadro 1")
    mes = _MESES_ES_NOMBRE.get(m.group(1).lower())
    anios = [int(m.group(i)) for i in (2, 3, 4)]
    if not mes or anios != [anios[0], anios[0] + 1, anios[0] + 2]:
        raise ValueError(f"SRT: período ilegible en el Cuadro 1 ({m.group(0)[-60:]})")

    # Filas numéricas del Cuadro 1: ocho filas de nueve cifras (3 años × UP/CP/total).
    ini = next((i for i, l in enumerate(lineas) if l.startswith("Cuadro 1.")), None)
    if ini is None:
        raise ValueError("SRT: no encuentro el Cuadro 1")
    fin = next((i for i, l in enumerate(lineas) if i > ini and l.startswith("Cuadro 2.")),
               len(lineas))
    filas = [[_srt_entero(t) for t in m9.group(1).split()]
             for m9 in (_SRT_FILA_9.search(l) for l in lineas[ini:fin]) if m9]
    if len(filas) < 5:
        raise ValueError(f"SRT: el Cuadro 1 trae {len(filas)} filas numéricas, esperaba 8")
    cubiertas, casos = filas[0], filas[4]
    # Los rótulos tienen que estar: protegen contra un reordenamiento de filas.
    bloque = " ".join(lineas[ini:fin])
    if "cubiertas" not in bloque or "itinere" not in bloque:
        raise ValueError("SRT: faltan los rótulos de las filas esperadas en el Cuadro 1")

    por_anio = {}
    for k, anio in enumerate(anios):
        por_anio[str(anio)] = {
            "cubiertos": _srt_terna(cubiertas[3 * k:3 * k + 3], tol=1),
            "casos": _srt_terna(casos[3 * k:3 * k + 3]),
        }
    # Las demás filas también tienen que cerrar (UP + CP = total).
    for j, fila in enumerate(filas):
        for k in range(3):
            _srt_terna(fila[3 * k:3 * k + 3], tol=1 if j == 0 else 0)
    if any(por_anio[str(a)]["cubiertos"]["total"] <= 0 or
           por_anio[str(a)]["casos"]["total"] <= 0 for a in anios):
        raise ValueError("SRT: cubiertos o casos no positivos")
    if not (casos[8] <= filas[2][8] <= filas[1][8]):
        raise ValueError("SRT: los casos AT/EP con baja deben ser parte de los casos con baja "
                         "y éstos de los notificados; la fila 5 no es la que busco")

    # Cuadro 2: el informe imprime las variaciones; deben coincidir con las propias.
    def _var_impresa(patron):
        for l in lineas[fin:]:
            if re.search(patron, l):
                pcts = re.findall(r"(-?\d+(?:,\d+)?)\s*%", l)
                if pcts:
                    return float(pcts[-1].replace(",", "."))
        return None

    imp_cub = _var_impresa(r"^Personas trabajadoras cubiertas")
    imp_cas = _var_impresa(r"^Casos AT y EP con d[ií]as de baja.*incapacitantes\s*\*")
    if imp_cub is None or imp_cas is None:
        raise ValueError("SRT: no encuentro en el Cuadro 2 las variaciones para cotejar")
    a, b = str(anios[2]), str(anios[1])
    prop_cub = (por_anio[a]["cubiertos"]["total"] / por_anio[b]["cubiertos"]["total"] - 1) * 100
    prop_cas = (por_anio[a]["casos"]["total"] / por_anio[b]["casos"]["total"] - 1) * 100
    if abs(prop_cub - imp_cub) > _SRT_TOL_CUADRO2 or abs(prop_cas - imp_cas) > _SRT_TOL_CUADRO2:
        raise ValueError(f"SRT: el Cuadro 2 imprime {imp_cub}% y {imp_cas}% y el Cuadro 1 "
                         f"da {prop_cub:.2f}% y {prop_cas:.2f}%")

    elab = re.search(r"Fecha de elaboraci[oó]n:\s*([a-záéíóú]+ de \d{4})", plano, re.I)
    nombre_mes = next(k for k, v in _MESES_ES_NOMBRE.items() if v == mes and k != "setiembre")
    return {
        "anio": anios[2],
        "hasta_mes": mes,
        "periodo_txt": f"enero a {nombre_mes} de {anios[2]}",
        "elaboracion": elab.group(1).lower() if elab else None,
        "anios": por_anio,
    }


def _srt_leer_provisorio() -> dict:
    """Baja el informe provisorio vigente y lo parsea (pdfplumber)."""
    import pdfplumber
    contenido = _http_get_resiliente(SRT_PROVISORIO_URL)
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        paginas = [(p.extract_text() or "") for p in pdf.pages[:8]]
    portada = paginas[0] if paginas else ""
    for i, pagina in enumerate(paginas):
        if "Cuadro 1." in pagina:
            # El Cuadro 2 puede caer en la página siguiente.
            texto = pagina if "Cuadro 2." in pagina else pagina + "\n" + "\n".join(paginas[i + 1:i + 2])
            edicion = srt_parsear_provisorio(texto + "\n" + portada)
            return edicion
    raise ValueError("SRT: el informe provisorio no tiene un Cuadro 1")


def srt_parsear_serie_xlsx(contenido: bytes) -> dict:
    """{año: {"casos", "incidencia_mil"}} del total del sistema (Rev. 4).

    Cuadro 2 = casos de AT y EP con días de baja o secuelas (sin in itinere);
    Cuadro 4 = índice de incidencia por mil cubiertos. Los títulos de las hojas
    se verifican: si la SRT reordena los cuadros, falla en vez de leer otra cosa."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True)

    def _total_sistema(hoja, exigidos):
        filas = list(wb[hoja].iter_rows(values_only=True))
        titulo = " ".join(str(c) for f in filas[:4] for c in f if isinstance(c, str))
        if not all(s.lower() in titulo.lower() for s in exigidos):
            raise ValueError(f"SRT: la hoja «{hoja}» ya no es {exigidos}")
        enc = next(f for f in filas if f[0] == "Sector económico")
        fila = next(f for f in filas if isinstance(f[0], str) and f[0].strip().lower() == "total sistema")
        out = {}
        for h, v in zip(enc[1:], fila[1:]):
            if isinstance(h, int) and isinstance(v, (int, float)) and v > 0:
                out[h] = float(v)
        return out

    casos = _total_sistema("Cuadro 2", ("con días con baja",))
    incid = _total_sistema("Cuadro 4", ("incidencia", "(por mil)"))
    anios = sorted(set(casos) & set(incid))
    if len(anios) < 2 or anios[-1] - anios[0] != len(anios) - 1:
        raise ValueError(f"SRT: serie anual incompleta ({anios})")
    out = {}
    for y in anios:
        cubiertos = casos[y] / incid[y] * 1000
        if not (5e6 <= cubiertos <= 15e6):    # el sistema ronda los 10 millones
            raise ValueError(f"SRT: {y} implica {cubiertos:,.0f} cubiertos; no es el total del sistema")
        out[str(y)] = {"casos": int(casos[y]), "incidencia_mil": incid[y]}
    return out


def srt_cargar_store() -> dict:
    try:
        return json.loads(SRT_SINIESTRALIDAD_PATH.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {"anuales": {}, "ediciones": {}}


def srt_guardar_store(store: dict) -> bool:
    """Escribe sólo si cambió (la corrida es idempotente). True si escribió."""
    nuevo = json.dumps(store, ensure_ascii=False, indent=2) + "\n"
    try:
        if SRT_SINIESTRALIDAD_PATH.read_text(encoding="utf-8-sig") == nuevo:
            return False
    except FileNotFoundError:
        pass
    SRT_SINIESTRALIDAD_PATH.write_text(nuevo, encoding="utf-8")
    return True


def srt_incorporar_edicion(store: dict, edicion: dict, leida: str | None = None) -> dict:
    """Suma la edición leída al store. Una edición idéntica a la guardada no
    cambia nada (ni siquiera la fecha de lectura): la clave es el período."""
    clave = f"{edicion['anio']}-{edicion['hasta_mes']:02d}"
    previa = store.setdefault("ediciones", {}).get(clave)
    nueva = {k: v for k, v in edicion.items()}
    if previa and {k: v for k, v in previa.items() if k != "leida"} == nueva:
        return store
    store["ediciones"][clave] = {**nueva, "leida": leida or date.today().isoformat()}
    store["ediciones"] = dict(sorted(store["ediciones"].items()))
    return store


def _srt_indice(terna_cubiertos: int, terna_casos: int) -> float:
    return terna_casos / terna_cubiertos * 1000


def siniestralidad_puntos(store: dict) -> list:
    """TODOS los puntos de la serie, de más viejo a más nuevo. Es la ÚNICA
    cuenta: la card toma el último y la serie los toma todos (ADR-0385).

    Anual: índice de incidencia del año contra el del año anterior, fechado en
    diciembre (Serie histórica Rev. 4). Acumulado: índice del período enero-mes
    contra el mismo período del año anterior (informe provisorio), fechado el
    primer día del último mes del período. Un acumulado a diciembre cede ante el
    anual definitivo del mismo año."""
    puntos = {}
    anuales = store.get("anuales", {})
    for y in sorted(int(k) for k in anuales):
        if str(y - 1) not in anuales:
            continue
        a, b = anuales[str(y)], anuales[str(y - 1)]
        var = (a["incidencia_mil"] / b["incidencia_mil"] - 1) * 100
        puntos[f"{y}-12-01"] = {
            "fecha": f"{y}-12-01", "tipo": "anual", "periodo_txt": f"año {y}",
            "valor": round(var, 1),
            "indice_actual": round(a["incidencia_mil"], 2),
            "indice_previo": round(b["incidencia_mil"], 2),
            "casos_actual": a["casos"], "casos_previo": b["casos"],
        }
    for ed in store.get("ediciones", {}).values():
        y, m = ed["anio"], ed["hasta_mes"]
        if m == 12 and str(y) in anuales and str(y - 1) in anuales:
            continue
        a, b = ed["anios"][str(y)], ed["anios"][str(y - 1)]
        ia = _srt_indice(a["cubiertos"]["total"], a["casos"]["total"])
        ib = _srt_indice(b["cubiertos"]["total"], b["casos"]["total"])
        fecha = f"{y}-{m:02d}-01"
        puntos[fecha] = {
            "fecha": fecha, "tipo": "acumulado", "periodo_txt": ed["periodo_txt"],
            "valor": round((ia / ib - 1) * 100, 1),
            "indice_actual": round(ia, 2), "indice_previo": round(ib, 2),
            "casos_actual": a["casos"]["total"], "casos_previo": b["casos"]["total"],
        }
    return [puntos[k] for k in sorted(puntos)]


def fetch_siniestralidad_laboral() -> dict | None:
    """ADR-0385. Variación % del índice de incidencia de AT y EP con días de
    baja o secuelas (sin in itinere, total del sistema, por mil cubiertos): el
    período acumulado del año contra el mismo período del año anterior. Menos es
    mejor. Mide lo que registra el sistema de riesgos del trabajo, no los
    juicios que genera (los medía `litigiosidad_laboral`)."""
    try:
        store = srt_cargar_store()
        srt_incorporar_edicion(store, _srt_leer_provisorio())
        try:                       # los anuales sólo cambian una vez por año
            anuales = srt_parsear_serie_xlsx(_http_get_resiliente(SRT_SERIE_ATEP_URL))
            store["anuales"] = {**store.get("anuales", {}), **anuales}
        except Exception as e:     # el store ya trae la serie: no frena el dato nuevo
            print(f"[WARN] {CINTURON}.siniestralidad_laboral: serie anual no actualizada ({e}).")
        srt_guardar_store(store)
        p = siniestralidad_puntos(store)[-1]
        coma = lambda n: f"{n:,}".replace(",", ".")
        return {
            "valor":          p["valor"],
            "unidad":         "% variación del índice de incidencia (mismo período, contra el año anterior)",
            "fuente":         "Superintendencia de Riesgos del Trabajo (SRT) — Informe provisorio de accidentabilidad laboral y Serie histórica de indicadores de accidentes de trabajo y enfermedades profesionales",
            "fecha_dato":     p["fecha"],
            "desactualizado": False,
            "indice_por_mil": p["indice_actual"],
            "detalle_txt":    (f"{p['periodo_txt'].capitalize()}: {coma(p['casos_actual'])} casos de AT y EP con baja "
                               f"({str(p['indice_actual']).replace('.', ',')} por mil cubiertos) contra "
                               f"{coma(p['casos_previo'])} ({str(p['indice_previo']).replace('.', ',')} por mil) "
                               "en el mismo período del año anterior"),
        }
    except Exception as e:
        _warn("siniestralidad_laboral", e)
        return None


# ADR-0365: juicios entrados en primera instancia de la Justicia Nacional del
# Trabajo (Capital). Es la cifra que citó la auditoría de CiGob (55.337 en 2024,
# 58.504 en 2025). La publica la Oficina de Estadísticas del Consejo de la
# Magistratura por semestre, en CSV, desde 2023; la API que usa su propio
# formulario no pide sesión.
PJN_API = "https://estadisticas.pjn.gov.ar/api/estadisticas"
PJN_JUR_TRABAJO = 23              # «Fuero del Trabajo» en el selector de la Oficina
PJN_DESDE = 2023                  # primer año con datos por semestre
_PJN_SEMESTRE = re.compile(r"Tr[aá]mite de expedientes\s+([12])\D+semestre", re.I)


def _pjn_opciones(step: str, **params) -> list:
    r = requests.get(f"{PJN_API}/options.php", params={"step": step, **params},
                     headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    d = r.json()
    if not d.get("ok"):
        raise ValueError(f"PJN options {step}: {d}")
    return d.get("items") or []


def _pjn_entrados_primera(csv_txt: str) -> int:
    """Total de expedientes entrados en primera instancia de un CSV «Resumen -
    Trámite de expedientes». La fila trae «Total Primera Instancia» y la columna
    «Entrados» se ubica por el encabezado, no por posición."""
    filas = list(csv.reader(io.StringIO(csv_txt), delimiter=";"))
    enc = next((f for f in filas if any(c.strip().lower() == "entrados" for c in f)), None)
    total = next((f for f in filas if f and f[0].strip().lower() == "total primera instancia"), None)
    if enc is None or total is None:
        raise ValueError("PJN: el CSV no trae la columna «Entrados» o la fila «Total Primera Instancia»")
    col = next(i for i, c in enumerate(enc) if c.strip().lower() == "entrados")
    valor = total[col].strip().replace(".", "")
    if not valor.isdigit():
        raise ValueError(f"PJN: total de entrados ilegible: {total[col]!r}")
    return int(valor)


def _pjn_juicios_semestrales(hasta: int | None = None) -> dict:
    """{(año, semestre): entrados en 1ª instancia} de todos los semestres publicados."""
    hasta = hasta or date.today().year
    out = {}
    for anio in range(PJN_DESDE, hasta + 1):
        titulos = _pjn_opciones("titulo", anio=anio, jur=PJN_JUR_TRABAJO)
        # Desde 2025 el PJN publica los archivos sin título: la página los pide
        # con tit=0 y sub=-1 cuando el selector de títulos viene vacío.
        listados = ([(t["value"], 0) for t in titulos
                     if "datos abiertos" in str(t.get("label", "")).lower()]
                    if titulos else [(0, -1)])
        for tit, sub in listados:
            for arch in _pjn_opciones("archivo", anio=anio, jur=PJN_JUR_TRABAJO, tit=tit, sub=sub):
                m = _PJN_SEMESTRE.search(str(arch.get("label", "")))
                if not m:
                    continue
                contenido = _http_get_resiliente(
                    f"{PJN_API}/file.php?id={arch['value']}&mode=inline")
                out[(anio, int(m.group(1)))] = _pjn_entrados_primera(contenido.decode("latin-1"))
    _pjn_no_retrocede(max(out) if out else None)
    return out


def _pjn_publicado() -> str:
    """fecha_dato de la última card publicada de juicios ("" si no hay)."""
    previo = load_cache().get("indicadores", {}).get("juicios_trabajo_capital")
    return (previo or {}).get("fecha_dato") or ""


def _pjn_no_retrocede(semestre: tuple | None) -> None:
    """El 2-nov-2026 el PJN devolvió vacíos los listados de 2025 y 2026, y con lo
    que quedaba (2023-2024) la card pasó de +12,4 % (1er semestre de 2026) a
    −5,4 % (2º de 2024) sin marca de desactualizada, y la serie se truncó en
    2024. Una fuente que de un día para otro trae menos semestres que los ya
    publicados está incompleta, no revisada: se falla, y la card y la serie
    conservan lo último publicado."""
    publicado = _pjn_publicado()
    if publicado and (semestre is None or _fecha_semestre(semestre) < publicado):
        hasta = f"el {semestre[1]}º semestre de {semestre[0]}" if semestre else "ningún semestre"
        raise ValueError(f"PJN: el listado llega hasta {hasta} y ya se publicó hasta "
                         f"{publicado[:7]}; listado incompleto, se mantiene lo publicado")


def _semestre_previo(s: tuple) -> tuple:
    anio, sem = s
    return (anio, 1) if sem == 2 else (anio - 1, 2)


def _juicios_trabajo_variacion(semestres: dict, ultimo: tuple) -> tuple:
    """Variación % de los juicios de los 12 meses que terminan en `ultimo`
    (ese semestre y el previo) contra los 12 anteriores. Exige los cuatro
    semestres: no compara un año con medio."""
    claves = [ultimo]
    for _ in range(3):
        claves.append(_semestre_previo(claves[-1]))
    if any(k not in semestres for k in claves):
        raise ValueError(f"PJN: faltan semestres para {ultimo}")
    actual = semestres[claves[0]] + semestres[claves[1]]
    anterior = semestres[claves[2]] + semestres[claves[3]]
    return round((actual / anterior - 1) * 100, 1), actual, anterior


def _ultimo_semestre_completo(semestres: dict) -> tuple:
    """El semestre más reciente con sus tres previos publicados. Si falta uno
    intermedio, se usa la última ventana entera en vez de perder el dato."""
    for s in sorted(semestres, reverse=True):
        try:
            _juicios_trabajo_variacion(semestres, s)
            return s
        except ValueError:
            continue
    raise ValueError("PJN: ningún semestre con los tres previos publicados")


def _fecha_semestre(s: tuple) -> str:
    """Día 1 del último mes del semestre, como fecha_dato de los mensuales."""
    return f"{s[0]}-{6 if s[1] == 1 else 12:02d}-01"


def fetch_juicios_trabajo_capital() -> dict | None:
    """ADR-0365. Juicios entrados en primera instancia de la Justicia Nacional
    del Trabajo (Capital), 12 meses contra los 12 previos. Segunda medida del
    resultado de la reforma laboral, al lado de `litigiosidad_laboral` (SRT,
    todo el país, sólo riesgos del trabajo): ésta cuenta todos los juicios
    laborales, pero sólo los de la Capital y por semestre."""
    try:
        semestres = _pjn_juicios_semestrales()
        ultimo = _ultimo_semestre_completo(semestres)
        # Un hueco en el medio hace caer en una ventana más vieja: tampoco vale.
        _pjn_no_retrocede(ultimo)
        var, actual, anterior = _juicios_trabajo_variacion(semestres, ultimo)
        return {
            "valor":          var,
            "unidad":         "% variación juicios entrados (12 meses frente a los 12 meses previos)",
            "fuente":         "Consejo de la Magistratura — Oficina de Estadísticas, Justicia Nacional del Trabajo",
            "fecha_dato":     _fecha_semestre(ultimo),
            "desactualizado": False,
            "juicios_12m":    actual,
            "detalle_txt":    (f"{actual:,} juicios entrados en 1ª instancia en los 12 meses "
                               f"hasta el {ultimo[1]}º semestre de {ultimo[0]} frente a {anterior:,} "
                               "en los 12 previos (sólo Capital)").replace(",", "."),
        }
    except Exception as e:
        _warn("juicios_trabajo_capital", e)
        return None


# ── D4: Privatizaciones e inversión ───────────────────────────────────────────

PRIVATIZACIONES_FECHAS_PATH = PROJECT_DIR / "data" / "gestion" / "privatizaciones_fechas.json"


def _privatizaciones_detalle(empresas: dict) -> list:
    """[{empresa, etapa, mecanismo, hito, norma, fecha}] ordenado por etapa.

    La `norma` conserva el documento primario de la última transición registrada
    que no supera la etapa vigente (Boletín Oficial, CNV u otro respaldo del
    hecho). Si el registro de transiciones no está disponible, el detalle
    sale igual pero sin norma — mejor incompleto que ausente.
    """
    try:
        fechas = json.loads(PRIVATIZACIONES_FECHAS_PATH.read_text(
            encoding="utf-8-sig")).get("empresas", {})
    except (OSError, json.JSONDecodeError):
        fechas = {}

    out = []
    for nombre, datos in sorted(empresas.items(), key=lambda kv: -float(kv[1]["etapa"])):
        etapa = float(datos["etapa"])
        norma = fecha = None
        transiciones = [t for t in fechas.get(nombre, [])
                        if float(t.get("etapa", 0)) <= etapa]
        if transiciones:
            ultima = max(transiciones, key=lambda t: (float(t["etapa"]), t.get("fecha", "")))
            norma, fecha = ultima.get("fuente"), ultima.get("fecha")
        out.append({
            "empresa":   nombre,
            "etapa":     etapa,
            "mecanismo": datos.get("mecanismo"),
            "hito":      datos.get("hito"),
            "norma":     norma,
            "fecha":     fecha,
        })
    return out


PRIVATIZACIONES_NOVEDADES_PATH = (PROJECT_DIR / "data" / "gestion"
                                  / "privatizaciones_novedades.json")

# Términos de búsqueda por empresa. La clave es el nombre del registro; el
# valor, cómo aparece la empresa nombrada en el Boletín Oficial. Se busca por
# el término MÁS DISTINTIVO: "AySA" trae poco ruido, "SOFSE" nada.
# Corredores Viales salió de la cartera (ADR-0407): su privatización es la
# concesión de la red vial, que ya mide concesiones_infraestructura. Buscarla
# acá sólo generaría avisos de una empresa que no promedia.
PRIVATIZACIONES_TERMINOS = {
    "AySA": "Agua y Saneamientos Argentinos",
    "Transener": "Transener",
    "Enarsa": "Energía Argentina",
    "Intercargo": "Intercargo",
    "Belgrano Cargas": "Belgrano Cargas",
    "Nucleoeléctrica": "Nucleoeléctrica",
    "YCRT": "Yacimientos Carboníferos Río Turbio",
    "SOFSE": "Operadora Ferroviaria",
}


# Una norma que sólo NOMBRA a la empresa no es una novedad del proceso: el BO
# la menciona todo el tiempo en trámites de rutina (designaciones, licencias,
# tarifas). Se exige además un verbo del proceso privatizador. Sin este filtro
# la primera corrida devolvió 180 "novedades" en tres meses, que es exactamente
# el ruido que haría que el analista dejara de mirar la lista.
_PRIVAT_PROCESO = re.compile(
    r"privatiza|desestatiza|transferencia\s+accionar|venta\s+de\s+(?:las\s+)?acciones|"
    r"paquete\s+accionar|pliego|licitaci[oó]n\s+p[uú]blica|adjudica|"
    r"concurso\s+p[uú]blico|sujeta\s+a\s+privatizaci[oó]n|programa\s+de\s+propiedad",
    re.I)


def _privat_empresas_en_texto(texto: str) -> list[str]:
    """InfoLeg busca tokens con OR: verificar nombres en el texto recibido."""
    def normalizar(s):
        s = ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))
        return ' '.join(re.sub(r'[^a-z0-9]+', ' ', s.lower()).split())
    cuerpo = ' ' + normalizar(texto) + ' '
    return [empresa for empresa, termino in PRIVATIZACIONES_TERMINOS.items()
            if any(' ' + normalizar(nombre) + ' ' in cuerpo
                   for nombre in (empresa, termino))]


# Tope de RELECTURAS por corrida: normas ya revisadas con el filtro anterior que
# hay que volver a leer con el vigente. Sin tope, el cambio de versión del
# filtro dispara cientos de descargas de InfoLeg en una sola noche y puede
# comerse el timeout del job. Lo que no entra en el lote queda anotado como
# pendiente y se lee en corridas siguientes; nada se marca revisado sin leerlo.
PRIVATIZACIONES_LOTE_RELECTURA = 25


def _infoleg_texto(norma_id: str) -> str:
    """Texto plano de una norma. Vacío si no está disponible."""
    from bs4 import BeautifulSoup
    lo = (int(norma_id) // 5000) * 5000
    url = INFOLEG_ANEXO.format(lo=lo, hi=lo + 4999, id=norma_id)
    try:
        r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT * 3)
        if r.status_code != 200:
            return ""
        return re.sub(r"\s+", " ",
                      BeautifulSoup(r.content, "html.parser").get_text(" ", strip=True))
    except Exception:
        return ""


def _privat_evaluar_norma(norma_id, titulo, empresa, anio_v, mes_v, previa, intentadas,
                          relecturas, relectura_pendiente, textos_fallidos, revisadas,
                          pendientes, nuevas):
    """Lee una norma y la clasifica. Devuelve (relecturas, nuevas) actualizados."""
    if previa is not None:
        if relecturas >= PRIVATIZACIONES_LOTE_RELECTURA:
            if norma_id not in relectura_pendiente:
                relectura_pendiente.append(norma_id)
            return relecturas, nuevas
        relecturas += 1
    intentadas.add(norma_id)
    # el texto de una norma publicada es inmutable: se evalúa una
    # sola vez y el veredicto queda cacheado, pase o no el filtro
    texto = _infoleg_texto(norma_id)
    if not texto.strip():
        textos_fallidos.append(norma_id)
        print(f"  [WARN] privatizaciones/novedades {norma_id}: texto no disponible; se reintentará")
        return relecturas, nuevas
    empresas_mencionadas = _privat_empresas_en_texto(texto)
    m = _PRIVAT_PROCESO.search(texto)
    es_candidata = bool(m and empresas_mencionadas)
    revisadas[norma_id] = {"empresa": empresas_mencionadas[0] if empresas_mencionadas else empresa,
                           "empresas_mencionadas": empresas_mencionadas,
                           "version_filtro": 2,
                           "periodo": f"{anio_v}-{mes_v:02d}",
                           "del_proceso": es_candidata}
    if not es_candidata:
        pendientes.pop(norma_id, None)
        return relecturas, nuevas
    era_pendiente = norma_id in pendientes
    pendientes[norma_id] = {
        "empresa": empresas_mencionadas[0],
        "empresas_mencionadas": empresas_mencionadas,
        "periodo": f"{anio_v}-{mes_v:02d}",
        "titulo": titulo,
        "coincidencia": m.group(0).lower(),
        "url": f"https://servicios.infoleg.gob.ar/infolegInternet/"
               f"verNorma.do?id={norma_id}",
    }
    return relecturas, nuevas + (not era_pendiente)


def detectar_novedades_privatizaciones(meses_atras: int = 3) -> dict:
    """Normas nuevas del Boletín Oficial que nombran a cada empresa privatizable.

    NO clasifica ni mueve etapas: sólo avisa. La asignación de etapa es criterio
    del analista y ADR-0101 documenta un caso —Nucleoeléctrica— donde el equipo
    deliberadamente se mantuvo por debajo de lo que la norma habilitaba.
    Automatizar esa decisión borraría un juicio que hoy está publicado y se
    puede discutir; lo que sí hay que automatizar es que no se escape una norma.

    Se revisan los últimos `meses_atras` meses y se marcan como PENDIENTES las
    normas cuyo id todavía no figura en el registro de novedades revisadas. Cada
    id revisado queda anotado, así que una norma se avisa una sola vez.
    """
    try:
        store = json.loads(PRIVATIZACIONES_NOVEDADES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        store = {}
    revisadas = store.setdefault("revisadas", {})
    pendientes = store.setdefault("pendientes", {})
    revision_manual = store.get("revision_auditoria", {})
    intentadas = set()
    consultas_fallidas = []
    textos_fallidos = []
    relectura_pendiente = []
    relecturas = 0
    consultas_sin_error = 0
    sin_texto_previo = set(store.get("_meta", {}).get("cobertura", {}).get("textos_fallidos", []))
    diferidas = []

    hoy = date.today()
    ventana = []
    anio, mes = hoy.year, hoy.month
    for _ in range(max(1, meses_atras)):
        ventana.append((anio, mes))
        mes -= 1
        if mes == 0:
            anio, mes = anio - 1, 12

    session = requests.Session()
    nuevas = 0
    for empresa, termino in PRIVATIZACIONES_TERMINOS.items():
        for anio_v, mes_v in ventana:
            clave_mes = f"{empresa}|{anio_v}-{mes_v:02d}"
            try:
                hallazgos = _infoleg_buscar_mes(termino, anio_v, mes_v, session=session)
                consultas_sin_error += 1
            except Exception as e:
                consultas_fallidas.append(clave_mes)
                print(f"  [WARN] privatizaciones/novedades {clave_mes}: {e}")
                continue
            for norma_id, titulo in hallazgos:
                if norma_id in revision_manual:
                    continue
                previa = revisadas.get(norma_id)
                if previa is not None and previa.get("version_filtro") == 2:
                    continue
                if norma_id in intentadas:
                    continue
                if previa is not None and norma_id in sin_texto_previo:
                    diferidas.append((norma_id, titulo, empresa, anio_v, mes_v))
                    continue
                relecturas, nuevas = _privat_evaluar_norma(
                    norma_id, titulo, empresa, anio_v, mes_v, previa, intentadas, relecturas,
                    relectura_pendiente, textos_fallidos, revisadas, pendientes, nuevas)

    # Las que la corrida anterior no pudo leer se reintentan al final, para que
    # no se coman el lote antes que las normas nuevas o nunca releídas.
    for norma_id, titulo, empresa, anio_v, mes_v in diferidas:
        if norma_id in intentadas:
            continue
        relecturas, nuevas = _privat_evaluar_norma(
            norma_id, titulo, empresa, anio_v, mes_v, revisadas.get(norma_id), intentadas,
            relecturas, relectura_pendiente, textos_fallidos, revisadas, pendientes, nuevas)

    store.setdefault("_meta", {}).update({
        "descripcion": ("Normas del BO que nombran empresas privatizables. Detección "
                        "automática; la etapa la sigue asignando el analista (ADR-0129). "
                        "Sacar de 'pendientes' lo ya revisado."),
        "ultima_corrida": hoy.isoformat(),
        "nuevas_en_la_corrida": nuevas,
        "cobertura": {
            "estado": "incompleta" if consultas_fallidas or textos_fallidos else "sin_fallos_detectados",
            "consultas_previstas": len(PRIVATIZACIONES_TERMINOS) * len(ventana),
            "consultas_sin_error": consultas_sin_error,
            "consultas_fallidas": consultas_fallidas,
            "textos_fallidos": textos_fallidos,
            "relectura_pendiente": relectura_pendiente,
        },
    })
    if relectura_pendiente:
        print(f"  [WARN] privatizaciones/novedades: {len(relectura_pendiente)} normas ya revisadas "
              f"esperan relectura con el filtro vigente (lote de {PRIVATIZACIONES_LOTE_RELECTURA} por corrida)")
    PRIVATIZACIONES_NOVEDADES_PATH.parent.mkdir(parents=True, exist_ok=True)
    PRIVATIZACIONES_NOVEDADES_PATH.write_text(
        json.dumps(store, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return store


def fetch_privatizaciones() -> dict | None:
    """
    Avance de privatizaciones por ETAPAS verificables (doc 260702): cada
    empresa de la cartera Ley Bases se puntúa 0-4 (0 sin definir · 1
    preparatoria · 2 pliegos · 3 licitación/adjudicación · 4 cerrada) en
    data/gestion/privatizaciones.json, actualizado con el Boletín Oficial.
    avance = promedio(etapa)/4 × 100 — separa el anuncio del hecho consumado.
    """
    try:
        if not PRIVATIZACIONES_PATH.exists():
            raise FileNotFoundError("data/gestion/privatizaciones.json ausente")
        with open(PRIVATIZACIONES_PATH, encoding="utf-8") as f:
            store = json.load(f)
        empresas = store.get("empresas", {})
        if not empresas:
            raise ValueError("store de privatizaciones sin empresas")
        etapas = [float(e["etapa"]) for e in empresas.values()]
        etapa_prom = sum(etapas) / len(etapas)
        avance = round(etapa_prom / 4.0 * 100.0, 1)
        cerradas = [n for n, e in empresas.items() if float(e["etapa"]) >= 4]

        # Detector de novedades (ADR-0129). No debe poder tumbar el indicador:
        # si InfoLeg no responde, se conserva el avance y se declara que la
        # consulta fue incompleta. No se borran pendientes ya conocidos.
        try:
            deteccion = detectar_novedades_privatizaciones()
            novedades = deteccion.get("pendientes", {})
            cobertura = deteccion.get("_meta", {}).get("cobertura", {"estado": "no_informada"})
        except Exception as e:
            print(f"  [WARN] privatizaciones: detector de novedades no corrió ({e})")
            cobertura = {"estado": "incompleta", "detector_fallo": True}
            try:
                novedades = json.loads(PRIVATIZACIONES_NOVEDADES_PATH.read_text(encoding="utf-8-sig")).get("pendientes", {})
            except (OSError, json.JSONDecodeError):
                novedades = {}

        return {
            "valor":          avance,
            "unidad":         "% de avance (etapas 0-4, cartera Ley Bases)",
            "fuente":         store.get("_meta", {}).get("fuente", "Boletín Oficial — seguimiento CIGOB"),
            "fecha_dato":     store.get("_meta", {}).get("actualizado", ""),
            "desactualizado": False,
            "etapa_promedio": round(etapa_prom, 2),
            "empresas":       len(etapas),
            # etapa por empresa → gráfico de barras del modal (0 = sin definir · 4 = cerrada)
            "componentes":    {n: float(e["etapa"]) for n, e in
                               sorted(empresas.items(), key=lambda kv: -float(kv[1]["etapa"]))},
            # Detalle empresa por empresa CON la norma que respalda su etapa
            # actual (ADR-0101). Es el único indicador del cinturón sin fuente
            # en vivo —la etapa la asigna el analista— así que publicar el
            # respaldo es lo que lo blinda frente a la objeción obvia de "¿quién
            # decide en qué etapa está cada empresa?". El dato ya existía en el
            # registro versionado; lo que faltaba era exponerlo.
            "empresas_detalle": _privatizaciones_detalle(empresas),
            # ADR-0129: normas del BO que nombran a una privatizable y hablan
            # del proceso, todavía sin revisar por el analista. NO mueven la
            # etapa; sólo avisan para que no se escape ninguna.
            "novedades_pendientes": novedades,
            "novedades_cobertura": cobertura,
            "detalle_txt": (f"{len(etapas)} empresas · etapa promedio "
                            f"{str(round(etapa_prom, 2)).replace('.', ',')}/4"
                            + (f" · cerradas: {', '.join(cerradas)}" if cerradas else "")
                            + (f" · {len(novedades)} norma(s) nueva(s) del Boletín "
                               f"Oficial sin revisar" if novedades else "")
                            + (" · consulta de novedades incompleta" if cobertura.get("estado") == "incompleta" else "")),
        }
    except Exception as e:
        _warn("privatizaciones", e)
        return None


def _rigi_sheet_csv(tab: str) -> list:
    """Lee una pestaña del Google Sheet oficial del RIGI vía gviz CSV."""
    url = RIGI_SHEET_GVIZ.format(sid=RIGI_SHEET_ID, tab=tab)
    r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    if "html" in r.headers.get("content-type", "").lower():
        raise ValueError(f"pestaña '{tab}' no accesible (devolvió HTML)")
    import csv as _csv, io as _io
    return list(_csv.reader(_io.StringIO(r.text)))


def _rigi_columnas(encabezado: list) -> dict:
    """{clave: posición} de una pestaña del sheet. La celda trae la clave sola
    («nombre») o la clave y su etiqueta («nombre Nombre del proyecto»): vale el
    primer token. 'evaluacion' cambió a la segunda forma en jul-2026 y 'dataset'
    el 24-dic-2026."""
    claves = [(c or "").split()[0].strip().lower() if (c or "").strip() else ""
              for c in encabezado]
    return {k: i for i, k in enumerate(claves) if k}


def _rigi_monto(raw: str) -> float:
    """Parsea un monto en millones de USD (es-AR: punto miles, coma decimal)."""
    s = raw.replace(".", "").replace(",", ".").strip()
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def _rigi_aprobados() -> tuple:
    """(cantidad de proyectos aprobados, inversión aprobada en M USD) desde la
    pestaña 'dataset'. Dedupe por título: un proyecto multi-provincia ocupa varias
    filas pero cuenta una vez (igual que el `Set(titulo)` del sitio oficial)."""
    rows = _rigi_sheet_csv("dataset")
    ci = _rigi_columnas(rows[0])
    n_idx, inv_idx = ci["nombre"], ci["inv-comprometida"]
    proyectos: dict = {}
    for r in rows[1:]:
        if not r or not r[0] or r[0] == "Provincia":   # saltea la fila de encabezado humano
            continue
        nombre = r[n_idx].strip()
        if nombre:
            proyectos.setdefault(nombre, _rigi_monto(r[inv_idx]))
    return len(proyectos), sum(proyectos.values())


def _rigi_evaluacion() -> tuple:
    """(cantidad, inversión M USD) de los proyectos en evaluación (pestaña
    agregada). El sheet oficial cambió de formato (jul-2026): los encabezados
    ahora traen 'clave Etiqueta' en la misma celda y los valores en la fila
    siguiente — se toma el primer token como clave y la primera fila numérica."""
    rows = _rigi_sheet_csv("evaluacion")
    ci = _rigi_columnas(rows[0])
    for fila in rows[1:]:
        try:
            return int(float(fila[ci["cantidad"]])), _rigi_monto(fila[ci["inversion"]])
        except (ValueError, IndexError, KeyError):
            continue
    raise ValueError("pestaña 'evaluacion' sin fila de valores numéricos")


def _rigi_fecha_norma(url: str) -> str | None:
    """Fecha de sanción (YYYY-MM-DD) de una norma del BO/normativa (argentina.gob.ar)."""
    try:
        rr = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        m = re.search(r"Sanci[oó]n[:\s]*(\d{2})-(\d{2})-(\d{4})", rr.text)
        if m:
            return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
        m = re.search(r"\d{4}-\d{2}-\d{2}", re.sub(r"<[^>]+>", " ", rr.text))
        return m.group(0) if m else None
    except Exception:
        return None


def rigi_proyectos_aprobados() -> list:
    """[(fecha_iso, nombre, inversión M USD)] de los proyectos aprobados, ordenado
    por fecha. La inversión sale del sheet (fresca); la fecha de sanción se cachea
    en RIGI_FECHAS_PATH y solo se fetchea del BO para proyectos nuevos. Reconstruye
    la serie histórica que la plataforma oficial no publica."""
    rows = _rigi_sheet_csv("dataset")
    ci = _rigi_columnas(rows[0])
    proy: dict = {}
    for r in rows[1:]:
        if not r or not r[0] or r[0] == "Provincia":
            continue
        nombre = r[ci["nombre"]].strip()
        if nombre and nombre not in proy:
            proy[nombre] = {"inv": _rigi_monto(r[ci["inv-comprometida"]]),
                            "enlace": r[ci["enlace"]] if ci.get("enlace") is not None else ""}
    store = {}
    if RIGI_FECHAS_PATH.exists():
        store = json.loads(RIGI_FECHAS_PATH.read_text(encoding="utf-8"))
    dirty = False
    for nombre, d in proy.items():
        if nombre not in store and d["enlace"]:
            f = _rigi_fecha_norma(d["enlace"])
            if f:
                store[nombre] = f
                dirty = True
    if dirty:
        RIGI_FECHAS_PATH.parent.mkdir(parents=True, exist_ok=True)
        RIGI_FECHAS_PATH.write_text(
            json.dumps(store, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return sorted((store[n], n, d["inv"]) for n, d in proy.items() if n in store)


def rigi_sobre_promesa(inv_aprobada_musd: float) -> float:
    """% de la promesa de US$ 100.000 M ya aprobado (ADR-0419). Lo usan la card
    y el mes rehecho (archivo.py), que lo saca del acumulado de la serie."""
    return round(100.0 * inv_aprobada_musd / RIGI_PROMESA_MUSD, 1)


def fetch_rigi_inversiones() -> dict | None:
    """Avance del RIGI desde la PLATAFORMA OFICIAL del Ministerio de Economía
    (jun-2026, ADR-0011): puntúa la **inversión aprobada sobre la promesa de
    US$ 100.000 M** (ADR-0419; hasta el 3-nov-2026, sobre la cartera aprobada +
    en evaluación). Lo que está en evaluación queda en la card como dato, sin
    puntuar. No existe fuente estructurada de inversión EJECUTADA/desembolsada
    (verificado 2026-07): lo aprobado es lo más cercano al hecho. Fallback:
    proxy histórico InfoLeg ('VPU')."""
    try:
        n_ap, inv_ap = _rigi_aprobados()
        n_ev, inv_ev = _rigi_evaluacion()
        if inv_ap <= 0:
            raise ValueError("inversión aprobada = 0")
        avance = rigi_sobre_promesa(inv_ap)
        miles = lambda x: f"{x:,.0f}".replace(",", ".")
        return {
            "valor":          avance,
            "unidad":         "% de la promesa de US$ 100.000 M aprobado",
            "fuente":         "Ministerio de Economía — Plataforma oficial del Régimen de Incentivo para Grandes Inversiones (RIGI)",
            "fecha_dato":     date.today().isoformat(),
            "desactualizado": False,
            "proyectos_aprobados":        n_ap,
            "inversion_aprobada_musd":    round(inv_ap),
            "proyectos_evaluacion":       n_ev,
            "inversion_evaluacion_musd":  round(inv_ev),
            "detalle_txt": (f"{n_ap} proyectos aprobados por US$ {miles(inv_ap)}M → "
                            f"{str(avance).replace('.', ',')}% de la promesa de US$ "
                            f"{miles(RIGI_PROMESA_MUSD)}M"),
        }
    except Exception as e:
        _warn("rigi_inversiones (plataforma oficial, cae a InfoLeg VPU)", e)
    try:  # FALLBACK histórico: conteo de Resoluciones RIGI vía InfoLeg ("VPU")
        today = date.today()
        count = _infoleg_post(
            texto="VPU", tipo_norma="3",
            fecha_desde=("01", "07", "2024"),
            fecha_hasta=(today.strftime("%d"), today.strftime("%m"), today.strftime("%Y")),
        )
        return {
            "valor":          round(min(100.0, float(count)), 1),
            "unidad":         "% (proxy: conteo de Resoluciones VPU)",
            "fuente":         "InfoLeg — Ministerio de Justicia (base de normas nacionales)",
            "fecha_dato":     today.isoformat(),
            "desactualizado": True,
        }
    except Exception as e:
        _warn("rigi_inversiones", e)
        return None


# ── D5 (contexto): alertas de manifestación — API Transporte GCBA ─────────────
# El endpoint histórico de cortes del GCBA (/transito/v1/eventos) está MUERTO
# (verificado 2026-07-02 con credenciales válidas: HTTP 500, comentado en el
# RAML oficial). Lo único vivo son los feeds GTFS-RT de alertas de servicio
# (colectivos y subtes): tiempo real puro, sin histórico → misma estrategia que
# los patentamientos de macro: ACUMULAR. Cada corrida upserta las alertas de
# manifestación activas en data/gestion/piquetes_alertas.json (dedupe por id y
# día); .github/workflows/piquetes-poll.yml muestrea además 2×/día en la franja
# típica de piquetes (12:00/18:00 ART). Ver ADR-0014.

BA_ALERTS_URL   = "https://apitransporte.buenosaires.gob.ar/{feed}/serviceAlerts"
BA_ALERTS_FEEDS = ("colectivos", "subtes")
PIQUETES_STORE_PATH = PROJECT_DIR / "data" / "gestion" / "piquetes_alertas.json"
ENV_PATH = PROJECT_DIR / ".env"

# GTFS-RT: cause=5 es DEMONSTRATION. El texto complementa (algunas alertas
# vienen con cause genérico 1/2 pero describen la protesta en el header).
GTFS_CAUSE_DEMONSTRATION = 5
PIQUETE_KEYWORDS = ("manifestaci", "piquete", "marcha", "protesta", "movilizaci")


def _ba_credenciales() -> tuple | None:
    """(client_id, client_secret) de la API Transporte GCBA: variables de
    entorno BA_TRANSPORTE_CLIENT_ID/SECRET (CI) o .env local gitignored."""
    cid = os.environ.get("BA_TRANSPORTE_CLIENT_ID")
    sec = os.environ.get("BA_TRANSPORTE_CLIENT_SECRET")
    if not (cid and sec) and ENV_PATH.exists():
        pares = {}
        for linea in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, _, v = linea.partition("=")
                pares[k.strip()] = v.strip().strip('"').strip("'")
        cid = cid or pares.get("BA_TRANSPORTE_CLIENT_ID")
        sec = sec or pares.get("BA_TRANSPORTE_CLIENT_SECRET")
    return (cid, sec) if cid and sec else None


def _gtfs_sin_guiones(x):
    """El canal de colectivos antepone «_» a cada campo (`_entity`, `_alert`,
    `_cause`); el de subtes, no. Se lleva todo a los nombres del estándar."""
    if isinstance(x, dict):
        return {k.lstrip("_"): _gtfs_sin_guiones(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_gtfs_sin_guiones(v) for v in x]
    return x


def _gtfs_entidades(cuerpo) -> list:
    """Las alertas del canal, o error si no trae la lista: un formato que no se
    reconoce no puede contar como «se muestreó y no había» (los colectivos
    dieron cero del 2-jul-2026 al 1-ene-2027 por eso)."""
    cuerpo = _gtfs_sin_guiones(cuerpo)
    if not isinstance(cuerpo, dict) or "entity" not in cuerpo:
        raise ValueError("respuesta sin la lista de alertas: ¿cambió el formato?")
    return cuerpo["entity"] or []


def _alerta_es_manifestacion(alert: dict) -> bool:
    if alert.get("cause") == GTFS_CAUSE_DEMONSTRATION:
        return True
    textos = []
    for campo in ("header_text", "description_text"):
        for t in (alert.get(campo) or {}).get("translation") or []:
            textos.append(str(t.get("text", "")))
    # «puesta en marcha» o «marcha reducida» hablan del servicio, no de una protesta
    blob = re.sub(r"\b(en marcha|marcha (reducida|lenta))\b", " ", " ".join(textos).lower())
    return any(kw in blob for kw in PIQUETE_KEYWORDS)


def actualizar_alertas_manifestacion() -> dict | None:
    """Consulta los feeds GTFS-RT de alertas (colectivos + subtes) y upserta las
    alertas de manifestación ACTIVAS en el store, keyed por día (dedupe por id:
    la misma protesta vista en dos muestreos del día cuenta una vez). Un día
    presente con dict vacío = "se muestreó y no había" (cobertura verificable).
    Devuelve {fecha, nuevas, total_dia} o None sin credenciales/red."""
    creds = _ba_credenciales()
    if not creds:
        print("[WARN] gestion.alertas_manifestacion: sin credenciales BA_TRANSPORTE_*. Salteado.")
        return None
    cid, sec = creds
    encontradas = {}
    ok_algun_feed = False
    for feed in BA_ALERTS_FEEDS:
        try:
            r = requests.get(BA_ALERTS_URL.format(feed=feed),
                             params={"json": 1, "client_id": cid, "client_secret": sec},
                             headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
            r.raise_for_status()
            entidades = _gtfs_entidades(r.json())
            ok_algun_feed = True
            for ent in entidades:
                alert = ent.get("alert") or {}
                if _alerta_es_manifestacion(alert):
                    tr = (alert.get("header_text") or {}).get("translation") or []
                    texto = str(tr[0].get("text", "")).strip()[:120] if tr else ""
                    # sin id, el texto distingue una alerta de otra
                    encontradas[f"{feed}:{ent.get('id') or texto}"] = texto
        except Exception as e:
            _warn(f"alertas_manifestacion ({feed})", e)
    if not ok_algun_feed:
        return None

    store = {"_meta": {"descripcion": ("Alertas GTFS-RT de manifestación (API Transporte GCBA, "
                                       "colectivos+subtes) por día. Acumulación desde jul-2026; "
                                       "dedupe por id de alerta. Día con {} = muestreado sin alertas."),
                       "acumula_desde": date.today().isoformat()},
             "dias": {}}
    if PIQUETES_STORE_PATH.exists():
        store = json.loads(PIQUETES_STORE_PATH.read_text(encoding="utf-8"))
    store.setdefault("_meta", {})["colectivos_sin_leer"] = (
        "Del 2026-07-02 al 2027-01-01 el canal de colectivos no se leyó (usa otros nombres de "
        "campo): en esos días {} sólo vale para subtes.")
    hoy = date.today().isoformat()
    dia = store.setdefault("dias", {}).setdefault(hoy, {})
    nuevas = 0
    for k, texto in encontradas.items():
        if k not in dia:
            dia[k] = texto
            nuevas += 1
    PIQUETES_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PIQUETES_STORE_PATH.write_text(
        json.dumps(store, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return {"fecha": hoy, "nuevas": nuevas, "total_dia": len(dia)}


def fetch_alertas_manifestacion() -> dict | None:
    """
    CONTEXTO (no integra el ITCG): alertas de manifestación únicas captadas en
    el mes corriente en los feeds GTFS-RT del transporte porteño. Serie en
    construcción (acumula desde jul-2026, sin baseline 2023): cuando tenga
    historia suficiente es el candidato a automatizar protocolo_antipiquetes.
    """
    try:
        actualizar_alertas_manifestacion()
        if not PIQUETES_STORE_PATH.exists():
            return None
        store = json.loads(PIQUETES_STORE_PATH.read_text(encoding="utf-8"))
        dias = store.get("dias", {})
        if not dias:
            return None
        ym = date.today().strftime("%Y-%m")
        dias_mes = {d: a for d, a in dias.items() if d.startswith(ym)}
        total_mes = sum(len(a) for a in dias_mes.values())
        return {
            "valor":          total_mes,
            "unidad":         "alertas de manifestación (mes corriente, GTFS-RT)",
            "fuente":         "API Transporte del Gobierno de la Ciudad de Buenos Aires — serviceAlerts (colectivos + subtes)",
            "fecha_dato":     max(dias),
            "desactualizado": False,
            "dias_muestreados_mes": len(dias_mes),
            "detalle_txt": (f"{total_mes} alertas en {len(dias_mes)} días muestreados de {ym} · "
                            f"acumula desde {min(dias)} (sin baseline 2023)"),
        }
    except Exception as e:
        _warn("alertas_manifestacion", e)
        return None


# ── D5: TDPS — asistencia directa (API Presupuesto Abierto, ADR-0015) ─────────
# TDPS = 100 × (devengado en 5.1.4 / devengado en inciso 5 del programa).
# "Directo" = partida 5.1.4 "Ayudas sociales a personas y asignaciones
# familiares" (clasificador por objeto del gasto). El resto del inciso 5 es
# otra clasificación presupuestaria: no identifica por sí solo intermediarios
# ni demuestra el pago final a beneficiarios. Programas sucesores: "Volver al
# Trabajo" y "Acompañamiento Social"; baseline: Potenciar Trabajo 2023
# (jurisdicción 85, programa 38), cacheado porque el ejercicio está cerrado.

PA_CREDITO_URL = "https://www.presupuestoabierto.gob.ar/api/v1/credito"
TDPS_ACTIVIDADES = ("Volver al Trabajo", "Acompañamiento Social")
TDPS_BASELINE_PATH = PROJECT_DIR / "data" / "gestion" / "tdps_baseline_2023.json"


def _pa_token() -> str | None:
    """Token de la API Presupuesto Abierto: env PRESUPUESTO_ABIERTO_TOKEN (CI)
    o .env local gitignored."""
    token = os.environ.get("PRESUPUESTO_ABIERTO_TOKEN")
    if not token and ENV_PATH.exists():
        for linea in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if linea.strip().startswith("PRESUPUESTO_ABIERTO_TOKEN="):
                token = linea.partition("=")[2].strip().strip('"').strip("'")
    return token or None


def _pa_credito(token: str, ejercicio: int, filtros: list, columns: list | None = None) -> list:
    """Consulta de crédito agrupada por partida (inciso.principal.parcial);
    `columns` permite pedir otra agrupación (ej. + mes, para la serie)."""
    body = {
        "ejercicios": [ejercicio],
        "columns": columns or ["inciso_id", "principal_id", "parcial_id",
                               "parcial_desc", "credito_devengado"],
        "filters": filtros,
    }
    r = requests.post(PA_CREDITO_URL, params={"format": "json"}, json=body,
                      headers={**HTTP_HEADERS, "Authorization": token},
                      timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return r.json()


def _tdps_de_partidas(rows: list) -> dict:
    """TDPS desde filas {inciso_id, principal_id, parcial_id, credito_devengado}:
    directo = 5.1.4 · total = inciso 5 completo. Montos en millones de ARS."""
    directo = total = 0.0
    for r in rows:
        try:
            if int(r.get("inciso_id") or 0) != 5:
                continue
            dev = float(r.get("credito_devengado") or 0)
        except (TypeError, ValueError):
            continue
        total += dev
        if int(r.get("principal_id") or 0) == 1 and int(r.get("parcial_id") or 0) == 4:
            directo += dev
    if total <= 0:
        raise ValueError("sin transferencias devengadas (inciso 5) en el período")
    return {"tdps": round(100.0 * directo / total, 1),
            "directo_musd": round(directo), "total_musd": round(total),
            "intermediado_musd": round(total - directo)}


def _tdps_baseline_2023(token: str) -> dict | None:
    """TDPS del Potenciar Trabajo 2023 (contexto de la ficha). El ejercicio está
    cerrado → se computa una vez y se cachea en data/gestion/."""
    if TDPS_BASELINE_PATH.exists():
        return json.loads(TDPS_BASELINE_PATH.read_text(encoding="utf-8"))
    try:
        rows = _pa_credito(token, 2023, [
            {"column": "jurisdiccion_id", "operator": "equal", "value": "85"},
            {"column": "programa_id", "operator": "equal", "value": "38"},
        ])
        base = _tdps_de_partidas(rows)
        base["_meta"] = ("Potenciar Trabajo 2023 (jur. 85, prog. 38), devengado del "
                         "ejercicio cerrado — API Presupuesto Abierto")
        TDPS_BASELINE_PATH.write_text(
            json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
        return base
    except Exception:
        return None


# ADR-0362: el indicador mide el acto con el que se eliminó la intermediación,
# no la clasificación del gasto. La TDPS (partida 5.1.4 sobre el inciso 5) ya
# marcaba 98,3 % en 2023: la intermediación del Potenciar Trabajo no estaba en
# quién cobraba sino en las unidades de gestión (municipios, cooperativas,
# organizaciones) que certificaban la contraprestación y manejaban la lista, y
# esas unidades cesaron por la Res. 84/2024, art. 6. La TDPS queda en el detalle.
CESE_INTERMEDIACION = {
    "fecha": "2024-04-10",
    "norma": "Resolución 84/2024 del Ministerio de Capital Humano, art. 6",
    "texto": "cese de las actividades de las Unidades de Gestión y de las Unidades de "
             "Certificación del Potenciar Trabajo",
    "url": "https://www.boletinoficial.gob.ar/detalleAviso/primera/305588/20240410",
}


def asistencia_directa_valor(dia: str) -> float:
    """100 desde el cese de las unidades de gestión (Boletín Oficial), 0 antes."""
    return 100.0 if str(dia)[:10] >= CESE_INTERMEDIACION["fecha"] else 0.0


def serie_asistencia_directa(hasta: date | None = None) -> list:
    """Serie mensual desde dic-2023, evaluada al cierre de cada mes (un acto del
    día 10 cuenta en ese mes), con la convención AAAA-MM-01 de las series."""
    hasta = hasta or date.today()
    serie, a, m = [], 2023, 12
    while (a, m) <= (hasta.year, hasta.month):
        # El mes en curso se evalúa hasta hoy, no hasta su cierre: si no, del 1
        # al 9 de un mes con hito el día 10 la serie se adelantaba a la card (G3).
        fin = min(f"{a}-{m:02d}-{calendar.monthrange(a, m)[1]:02d}", hasta.isoformat())
        serie.append([f"{a}-{m:02d}-01", asistencia_directa_valor(fin)])
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return serie


def _tdps_contexto() -> str:
    """La TDPS del ejercicio corriente y la de 2023, como contexto del detalle.
    No puntúa: si la API falla, el indicador se calcula igual."""
    token = _pa_token()
    if not token:
        return ""
    try:
        anio = date.today().year
        for ej in (anio, anio - 1):
            rows = []
            for actividad in TDPS_ACTIVIDADES:
                rows += _pa_credito(token, ej, [
                    {"column": "actividad_desc", "operator": "like", "value": f"%{actividad}%"},
                ])
            if any(float(r.get("credito_devengado") or 0) > 0 for r in rows):
                tdps = _tdps_de_partidas(rows)
                base = _tdps_baseline_2023(token)
                num = lambda x: str(x).replace(".", ",")
                return (f" · Contexto: el devengado {ej} de Volver al Trabajo y Acompañamiento Social "
                        f"está {num(tdps['tdps'])}% clasificado como ayudas a personas"
                        + (f" (Potenciar Trabajo 2023: {num(base['tdps'])}%)" if base else "")
                        + "; ese porcentaje no mide la intermediación y no puntúa.")
    except Exception as e:
        print(f"[WARN] gestion.asistencia_directa: TDPS de contexto no disponible ({e})")
    return ""


def fetch_asistencia_directa() -> dict | None:
    """Desintermediación de los planes sociales (ADR-0362): 100 desde que la
    Res. 84/2024 hizo cesar las unidades de gestión y de certificación del
    Potenciar Trabajo, 0 antes. Hecho binario con su norma; la TDPS viaja como
    contexto."""
    hoy = date.today().isoformat()
    c = CESE_INTERMEDIACION
    valor = asistencia_directa_valor(hoy)
    estado = (f"Unidades de gestión y de certificación sin actividad desde el {c['fecha']} "
              f"({c['norma']}: «{c['texto']}»)" if valor else
              "Las unidades de gestión siguen interviniendo")
    return {
        "valor":          valor,
        "unidad":         "hito de desintermediación (0 = intermediarios vigentes · 100 = unidades de gestión dadas de baja)",
        "fuente":         "Boletín Oficial — Resolución 84/2024 del Ministerio de Capital Humano; contexto: API Presupuesto Abierto",
        "fecha_dato":     hoy,
        "desactualizado": False,
        "hito":           dict(c),
        "detalle_txt":    estado + _tdps_contexto()
                          + " · Mide el acto que eliminó a los intermediarios del circuito; no acredita cómo se paga cada prestación ni que no haya intermediación informal.",
    }


# ── D4: concesiones viales — CONTRAT.AR + página RFC (ADR-0016) ───────────────
# La Red Federal de Concesiones se licita por CONTRAT.AR (UOC 504, Min.
# Economía): la búsqueda avanzada del portal funciona sin login (ASP.NET
# WebForms: sesión + __VIEWSTATE y POST del formulario). El kilometraje por
# tramo/etapa sale de las tablas de la página oficial de la RFC. Los datos
# abiertos de CONTRAT.AR (CKAN) están congelados en mar-2023 — verificado.

CONTRATAR_HOME  = "https://contratar.gob.ar/"
CONTRATAR_BUSQ  = "https://contratar.gob.ar/BuscarAvanzado.aspx"
RFC_PAGE_URL    = "https://www.argentina.gob.ar/transporte/vialidad-nacional/red-federal-de-concesiones"


def _contratar_procesos_rfc() -> list:
    """[(proceso, nombre, estado)] de la búsqueda 'RED FEDERAL' en CONTRAT.AR."""
    from bs4 import BeautifulSoup
    s = requests.Session()
    s.get(CONTRATAR_HOME, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r = s.get(CONTRATAR_BUSQ, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    form = {}
    for campo in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION"):
        tag = soup.find("input", {"name": campo})
        if tag and tag.get("value") is not None:
            form[campo] = tag["value"]
    if "__VIEWSTATE" not in form:
        raise ValueError("CONTRAT.AR: __VIEWSTATE no encontrado (¿rediseño del portal?)")
    form["ctl00$CPH1$txtNombrePliego"] = "RED FEDERAL"
    form["ctl00$CPH1$btnListarPliegoAvanzado"] = "Buscar"
    r = s.post(CONTRATAR_BUSQ, data=form, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    procesos = []
    for fila in BeautifulSoup(r.text, "html.parser").find_all("tr"):
        celdas = [c.get_text(" ", strip=True) for c in fila.find_all("td")]
        texto = " | ".join(celdas)
        m = re.search(r"\b(\d{3}-\d{4}-[A-Z]{3}\d{2})\b", texto)
        if m and "RED FEDERAL" in texto.upper() and len(celdas) >= 3:
            # Columnas: proceso · nombre · tipo · apertura · ESTADO · UOC
            estado = celdas[-2]
            nombre = next((c for c in celdas if "RED FEDERAL" in c.upper()), texto)
            procesos.append((m.group(1), nombre, estado))
    if not procesos:
        raise ValueError("CONTRAT.AR: la búsqueda 'RED FEDERAL' no devolvió procesos")
    return procesos


def _rfc_km_por_etapa() -> dict:
    """{etapa: km} desde las tablas de la página oficial de la RFC (una tabla
    por etapa). La etapa sale del encabezado «Etapa X» que precede a cada tabla,
    no de una lista fija: una Etapa IV tiene que poder entrar. «II-A» es la «II»
    del store. Los km vienen 'es-AR' (682,28)."""
    from bs4 import BeautifulSoup
    html = _http_get_resiliente(RFC_PAGE_URL).decode("utf-8", errors="replace")
    tablas = BeautifulSoup(html, "html.parser").find_all("table")

    def _etapa_del_encabezado(tabla) -> str | None:
        enc = tabla.find_previous(
            string=re.compile(r"^\s*Etapa\s+[IVX]+(?:\s*-\s*[AB])?\s*$", re.I))
        if enc is None:
            return None
        et = re.sub(r"\s+", "", re.sub(r"(?i)etapa", "", enc)).upper()
        return et[:-2] if et.endswith("-A") else et

    def _km(s: str) -> float | None:
        """'682,28' (es-AR) · '681.92' (punto decimal, tabla Etapa III) · '720'."""
        s = s.strip()
        if re.match(r"^[\d\.]+,\d+$", s):
            return float(s.replace(".", "").replace(",", "."))
        if re.match(r"^\d+(\.\d+)?$", s):
            return float(s)
        return None

    km_por_etapa = {}
    for tabla in tablas:
        etiqueta = _etapa_del_encabezado(tabla)
        if etiqueta is None:
            continue
        km_total = 0.0
        for fila in tabla.find_all("tr"):
            celdas = [c.get_text(" ", strip=True) for c in fila.find_all("td")]
            if len(celdas) >= 2:
                v = _km(celdas[1])
                if v is not None:
                    km_total += v
        if km_total > 0:
            km_por_etapa[etiqueta] = round(km_por_etapa.get(etiqueta, 0.0) + km_total, 2)
    if len(km_por_etapa) < 3:
        raise ValueError(f"página RFC: se esperaban ≥3 etapas con km, hay {len(km_por_etapa)}")
    return km_por_etapa


def _km_rfc_con_verificados(km_pagina: dict, etapas: dict) -> dict:
    """Los km de la página RFC, salvo las etapas del store con `km_verificado`,
    que mandan. Desde oct-2026 la página da 371,37 km para el tramo Cuyo de la
    Etapa III: es la Ruta 7 de punta a punta (km 865,49 a 1.236,86), con los
    42,28 km entre Palmira y la RN 40 que no se concesionan. Lo concesionado
    son 329,09 km, y la etapa 3.920,21 (auditoría de oct-2026)."""
    km = dict(km_pagina)
    for etapa, d in etapas.items():
        fijo = d.get("km_verificado")
        if fijo is None:
            continue
        if etapa in km and abs(km[etapa] - fijo) > 0.01:
            print(f"  [WARN] concesiones: la página RFC da {km[etapa]} km para la "
                  f"etapa {etapa}; se usa el verificado ({fijo})")
        km[etapa] = float(fijo)
    return km


def _etapa_de_proceso(nombre: str) -> str | None:
    m = re.search(r"ETAPA\s+([IVX]+(?:\s*-\s*B)?)", nombre.upper())
    return m.group(1).replace(" ", "") if m else None


def _esta_adjudicado(estado: str) -> bool:
    """CONTRAT.AR usa 'Preadjudicado' para la etapa previa a la adjudicación, y
    **'ADJUDICADO' in 'PREADJUDICADO' es True** (ADR-0087). La frontera de
    palabra distingue las dos: `\\bADJUDICADO\\b` no matchea dentro de
    PREADJUDICADO, y sigue aceptando variantes como 'Adjudicado Parcial'."""
    return bool(re.search(r"\bADJUDICADO\b", (estado or "").upper()))


# CONTRAT.AR informa el estado del proceso, pero **se queda viejo**: al 25-ago-2026
# mostraba «Disponible Para Adjudicar» dos etapas que ya estaban adjudicadas por
# resolución publicada —la II-B desde el 28-jul y la III desde el 24-ago—. El
# acto jurídico que adjudica es la resolución, no el estado del portal, así que
# el indicador lo busca en el Boletín Oficial vía InfoLeg (ADR-0244).

_RE_PROCESO_RFC = re.compile(r"\b504-\d{4}-LPU\d{2}\b")
# En esta licitación de etapa múltiple, la adjudicación es la aprobación de lo
# actuado en la SEGUNDA etapa: la primera precalifica oferentes y la segunda
# evalúa las ofertas económicas y adjudica los renglones. Verificado contra el
# texto del Boletín Oficial de la Resolución 1379/2026, que lista los ocho
# tramos con sus adjudicatarios.
_RE_ADJUDICA_RFC = re.compile(r"SEGUNDA\s+ETAPA")
INFOLEG_VER_NORMA = "https://servicios.infoleg.gob.ar/infolegInternet/verNorma.do?id={id}"
_ADJ_RFC_MEMO: dict = {}


def _infoleg_texto_norma(session, infoleg_id: str) -> str:
    """Texto plano de la ficha de una norma en InfoLeg."""
    from bs4 import BeautifulSoup
    r = session.get(INFOLEG_VER_NORMA.format(id=infoleg_id),
                    headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return re.sub(r"\s+", " ", BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True))


def _adjudicacion_publicada(proceso: str) -> dict | None:
    """{'norma', 'fecha_pub'} de la resolución que adjudicó ese proceso, o None.

    Dos filtros, y hacen falta los dos. El buscador de InfoLeg **no es exacto**:
    pedirle `504-0007-LPU25` devuelve también resoluciones que hablan de otros
    procesos, así que el número se verifica dentro del texto completo de cada
    candidata. Y el sumario del listado viene truncado, así que la candidatura
    se decide por la frase que sí entra —«SEGUNDA ETAPA»— y la confirmación por
    el texto de la ficha.
    """
    if proceso in _ADJ_RFC_MEMO:
        return _ADJ_RFC_MEMO[proceso]
    from bs4 import BeautifulSoup
    ses = requests.Session()
    r_home = ses.get(INFOLEG_HOME, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r_home.raise_for_status()
    m = re.search(r'action="(/infolegInternet/[^"]+)"', r_home.text)
    if not m:
        raise ValueError("InfoLeg: no se encontró la URL del formulario")
    url = "https://servicios.infoleg.gob.ar" + m.group(1)
    hoy = date.today()
    datos = {"tipoNorma": "3", "numero": "", "anioSancion": "", "dependencia": "",
             "diaPubDesde": "01", "mesPubDesde": "01", "anioPubDesde": "2024",
             "diaPubHasta": f"{hoy.day:02d}", "mesPubHasta": f"{hoy.month:02d}",
             "anioPubHasta": str(hoy.year), "texto": proceso}
    r = ses.post(url, data=datos, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    if "Encontradas" not in r.text and "No se encontraron normas" not in r.text:
        raise ValueError(f"InfoLeg: respuesta sin listado para {proceso}")

    hallazgo = None
    for fila in BeautifulSoup(r.text, "html.parser").find_all("tr"):
        enlace = fila.find("a", href=re.compile(r"verNorma\.do\?(?:resaltar=true&)?id=\d+"))
        celdas = [c.get_text(" ", strip=True) for c in fila.find_all("td")]
        if not enlace or len(celdas) < 3:
            continue
        if not _RE_ADJUDICA_RFC.search(celdas[2].upper()):
            continue                       # ni siquiera es candidata
        iid = re.search(r"id=(\d+)", enlace["href"]).group(1)
        texto = _infoleg_texto_norma(ses, iid).upper()
        if proceso not in texto or not _RE_ADJUDICA_RFC.search(texto):
            continue                       # el buscador la trajo por otro proceso
        fecha = _fecha_infoleg_rfc(celdas[1])
        norma = re.sub(r"\s+", " ", celdas[0]).split(" MINISTERIO")[0]
        norma = norma.split(" SECRETARIA")[0].strip()
        if fecha and (hallazgo is None or fecha < hallazgo["fecha_pub"]):
            hallazgo = {"norma": norma, "fecha_pub": fecha, "infoleg_id": iid}
    _ADJ_RFC_MEMO[proceso] = hallazgo
    return hallazgo


_MESES_RFC = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
              "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}


def _fecha_infoleg_rfc(texto: str) -> str | None:
    """'24-ago-2026' → '2026-08-24'."""
    m = re.search(r"(\d{1,2})-([a-zA-Z]{3})[a-zA-Z]*-(\d{4})", texto or "")
    if not m:
        return None
    mes = _MESES_RFC.get(m.group(2).lower())
    return f"{m.group(3)}-{mes:02d}-{int(m.group(1)):02d}" if mes else None


CONCESIONES_FECHAS_PATH = PROJECT_DIR / "data" / "gestion" / "concesiones_fechas.json"


def _etapas_adjudicadas_store() -> dict:
    """{etapa: {km, proceso, resolucion, fecha_pub, fecha, fuente}} del store
    fechado: las resoluciones del Boletín Oficial ya registradas."""
    store = json.loads(CONCESIONES_FECHAS_PATH.read_text(encoding="utf-8-sig"))
    return store["etapas"]


def fetch_concesiones_infraestructura() -> dict | None:
    """
    Tasa de adjudicación de la Red Federal de Concesiones, en KM (doc 260702:
    'km bajo concesión adjudicada / km totales del proceso').

    **La fuente del estado es el store fechado** (`data/gestion/concesiones_fechas.json`:
    una resolución del Boletín Oficial por etapa) y el kilometraje, la página
    oficial de la RFC (con el store de respaldo). El acto jurídico manda sobre el
    portal (ADR-0244).

    **CONTRAT.AR es un detector NO fatal**, como el de Diagnóstico Político en
    piquetes: si responde, se usa para descubrir procesos que el store no
    conoce (una Etapa IV) y avisar; si da timeout —15 de 33 noches desde los
    runners de GitHub— se loguea un [WARN] y el indicador sale igual, fresco.
    Antes el orden era el inverso y un timeout dejaba el indicador entero en
    cache (16 de 46 noches desactualizado).

    Para un proceso que el store NO conoce cuenta sólo si InfoLeg tiene la
    resolución del Boletín (ADR-0244); que CONTRAT.AR diga «Adjudicado» no
    alcanza y es sólo un aviso para cargarlo en el store.

    `fecha_dato`: si CONTRAT.AR respondió, es hoy (el estado se contrastó hoy).
    Si no se consultó ninguna fuente de estado, es la fecha de la última
    resolución del store y `desactualizado` sale del tope de frescura de la card
    (`config.MAX_DIAS`), no de que el script haya corrido.
    """
    try:
        store = _etapas_adjudicadas_store()
        km = {e: float(d["km"]) for e, d in store.items()}
        try:
            km.update(_rfc_km_por_etapa())
        except Exception as e:                              # km de respaldo: el store
            print(f"  [WARN] concesiones: página RFC no respondió ({e}); "
                  f"se usan los km del store")
        km = _km_rfc_con_verificados(km, store)
        km_total = sum(km.values())

        inventario, adjudicadas, detalle_p = [], set(), []
        for etapa, d in store.items():
            adjudicadas.add(etapa)
            inventario.append({
                "etapa": etapa, "proceso": d.get("proceso"), "km": km.get(etapa),
                "adjudicado": True, "estado_contratar": None,
                "fuente_estado": "Boletín Oficial",
                "resolucion": d.get("resolucion"),
                "fecha_adjudicacion": d.get("fecha_pub"),
            })
            detalle_p.append(f"{etapa}: adjudicada por {d.get('resolucion') or 'resolución'}"
                             f" ({d.get('fecha_pub')})")

        # ── Detector (no fatal): CONTRAT.AR ───────────────────────────────────
        procesos, atrasadas, nuevos = [], [], []
        advertencia = ""
        try:
            procesos = _contratar_procesos_rfc()
        except Exception as e:
            advertencia = ("No se pudo contrastar con CONTRAT.AR (sin respuesta); "
                           "el estado sale de las resoluciones del Boletín Oficial registradas.")
            print(f"  [WARN] concesiones: CONTRAT.AR no respondió ({e}); "
                  f"el indicador sale del store fechado")
        for proceso, nombre, estado in procesos:
            etapa = _etapa_de_proceso(nombre)
            if etapa in store:
                if not _esta_adjudicado(estado):
                    atrasadas.append(etapa)     # el portal se queda viejo (ADR-0244)
                continue
            # proceso que el store no conoce
            por_portal = _esta_adjudicado(estado)   # sólo informativo
            resolucion = None
            try:
                resolucion = _adjudicacion_publicada(proceso)
            except Exception as e:                      # la RFC no depende de InfoLeg
                print(f"  [WARN] concesiones {proceso}: InfoLeg no respondió ({e})")
            adjudicado = resolucion is not None
            if etapa and adjudicado and etapa in km:
                adjudicadas.add(etapa)
            nuevos.append(f"{proceso} (Etapa {etapa or '?'}, «{estado}»)")
            inventario.append({
                "etapa": etapa, "proceso": proceso, "km": km.get(etapa),
                "adjudicado": adjudicado, "estado_contratar": estado,
                "fuente_estado": "Boletín Oficial" if resolucion
                                 else ("CONTRAT.AR dice adjudicado, sin resolución" if por_portal
                                       else "sin adjudicar"),
                "resolucion": (resolucion or {}).get("norma"),
                "fecha_adjudicacion": (resolucion or {}).get("fecha_pub"),
            })
            detalle_p.append(f"{etapa or proceso}: "
                             f"{'adjudicada' if adjudicado else estado}")
        if nuevos:
            advertencia = ("CONTRAT.AR lista procesos que el store no registra: "
                           + "; ".join(nuevos)
                           + ". Revisar y cargar en data/gestion/concesiones_fechas.json.")
            print(f"  [AVISO] concesiones: {advertencia}")
        elif atrasadas:
            advertencia = (f"CONTRAT.AR todavía no refleja la adjudicación de "
                           f"{', '.join(sorted(set(atrasadas)))}, que constan en el Boletín Oficial")

        km_adj = sum(km[e] for e in adjudicadas if e in km)
        avance = round(100.0 * km_adj / km_total, 1)
        miles = lambda x: f"{x:,.0f}".replace(",", ".")
        etapa_key = {"I": "etapa_i", "II": "etapa_ii", "II-B": "etapa_ii_b", "III": "etapa_iii"}
        publico = advertencia if (nuevos or atrasadas) else ""
        if procesos:
            fecha_dato, desactualizado = date.today().isoformat(), False
        else:
            fechas = [d.get("fecha_pub") or d["fecha"] + "-01" for d in store.values()]
            fecha_dato = max(fechas)
            sys.path.insert(0, str(PROJECT_DIR))
            from config import MAX_DIAS, MAX_DIAS_DEFAULT
            tope = MAX_DIAS.get("concesiones_infraestructura", MAX_DIAS_DEFAULT)
            # ADR-0449: con el plan entero adjudicado no queda estado que pueda cambiar; la fecha de la
            # última resolución sólo envejece y no dice que el dato esté viejo.
            desactualizado = avance < 100.0 and (date.today() - date.fromisoformat(fecha_dato)).days > tope
        return {
            "valor":          avance,
            "unidad":         "% de km adjudicados / km del plan (Red Federal de Concesiones)",
            "fuente":         "Boletín Oficial (resoluciones de adjudicación) + página oficial RFC; CONTRAT.AR (UOC 504) como detector",
            "fecha_dato":     fecha_dato,
            "desactualizado": desactualizado,
            "km_adjudicados": round(km_adj),
            "km_totales":     round(km_total),
            "procesos":       len(procesos) if procesos else len(inventario),
            "inventario_etapas": inventario,
            "advertencia_fuente": advertencia,
            # % adjudicado por etapa → gráfico de barras del modal
            "componentes":    {etapa_key.get(e, e): (100.0 if e in adjudicadas else 0.0)
                               for e in km},
            "detalle_txt": (f"{miles(km_adj)} de {miles(km_total)} km adjudicados · "
                            + " · ".join(sorted(set(detalle_p)))
                            + (f" · {publico}" if publico else "")),
        }
    except Exception as e:
        _warn("concesiones_infraestructura", e)
        return None


# ── D5: libertad de opción en salud — XLSX oficiales SSS (ADR-0016) ───────────
# La SSS publica en argentina.gob.ar/sssalud/estadisticas los XLSX de
# beneficiarios por entidad (RNAS, mensual) y usuarios de prepagas (RNEMP).
# Las prepagas inscriptas como Agentes del Seguro (post DNU 70/23) llevan
# código RNAS >= 900000: sus beneficiarios son aportes DERIVADOS DIRECTO, sin
# triangulación. El viejo contador de "opciones de cambio" de sssalud.gob.ar
# sigue muerto (fingerprinting back-end) — esto lo reemplaza con más riqueza.

SSS_RNAS_URL  = ("https://www.argentina.gob.ar/sites/default/files/2020/07/"
                 "evolucion_anual_de_beneficiarios_de_agentes_del_seguro_de_salud_por_entidad_-_ano_{anio}.xlsx")
SSS_RNEMP_URL = ("https://www.argentina.gob.ar/sites/default/files/2020/07/"
                 "evolucion_anual_de_usuarios_por_entidades_de_medicina_prepaga_-_ano_{anio}.xlsx")
RNAS_PREPAGA_MIN = 900000   # códigos RNAS de prepagas inscriptas (DNU 70/23)
SSS_PORTAL_URL = "https://www.argentina.gob.ar/sssalud/estadisticas"


def _sss_archivo(url_tpl: str, anio: int):
    """Descubre el archivo referenciado por SSS; no presume un nombre fijo vigente."""
    import openpyxl
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin
    html = _http_get_resiliente(SSS_PORTAL_URL)
    prefijo = url_tpl.format(anio=anio).removesuffix('.xlsx')
    candidatos = {}
    for enlace in BeautifulSoup(html, 'html.parser').select('a[href]'):
        href = enlace['href']
        inactivo = href.startswith('blank:#')
        if inactivo:
            href = href[len('blank:#'):]
        url = urljoin(SSS_PORTAL_URL, href)
        if re.fullmatch(re.escape(prefijo) + r'(?:[._]\d+)*\.xlsx', url):
            candidatos[url] = candidatos.get(url, True) and inactivo
    if not candidatos:
        raise LookupError(f'SSS: sin referencia de archivo para {anio}')
    if len(candidatos) != 1:
        raise ValueError(f'SSS: varias referencias para {anio}; vigencia ambigua')
    url, inactivo = next(iter(candidatos.items()))
    wb = openpyxl.load_workbook(io.BytesIO(_http_get_resiliente(url)), data_only=True)
    wb._cigob_fuente_url = url
    wb._cigob_referencia_inactiva = inactivo
    return wb


def _sss_xlsx(url_tpl: str) -> tuple:
    """(workbook, año) del XLSX del año corriente (fallback: año previo)."""
    anio = date.today().year
    for a in (anio, anio - 1):
        try:
            return _sss_archivo(url_tpl, a), a
        except LookupError:
            continue
    raise ValueError("XLSX SSS no disponible (año corriente ni previo)")


_MES_NUM = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
            "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}


def _sss_mes_columna(valor) -> str | None:
    """Mes de una columna SSS.

    Algunos RNEMP historicos no traen los 12 meses: 2024 publica
    "1er. Cuatrimestre" y "agosto y septiembre". En esos casos se usa el
    ultimo mes del rango; el consumidor arrastra el ultimo denominador conocido.
    """
    texto = str(valor or "").strip().lower()
    if not texto:
        return None
    meses = [num for mes, num in _MES_NUM.items() if mes in texto]
    if meses:
        return f"{max(meses):02d}"
    if "cuatrimestre" in texto:
        if "1" in texto or "primer" in texto:
            return "04"
        if "2" in texto or "segundo" in texto:
            return "08"
        if "3" in texto or "tercer" in texto:
            return "12"
    return None


def _sss_tabla(ws) -> tuple:
    """({col: 'MM'}, [(código, fila)]) de una hoja RNAS/RNEMP: columnas de
    meses y filas de entidades (código numérico en la col. 0). Los totales se
    computan sumando entidades — la fila 'Total de ...' FALTA en los archivos
    de algunos años (ej. 2025), así que no se depende de ella."""
    filas = list(ws.iter_rows(values_only=True))
    fila_meses = next((f for f in filas
                       if sum(1 for c in f if _sss_mes_columna(c)) >= 3), None)
    if fila_meses is None:
        raise ValueError("hoja SSS sin fila de meses")
    cols = {i: mm
            for i, m in enumerate(fila_meses)
            for mm in [_sss_mes_columna(m)]
            if mm}
    entidades = []
    for f in filas:
        try:
            entidades.append((int(str(f[0]).strip()), f))
        except (TypeError, ValueError):
            continue
    if not cols or not entidades:
        raise ValueError("hoja SSS sin meses o sin entidades")
    return cols, entidades


def _sss_suma_mes(entidades: list, col: int, solo_prepagas: bool = False) -> tuple:
    """(suma de beneficiarios/usuarios del mes, entidades con dato > 0)."""
    total, n = 0.0, 0
    for codigo, f in entidades:
        if solo_prepagas and codigo < RNAS_PREPAGA_MIN:
            continue
        try:
            v = float(f[col] or 0)
        except (TypeError, ValueError):
            continue
        if v > 0:
            total += v
            n += 1
    return total, n


# ADR-0371 (2026-10-26): propuesta de Marcos, decidida por Juan. El indicador
# deja de puntuar el % de usuarios de prepagas con derivación directa —que
# depende de decisiones individuales que el Gobierno no controla— y pasa a
# medir la IMPLEMENTACIÓN de la libre elección por hitos fechados. El % sigue
# en la tarjeta como dato de contexto y es la prueba del último hito.
OPCION_SALUD_HITOS_PATH = PROJECT_DIR / "data" / "gestion" / "opcion_salud_hitos.json"


def salud_indice(hitos: dict, en_fecha: str, pct_por_mes: dict) -> tuple:
    """Avance 0-100 de la libre elección a `en_fecha` (YYYY-MM-DD).

    Los hitos normativos cuentan si su fecha ya pasó. El de funcionamiento se
    cumple desde el primer mes, no anterior a la derivación directa, en que el
    padrón muestra al menos el umbral de usuarios de prepagas con aportes
    derivados directo. `pct_por_mes` = {YYYY-MM: %}. Devuelve (indice, hitos)."""
    umbral = float(hitos["_meta"]["umbral_funcionamiento_pct"])
    por_clave = {h["clave"]: h for h in hitos["hitos"]}
    desde_derivacion = (por_clave["derivacion_directa"]["fecha"] or "9999-12")[:7]
    cumple = sorted(ym for ym, v in pct_por_mes.items()
                    if v is not None and v >= umbral and ym >= desde_derivacion)
    # Un hito cumplido no se pierde: si el registro ya fechó el funcionamiento
    # (primer mes que cruzó el umbral), manda esa fecha; la serie del padrón
    # sólo la descubre si todavía no está registrada (Codex, 26-oct-2026).
    registrada = por_clave["funcionamiento"].get("fecha")
    fecha_func = registrada or (f"{cumple[0]}-01" if cumple else None)
    estado, total = [], 0.0
    for h in hitos["hitos"]:
        if h["clave"] == "funcionamiento":
            fecha = fecha_func
            hecho = bool(fecha_func and fecha_func[:7] <= en_fecha[:7])
        else:
            fecha = h["fecha"]
            hecho = bool(fecha and fecha <= en_fecha)
        total += h["peso"] if hecho else 0.0
        estado.append({"clave": h["clave"], "hito": h["hito"], "norma": h["norma"],
                       "fecha": fecha, "peso": h["peso"], "cumplido": hecho})
    return round(100.0 * total, 1), estado


def fetch_libertad_opcion_salud() -> dict | None:
    """
    Libertad de opción en salud, contra los XLSX oficiales de la SSS:
    % de los usuarios de medicina prepaga (RNEMP) cuyos aportes van DERIVADOS
    DIRECTO a la prepaga inscripta como Agente del Seguro (RNAS, códigos
    900000+, habilitados por el DNU 70/23). Antes de la reforma este canal no
    existía (todo se triangulaba por una obra social). Expone además el conteo
    de prepagas inscriptas.
    """
    try:
        wb_rnas, anio_rnas = _sss_xlsx(SSS_RNAS_URL)
        ws = wb_rnas[next(h for h in wb_rnas.sheetnames if "RNAS" in h.upper())]
        cols, entidades = _sss_tabla(ws)
        col_rnas = mm_rnas = derivados = prepagas = None
        for col, mm in sorted(cols.items()):
            total_mes, _ = _sss_suma_mes(entidades, col)
            if total_mes > 0:
                col_rnas, mm_rnas = col, mm
        if col_rnas is None:
            raise ValueError("RNAS sin ningún mes con datos")
        derivados, prepagas = _sss_suma_mes(entidades, col_rnas, solo_prepagas=True)

        wb_rnemp, anio_rnemp = _sss_xlsx(SSS_RNEMP_URL)
        ws2 = wb_rnemp[next(h for h in wb_rnemp.sheetnames if "RNEMP" in h.upper())]
        cols2, entidades2 = _sss_tabla(ws2)
        usuarios_prepagas = mm_rnemp = None
        for col, mm in sorted(cols2.items()):
            total_mes, _ = _sss_suma_mes(entidades2, col)
            if total_mes > 0 and f"{anio_rnemp}-{mm}" <= f"{anio_rnas}-{mm_rnas}":
                usuarios_prepagas, mm_rnemp = total_mes, mm
        if not usuarios_prepagas or not derivados:
            raise ValueError("RNAS o RNEMP sin datos del período")

        pct = round(100.0 * derivados / usuarios_prepagas, 1)
        miles = lambda x: f"{x:,.0f}".replace(",", ".")
        fecha = f"{anio_rnas}-{mm_rnas}-01"
        mes_rnas, mes_rnemp = f"{mm_rnas}/{anio_rnas}", f"{mm_rnemp}/{anio_rnemp}"
        hitos = json.loads(OPCION_SALUD_HITOS_PATH.read_text(encoding="utf-8-sig"))
        # El funcionamiento se cumple si el padrón ya cruzó el umbral; con el
        # dato de hoy alcanza para la tarjeta (la serie fecha el primer mes).
        cierre = f"{fecha[:7]}-{calendar.monthrange(int(anio_rnas), int(mm_rnas))[1]:02d}"
        avance, estado = salud_indice(hitos, cierre, {fecha[:7]: pct})
        return {
            "valor":          avance,
            "unidad":         "Avance de la libre elección de cobertura de salud (hitos 0–100)",
            "fuente":         "Boletín Oficial (decreto de necesidad y urgencia 70/2023, Decreto 170/2024, Resolución 3284/2024 de la Superintendencia de Servicios de Salud) · Agencia de Recaudación y Control Aduanero y Superintendencia de Servicios de Salud (trámite de opción de cambio) · Superintendencia de Servicios de Salud — Registro Nacional de Agentes del Seguro de Salud y Registro Nacional de Entidades de Medicina Prepaga, por entidad",
            "hitos":          estado,
            "pct_derivados":  pct,
            "fecha_dato":     fecha,
            "desactualizado": False,
            "derivados":            round(derivados),
            "prepagas_inscriptas":  prepagas,
            "usuarios_prepagas":    round(usuarios_prepagas),
            "fecha_numerador": f"{anio_rnas}-{mm_rnas}-01",
            "fecha_denominador": f"{anio_rnemp}-{mm_rnemp}-01",
            "fuentes_detalle": {
                "rnas": {"url": getattr(wb_rnas, '_cigob_fuente_url', None),
                         "referencia_inactiva": getattr(wb_rnas, '_cigob_referencia_inactiva', False)},
                "rnemp": {"url": getattr(wb_rnemp, '_cigob_fuente_url', None),
                          "referencia_inactiva": getattr(wb_rnemp, '_cigob_referencia_inactiva', False)}},
            "detalle_txt": (f"{sum(1 for h in estado if h['cumplido'])} de {len(estado)} hitos cumplidos. "
                            f"Contexto: {pct} % de los usuarios de prepagas con aportes derivados directo — "
                            f"{miles(derivados)} beneficiarios derivados directo a {prepagas} prepagas "
                            f"inscriptas ({mes_rnas}) / {miles(usuarios_prepagas)} usuarios de "
                            f"prepagas (RNEMP {mes_rnemp}); canal inexistente pre-DNU 70/23"
                            + (". El portal referencia RNEMP con un enlace inactivo; el archivo público responde."
                               if getattr(wb_rnemp, '_cigob_referencia_inactiva', False) else "")),
        }
    except Exception as e:
        _warn("libertad_opcion_salud", e)
        return None


# ── D5: protocolo antipiquetes — Diagnóstico Político (ADR-0025) ──────────────

DP_PIQUETES_PATH = PROJECT_DIR / "data" / "gestion" / "dp_piquetes.json"
# Detector de cierres nuevos (revisión del 15/16-nov-2026). El sitio de la
# consultora se rehízo en 2026: la sección «Monitoreos» da 404 y el contenido
# nuevo (un CMS, Sanity) no tiene nada de piquetes. Desde 2023 el cierre anual
# sale en enero por prensa (el de 2025: La Nación, 13-ene-2026, «Los piquetes se
# redujeron 52,7%…»). El detector busca en Google Noticias las notas que citan a
# Diagnóstico Político y piquetes: una nota publicada desde el 1 de enero del año
# siguiente al próximo cierre, o que nombra un año posterior al último anclaje,
# avisa para cargarlo en el store.
DP_NOTICIAS_RSS = ("https://news.google.com/rss/search?q=%22Diagn%C3%B3stico+Pol%C3%ADtico%22"
                   "+piquetes&hl=es-419&gl=AR&ceid=AR:es-419")


def anios_de_piquetes_dp(texto: str) -> set[int]:
    """Años de piquetes que anuncia un texto: «3.893 piquetes en 2025»,
    «piquetes 2025» o una URL «/3-893-piquetes-2025-...»."""
    return {int(a) for a in re.findall(r"piquetes[\s-]+(?:en[\s-]+)?(20\d{2})", texto, re.I)}


def cierres_nuevos_dp(rss: str, ultimo_anclaje: int) -> list[tuple[str, str]]:
    """[(fecha ISO, título)] de las notas del RSS que anuncian un cierre
    posterior a `ultimo_anclaje`: publicadas desde el 1 de enero de
    ultimo_anclaje + 2 (el cierre de ultimo_anclaje + 1 sale en enero de ese
    año) o con un año de piquetes posterior en el título."""
    import html as _html
    from email.utils import parsedate_to_datetime
    desde = datetime(ultimo_anclaje + 2, 1, 1).date()
    out = []
    for item in re.findall(r"<item>(.*?)</item>", rss, re.S):
        t = re.search(r"<title>(.*?)</title>", item, re.S)
        f = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
        if not t or not f:
            continue
        titulo = _html.unescape(t.group(1)).strip()
        try:
            fecha = parsedate_to_datetime(f.group(1).strip()).date()
        except (TypeError, ValueError):
            continue
        if fecha >= desde or any(a > ultimo_anclaje for a in anios_de_piquetes_dp(titulo)):
            out.append((fecha.isoformat(), titulo))
    return sorted(out)          # la primera nota del año suele ser el cierre


def fetch_protocolo_antipiquetes() -> dict | None:
    """
    IRPC automático (ADR-0025): reducción % de cortes en la CIUDAD DE BUENOS
    AIRES vs 2023, con los anclajes ANUALES PÚBLICOS de Diagnóstico Político
    (consultora privada; su definición de piquete coincide con la Res. 943/23).
    ADR-0405 lo había pasado al total nacional; ADR-0408 lo devuelve a la
    Ciudad por decisión previa de Juan. La base 2023 de la Ciudad (931) es
    estimada desde una participación redondeada, y así se declara. Los totales
    nacionales quedan en el store como contexto y no puntúan. Anclajes curados
    con fuente en data/gestion/dp_piquetes.json. Además busca en Google
    Noticias las notas que citan a la consultora como DETECTOR: si aparece un
    cierre nuevo, avisa para actualizar el store.
    """
    try:
        dp = json.loads(DP_PIQUETES_PATH.read_text(encoding="utf-8-sig"))
        caba = {int(k): int(v) for k, v in dp["caba"].items()}
        base = caba[2023]
        ult = max(caba)
        irpc = round((1.0 - caba[ult] / base) * 100.0, 1)

        # Detector de cierres nuevos (no fatal): notas de prensa que citan a
        # Diagnóstico Político con un cierre posterior al último anclaje.
        advertencia = ""
        try:
            r = requests.get(DP_NOTICIAS_RSS, headers=HTTP_HEADERS, timeout=30)
            r.raise_for_status()
            if "<item>" not in r.text:
                raise ValueError("la búsqueda de noticias no devolvió notas")
            nuevos = cierres_nuevos_dp(r.text, ult)
            if nuevos:
                fecha, titulo = nuevos[0]
                advertencia = (f"La prensa publicó un relevamiento nuevo de Diagnóstico Político "
                               f"(«{titulo}», {fecha}); el anclaje publicado sigue en {ult}.")
                print(f"  [AVISO] Diagnóstico Político: posible cierre posterior a {ult} "
                      f"(«{titulo}», {fecha}): actualizar data/gestion/dp_piquetes.json")
        except Exception:
            advertencia = "No se pudo verificar si el portal publicó anclajes más recientes."

        return {
            "valor":          irpc,
            "unidad":         "% de reducción de cortes por manifestación en la Ciudad de Buenos Aires frente a 2023",
            "fuente":         "Diagnóstico Político (consultora privada) — monitoreos públicos de piquetes",
            "fecha_dato":     f"{ult}-12-31",
            "desactualizado": False,
            "componentes":    {"caba_2023": base, f"caba_{ult}": caba[ult]},
            "advertencia_fuente": advertencia,
            "detalle_txt":    (f"{caba[ult]} cortes en la Ciudad de Buenos Aires en {ult} frente a {base} en 2023"
                               " (Diagnóstico Político, consultora privada; base 2023 estimada"
                               " desde una participación redondeada)"
                               + (f" · {advertencia}" if advertencia else "")),
        }
    except Exception as e:
        _warn("protocolo_antipiquetes", e)
        return None


# ── D5 (contexto): protestas en CABA — ACLED (ADR-0017) ───────────────────────
# ACLED (acleddata.com) publica para miembros un agregado SEMANAL × provincia ×
# tipo de evento (archivo XLSX regional, actualizado semanalmente). El nivel
# "Open" de la cuenta no habilita la API de eventos (403) pero SÍ este archivo,
# vía sesión web (login Drupal). CABA cubierta desde 2018 → línea base 2023
# real. OJO: ACLED cuenta EVENTOS DE PROTESTA (marchas, concentraciones), no
# cortes de calle — complementa a protocolo_antipiquetes (que mide cortes, DP)
# y expone el contraste: la protesta no bajó, se reconvirtió a marcha sin corte.
# Atribución obligatoria: datos de ACLED (acleddata.com).

ACLED_LOGIN_URL = "https://acleddata.com/user/login"
ACLED_AGG_PAGE  = "https://acleddata.com/aggregated/aggregated-data-latin-america-caribbean"
PROTESTAS_STORE_PATH = PROJECT_DIR / "data" / "gestion" / "protestas_caba.json"


def _acled_credenciales() -> tuple | None:
    """(usuario, contraseña) de ACLED: env ACLED_USERNAME/ACLED_PASSWORD (CI)
    o .env local gitignored."""
    user = os.environ.get("ACLED_USERNAME")
    pwd  = os.environ.get("ACLED_PASSWORD")
    if not (user and pwd) and ENV_PATH.exists():
        pares = {}
        for linea in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, _, v = linea.partition("=")
                pares[k.strip()] = v.strip().strip('"').strip("'")
        user = user or pares.get("ACLED_USERNAME")
        pwd  = pwd or pares.get("ACLED_PASSWORD")
    return (user, pwd) if user and pwd else None


# ── Cortes en CABA vía API de EVENTOS de ACLED (cuenta académica UBA) ─────────
# La cuenta 69pi...@campus.economicas.uba.ar autentica OK pero nació con nivel
# Open (la API de eventos da 403). El perfil quedó Academic/UBA, que es lo que
# ACLED reevalúa de forma asíncrona. Este colector es AUTO-DESTRABANTE: corre
# cada noche en el pipeline, y el día que el nivel pase a Research construye
# solo la serie de cortes sin tocar código. Nivel Research = eventos con ~12
# meses de rezago: suficiente para el baseline 2023 y la validación de los
# anclajes DP (ADR-0025); el numerador vivo del IRPC sigue siendo DP.
ACLED_OAUTH_URL = "https://acleddata.com/oauth/token"
ACLED_READ_URL  = "https://acleddata.com/api/acled/read"
ACLED_CORTES_STORE = PROJECT_DIR / "data" / "gestion" / "acled_cortes.json"
# memo por proceso del store de protestas (ver actualizar_protestas_caba)
_PROTESTAS_STORE_MEMO: dict | None = None
# vocabulario de bloqueo en las notas (ACLED codifica en inglés)
ACLED_CORTES_KEYWORDS = ("block", "picket", "barricad", "roadblock", "corte", "piquete")


def _acled_uba_credenciales() -> tuple | None:
    """(usuario, contraseña) de la cuenta ACLED académica: env o .env
    ACLED_UBA_USERNAME/ACLED_UBA_PASSWORD."""
    user = os.environ.get("ACLED_UBA_USERNAME")
    pwd  = os.environ.get("ACLED_UBA_PASSWORD")
    if not (user and pwd) and ENV_PATH.exists():
        pares = {}
        for linea in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, _, v = linea.partition("=")
                pares[k.strip()] = v.strip().strip('"').strip("'")
        user = user or pares.get("ACLED_UBA_USERNAME")
        pwd  = pwd or pares.get("ACLED_UBA_PASSWORD")
    return (user, pwd) if user and pwd else None


def actualizar_acled_cortes() -> None:
    """Intenta la API de eventos con la cuenta UBA; con nivel Open (403) se
    saltea informando, con Research pagina los eventos de protesta de CABA
    (2018→hoy), cuenta por mes los que mencionan bloqueo en las notas y guarda
    data/gestion/acled_cortes.json con la comparación anual contra los
    anclajes DP. No puntúa: es el store de validación del IRPC."""
    creds = _acled_uba_credenciales()
    if not creds:
        print("[INFO] gestion.acled_cortes: sin credenciales ACLED_UBA_*. Salteado.")
        return
    user, pwd = creds
    try:
        r = requests.post(ACLED_OAUTH_URL,
                          data={"username": user, "password": pwd,
                                "grant_type": "password", "client_id": "acled",
                                "scope": "authenticated"},
                          headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        if r.status_code != 200:
            print(f"[WARN] gestion.acled_cortes: OAuth {r.status_code}. Salteado.")
            return
        H = {"Authorization": f"Bearer {r.json()['access_token']}",
             "User-Agent": "Mozilla/5.0"}
        # Desde fines de oct-2026 la API no acepta `page` (400): pagina con el
        # `next_cursor` de cada respuesta, que se omite en el primer pedido.
        eventos, pagina, cursor = [], 1, None
        while pagina <= 40:
            params = {"country": "Argentina",
                      "admin1": "Ciudad Autonoma de Buenos Aires",
                      "event_date": "2018-01-01|2030-01-01",
                      "event_date_where": "BETWEEN",
                      "limit": 1000}
            if cursor:
                params["cursor"] = cursor
            r2 = requests.get(ACLED_READ_URL, params=params, headers=H, timeout=120)
            if r2.status_code == 403:
                print("[INFO] gestion.acled_cortes: la cuenta UBA sigue en nivel Open "
                      "(403 en eventos); se reintenta en la próxima corrida.")
                return
            r2.raise_for_status()
            cuerpo = r2.json()
            lote = cuerpo.get("data", [])
            if not lote:
                break
            eventos.extend(lote)
            cursor = cuerpo.get("next_cursor")
            if not cursor:
                break
            pagina += 1
        if not eventos:
            print("[WARN] gestion.acled_cortes: API de eventos accesible pero vacía.")
            return
        mensual: dict = {}
        for e in eventos:
            ym = str(e.get("event_date", ""))[:7]
            if not ym:
                continue
            fila = mensual.setdefault(ym, {"eventos": 0, "cortes": 0})
            fila["eventos"] += 1
            notas = str(e.get("notes", "")).lower()
            if any(k in notas for k in ACLED_CORTES_KEYWORDS):
                fila["cortes"] += 1
        anual = {}
        for ym, fila in mensual.items():
            a = anual.setdefault(ym[:4], {"eventos": 0, "cortes": 0})
            a["eventos"] += fila["eventos"]
            a["cortes"] += fila["cortes"]
        dp = {}
        if DP_PIQUETES_PATH.exists():
            dp = json.loads(DP_PIQUETES_PATH.read_text(encoding="utf-8-sig")).get("caba", {})
        store = {
            "_meta": {
                "fuente": "Armed Conflict Location & Event Data (ACLED, acleddata.com) — API de eventos, cuenta académica de la Universidad de Buenos Aires",
                "descargado": datetime.now().strftime("%Y-%m-%d"),
                "criterio": f"cortes = notas con {ACLED_CORTES_KEYWORDS}",
                "nota": ("Serie de VALIDACIÓN de los anclajes DP (no puntúa). "
                         "Nivel Research = eventos con ~12 meses de rezago."),
                "dp_caba": dp,
            },
            "anual": anual,
            "mensual": dict(sorted(mensual.items())),
        }
        ACLED_CORTES_STORE.write_text(
            json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
        comparacion = " · ".join(
            f"{a}: ACLED {anual[a]['cortes']} cortes vs DP {dp.get(a, '—')}"
            for a in sorted(anual) if a in {str(k) for k in dp} or a >= "2023")
        print(f"[OK] gestion.acled_cortes: ¡NIVEL RESEARCH ACTIVO! {len(eventos)} eventos "
              f"→ {ACLED_CORTES_STORE.name} | {comparacion}")
    except Exception as e:
        print(f"[WARN] gestion.acled_cortes: {e}. Salteado.")


def actualizar_protestas_caba() -> dict | None:
    """Baja el agregado semanal LatAm de ACLED (sesión web), filtra Argentina ×
    Protests/Riots, agrega por mes — CABA ("mensual") y país entero
    ("mensual_nacional", ADR-0052: insumo de conflictividad_nacional del ITCP)
    — y guarda ambas series en el store versionado (así descargar_series no
    re-baja los ~8 MB). Devuelve el store completo.

    Memo por proceso: politica.py consume este store dos veces por corrida
    (conflictividad_nacional y protestas_caba de contexto) y gestion.py una —
    sin el memo, cada llamada re-bajaría el XLSX de ~8 MB."""
    global _PROTESTAS_STORE_MEMO
    if _PROTESTAS_STORE_MEMO is not None:
        return _PROTESTAS_STORE_MEMO
    creds = _acled_credenciales()
    if not creds:
        print("[WARN] gestion.protestas_caba: sin credenciales ACLED_*. Salteado.")
        return None
    import openpyxl
    user, pwd = creds
    try:
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        r = s.get(ACLED_LOGIN_URL, timeout=HTTP_TIMEOUT)
        m = re.search(r'name="form_build_id" value="([^"]+)"', r.text)
        if not m:
            raise ValueError("login ACLED: form_build_id no encontrado")
        s.post(ACLED_LOGIN_URL, data={"name": user, "pass": pwd, "form_build_id": m.group(1),
                                      "form_id": "user_login_form", "op": "Log in"},
               timeout=HTTP_TIMEOUT)
        page = s.get(ACLED_AGG_PAGE, timeout=HTTP_TIMEOUT).text
        m = re.search(r'href="(https://acleddata\.com/system/files/[^"]+aggregated_data[^"]+\.xlsx)"', page)
        if not m:
            raise ValueError("página de agregados ACLED sin link .xlsx (¿sesión no logueada?)")
        url_xlsx = m.group(1)
        content = s.get(url_xlsx, timeout=300).content

        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
        ws = wb[wb.sheetnames[0]]
        ws.reset_dimensions()   # el export trae dimensiones rotas (dice 1×1)
        filas = ws.iter_rows(values_only=True)
        cabecera = next(filas)
        if tuple(cabecera[:7]) != ('WEEK','REGION','COUNTRY','ADMIN1','EVENT_TYPE','SUB_EVENT_TYPE','EVENTS'):
            raise ValueError('Agregado ACLED con columnas incompatibles')
        mensual: dict = {}
        nacional: dict = {}
        hasta = None
        for f in filas:
            if not f or len(f) < 7 or not isinstance(f[0], datetime):
                continue
            # El corte es del archivo, no de la última protesta de Argentina:
            # una semana sin eventos no puede atrasar la cobertura declarada.
            hasta = max(hasta, f[0].date()) if hasta else f[0].date()
            if str(f[2]) != "Argentina":
                continue
            if str(f[4]) not in ("Protests", "Riots"):
                continue
            ym = f[0].strftime("%Y-%m")
            n = int(f[6] or 0)
            nacional[ym] = nacional.get(ym, 0) + n
            if "Ciudad" in str(f[3]):
                mensual[ym] = mensual.get(ym, 0) + n
        if not mensual:
            raise ValueError("agregado ACLED sin filas de CABA")
        store = {"_meta": {"descripcion": ("Eventos de protesta (Protests+Riots) agrupados por mes de inicio de semana, del "
                                           "agregado semanal de ACLED (acleddata.com): 'mensual' "
                                           "= CABA (card de contexto de gestión), "
                                           "'mensual_nacional' = Argentina entera (insumo de "
                                           "conflictividad_nacional del ITCP, ADR-0052). "
                                           "Atribución: datos de ACLED."),
                           "actualizado": date.today().isoformat(),
                           "hasta_semana": hasta.isoformat(),
                           "fuente_xlsx": url_xlsx},
                 "mensual": {ym: mensual[ym] for ym in sorted(mensual)},
                 "mensual_nacional": {ym: nacional[ym] for ym in sorted(nacional)}}
        from acled_calendario import cobertura_hasta
        store['_meta']['cobertura_hasta'] = cobertura_hasta(store).isoformat()
        store['_meta']['convencion_mes'] = 'mes del sábado inicial; semanas sábado–viernes sin dividir'
        PROTESTAS_STORE_PATH.write_text(
            json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
        _PROTESTAS_STORE_MEMO = store
        return store
    except Exception as e:
        _warn("protestas_caba (descarga ACLED)", e)
        return None


def fetch_protestas_caba() -> dict | None:
    """
    CONTEXTO (no integra el ITCG): eventos de protesta en CABA según ACLED,
    acumulado 12 meses (sin el mes parcial del archivo), contra el total 2023.
    Mide protesta callejera (marchas, concentraciones), NO cortes: leído junto
    a protocolo_antipiquetes expone si la protesta cayó o solo se reconvirtió.
    """
    try:
        store = actualizar_protestas_caba()
        descarga_exitosa = store is not None
        if store is None and PROTESTAS_STORE_PATH.exists():
            store = json.loads(PROTESTAS_STORE_PATH.read_text(encoding="utf-8"))
        if not store:
            return None
        from acled_calendario import serie_12m
        calculo = serie_12m(store, "mensual")
        ultimo = calculo["puntos"][-1]
        ult12, base_2023 = ultimo["acum_12m"], calculo["base_2023"]
        var = ultimo["variacion"]
        return {
            "valor":          ult12,
            "unidad":         "eventos de protesta en 12 meses (CABA, ACLED)",
            "fuente":         "Armed Conflict Location & Event Data (ACLED) — agregado semanal por provincia (acleddata.com)",
            "fecha_dato":     ultimo["fecha"],
            "cobertura_hasta": calculo["cobertura_hasta"],
            "referencia_temporal": "mes de inicio de las semanas ACLED",
            "desactualizado": not descarga_exitosa,
            "obtenido_en": store["_meta"]["actualizado"],
            "eventos_2023":   base_2023,
            "var_vs_2023":    var,
            "detalle_txt": (f"{ult12} eventos en 12 meses (grupos hasta {ultimo['fecha'][:7]}) frente a {base_2023} en la base 2023"
                            + (f" ({var:+.1f}%)".replace(".", ",") if var is not None else "")
                            + " — semanas sábado–viernes agrupadas por su mes de inicio. "
                              "Cuenta marchas y concentraciones, no cortes: contrastar con el protocolo"),
        }
    except Exception as e:
        _warn("protestas_caba", e)
        return None


# ── Scoring (ITCG — Paramétrica CIGOB jul-2026) ───────────────────────────────

def calcular_itcg_cinturon(indicadores: dict) -> dict | None:
    """ITCG 0-100 (ver scripts/itcg.py) sobre los indicadores del índice.
    Overrides del analista vigentes para el mes corriente en
    data/gestion/ajustes_itcg.json (con justificación y vencimiento)."""
    periodo = datetime.now().strftime("%Y-%m")
    ajustes = itcg.cargar_ajustes(AJUSTES_PATH, periodo)
    valores = {}
    for nombre in itcg.BANDAS_ITCG:
        v = indicadores.get(nombre, {}).get("valor")
        valores[nombre] = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    return itcg.calcular_itcg(valores, ajustes)


def anotar_indicadores(indicadores: dict, resultado: dict | None) -> None:
    """Marca cada indicador con su rol en el ITCG: los del índice llevan
    puntaje, dimensión y peso efectivo; el resto queda como contexto."""
    por_indicador = {}
    if resultado:
        for dkey, dim in resultado["dimensiones"].items():
            for ikey, info in dim["indicadores"].items():
                por_indicador[ikey] = {
                    "en_indice": True,
                    "dimension": dkey,
                    "puntaje_itcg": info["puntaje_aplicado"],
                    "puntaje_banda": info["puntaje_banda"],
                    "peso_efectivo": info["peso_efectivo"],
                }
    for nombre, ind in indicadores.items():
        if nombre in por_indicador:
            ind.update(por_indicador[nombre])
        else:
            ind["en_indice"] = nombre in itcg.BANDAS_ITCG  # del índice pero sin dato
            if nombre in itcg.INDICADORES_CONTEXTO:
                ind["en_indice"] = False
        # Las promesas cumplidas se muestran pero no puntúan (ADR-0100). Se
        # marcan SIEMPRE, hayan entrado o no por por_indicador.
        if nombre in itcg.INDICADORES_CUMPLIDOS:
            meta_cumplido = dict(itcg.INDICADORES_CUMPLIDOS[nombre])
            ind["en_indice"] = False
            # conserva su dimensión para poder mostrarse junto a sus pares
            ind["dimension"] = meta_cumplido.get("dimension")
            ind["cumplido"] = meta_cumplido
        # Retirados del índice por decisión editorial, no por techo alcanzado
        # (ADR-0186): mismo mecanismo, motivo distinto — se marcan SIEMPRE,
        # igual que las cumplidas.
        if nombre in itcg.INDICADORES_SUSPENDIDOS:
            meta_susp = dict(itcg.INDICADORES_SUSPENDIDOS[nombre])
            ind["en_indice"] = False
            ind["dimension"] = meta_susp.get("dimension")
            ind["suspendido"] = meta_susp


def calcular_score(indicadores: dict) -> float:
    """Tensión 0-10 del cinturón, derivada del ITCG: (100 − ITCG) / 10.
    Sin ningún indicador del índice disponible, devuelve 5.0 (neutro)."""
    resultado = calcular_itcg_cinturon(indicadores)
    return itcg.tension_de_itcg(resultado["valor"]) if resultado else 5.0


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    cache_anterior = load_cache()
    manuales       = load_manuales()

    # sonda auto-destrabante: cortes CABA vía eventos ACLED (cuenta UBA).
    # Mientras el nivel sea Open se saltea con un INFO; nunca corta la corrida.
    actualizar_acled_cortes()

    indicadores: dict = {}
    frescos_auto = 0

    # cepo primero: su brecha alimenta el componente cambiario del ILCE.
    cepo = fetch_cepo_mulc()
    brecha = float(cepo["valor"]) if cepo and isinstance(cepo.get("valor"), (int, float)) else None

    auto_fetchers = {
        "cepo_mulc":                    lambda: cepo,
        "apertura_comercial":           lambda: fetch_apertura_comercial(brecha),
        "desregulacion_normativa":      fetch_desregulacion_normativa,
        "reduccion_estado":             fetch_reduccion_estado,
        "gasto_funcionamiento":         fetch_gasto_funcionamiento,
        "masa_salarial":                fetch_masa_salarial,
        "reestructuracion_organismos":  fetch_reestructuracion_organismos,
        "fal_modernizacion_laboral":    fetch_fal_modernizacion_laboral,
        "litigiosidad_laboral":         fetch_litigiosidad_laboral,
        "siniestralidad_laboral":       fetch_siniestralidad_laboral,
        "juicios_trabajo_capital":      fetch_juicios_trabajo_capital,
        "privatizaciones":              fetch_privatizaciones,
        "rigi_inversiones":             fetch_rigi_inversiones,
        "concesiones_infraestructura":  fetch_concesiones_infraestructura,
        "asistencia_directa":           fetch_asistencia_directa,
        "protocolo_antipiquetes":       fetch_protocolo_antipiquetes,
        "libertad_opcion_salud":        fetch_libertad_opcion_salud,
        "alertas_manifestacion":        fetch_alertas_manifestacion,
        "protestas_caba":               fetch_protestas_caba,
    }

    for nombre in INDICADORES_ESPERADOS:
        resultado = None
        if nombre in auto_fetchers:
            resultado = auto_fetchers[nombre]()

        if resultado is not None and resultado.get("valor") is not None:
            indicadores[nombre] = _sellar(resultado)
            if not resultado.get("desactualizado"):
                frescos_auto += 1
        else:
            fallback = _manual_entry(nombre, manuales, cache_anterior)
            indicadores[nombre] = fallback or {
                "valor":          None,
                "unidad":         "",
                "fuente":         "pendiente",
                "fecha_dato":     "",
                "desactualizado": True,
            }

    resultado_itcg = calcular_itcg_cinturon(indicadores)
    anotar_indicadores(indicadores, resultado_itcg)
    score = itcg.tension_de_itcg(resultado_itcg["valor"]) if resultado_itcg else 5.0

    payload = {
        "cinturon":     CINTURON,
        "generated_at": datetime.now().isoformat(),
        "score":        score,
        "itcg":         resultado_itcg,
        "indicadores":  indicadores,
    }
    save_cache(payload)

    total      = len(INDICADORES_ESPERADOS)
    total_auto = len(auto_fetchers)
    con_datos  = sum(1 for v in indicadores.values() if v and v.get("valor") is not None)
    itcg_txt   = resultado_itcg["valor"] if resultado_itcg else "—"
    print(f"[OK] {CINTURON}: ITCG={itcg_txt} score={score} "
          f"auto_frescos={frescos_auto}/{total_auto} con_datos={con_datos}/{total}")

    if frescos_auto == total_auto:
        sys.exit(0)
    elif frescos_auto > 0:
        sys.exit(1)
    else:
        sys.exit(2)


if __name__ == "__main__":
    main()
