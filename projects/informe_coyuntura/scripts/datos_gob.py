"""Pedidos a la API de series de datos.gob.ar que no se dejan engañar por respuestas a medias.

Desde el 12-oct-2026 la API contesta 200 con la misma serie de tres maneras según
el servidor que atienda: completa, vacía (`"data": []`, `count` 0) o recortada.
Medido el 15-oct con diez pedidos frescos por serie: el EMAE vino 7 veces con 271
filas y 3 con 167; la faena vacuna, 6 veces vacía. Y hay series que ningún servidor
tiene enteras: «otros gastos de funcionamiento» del IMIG vuelve siempre con 28 de
sus 128 filas (2016 a 2018), aunque el CSV oficial llega a agosto de 2026. Los
runners de GitHub se lo comían entero: cada noche fallaban series distintas, la
card y la serie del mismo indicador salían de lecturas distintas y el gate frenaba
la publicación (G3 card ≠ serie, G7 anclas del panel sin el 4T-2023).

Lo que no viene roto es el catálogo: con `metadata=full`, cada serie trae
`time_index_size`, cuántas filas tiene de verdad. Entonces, para un pedido de una
sola serie, `get` acepta la primera lectura con todas las filas que declara el
catálogo; si ninguna de `LECTURAS_MAX` las trae, arma la respuesta desde el CSV de
la distribución (`downloadURL`, columna `title`). Cada lectura lleva un parámetro
propio, porque la misma URL repetida devuelve la misma respuesta, buena o mala.

Un pedido de varias series a la vez se parte en pedidos de una y se vuelve a armar
con la misma forma (las sectoriales del EMAE son quince). Una respuesta sin catálogo
no tiene `time_index_size`: ahí se juntan `LECTURAS_BUENAS` lecturas no vacías y
gana la de más filas, porque un servidor roto puede quitar filas pero no agregarlas.

Si la API no contesta nada (521/522 o timeouts: del 7 al 10-dic-2026 estuvo caída
y el gate frenó tres noches por las anclas del panel), la serie se lee igual del CSV
de su distribución, que se ubica con el catálogo `data.json` de infra.datos.gob.ar:
ese host es otro y siguió andando. Sólo para pedidos de una serie que el CSV puede
reproducir tal cual (sin variaciones, promedios ni paginado).

Si todo falla, la última respuesta, y el que llama decide como hasta ahora (cache o
error). Un error de red se reintenta una sola vez: una API colgada no tiene que
comerse el tope de tiempo de la corrida.
"""
import csv
import io
import logging
import time
from itertools import count

import requests
from requests import RequestException

import indec_api

logger = logging.getLogger(__name__)

LECTURAS_BUENAS = 3
LECTURAS_MAX = 6
ESPERA = 0.5
LIMITE_API = 100            # el `limit` por defecto de la API
_numero = count(1)
_csvs: dict[str, str] = {}
CATALOGOS_INFRA = ("sspm",)
_indice_infra: dict | None = None
# Una vez que la API no contestó y el CSV sí, el resto del proceso va directo al CSV:
# esperar dos timeouts por serie hizo que la validación externa agotara sus 5 min
# (10-dic-2026) con todas las series disponibles en infra.
_api_caida = False


def _cuerpo(r):
    try:
        cuerpo = r.json()
    except ValueError:
        return None
    return cuerpo if isinstance(cuerpo, dict) and "count" in cuerpo else None


def _campo(cuerpo) -> dict:
    for m in cuerpo.get("meta") or []:
        if isinstance(m, dict) and "field" in m:
            return {**m.get("distribution", {}), **m["field"]}
    return {}


def _declaradas(cuerpo) -> int | None:
    try:
        return int(_campo(cuerpo)["time_index_size"])
    except (KeyError, TypeError, ValueError):
        return None


class _DesdeCSV:
    """Respuesta armada desde el CSV oficial, con la forma de la de la API."""

    def __init__(self, cuerpo):
        self._cuerpo = cuerpo
        self.status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return self._cuerpo


def _desde_csv(cuerpo_api, params: dict, timeout):
    campo = _campo(cuerpo_api)
    url, columna = campo.get("downloadURL"), campo.get("title")
    if not url or not columna:
        return None
    if url not in _csvs:
        r = requests.get(url, timeout=timeout or 60)
        r.raise_for_status()
        _csvs[url] = r.content.decode("utf-8-sig")
    # El CSV se actualiza antes que la API: puede traer un mes que el catálogo
    # todavía no declara. Se corta en `time_index_end` para que la lectura desde
    # el CSV sea la misma que una completa de la API; si no, dos series del mismo
    # indicador terminan en meses distintos (16-oct: SIPA con 174 y 175 filas).
    fin = str(campo.get("time_index_end") or "")[:10]
    desde = str(params.get("start_date") or "")[:10]
    filas = []
    for fila in csv.DictReader(io.StringIO(_csvs[url])):
        valor = (fila.get(columna) or "").strip()
        fecha = fila["indice_tiempo"][:10]
        if valor and (not fin or fecha <= fin) and (not desde or fecha >= desde):
            filas.append([fecha, float(valor)])
    filas.sort(key=lambda f: f[0], reverse=params.get("sort") == "desc")
    limite = int(params.get("limit", LIMITE_API))
    return _DesdeCSV({"data": filas[:limite], "count": len(filas),
                      "meta": cuerpo_api.get("meta", [])})


