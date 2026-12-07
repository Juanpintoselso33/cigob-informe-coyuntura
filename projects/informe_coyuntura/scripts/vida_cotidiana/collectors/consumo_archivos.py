"""Series de consumo de los hogares que bajan de archivos CSV grandes y sólo guardan agregados (ADR-0447).

Se guardan con el registro común (`consumo_registro`) y NO se publican ni puntúan:

* `naftas_al_publico` / `gasoil_al_publico`: volumen vendido en estaciones de servicio
  (Secretaría de Energía, Res. 1104/04, recurso «Volumenes en EESS»), en m³.
* `garrafa_glp`: toneladas de GLP en garrafas vendidas por fraccionadores (Secretaría de Energía).
* `viajes_sube`, `viajes_sube_colectivo`, `viajes_sube_tren`, `viajes_sube_subte`: transacciones
  SUBE por mes, en millones (Secretaría de Transporte).

Los CSV se leen en streaming (nunca se guardan ni se cargan enteros): lo único que queda
es el agregado mensual. Cada grupo está protegido: si una fuente cae, las otras siguen.

Reglas que existen porque la fuente las pide (verificadas el 4-dic-2026):

* **Mes incompleto.** Se descarta el mes en curso y todo mes cuyo valor sea menor a 25 % de la
  mediana de los 12 meses anteriores (oct-2026 de GLP traía 184 t contra ~55.000 de un mes
  entero). SUBE: sólo cuentan los meses con todos los días y con menos de 2 % de las
  transacciones marcadas DATO_PRELIMINAR (ver TOPE_PRELIMINAR).
* **Combustibles: unidades rotas.** La columna `vol_m3` mezcla m³ con otra escala fila por
  fila (YPF Formosa nafta súper: ~3.500 en 2023, ~450.000 desde oct-2024, 183 en oct-2026)
  y el total nacional de naftas al público salta de ~0,8 M m³ a 9-19 M desde 2022-09. Por eso
  se exige que los últimos 12 meses estén todos dentro de una banda plausible; si no, la serie
  NO se guarda (no hay dato antes que un dato inventado).
"""
from __future__ import annotations

import calendar
import csv
import logging
import os
import re
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Callable, Iterable

import requests

from . import consumo_registro as reg

logger = logging.getLogger(__name__)

HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CIGOB-Monitor/1.0)"}
HTTP_TIMEOUT = (30, 120)

PAGINA_1104 = "https://datos.energia.gob.ar/dataset/precios-eess---resolucion-1104-04"
URL_1104 = ("https://datos.energia.gob.ar/dataset/64e4aff8-2dba-454d-82c0-becaeae45a2d/resource/"
            "c75434d8-cccf-457e-a625-0b8db3b884cf/download/volumenes_en_eess.csv")
ARCHIVO_1104 = "volumenes_en_eess.csv"
PAGINA_GLP = "https://datos.energia.gob.ar/dataset/ventas-glp"
URL_GLP = ("https://datos.energia.gob.ar/dataset/229d39df-ef54-4fff-b6a7-a5ff031d76bb/resource/"
           "c4d32f02-95c2-4794-86c9-2569dbc8cc47/download/ventas_de_fraccionadores_de_glp.csv")
ARCHIVO_GLP = "ventas_de_fraccionadores_de_glp.csv"
URL_SUBE = "https://archivos-datos.transporte.gob.ar/upload/Dat_Ab_Usos/dat-ab-usos-{anio}.csv"
SUBE_DESDE = 2020
# Un mes se descarta si más de 2 % de sus transacciones vienen marcadas preliminares. La fuente deja
# unas pocas filas sueltas en «SI» en meses viejos (oct-2026: 15 filas, 0,09 %), así que «ningún día
# preliminar» descartaría casi todo el año; los meses recientes enteros en «SI» (nov, dic) sí caen.
TOPE_PRELIMINAR = 0.02

UMBRAL_PARCIAL = 0.25
VENTANA_PARCIAL = 12
# Bandas plausibles (m³/mes, ventas al público): ver la nota de unidades del módulo.
BANDAS = {"naftas": (300_000, 1_300_000), "gasoil": (250_000, 1_200_000)}
MESES_CONTINUOS = 12
MAX_ATRASO_MESES = 3

