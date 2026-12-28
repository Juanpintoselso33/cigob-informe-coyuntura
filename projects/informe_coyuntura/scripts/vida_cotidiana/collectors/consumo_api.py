"""Series de consumo de los hogares que se bajan solas cada noche y NO se publican (ADR-0447).

Cada serie se guarda con `consumo_registro.actualizar` en `data/vida/consumo/<clave>.json`
y está protegida por separado: si una fuente cae, las demás siguen y la caída queda con lo
último guardado. Las series de datos.gob.ar se piden con `datos_gob.get` (reintentos y
completado desde el CSV oficial); las de ENACOM, del CSV abierto del organismo.

Verificado el 4-dic-2026 contra la API y los CSV (ver `nota` de cada serie).
"""
from __future__ import annotations

import csv
import io
import logging
import sys
from pathlib import Path

import requests

_SCRIPTS = str(Path(__file__).resolve().parents[2])
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)  # scripts/: datos_gob
import datos_gob  # noqa: E402
import indec_api  # noqa: E402

from . import consumo_registro as registro  # noqa: E402

logger = logging.getLogger(__name__)

API = "https://apis.datos.gob.ar/series/api/series/"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CIGOB-Monitor/1.0)"}
TIMEOUT = 30
ENACOM = "https://indicadores.enacom.gob.ar/Files/DatosAbiertos"

_CAMMESA = "https://infra.datos.gob.ar/catalog/sspm/dataset/367/distribution/367.3/download/demanda-de-electricidad-datos-mensuales.csv"
_GAS = "https://infra.datos.gob.ar/catalog/sspm/dataset/364/distribution/364.3/download/actividad-gas.csv"
_NOTA_ELEC = ("Depende del clima (calefacción y aire acondicionado): comparar contra el mismo mes "
              "de otros años, no contra el mes anterior. ")

# clave -> (id de la API, meta). `periodo` lo decide la frecuencia.
SERIES_API = {
    "electricidad_residencial": ("367.3_DEMANDA_REIAL__19", {
        "nombre": "Demanda eléctrica residencial", "fuente": "CAMMESA, vía datos.gob.ar",
        "url": _CAMMESA, "unidad": "GWh", "frecuencia": "mensual", "hogares": True,
        "nota": _NOTA_ELEC + "Es la demanda de las distribuidoras en la categoría residencial."}),
    "electricidad_comercio_industria": ("367.3_COMERCIO_ERIA__20", {
        "nombre": "Demanda eléctrica de comercio e industria", "fuente": "CAMMESA, vía datos.gob.ar",
        "url": _CAMMESA, "unidad": "GWh", "frecuencia": "mensual", "hogares": False,
        "nota": _NOTA_ELEC + "Categoría de comparación: no son hogares."}),
    "electricidad_grandes_usuarios": ("367.3_GRANDES_USIOS__16", {
        "nombre": "Demanda eléctrica de grandes usuarios", "fuente": "CAMMESA, vía datos.gob.ar",
        "url": _CAMMESA, "unidad": "GWh", "frecuencia": "mensual", "hogares": False,
        "nota": "Grandes usuarios del MEM (industria y comercio): no son hogares."}),
    "gas_residencial": ("364.3_RESIDENCIAIAL__11", {
        "nombre": "Consumo de gas natural residencial", "fuente": "ENARGAS, vía datos.gob.ar",
        "url": _GAS,
        "unidad": "millones de m³", "frecuencia": "mensual", "hogares": True,
        "nota": "Muy estacional (calefacción): comparar contra el mismo mes de otros años."}),
    "gnc": ("364.3_GNCGNC__3", {
        "nombre": "Consumo de gas natural comprimido (GNC)", "fuente": "ENARGAS, vía datos.gob.ar",
        "url": _GAS,
        "unidad": "millones de m³", "frecuencia": "mensual", "hogares": False,
        "nota": "Lo consumen sobre todo vehículos particulares, taxis y remises: no separa hogares."}),
    "autoservicios_mayoristas": ("456.1_VENTAS_PRETES_0_M_25_67", {
        "nombre": "Autoservicios mayoristas: ventas a precios constantes",
        "fuente": "INDEC, API de datos (respaldo: datos.gob.ar)",
        "url": "https://infra.datos.gob.ar/catalog/sspm/dataset/456/distribution/456.1/download/ventas-totales-autoservicios-mayoristas.csv",
        "unidad": "millones de pesos constantes", "frecuencia": "mensual", "hogares": False,
        "nota": "Venden también a comercios y revendedores, no sólo a hogares."}),
    "centros_de_compras": ("458.1_VENTAS_TOTTES_ABRI_M_33_40", {
        "nombre": "Centros de compras (shoppings): ventas totales a precios constantes",
        "fuente": "INDEC, API de datos (respaldo: datos.gob.ar)",
        "url": "https://infra.datos.gob.ar/catalog/sspm/dataset/458/distribution/458.1/download/ventas-totales-nacionales-centros-compras-valores-mensuales.csv",
        "unidad": "millones de pesos constantes", "frecuencia": "mensual", "hogares": True,
        "nota": "Ventas de los locales de los shoppings, compradas en su mayoría por personas."}),
    "consumo_privado": ("4.2_MGCP_2004_T_25", {
        "nombre": "Consumo privado a precios constantes de 2004", "fuente": "INDEC, vía datos.gob.ar",
        "url": "https://infra.datos.gob.ar/catalog/sspm/dataset/4/distribution/4.2/download/oferta-demanda-globales-precios-2004-valores-trimestrales-base-2004.csv",
        "unidad": "millones de pesos de 2004", "frecuencia": "trimestral", "hogares": True,
        "nota": ("Cuentas nacionales, serie original (sin desestacionalizar), columna demanda_global_consumo_priv. "
                 "Incluye el consumo de instituciones sin fines de lucro. Se revisa con cada publicación.")}),
}

