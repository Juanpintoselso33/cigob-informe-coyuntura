"""Recaudación del último mes desde la planilla de prensa de Economía (ADR-0461).

La Dirección Nacional de Investigaciones y Análisis Fiscal cuelga el cuadro del
mes el día del comunicado (primer día hábil del mes siguiente). datos.gob.ar
copia los mismos números semanas después: noviembre de 2026 salió el 1-dic y al
1-ene la API seguía en octubre. Este módulo completa la serie de la API con los
meses que la planilla ya tiene, con la misma regla que el resultado primario
(`imig_hacienda`, ADR-0443): si en un mes común no coinciden, no se cose.

Cada planilla trae tres meses: el del comunicado, el anterior y el mismo del año
pasado. Los dos últimos sirven de control contra la API.
"""
from __future__ import annotations

import io
import re
from functools import lru_cache
from urllib.parse import urljoin, urlparse

import openpyxl
import requests
from bs4 import BeautifulSoup

from imig_hacienda import MESES, _norm, coser

PAGINA = "https://www.argentina.gob.ar/economia/ingresospublicos/dniaf/recaudacion"
# Serie de datos.gob.ar → fila del cuadro «Recaudación tributaria».
SERIES = {
    "172.3_SOTAL_DDGI_M_0_0_12": "subtotal dgi",
    "172.3_SOTAL_DDGA_M_0_0_12": "subtotal dga",
    "172.3_TL_RECAION_M_0_0_17": "total recursos tributarios",
    "142.3_IVA_D_2001_M_7": "iva dgi",
    "142.3_CREDI_2001_M_24": "creditos y debitos en cta. cte.",
    "142.3_DEREC_2001_M_20": "derechos de exportacion",
    "142.3_DEREC_2001_M_26": "derechos de importacion y tasa estadistica",
}
SEGURIDAD_SOCIAL = "sistema seguridad social"
ABREVIADOS = {m[:3]: n for m, n in MESES.items()} | {"set": 9}
CABECERA = re.compile(r"([a-z]{3,10})\.?\s*['’´`]\s*(\d{2})")
HEADERS = {"User-Agent": "Mozilla/5.0"}


def _archivo(href: str) -> str | None:
    url = urljoin(PAGINA, href)
    p = urlparse(url)
    ok = (p.netloc == "www.argentina.gob.ar" and p.path.startswith("/sites/default/files/")
          and p.path.lower().endswith(".xlsx"))
    return url if ok else None


def descubrir(html: str) -> tuple[str, str | None]:
    """(planilla del último mes, página con las del año). Los nombres de archivo no
    siguen ninguna regla: se va por el texto del enlace («Último: noviembre 2026»)."""
    ultimo = anual = None
    for a in BeautifulSoup(html, "html.parser").select("a[href]"):
        texto = _norm(a.get_text())
        if ultimo is None and texto.startswith("ultimo"):
            ultimo = _archivo(a["href"])
        elif anual is None and re.fullmatch(r"20\d\d", texto):
            url = urljoin(PAGINA, a["href"])
            if url.startswith("https://www.argentina.gob.ar/economia/ingresospublicos/"):
                anual = url
    if not ultimo:
        raise ValueError("No se encontró la planilla del último mes de recaudación")
    return ultimo, anual


def del_anio(html: str) -> list[str]:
    """Las planillas mensuales de la página del año, de la última a la primera."""
    urls = [(MESES[_norm(a.get_text())], _archivo(a["href"]))
            for a in BeautifulSoup(html, "html.parser").select("a[href]")
            if _norm(a.get_text()) in MESES]
    return [u for _, u in sorted(urls, key=lambda x: x[0], reverse=True) if u]


def parsear(contenido: bytes) -> dict[str, dict[str, float]]:
    """{fila: {AAAA-MM: millones de pesos}} de las columnas de nivel del cuadro."""
    hojas = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True).worksheets
    filas = list(hojas[0].iter_rows(values_only=True))
    columnas: dict[int, str] = {}
    for r in filas:
        # «Nov. '26» es un nivel; «Nov. '26 /» y «Ene-Nov '26» no lo son.
        cab = {j: CABECERA.fullmatch(_norm(x)) for j, x in enumerate(r) if isinstance(x, str)}
        cab = {j: f"20{m[2]}-{ABREVIADOS[m[1][:3]]:02d}" for j, m in cab.items()
               if m and m[1][:3] in ABREVIADOS}
        if len(cab) >= 2:
            columnas = cab
            break
    if not columnas or len(set(columnas.values())) != len(columnas):
        raise ValueError("Sin fila de meses, o con meses repetidos, en el cuadro de recaudación")
    buscadas = set(SERIES.values()) | {SEGURIDAD_SOCIAL}
    salida: dict[str, dict[str, float]] = {}
    for r in filas:
        etiqueta = next((_norm(x) for x in r if isinstance(x, str) and x.strip()), "")
        etiqueta = re.sub(r"(\s*\(\d+\))+$", "", etiqueta)          # llamadas a notas
        if etiqueta in buscadas and etiqueta not in salida:
            valores = {ym: float(r[j]) for j, ym in columnas.items()
                       if isinstance(r[j], (int, float))}
            if len(valores) == len(columnas):
                salida[etiqueta] = valores
    faltan = buscadas - set(salida)
    if faltan:
        raise ValueError(f"Filas ausentes en el cuadro de recaudación: {sorted(faltan)}")
    for ym, total in salida["total recursos tributarios"].items():
        partes = sum(salida[f][ym] for f in ("subtotal dgi", "subtotal dga", SEGURIDAD_SOCIAL))
        if abs(partes - total) > 1:
            raise ValueError(f"El cuadro de recaudación no cierra en {ym}: {partes} contra {total}")
    return salida


def _bajar(url: str) -> requests.Response:
    r = requests.get(url, timeout=60, headers=HEADERS)
    r.raise_for_status()
    return r


@lru_cache(maxsize=1)
def planilla() -> dict[str, dict[str, float]]:
    """Las tres últimas planillas juntas. La más nueva manda: trae el mes anterior
    revisado. Las de la página del año son un refuerzo y pueden faltar."""
    ultimo, anual = descubrir(_bajar(PAGINA).text)
    filas = parsear(_bajar(ultimo).content)
    try:
        previas = [u for u in del_anio(_bajar(anual).text) if u != ultimo][:2] if anual else []
        for url in previas:
            for fila, valores in parsear(_bajar(url).content).items():
                filas[fila] = valores | filas[fila]
    except Exception as e:  # noqa: BLE001
        print(f"  [Recaudación] sólo la planilla del último mes ({e})")
    return filas


def con_planilla(series_id: str, filas_api: list, limit: int) -> list:
    """Las filas de la API más los meses posteriores de la planilla. Si la planilla
    falla o no coincide, quedan las de la API y se avisa en el log."""
    if series_id not in SERIES:
        return filas_api
    try:
        return coser(filas_api, planilla()[SERIES[series_id]], limit, "Planilla de recaudación")
    except Exception as e:  # noqa: BLE001
        print(f"  [Recaudación] {SERIES[series_id]}: se usa sólo datos.gob.ar ({e})")
        return filas_api