def _url_distribucion(catalogo: str, d: dict) -> str | None:
    if d.get("downloadURL"):
        return d["downloadURL"]
    if d.get("dataset_identifier") and d.get("identifier") and d.get("fileName"):
        return (f"https://infra.datos.gob.ar/catalog/{catalogo}/dataset/{d['dataset_identifier']}"
                f"/distribution/{d['identifier']}/download/{d['fileName']}")
    return None


def indice_infra(timeout=None) -> dict:
    """{id de serie: campo con `downloadURL` y `title`}, del catálogo de infra.datos.gob.ar.
    Se baja una vez por proceso y sólo cuando la API no contesta."""
    global _indice_infra
    if _indice_infra is None:
        indice: dict = {}
        for cat in CATALOGOS_INFRA:
            try:
                r = requests.get(f"https://infra.datos.gob.ar/catalog/{cat}/data.json",
                                 timeout=timeout or 60)
                r.raise_for_status()
                catalogo = r.json()
            except Exception as e:                            # noqa: BLE001
                logger.warning("datos.gob.ar: no se pudo leer el catálogo %s de infra (%s)", cat, e)
                continue
            for ds in catalogo.get("dataset") or []:
                for d in ds.get("distribution") or []:
                    url = _url_distribucion(cat, d)
                    if not url:
                        continue
                    for f in d.get("field") or []:
                        if f.get("id") and f.get("title"):
                            indice[f["id"]] = {**{k: f[k] for k in ("id", "title", "units",
                                                                    "description") if k in f},
                                               "downloadURL": url}
        _indice_infra = indice
    return _indice_infra


def _es_del_pedido(e) -> bool:
    estado = getattr(getattr(e, "response", None), "status_code", None)
    return estado is not None and 400 <= estado < 500 and estado != 429


def _sin_api(ids: str, params: dict, timeout):
    """La serie desde el CSV de infra cuando la API no contestó ninguna lectura."""
    if (not ids or "," in ids or _NO_COMPLETAR & set(params)
            or str(params.get("format", "json")) != "json"):
        return None
    try:
        campo = indice_infra(timeout).get(ids)
        if not campo:
            return None
        # El catálogo de infra no trae `time_index_end`: el CSV puede tener un mes que la
        # API todavía no declara. Con la API caída entera todas las series salen de acá y
        # quedan parejas entre sí; es el mismo dato oficial, un poco antes.
        r = _desde_csv({"meta": [{"frequency": None}, {"field": campo}]}, params, timeout)
    except Exception as e:                                    # noqa: BLE001
        logger.warning("datos.gob.ar: %s sin API y el CSV de infra no se pudo leer (%s)", ids, e)
        return None
    if r is not None and r.json()["count"]:
        global _api_caida
        if not _api_caida:
            logger.warning("datos.gob.ar: la API no contesta; desde acá las series van "
                           "directo al CSV de infra")
        _api_caida = True
        logger.warning("datos.gob.ar: la API no contestó %s; se lee el CSV de infra (%d filas)",
                       ids, r.json()["count"])
        return r
    return None


def _juntar(url: str, params: dict, **kwargs):
    """Un pedido de varias series, hecho serie por serie y rearmado igual que la API:
    `data` = [fecha, v1, v2, …] en el orden de `ids`, `meta` = [índice, campo1, …]."""
    ids = str(params["ids"]).split(",")
    columnas, metas = [], []
    for sid in ids:
        cuerpo = get(url, params={**params, "ids": sid}, **kwargs).json()
        columnas.append({f[0]: f[1] for f in cuerpo.get("data") or []})
        meta = cuerpo.get("meta") or []
        metas.append(meta[1] if len(meta) > 1 else {"field": {"id": sid}})
    fechas = sorted(set().union(*columnas), reverse=params.get("sort") == "desc")
    filas = [[f] + [c.get(f) for c in columnas] for f in fechas]
    limite = int(params.get("limit", LIMITE_API))
    return _DesdeCSV({"data": filas[:limite], "count": len(filas),
                      "meta": [{"frequency": None}] + metas})