# Las dos que están en la API del INDEC (ADR-0458). datos.gob.ar rotula la de shoppings «miles de
# pesos»; el INDEC, para los mismos números, «millones».
_VENTAS = {"area_geografica_nom": "Total del país", "tipo_de_precios": "Precios Constantes",
           "tipo_de_indicador": "Ventas"}
EN_LA_API = {
    "autoservicios_mayoristas": ("encuesta_autoservicios", {**_VENTAS, "cuadro_web": "3"}),
    "centros_de_compras": ("centros_compras", {**_VENTAS, "cuadro_web": "7"}),
}

# clave -> (archivo ENACOM, columna, meta)
SERIES_ENACOM = {
    "internet_fija_accesos": ("internet_accesos_baf.csv", "banda_ancha_fija", {
        "nombre": "Accesos a internet de banda ancha fija", "fuente": "ENACOM, datos abiertos",
        "url": f"{ENACOM}/internet_accesos_baf.csv", "unidad": "accesos", "frecuencia": "trimestral",
        "hogares": False, "nota": "Accesos residenciales y de organizaciones juntos; no separa hogares."}),
    "lineas_moviles": ("comunicaciones_moviles_accesos.csv", "operativos", {
        "nombre": "Líneas móviles operativas (pospago + prepago)", "fuente": "ENACOM, datos abiertos",
        "url": f"{ENACOM}/comunicaciones_moviles_accesos.csv", "unidad": "líneas", "frecuencia": "trimestral",
        "hogares": False, "nota": "Líneas, no personas; incluye las de empresas y las de datos/módems."}),
}


# Ventas al mercado interno de combustibles de producción nacional (Secretaría de
# Energía, dataset 38 de datos.gob.ar). Se lee la columna del CSV oficial y no la
# API porque el CSV llega un mes más adelante (octubre contra septiembre, 4-dic-2026).
# El recurso «Volúmenes en EESS» (por canal) no sirve: mezcla escalas fila por fila.
CSV_COMBUSTIBLES = ("https://infra.datos.gob.ar/catalog/sspm/dataset/38/distribution/38.3/download/"
                    "ventas-al-mercado-interno-produccion-nacional-base-1994-valores-mensuales.csv")