META_NAFTAS = {
    "clave": "naftas_al_publico", "nombre": "Naftas vendidas al público (estaciones de servicio)",
    "fuente": "Secretaría de Energía, Res. 1104/04 (datos.energia.gob.ar)", "unidad": "m³",
    "frecuencia": "mensual", "hogares": True,
    "nota": "Súper + premium, canal «Al público». Proxy del consumo de los hogares: incluye autos de "
            "empresas y de turistas. Sólo se guarda si la fuente trae volúmenes plausibles (ver módulo)."}
META_GASOIL = {
    "clave": "gasoil_al_publico", "nombre": "Gasoil vendido al público (estaciones de servicio)",
    "fuente": "Secretaría de Energía, Res. 1104/04 (datos.energia.gob.ar)", "unidad": "m³",
    "frecuencia": "mensual", "hogares": False,
    "nota": "Grado 2 + grado 3, canal «Al público»: lo compran camiones, agro y utilitarios, "
            "no sólo hogares."}
META_GLP = {
    "clave": "garrafa_glp", "nombre": "GLP envasado en garrafas (ventas de fraccionadores)",
    "fuente": "Secretaría de Energía, ventas de fraccionadores de GLP (datos.energia.gob.ar)",
    "unidad": "toneladas", "frecuencia": "mensual", "hogares": True,
    "nota": "Todas las garrafas (10, 12, 15 kg, etc.), todos los tipos de venta del fraccionador; "
            "los cilindros y el granel quedan afuera. Se descartan el mes en curso y los meses "
            "con menos de 25 % de la mediana de los 12 anteriores. Precio libre desde jul-2025 "
            "(Res. 15/2025): posible quiebre de serie. Estacional (invierno)."}
META_SUBE = {
    "viajes_sube": ("Viajes en transporte público con SUBE (total)", None,
                    "Total de transacciones SUBE (colectivo, tren, subte y lanchas)."),
    "viajes_sube_colectivo": ("Viajes en colectivo con SUBE", "COLECTIVO", "Sólo colectivos."),
    "viajes_sube_tren": ("Viajes en tren con SUBE", "TREN", "Sólo trenes."),
    "viajes_sube_subte": ("Viajes en subte con SUBE", "SUBTE", "Sólo subte."),
}
NOTA_SUBE = (" Transacciones, no personas. Sólo meses con todos los días y con menos de 2 % "
             "de transacciones preliminares (DATO_PRELIMINAR). Los años cerrados no se vuelven a bajar.")


# ---------------------------------------------------------------- red

def abrir_http(url: str) -> Iterable[str]:
    """Líneas de texto de una URL, en streaming (nunca el archivo entero en memoria)."""
    with requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT, stream=True) as r:
        r.raise_for_status()
        r.encoding = "utf-8"
        for linea in r.iter_lines(decode_unicode=True):
            if linea is not None:
                yield linea


def resolver_url(pagina: str, archivo: str, respaldo: str, abrir: Callable) -> str:
    """URL actual del recurso `archivo` leyéndola de la página del dataset; si no se
    puede, la última conocida. Los IDs de recurso cambian cuando Energía reorganiza."""
    try:
        patron = re.compile(r'href="(https://[^"]+/download/' + re.escape(archivo) + r')"')
        for linea in abrir(pagina):
            m = patron.search(linea)
            if m:
                return m.group(1)
    except Exception as e:  # noqa: BLE001
        logger.warning("consumo: no se pudo leer %s, uso la URL conocida: %s", pagina, e)
    return respaldo


# ---------------------------------------------------------------- reglas comunes

def _mes_siguiente(p: str) -> str:
    a, m = int(p[:4]), int(p[5:])
    return f"{a + (m == 12)}-{m % 12 + 1:02d}"


def _mes_anterior(p: str) -> str:
    a, m = int(p[:4]), int(p[5:])
    return f"{a - (m == 1)}-{(m - 2) % 12 + 1:02d}"


def quitar_parciales(serie: dict, hoy: date) -> dict:
    """Saca el mes en curso (y posteriores) y todo mes por debajo de UMBRAL_PARCIAL de la
    mediana de los hasta 12 meses anteriores ya aceptados (necesita al menos 3)."""
    en_curso = hoy.strftime("%Y-%m")
    out: dict = {}
    for p in sorted(serie):
        if p >= en_curso:
            continue
        previos = [out[k] for k in list(out)[-VENTANA_PARCIAL:]]
        if len(previos) >= 3 and serie[p] < UMBRAL_PARCIAL * statistics.median(previos):
            logger.info("consumo: %s descartado por parcial (%s vs mediana %s)",
                        p, serie[p], statistics.median(previos))
            continue
        out[p] = serie[p]
    return out