# Parámetros con los que la respuesta ya no es la serie tal cual (una variación,
# un promedio, un corte de fechas): ahí no se completa con el original.
# `start` y `last` paginan la respuesta: completarla se saltearía la página.
_NO_COMPLETAR = {"representation_mode", "collapse", "collapse_aggregation", "end_date",
                 "start", "last"}


def _completar_ipc(r, params: dict):
    """La API replica el IPC con días de atraso respecto del INDEC (ipc_indec.py).
    Si la planilla original ya tiene meses nuevos, se agregan a la respuesta con
    su misma forma. Ante cualquier duda, la respuesta de la API tal como vino."""
    if _NO_COMPLETAR & set(params) or str(params.get("format", "json")) != "json":
        return r
    try:
        cuerpo = r.json()
        filas = cuerpo.get("data") or []
        desc = params.get("sort") == "desc"
        limite = int(params.get("limit", LIMITE_API))
        # Con orden ascendente y la serie recortada por `limit`, lo que vino no
        # llega al final: agregarle meses dejaría un hueco en el medio.
        if not desc and cuerpo.get("count", len(filas)) > len(filas):
            return r
        import ipc_indec
        sid = str(params.get("ids", ""))
        nuevas = ipc_indec.completar(filas, ipc_indec.serie(sid))
        desde = str(params.get("start_date") or "")[:10]
        nuevas = [f for f in nuevas if f[0] >= desde]
        if not nuevas:
            return r
        # Un mes que la API trae vacío y el original sí tiene se reemplaza: si
        # quedaran los dos, la fecha saldría duplicada (revisión de Codex).
        fechas_nuevas = {f[0][:10] for f in nuevas}
        filas = [f for f in filas if str(f[0])[:10] not in fechas_nuevas]
        todas = sorted(filas + nuevas, key=lambda f: f[0], reverse=desc)
        meta = []
        for m in cuerpo.get("meta") or []:
            if isinstance(m, dict) and isinstance(m.get("field"), dict):
                campo = dict(m["field"])
                if "time_index_end" in campo:
                    campo["time_index_end"] = nuevas[-1][0]
                if "time_index_size" in campo:
                    try:
                        campo["time_index_size"] = int(campo["time_index_size"]) + len(nuevas)
                    except (TypeError, ValueError):
                        pass
                m = {**m, "field": campo}
            meta.append(m)
        logger.warning("datos.gob.ar: %s llega a %s; el INDEC ya publicó hasta %s, "
                       "se completa desde su planilla", sid,
                       max(f[0] for f in filas)[:7], nuevas[-1][0][:7])
        return _DesdeCSV({**cuerpo, "data": todas[:limite], "meta": meta,
                          "count": cuerpo.get("count", len(filas)) + len(nuevas)})
    except Exception as e:                                    # noqa: BLE001
        logger.warning("IPC: no se pudo completar desde la planilla del INDEC (%s)", e)
        return r


def _completar_eph(r, params: dict, timeout=None):
    """La copia de la EPH más los trimestres que sólo tiene la API del INDEC (ADR-0451).
    Si en alguno de los últimos ocho trimestres comunes difieren en más de una décima de
    redondeo, no se cose nada. Un token rechazado sí falla, como en el resto."""
    if (_NO_COMPLETAR & set(params) or str(params.get("format", "json")) != "json"
            or indec_api._caida or "INDEC_API_TOKEN" not in indec_api.os.environ):
        return r
    sid = str(params["ids"])
    try:
        cuerpo = r.json()
        filas = [f for f in cuerpo.get("data") or [] if f[1] is not None]
        desc = params.get("sort") == "desc"
        # Ascendente y recortada por `limit`: lo que vino no llega al final.
        if not filas or (not desc and cuerpo.get("count", len(filas)) > len(filas)):
            return r
        api = dict(map(tuple, indec_api.eph(sid, timeout)))
        copia = {str(f)[:10]: v for f, v in filas}
        ultimo = max(copia)
        comunes = sorted(set(api) & set(copia))[-8:]
        # La API publica con un decimal y la copia con más: 0,05 pp es redondeo.
        if ultimo not in api or any(abs(api[f] - copia[f]) > 0.00051 for f in comunes):
            logger.warning("EPH: %s no coincide entre la API del INDEC y la copia; "
                           "no se completa", sid)
            return r
        desde = str(params.get("start_date") or "")[:10]
        nuevas = [[f, v] for f, v in api.items() if f > ultimo and f >= desde]
        if not nuevas:
            return r
        logger.warning("datos.gob.ar: %s llega a %s; se completa hasta %s desde el Catálogo "
                       "API-INDEC", sid, ultimo[:7], max(nuevas)[0][:7])
        todas = sorted(filas + nuevas, key=lambda f: f[0], reverse=desc)
        return _DesdeCSV({**cuerpo, "data": todas[:int(params.get("limit", LIMITE_API))],
                          "count": cuerpo.get("count", len(filas)) + len(nuevas)})
    except indec_api.TokenRechazado:
        raise
    except Exception as e:                                    # noqa: BLE001
        logger.warning("EPH: no se pudo completar %s desde la API del INDEC (%s)", sid, e)
        return r