SERIES_CSV = {
    "naftas_mercado_interno": ("naftas", {
        "nombre": "Ventas al mercado interno de naftas de producción nacional",
        "fuente": "Secretaría de Energía, vía datos.gob.ar", "url": CSV_COMBUSTIBLES,
        "unidad": "miles de m³", "frecuencia": "mensual", "hogares": False,
        "nota": "Proxy del consumo de nafta de los autos particulares: incluye flotas de empresas y "
                "no incluye naftas importadas."}),
    "gasoil_mercado_interno": ("gasoil", {
        "nombre": "Ventas al mercado interno de gasoil de producción nacional",
        "fuente": "Secretaría de Energía, vía datos.gob.ar", "url": CSV_COMBUSTIBLES,
        "unidad": "miles de m³", "frecuencia": "mensual", "hogares": False,
        "nota": "Lo consumen sobre todo camiones, transporte y campo: es actividad, no consumo de hogares."}),
}


def serie_csv_columna(texto: str, columna: str) -> dict:
    out = {}
    for fila in csv.DictReader(io.StringIO(texto)):
        valor = (fila.get(columna) or "").strip()
        if valor:
            out[fila["indice_tiempo"][:7]] = float(valor)
    if not out:
        raise ValueError(f"el CSV no trae la columna {columna!r} con datos")
    return out


def periodo(fecha: str, frecuencia: str) -> str:
    """'2026-04-01' -> '2026-04' (mensual) o '2026-T2' (trimestral, por mes de inicio)."""
    anio, mes = int(fecha[:4]), int(fecha[5:7])
    return f"{anio}-T{(mes - 1) // 3 + 1}" if frecuencia == "trimestral" else f"{anio}-{mes:02d}"


def _pedir_api(serie_id: str) -> dict:
    r = datos_gob.get(API, params={"ids": serie_id, "format": "json", "limit": 5000, "sort": "asc"},
                      headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def _pedir_texto(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.content.decode("utf-8-sig")


def serie_api(serie_id: str, frecuencia: str) -> dict:
    cuerpo = _pedir_api(serie_id)
    filas = cuerpo.get("data") or []
    return {periodo(f[0], frecuencia): float(f[1]) for f in filas if len(f) > 1 and f[1] is not None}


def _serie_de(clave: str, serie_id: str, frecuencia: str) -> dict:
    if clave not in EN_LA_API:
        return serie_api(serie_id, frecuencia)
    return indec_api.con_respaldo(clave, {clave: EN_LA_API[clave]},
                                  lambda: {clave: serie_api(serie_id, frecuencia)}, tolerancia=0.5)[clave]


def serie_enacom(texto: str, columna: str) -> dict:
    """CSV `anio,trimestre,…` -> {'AAAA-Tn': valor}; salta las filas con la celda vacía."""
    out = {}
    for fila in csv.DictReader(io.StringIO(texto)):
        valor = (fila.get(columna) or "").strip()
        if valor:
            out[f"{int(fila['anio'])}-T{int(fila['trimestre'])}"] = float(valor)
    return out


def fetch_consumo_api(directorio=registro.DIR) -> dict:
    """Actualiza todas las series; devuelve {clave: resumen}. Una caída no frena a las otras."""
    resultado = {}
    tareas = [(clave, {"clave": clave, **meta},
               (lambda k=clave, i=sid, f=meta["frecuencia"]: _serie_de(k, i, f)))
              for clave, (sid, meta) in SERIES_API.items()]
    tareas += [(clave, {"clave": clave, **meta},
                (lambda a=archivo, c=col: serie_enacom(_pedir_texto(f"{ENACOM}/{a}"), c)))
               for clave, (archivo, col, meta) in SERIES_ENACOM.items()]
    tareas += [(clave, {"clave": clave, **meta},
                (lambda c=col: serie_csv_columna(_pedir_texto(CSV_COMBUSTIBLES), c)))
               for clave, (col, meta) in SERIES_CSV.items()]
    for clave, meta, bajar in tareas:
        try:
            resultado[clave] = registro.actualizar(meta, bajar, directorio)
        except Exception as e:  # noqa: BLE001 — ni un meta mal armado tumba a las demás
            logger.error("consumo %s: %s", clave, e)
            resultado[clave] = {"ultimo": None, "valor": None, "fresco": False}
    return resultado