def _dict_reader(lineas: Iterable[str]):
    return csv.DictReader(lineas)


# ---------------------------------------------------------------- combustibles

def agregar_combustibles(lineas: Iterable[str]) -> tuple[dict, dict]:
    """(naftas, gasoil) por mes AAAA-MM, m³, sólo canal «Al público»."""
    naftas: dict = defaultdict(float)
    gasoil: dict = defaultdict(float)
    for r in _dict_reader(lineas):
        if (r.get("canal_de_comercializacion") or "").strip().casefold() != "al público":
            continue
        prod = (r.get("producto") or "").casefold()
        destino = naftas if prod.startswith("nafta") else gasoil if prod.startswith("gas oil") else None
        if destino is None:
            continue
        try:
            destino[r["indice_tiempo"]] += float(r["vol_m3"])
        except (ValueError, KeyError, TypeError):
            continue
    return dict(naftas), dict(gasoil)


def validar_banda(serie: dict, banda: tuple, hoy: date) -> dict:
    """Devuelve la serie con los meses plausibles y completos, o levanta ValueError si los
    últimos 12 meses (hasta el último mes entero) no están todos dentro de la banda."""
    bajo, alto = banda
    limpia = quitar_parciales(serie, hoy)
    if not limpia:
        raise ValueError("sin meses completos")
    ultimo = max(limpia)
    if (hoy.year * 12 + hoy.month) - (int(ultimo[:4]) * 12 + int(ultimo[5:])) > MAX_ATRASO_MESES:
        raise ValueError(f"la serie termina en {ultimo}: demasiado vieja")
    p = ultimo
    for _ in range(MESES_CONTINUOS):
        v = limpia.get(p)
        if v is None or not bajo <= v <= alto:
            raise ValueError(f"volúmenes fuera de rango en {p} ({v}): unidad inconsistente en la fuente")
        p = _mes_anterior(p)
    return {k: v for k, v in limpia.items() if bajo <= v <= alto}


def _memo(fn):
    caja: list = []

    def f():
        if not caja:
            caja.append(fn())
        return caja[0]
    return f


def combustibles(abrir: Callable, directorio: Path, hoy: date) -> dict:
    url = resolver_url(PAGINA_1104, ARCHIVO_1104, URL_1104, abrir)
    datos = _memo(lambda: agregar_combustibles(abrir(url)))
    res = {}
    for meta, i, banda in ((META_NAFTAS, 0, BANDAS["naftas"]), (META_GASOIL, 1, BANDAS["gasoil"])):
        res[meta["clave"]] = reg.actualizar(
            {**meta, "url": url},
            lambda i=i, banda=banda: validar_banda(datos()[i], banda, hoy),
            directorio, hoy)
    return res


# ---------------------------------------------------------------- GLP

def agregar_glp(lineas: Iterable[str]) -> dict:
    """Toneladas de garrafas por mes AAAA-MM (columna `volumen`, envase «Garrafas»)."""
    out: dict = defaultdict(float)
    for r in _dict_reader(lineas):
        if (r.get("envase") or "").strip().casefold() != "garrafas":
            continue
        try:
            out[f"{int(r['ano'])}-{int(r['mes']):02d}"] += float(r["volumen"] or 0)
        except (ValueError, KeyError, TypeError):
            continue
    return {k: round(v, 3) for k, v in out.items()}


def glp(abrir: Callable, directorio: Path, hoy: date) -> dict:
    # datos.energia.gob.ar no acepta conexiones desde los servidores de GitHub
    # (timeout de conexión el 5, 6 y 7-dic-2026; desde la Mac responde en 1 s).
    # En la corrida nocturna se sigue con lo guardado y la serie, que es mensual,
    # se actualiza desde la Mac (docs/pendientes-monitor.md).
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return {META_GLP["clave"]: reg.resumen(reg.leer(META_GLP["clave"], directorio), False)}
    url = resolver_url(PAGINA_GLP, ARCHIVO_GLP, URL_GLP, abrir)
    return {META_GLP["clave"]: reg.actualizar(
        {**META_GLP, "url": url},
        lambda: quitar_parciales(agregar_glp(abrir(url)), hoy), directorio, hoy)}