def get(url: str, params: dict | None = None, **kwargs):
    """Como `requests.get`, pero devuelve una lectura completa de la serie."""
    params = dict(params or {})
    # El EMAE y el índice de salarios salen de la API del propio INDEC, que tiene
    # la publicación vigente (ADR-0417). Un token rechazado no vuelve a la copia:
    # tiene que fallar para que se vea. Cualquier otra falla, sí.
    if indec_api.atiende(params):
        try:
            return indec_api.get(params, timeout=kwargs.get("timeout"))
        except indec_api.TokenRechazado:
            raise
        except Exception as e:                                # noqa: BLE001
            logger.warning("Catálogo API-INDEC sin respuesta para %s (%s); se lee la "
                           "copia de datos.gob.ar", params["ids"], e)
            indec_api.marcar_copia(str(params["ids"]))
    import ipc_indec
    if str(params.get("ids", "")) in ipc_indec.SERIES:
        return _completar_ipc(_get(url, params, **kwargs), params)
    if str(params.get("ids", "")) in indec_api.SERIES_EPH:
        return _completar_eph(_get(url, params, **kwargs), params, kwargs.get("timeout"))
    return _get(url, params, **kwargs)


def _get(url: str, params: dict, **kwargs):
    ids = str(params.get("ids", ""))
    if "," in ids:
        return _juntar(url, params, **kwargs)
    una_serie = bool(ids)
    if una_serie:
        params.setdefault("metadata", "full")
    if _api_caida:
        r = _sin_api(ids, params, kwargs.get("timeout"))
        if r is not None:
            return r
    mejor, mejor_filas, mejor_cuerpo = None, -1, None
    buenas = errores = 0
    ultima = None
    vistas = []
    for lectura in range(LECTURAS_MAX):
        if lectura:
            time.sleep(ESPERA)
        try:
            r = requests.get(url, params={**params, "_lectura": next(_numero)}, **kwargs)
            r.raise_for_status()
        except RequestException as e:
            if _es_del_pedido(e):
                # 4xx: el pedido está mal; un CSV no lo arregla (revisión de Codex).
                raise
            errores += 1
            if errores < 2:
                continue
            if mejor is not None:
                return mejor
            r = _sin_api(ids, params, kwargs.get("timeout"))
            if r is not None:
                return r
            raise
        ultima = r
        cuerpo = _cuerpo(r)
        if cuerpo is None:
            # Sin `count` no hay con qué comparar (o no es esta API): como antes.
            return r
        filas = cuerpo["count"]
        vistas.append(filas)
        declaradas = _declaradas(cuerpo) if una_serie else None
        if declaradas is not None and filas >= declaradas > 0:
            if lectura:
                logger.warning("datos.gob.ar: %s completa recién en la lectura %d %s",
                               ids, lectura + 1, vistas)
            return r
        if filas > mejor_filas and filas > 0:
            mejor, mejor_filas, mejor_cuerpo = r, filas, cuerpo
        if filas > 0:
            buenas += 1
        if declaradas is None and buenas >= LECTURAS_BUENAS:
            break
    declaradas = _declaradas(mejor_cuerpo or _cuerpo(ultima) or {}) if una_serie and ultima else None
    if declaradas and mejor_filas < declaradas:
        try:
            r = _desde_csv(mejor_cuerpo or _cuerpo(ultima), params, kwargs.get("timeout"))
            if r is not None:
                logger.warning("datos.gob.ar: %s nunca vino completa %s de %d filas; "
                               "se usa el CSV oficial (%d filas)",
                               ids, vistas, declaradas, r.json()["count"])
                return r
        except Exception as e:                                # noqa: BLE001
            logger.warning("datos.gob.ar: %s incompleta y el CSV no se pudo leer (%s)", ids, e)
    if len(set(vistas)) > 1:
        logger.warning("datos.gob.ar devolvió %s desparejo %s; se usa la de %d filas",
                       ids, vistas, mejor_filas)
    if mejor is not None:
        return mejor
    if ultima is None:
        r = _sin_api(ids, params, kwargs.get("timeout"))
        if r is not None:
            return r
        raise RequestException(f"datos.gob.ar no contestó {ids}")
    return ultima