# ---------------------------------------------------------------- SUBE

def agregar_sube(lineas: Iterable[str]) -> dict:
    """{clave: {AAAA-MM: millones}} de UN archivo anual, sólo meses completos y no preliminares."""
    tot: dict = {c: defaultdict(float) for c in META_SUBE}
    dias: dict = defaultdict(set)
    prelim: dict = defaultdict(float)
    total: dict = defaultdict(float)
    tipo_de = {v[1]: c for c, v in META_SUBE.items() if v[1]}
    for r in _dict_reader(lineas):
        try:
            dia = r["DIA_TRANSPORTE"].strip()
            mes = dia[:7]
            n = float(r["CANTIDAD"])
        except (KeyError, ValueError, AttributeError):
            continue
        dias[mes].add(dia)
        total[mes] += n
        if (r.get("DATO_PRELIMINAR") or "").strip().upper() != "NO":
            prelim[mes] += n
        tot["viajes_sube"][mes] += n
        clave = tipo_de.get((r.get("TIPO_TRANSPORTE") or "").strip().upper())
        if clave:
            tot[clave][mes] += n
    completos = [m for m, d in dias.items()
                 if prelim[m] <= TOPE_PRELIMINAR * total[m] and len(d) == calendar.monthrange(int(m[:4]), int(m[5:7]))[1]]
    return {c: {m: round(s[m] / 1e6, 3) for m in sorted(completos) if m in s} for c, s in tot.items()}


def sube(abrir: Callable, directorio: Path, hoy: date) -> dict:
    def calcular() -> dict:
        previas = {c: (reg.leer(c, directorio) or {}).get("serie", {}) for c in META_SUBE}
        series = {c: dict(s) for c, s in previas.items()}
        for anio in range(SUBE_DESDE, hoy.year + 1):
            cerrado = anio < hoy.year - 1 and all(
                sum(1 for m in s if m.startswith(f"{anio}-")) == 12 for s in previas.values())
            if cerrado:
                continue
            nuevo = agregar_sube(abrir(URL_SUBE.format(anio=anio)))
            for c in META_SUBE:
                series[c] = {m: v for m, v in series[c].items() if not m.startswith(f"{anio}-")}
                series[c].update(nuevo[c])
        return series

    datos = _memo(calcular)
    res = {}
    for clave, (nombre, _, detalle) in META_SUBE.items():
        meta = {"clave": clave, "nombre": nombre, "fuente": "Secretaría de Transporte, SUBE (archivos-datos.transporte.gob.ar)",
                "url": URL_SUBE.format(anio=hoy.year), "unidad": "millones de transacciones",
                "frecuencia": "mensual", "hogares": True, "nota": detalle + NOTA_SUBE}
        res[clave] = reg.actualizar(meta, lambda clave=clave: datos()[clave], directorio, hoy)
    return res


# ---------------------------------------------------------------- entrada

def fetch_consumo_archivos(directorio: Path = reg.DIR, hoy: date | None = None,
                           abrir: Callable | None = None) -> dict:
    """Corre los tres grupos y devuelve {clave: {ultimo, valor, fresco}}. Un grupo que revienta
    no tumba a los otros: sus claves quedan con lo guardado (fresco=False)."""
    hoy = hoy or date.today()
    abrir = abrir or abrir_http
    # `combustibles` (volúmenes en estaciones de servicio) queda fuera de la corrida
    # (4-dic-2026): la fuente mezcla escalas fila por fila. Los combustibles salen
    # de las ventas al mercado interno en consumo_api.py. Si Energía arregla el
    # recurso, se vuelve a sumar acá.
    claves = {glp: [META_GLP["clave"]], sube: list(META_SUBE)}
    out: dict = {}
    for grupo, cl in claves.items():
        try:
            out.update(grupo(abrir, directorio, hoy))
        except Exception as e:  # noqa: BLE001
            logger.error("consumo_archivos %s: %s", grupo.__name__, e)
            for c in cl:
                try:
                    out[c] = reg.resumen(reg.leer(c, directorio), False)
                except Exception:  # noqa: BLE001
                    out[c] = reg.resumen(None, False)
    return out
