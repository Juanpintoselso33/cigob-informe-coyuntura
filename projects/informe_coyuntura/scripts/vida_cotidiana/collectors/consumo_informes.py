"""Series de consumo de los hogares que salen de informes: se guardan y NO se publican (ADR-0447).

Pedido de Juan, 4-dic-2026: dejar recolectándose lo que no se muestra ni puntúa. Cada
serie vive en `data/vida/consumo/<clave>.json` (formato y reglas en `consumo_registro`).

**Regla de reparto.** Si la fuente publica el dato en un archivo con URL descubrible de
forma estable (Excel/PDF con patrón o página índice con links), se AUTOMATIZA: bajar,
parsear y validar. Si sólo sale en notas de prensa o en tablas que son una imagen dentro
del PDF, queda `carga: "manual"`: el JSON lo cargó una persona con lo verificado en la
fuente, con la url del informe de cada mes en `fuentes_por_periodo`, y este módulo sólo
lo lee (`fresco=False`).

| Clave | Carga | Por qué |
|---|---|---|
| issp_general, issp_electricidad_gas_agua, issp_transporte_pasajeros, issp_telefonia | automática | INDEC: `sh_issp_AAAA.xls`, un Excel por año con toda la serie desde 2012 |
| yerba_mercado_interno | automática | INYM: PDF mensual enlazado desde la página índice del año; el cuadro 4 trae 5 años |
| vino_mercado_interno | automática | INV: PDF mensual enlazado desde la página de informes; trae 2 años por mes |
| icp_up | automática | Palermo: `ICP-UP-Informe-<mes>-<año>.pdf`, tabla de 13 meses |
| medicamentos_unidades | automática | CILFA: «CILFA al día», PDF mensual enlazado desde un índice paginado |
| pagos_debito, pagos_credito | automática | BCRA: la página de cada informe mensual de pagos minoristas |
| came_minoristas_pyme | manual | la tabla histórica del PDF es una imagen; la url del PDF lleva un hash |
| scentia_consumo_masivo, nielseniq_consumo_masivo | manual | sólo salen en notas de prensa y comunicados |
| cac_consumo | manual | el PDF trae los gráficos como imagen; la url lleva un hash |
| leche_demanda_interna | manual | OCLA: la tabla de la nota es una imagen. Ver la nota del registro |

Los datos no puntúan, así que ninguna fuente tumba la corrida: cada una va protegida y, si
falla, sigue lo guardado (ver `consumo_registro.actualizar`).
"""
from __future__ import annotations

import html as _html
import io
import logging
import re
import time
from datetime import date, datetime

import requests

try:  # cargado como paquete (`collectors.consumo_informes`) o por ruta, como los tests
    from . import consumo_registro as cr
except ImportError:  # pragma: no cover
    from collectors import consumo_registro as cr  # type: ignore

logger = logging.getLogger(__name__)

HTTP_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124 Safari/537.36"),
}
HTTP_TIMEOUT = 60

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
_MES_NUM = {m: i + 1 for i, m in enumerate(MESES)} | {"setiembre": 9}
_ABREV = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8,
          "sep": 9, "sept": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12}

MANUALES = ("came_minoristas_pyme", "scentia_consumo_masivo", "nielseniq_consumo_masivo",
            "cac_consumo", "leche_demanda_interna")


# ───────────────────────── utilidades comunes ─────────────────────────

def _bajar(url: str, firma: bytes | None = None, ok_404: bool = False) -> bytes | None:
    """GET con control de firma: algunos sitios (INDEC) contestan 200 con una cáscara HTML."""
    r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
    if r.status_code == 404 and ok_404:
        return None
    r.raise_for_status()
    if firma and not r.content.startswith(firma):
        if ok_404:
            return None
        raise ValueError(f"{url}: la respuesta no es el archivo esperado ({len(r.content)} bytes)")
    return r.content


def _texto_html(contenido: bytes | str) -> str:
    t = contenido.decode("utf-8", "ignore") if isinstance(contenido, bytes) else contenido
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S | re.I)
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def _texto_pdf(contenido: bytes, hasta=None, paginas=None) -> str:
    """Texto del PDF. `hasta(texto_acumulado) -> bool` corta la lectura cuando ya se tiene lo buscado."""
    import pdfplumber
    partes = []
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        for i, pg in enumerate(pdf.pages):
            if paginas is not None and i not in paginas:
                continue
            partes.append(pg.extract_text() or "")
            if hasta and hasta("\n".join(partes)):
                break
    return "\n".join(partes)


def _num_es(s: str) -> float:
    """'1.234,5' → 1234.5 · '-0,4' → -0.4 · '64,3' → 64.3"""
    return float(s.replace(".", "").replace(",", "."))


def _mes_actual() -> tuple[int, int]:
    h = date.today()
    return h.year, h.month


def _retroceder(y: int, m: int, n: int) -> tuple[int, int]:
    k = y * 12 + (m - 1) - n
    return k // 12, k % 12 + 1


# Los PDF de INYM/INV extraen los miles con un espacio tras el primer dígito
# («2 0.169.086» es 20.169.086). Se pega antes de leer los números.
_RE_DIGITO_SUELTO = re.compile(r"(?<![\d.,])(\d) (\d{1,2}\.\d{3}(?:\.\d{3})?)(?![\d])")
_RE_MILES = re.compile(r"\d{1,3}(?:\.\d{3})+")


def _pegar_miles(linea: str) -> str:
    return _RE_DIGITO_SUELTO.sub(r"\1\2", linea)


def _extras_y_serie(meta: dict, obtener, directorio=None, conservar: bool = False) -> dict:
    """Como `consumo_registro.actualizar`, pero `obtener()` devuelve (serie, extras): campos
    por período (p. ej. la variación interanual) que se guardan junto a la serie.

    Con `conservar`, los períodos que la fuente ya no trae (ventana móvil de informes) se
    mantienen del registro anterior; los que trae pisan a los viejos."""
    kw = {} if directorio is None else {"directorio": directorio}
    previo = cr.leer(meta["clave"], **kw)
    try:
        serie, extras = obtener()
    except Exception as e:  # noqa: BLE001 — red o formato: se sigue con lo guardado
        logger.error("consumo %s: no se pudo actualizar, sigo con lo guardado: %s", meta["clave"], e)
        return cr.resumen(previo, False)
    if conservar and previo:
        serie = {**previo["serie"], **serie}
        extras = {k: {**previo.get(k, {}), **v} for k, v in extras.items()}
    meta = {**meta, **{k: dict(sorted(v.items())) for k, v in extras.items()}}
    return cr.actualizar(meta, lambda: serie, **kw)


# ───────────────────────── 1. INDEC · ISSP ─────────────────────────

ISSP_URL = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_issp_{anio}.xls"
ISSP_PAGINA = "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-52"
ISSP_HOJA = "3"   # Cuadro 3: serie desestacionalizada, base 2004=100, nivel general y sectores
ISSP_COLUMNS = {
    "issp_general": ("issp nivel general", "ISSP, nivel general"),
    "issp_electricidad_gas_agua": ("electricidad, gas y agua", "ISSP, electricidad, gas y agua"),
    "issp_transporte_pasajeros": ("transporte de pasajeros", "ISSP, transporte de pasajeros"),
    "issp_telefonia": ("telefonía", "ISSP, telefonía"),
}
_RE_FIN_TITULO = re.compile(r"-\s*([a-záéíóú]+)\s+(\d{4})\s*$", re.I)


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def parsear_issp(filas: list[list], titulo: str) -> dict[str, dict]:
    """Cuadro 3 del Excel del ISSP → {clave: {AAAA-MM: índice}}.

    `filas` son las filas de la hoja, con la primera columna ya convertida a `datetime`
    en los meses. Las columnas se buscan por su encabezado y no por posición; la última
    fecha tiene que coincidir con la que declara el título («… Enero 2012-agosto 2026»)."""
    ini = next((i for i, f in enumerate(filas) if _norm(f[0]) == "período"), None)
    if ini is None:
        raise ValueError("ISSP: no hay fila de encabezado «Período»")
    enc = [_norm(c) for c in filas[ini]]
    cols = {}
    for clave, (pat, _) in ISSP_COLUMNS.items():
        # la columna de números índice es la primera que coincide (a su derecha vienen las variaciones)
        idx = next((j for j, c in enumerate(enc) if c.replace("\n", " ") == pat), None)
        if idx is None:
            raise ValueError(f"ISSP: no hay columna «{pat}» en {enc}")
        cols[clave] = idx
    salida: dict[str, dict] = {k: {} for k in cols}
    for f in filas[ini + 1:]:
        if not isinstance(f[0], (datetime, date)):
            continue
        per = f[0].strftime("%Y-%m")
        for clave, j in cols.items():
            v = f[j]
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                salida[clave][per] = float(v)
    m = _RE_FIN_TITULO.search(re.sub(r"\s+", " ", titulo or "").strip())
    if not m or m.group(1).lower() not in _MES_NUM:
        raise ValueError(f"ISSP: el título no declara el último mes: {titulo!r}")
    fin = f"{int(m.group(2)):04d}-{_MES_NUM[m.group(1).lower()]:02d}"
    for clave, s in salida.items():
        if len(s) < 100 or sorted(s)[-1] != fin:
            raise ValueError(f"ISSP {clave}: {len(s)} meses y último {sorted(s)[-1:]} ≠ título ({fin})")
        if not all(0 < v < 1000 for v in s.values()):
            raise ValueError(f"ISSP {clave}: valores fuera de rango")
    return salida


def _filas_issp(contenido: bytes) -> tuple[list[list], str]:
    import xlrd
    wb = xlrd.open_workbook(file_contents=contenido)
    hoja = wb.sheet_by_name(ISSP_HOJA)
    filas = []
    for r in range(hoja.nrows):
        fila = []
        for c in range(hoja.ncols):
            cel = hoja.cell(r, c)
            if cel.ctype == xlrd.XL_CELL_DATE or (c == 0 and cel.ctype == xlrd.XL_CELL_NUMBER
                                                   and 30000 < cel.value < 60000):
                fila.append(xlrd.xldate.xldate_as_datetime(cel.value, wb.datemode))
            else:
                fila.append(cel.value)
        filas.append(fila)
    return filas, str(hoja.cell_value(0, 0))


def bajar_issp() -> dict[str, dict]:
    """Excel del año en curso; en enero, hasta que el INDEC lo crea, el del año anterior."""
    anio = date.today().year
    for a in (anio, anio - 1):
        cont = _bajar(ISSP_URL.format(anio=a), firma=b"\xd0\xcf\x11\xe0", ok_404=True)
        if cont:
            filas, titulo = _filas_issp(cont)
            return parsear_issp(filas, titulo)
    raise ValueError("ISSP: ni el Excel de este año ni el del anterior (el INDEC contesta HTML si no existe)")


def _meta_issp(clave: str) -> dict:
    return {"clave": clave, "nombre": ISSP_COLUMNS[clave][1], "fuente": "INDEC, Indicador sintético de servicios públicos",
            "url": ISSP_URL.format(anio=date.today().year), "unidad": "índice base 2004=100",
            "frecuencia": "mensual", "hogares": False,
            "nota": ("Cuadro 3 del Excel: serie desestacionalizada, volumen físico (Laspeyres), base 2004=100. "
                     "Mide la actividad de los servicios, no sólo el consumo de los hogares. Se publica con "
                     f"~70 días de rezago; el INDEC revisa meses viejos. Página: {ISSP_PAGINA}")}


def _issp_todas(directorio=None) -> dict:
    kw = {} if directorio is None else {"directorio": directorio}
    try:
        datos = bajar_issp()
    except Exception as e:  # noqa: BLE001
        logger.error("consumo ISSP: no se pudo bajar: %s", e)
        datos = None
    res = {}
    for clave in ISSP_COLUMNS:
        if datos is None:
            res[clave] = cr.resumen(cr.leer(clave, **kw), False)
        else:
            res[clave] = cr.actualizar(_meta_issp(clave), lambda c=clave: datos[c], **kw)
    return res


# ───────────────────────── 2. INYM · yerba mate ─────────────────────────

INYM_PAGINA = "https://inym.org.ar/descargar/publicaciones/estadisticas/{anio}.html"
_RE_ENLACE_INYM = re.compile(r'<a[^>]+href="([^"]+descargar\.html\?archivo=[^"]+)"[^>]*>(.*?)</a>', re.S)


def ultimo_enlace_inym(html: str) -> tuple[str, str] | None:
    """(url, 'AAAA-MM') del informe más reciente de la página del año."""
    mejor = None
    for href, cuerpo in _RE_ENLACE_INYM.findall(html):
        t = _texto_html(cuerpo)
        m = re.match(r"([A-Za-záéíóú]+)\s+(\d{4})\b", t)
        if m and m.group(1).lower() in _MES_NUM:
            per = f"{int(m.group(2)):04d}-{_MES_NUM[m.group(1).lower()]:02d}"
            if mejor is None or per > mejor[1]:
                mejor = (_html.unescape(href), per)
    return mejor


def parsear_yerba(texto: str) -> dict[str, float]:
    """Cuadro 4 del informe del INYM: salida de molino al mercado interno (kg), 5 años por mes."""
    i = texto.find("Mercado Interno – Histórico")
    if i < 0:
        i = texto.find("Mercado Interno - Histórico")
    if i < 0:
        raise ValueError("INYM: no está el cuadro «Mercado Interno – Histórico»")
    bloque = texto[i:]
    cab = re.search(r"PERIODO((?:\s+\d{4})+)", bloque)
    if not cab:
        raise ValueError("INYM: el cuadro no tiene encabezado de años")
    anios = [int(a) for a in cab.group(1).split()]
    serie: dict[str, float] = {}
    sumas = {a: 0.0 for a in anios}
    totales = None
    for linea in bloque[cab.end():].splitlines():
        linea = _pegar_miles(linea.strip())
        m = re.match(r"([A-Za-záéíóú]+)\s+(.*)$", linea)
        if not m:
            continue
        nombre = m.group(1).lower()
        celdas = re.findall(r"\d{1,3}(?:\.\d{3})+|-", m.group(2))
        if nombre == "total":
            if len(celdas) == len(anios):
                totales = [None if c == "-" else _num_es(c) for c in celdas]
            break
        if nombre not in _MES_NUM:
            continue
        if len(celdas) != len(anios):
            raise ValueError(f"INYM {nombre}: {len(celdas)} celdas para {len(anios)} años: {linea!r}")
        for a, c in zip(anios, celdas):
            if c != "-":
                v = _num_es(c)
                serie[f"{a}-{_MES_NUM[nombre]:02d}"] = v
                sumas[a] += v
    if totales is None:
        raise ValueError("INYM: no se encontró la fila TOTAL")
    for a, tot in zip(anios, totales):
        if tot is not None and abs(sumas[a] - tot) > 1:
            raise ValueError(f"INYM {a}: los meses suman {sumas[a]:.0f} y el total dice {tot:.0f}")
    if not serie:
        raise ValueError("INYM: serie vacía")
    return serie


def bajar_yerba() -> dict[str, float]:
    anio = date.today().year
    for a in (anio, anio - 1):
        pag = _bajar(INYM_PAGINA.format(anio=a)).decode("latin-1")
        enlace = ultimo_enlace_inym(pag)
        if enlace:
            pdf = _bajar(enlace[0], firma=b"%PDF")
            return parsear_yerba(_texto_pdf(pdf))
    raise ValueError("INYM: la página de estadísticas no lista informes")


META_YERBA = {
    "clave": "yerba_mercado_interno", "nombre": "Yerba mate: salida de molino al mercado interno",
    "fuente": "INYM, Informe del Sector Yerbatero (cuadro 4)", "url": "https://inym.org.ar/estadisticas/",
    "unidad": "kg", "frecuencia": "mensual", "hogares": False,
    "nota": ("Yerba elaborada a salida de molino con destino al mercado interno, incluida la envasada "
             "estampillada y la sin estampillas (soluble, saquitos). El INYM la presenta como el indicador "
             "más cercano a la góndola. Es volumen de despacho, no consumo de los hogares."),
}


# ───────────────────────── 3. INV · vino ─────────────────────────

INV_PAGINA = "https://www.argentina.gob.ar/inv/vinos/estadisticas/mercado-interno/informes"
_RE_ENLACE_INV = re.compile(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', re.S | re.I)


def ultimo_enlace_inv(html: str) -> tuple[str, str] | None:
    """(url, 'AAAA-MM') del informe mensual más reciente, por el título del link."""
    mejor = None
    for href, cuerpo in _RE_ENLACE_INV.findall(html):
        t = _texto_html(cuerpo).lower()
        m = re.search(r"mercado interno\s*-\s*([a-záéíóú]+)\s+(\d{4})", t)
        if m and m.group(1) in _MES_NUM:
            per = f"{int(m.group(2)):04d}-{_MES_NUM[m.group(1)]:02d}"
            if mejor is None or per > mejor[1]:
                url = _html.unescape(href)
                if url.startswith("/"):
                    url = "https://www.argentina.gob.ar" + url
                mejor = (url, per)
    return mejor


def parsear_vino(texto: str) -> dict[str, float]:
    """Tabla «Mercado interno de vino por mes – variación interanual» (hl), dos años por informe."""
    m = re.search(r"VARIACI[ÓO]N INTERANUAL\s+(\d{4})-(\d{4})\s*-\s*En hect[óo]litros[^\n]*\n\s*TOTAL PA[ÍI]S", texto)
    if not m:
        raise ValueError("INV: no está la tabla mensual del total del país")
    a1, a2 = int(m.group(1)), int(m.group(2))
    serie: dict[str, float] = {}
    sumas = {a1: 0.0, a2: 0.0}
    total_n = None
    for linea in texto[m.end():].splitlines():
        linea = _pegar_miles(linea.strip())
        t = re.match(r"Total\s+(\d+)\s+meses\s+(.*)$", linea)
        if t:
            nums = _RE_MILES.findall(t.group(2))
            if len(nums) >= 2:
                total_n = (int(t.group(1)), _num_es(nums[0]), _num_es(nums[1]))
            continue
        mm = re.match(r"([A-Za-záéíóú]+)\s+(.*)$", linea)
        if not mm or mm.group(1).lower() not in _MES_NUM:
            continue
        nums = _RE_MILES.findall(mm.group(2))
        if not nums:
            continue
        mes = _MES_NUM[mm.group(1).lower()]
        serie[f"{a1}-{mes:02d}"] = _num_es(nums[0])
        sumas[a1] += _num_es(nums[0])
        if len(nums) >= 2:
            serie[f"{a2}-{mes:02d}"] = _num_es(nums[1])
            sumas[a2] += _num_es(nums[1])
    if total_n is None:
        raise ValueError("INV: no se encontró la fila «Total N meses»")
    n, t1, t2 = total_n
    meses_a2 = sum(1 for k in serie if k.startswith(f"{a2}-"))
    meses_a1_comparables = {k: v for k, v in serie.items() if k.startswith(f"{a1}-") and int(k[5:]) <= n}
    if meses_a2 != n or abs(sumas[a2] - t2) > 1 or abs(sum(meses_a1_comparables.values()) - t1) > 1:
        raise ValueError(f"INV: los meses no suman el total ({n} meses: {t1}/{t2}, leí {sumas})")
    return serie


def bajar_vino() -> dict[str, float]:
    html = _bajar(INV_PAGINA).decode("utf-8", "ignore")
    enlace = ultimo_enlace_inv(html)
    if not enlace:
        raise ValueError("INV: la página de informes no lista PDF mensuales")
    pdf = _bajar(enlace[0], firma=b"%PDF")
    texto = _texto_pdf(pdf, hasta=lambda t: "Total" in t and re.search(r"Total\s+\d+\s+meses", t)
                       and "VARIACIÓN INTERANUAL" in t)
    return parsear_vino(texto)


META_VINO = {
    "clave": "vino_mercado_interno", "nombre": "Vino: despachos al mercado interno",
    "fuente": "INV, Informe mensual del mercado interno de vinos", "url": INV_PAGINA,
    "unidad": "hl", "frecuencia": "mensual", "hogares": False,
    "nota": ("Ventas de vino en el mercado interno según el formulario MV-01/C; datos provisorios que el INV "
             "corrige en el anuario. Cada informe trae sólo los últimos 24 meses: los anteriores se conservan "
             "de lo guardado. No distingue hogares de gastronomía."),
}


# ───────────────────────── 8. Universidad de Palermo · ICP-UP ─────────────────────────

ICP_URL = "https://www.palermo.edu/Archivos_content/2025/negocios/icp-up/pdf/ICP-UP-Informe-{mes}-{anio}.pdf"
_RE_ICP = re.compile(r"\b(ene|feb|mar|abr|may|jun|jul|ago|sept?|set|oct|nov|dic)-\s*(\d{2})\s+"
                     r"(-?\d+,\d)%\s+(-?\d+,\d)%\s+(-?\d+,\d)%", re.I)


def parsear_icp(texto: str) -> tuple[dict[str, float], dict[str, dict]]:
    """Tabla 1 del informe: mensual, interanual y acumulada por mes → (serie i.a., extras)."""
    serie, mensual, acum = {}, {}, {}
    for ab, yy, mm, ia, ac in _RE_ICP.findall(texto):
        per = f"20{yy}-{_ABREV[ab.lower()]:02d}"
        serie[per] = _num_es(ia)
        mensual[per] = _num_es(mm)
        acum[per] = _num_es(ac)
    if len(serie) < 12:
        raise ValueError(f"ICP-UP: la tabla 1 trae {len(serie)} meses")
    ks = sorted(serie)
    for a, b in zip(ks, ks[1:]):
        ya, ma = int(a[:4]), int(a[5:])
        if _retroceder(int(b[:4]), int(b[5:]), 1) != (ya, ma):
            raise ValueError(f"ICP-UP: faltan meses entre {a} y {b}")
    if not all(-60 < v < 100 for v in serie.values()):
        raise ValueError("ICP-UP: interanual fuera de rango")
    return serie, {"variacion_mensual_desestacionalizada_pct": mensual, "variacion_acumulada_pct": acum}


def bajar_icp() -> tuple[dict, dict, str]:
    y, m = _mes_actual()
    for n in range(0, 4):
        yy, mm = _retroceder(y, m, n)
        url = ICP_URL.format(mes=MESES[mm - 1], anio=yy)
        cont = _bajar(url, firma=b"%PDF", ok_404=True)
        if cont:
            serie, extras = parsear_icp(_texto_pdf(cont, paginas={3, 4}))
            return serie, extras, url
    raise ValueError("ICP-UP: no hay informe en los últimos 4 meses")


def _icp(directorio=None) -> dict:
    url_usada = []

    def obtener():
        serie, extras, url = bajar_icp()
        url_usada.append(url)
        return serie, extras

    meta = {"clave": "icp_up", "nombre": "Índice de consumo privado ICP-UP (Universidad de Palermo)",
            "fuente": "Universidad de Palermo, Facultad de Negocios, Monitor del consumo privado",
            "url": ICP_URL.format(mes="<mes>", anio="<año>"), "unidad": "% interanual",
            "frecuencia": "mensual", "hogares": True,
            "nota": ("Indicador adelantado del consumo privado, serie original; el informe sólo da la variación "
                     "(no publica el nivel), por eso el valor es la interanual. Trae 13 meses por informe: los "
                     "anteriores se conservan de lo guardado. Campos extra por período: mensual desestacionalizada "
                     "y acumulada del año.")}
    # la url del informe que se usó se fija en el registro apenas se sabe
    res = _extras_y_serie(meta, obtener, directorio, conservar=True)
    if url_usada:
        kw = {} if directorio is None else {"directorio": directorio}
        reg = cr.leer("icp_up", **kw)
        reg["url"] = url_usada[0]
        cr.guardar(reg, **kw)
    return res


# ───────────────────────── 7. CILFA · medicamentos ─────────────────────────

CILFA_INDICE = "https://cilfa.org.ar/wp1/cilfa-al-dia/"
_RE_PDF_CILFA = re.compile(r'href="(https://cilfa\.org\.ar/[^"]*CILFA-al-Dia[^"]*\.pdf)"', re.I)
_RE_CILFA_FRASE = re.compile(
    r"En (\w+) de (\d{4}),? las ventas farmac[ée]uticas[^.]*?\b(aument\w*|crec\w*|cay\w*|disminu\w*|baj\w*)\s+"
    r"(?:un\s+)?(-?\d+,\d)\s*%", re.S)
_RE_CILFA_FILA = re.compile(r"^(\d{2,3},\d)\s+(-?\d+,\d)\s*%\s+(\d{1,3}(?:\.\d{3})*,\d)\s+(-?\d+,\d)\s*%", re.M)


def enlaces_cilfa(html: str) -> list[str]:
    return sorted(set(_RE_PDF_CILFA.findall(html)))


def parsear_cilfa(texto: str) -> tuple[str, float, float]:
    """Un informe «CILFA al día» → ('AAAA-MM', millones de unidades, variación interanual %).

    La frase («En agosto de 2026, … aumentaron un 3,2 % en unidades») fija el mes; la fila
    «Unidades (millones)» del cuadro final da el valor. Las dos tienen que coincidir en la variación."""
    f = _RE_CILFA_FRASE.search(texto)
    if not f or f.group(1).lower() not in _MES_NUM:
        raise ValueError("CILFA: no está la frase del mercado farmacéutico")
    per = f"{int(f.group(2)):04d}-{_MES_NUM[f.group(1).lower()]:02d}"
    var_frase = _num_es(f.group(4)) * (-1 if f.group(3).lower().startswith(("cay", "disminu", "baj")) else 1)
    fila = _RE_CILFA_FILA.search(texto)
    if not fila:
        raise ValueError("CILFA: no está la fila «Unidades (millones)»")
    unidades, var_tabla = _num_es(fila.group(1)), _num_es(fila.group(2))
    if abs(var_frase - var_tabla) > 0.05:
        raise ValueError(f"CILFA {per}: la frase dice {var_frase} y el cuadro {var_tabla}")
    if not 20 < unidades < 150:
        raise ValueError(f"CILFA {per}: {unidades} M de unidades fuera de rango")
    return per, unidades, var_tabla


def bajar_cilfa() -> tuple[dict, dict]:
    enlaces: set[str] = set()
    for p in range(1, 7):
        url = CILFA_INDICE if p == 1 else f"{CILFA_INDICE}page/{p}/"
        r = requests.get(url, headers=HTTP_HEADERS, timeout=HTTP_TIMEOUT)
        if r.status_code == 404:
            break
        r.raise_for_status()
        nuevos = set(enlaces_cilfa(r.text)) - enlaces
        if not nuevos:
            break
        enlaces |= nuevos
    if not enlaces:
        raise ValueError("CILFA: el índice no lista informes")
    serie, var = {}, {}
    for url in sorted(enlaces):
        try:
            texto = _texto_pdf(_bajar(url, firma=b"%PDF"),
                               hasta=lambda t: bool(_RE_CILFA_FRASE.search(t) and _RE_CILFA_FILA.search(t)))
            per, u, v = parsear_cilfa(texto)
            serie[per], var[per] = u, v
        except Exception as e:  # noqa: BLE001 — un informe con otro formato no tumba a los demás
            logger.warning("CILFA: no se leyó %s: %s", url, e)
    if not serie:
        raise ValueError("CILFA: ningún informe se pudo leer")
    return serie, {"variacion_interanual_pct": var}


META_CILFA = {
    "clave": "medicamentos_unidades", "nombre": "Medicamentos: unidades vendidas del mercado total",
    "fuente": "CILFA («CILFA al día»), con datos de IQVIA Argentina", "url": CILFA_INDICE,
    "unidad": "millones de unidades", "frecuencia": "mensual", "hogares": False,
    "nota": ("Ventas farmacéuticas del mercado total argentino en unidades. El informe sale ~50 días después del "
             "mes. El índice del sitio lista los informes más recientes: los meses que ya no figuran se conservan "
             "de lo guardado. Campo extra por período: variación interanual publicada."),
}


# ───────────────────────── 11. BCRA · pagos minoristas con tarjeta ─────────────────────────

BCRA_PAGINA = "https://www.bcra.gob.ar/publicaciones/informe-de-pagos-minoristas-{mes}-de-{anio}/"
BCRA_PDFS = (
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/Informes/informe-mensual-pagos-minoristas-{anio}-{mm:02d}.pdf",
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/informe-pagos-minoristas-{anio}-{mm:02d}.pdf",
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/Informe-Mensual-de-Pagos-Minoristas-{mes}-{anio}.pdf",
)
_NUM = r"(-?[\d.,]+)"
_RE_DEBITO = re.compile(
    r"D[ée]bito\s*:\s*se efectuaron ([\d.,]+) millones de transacciones por \$ ([\d.,]+) (?:billones|miles de millones|millones)?"
    r"[^.]*? en (\w+) \(\s*[úu]ltimo dato disponible\s*\),?\s*con (?:un |una )?(\w+) (?:de |del )?" + _NUM +
    r"\s*% i\.a\. en cantidades y (?:de |del )?" + _NUM + r"\s*% i\.a\. en montos reales", re.I)
_RE_CREDITO = re.compile(
    r"Cr[ée]dito\s*:\s*se observaron (\w+) interanuales de " + _NUM + r"\s*% en cantidades y " + _NUM +
    r"\s*% en montos reales,\s*realiz[áa]ndose ([\d.,]+) millones de pagos", re.I)
_NEG = ("disminu", "ca", "baja")


def _con_signo(palabra: str, texto_num: str) -> float:
    """El signo lo trae el número («-13,3») o, si no, el verbo («disminuciones de 6,9»)."""
    v = _num_es(texto_num)
    if texto_num.startswith("-"):
        return v
    return -v if palabra.lower().startswith(_NEG) else v


def parsear_pagos(texto: str, anio_informe: int, mes_informe: int) -> dict:
    """Texto de un informe mensual de pagos minoristas → {'periodo', 'debito': {...}, 'credito': {...}}.

    El informe de un mes trae tarjetas con 1 o 2 meses de rezago: el mes se lee de la frase
    («en septiembre (último dato disponible)»), no del informe. El año se infiere: si ese mes es
    posterior al del informe, es del año anterior."""
    d = _RE_DEBITO.search(texto)
    c = _RE_CREDITO.search(texto)
    if not d or not c:
        raise ValueError("BCRA: no están las frases de débito y crédito")
    mes = d.group(3).lower()
    if mes not in _MES_NUM:
        raise ValueError(f"BCRA: mes {mes!r}")
    mnum = _MES_NUM[mes]
    anio = anio_informe if mnum <= mes_informe else anio_informe - 1
    return {
        "periodo": f"{anio:04d}-{mnum:02d}",
        "debito": {"millones": _num_es(d.group(1)), "ia_cantidad": _con_signo(d.group(4), d.group(5)),
                   "ia_monto_real": _con_signo(d.group(4), d.group(6))},
        "credito": {"millones": _num_es(c.group(4)), "ia_cantidad": _con_signo(c.group(1), c.group(2)),
                    "ia_monto_real": _con_signo(c.group(1), c.group(3))},
    }


def _ambas(t: str) -> bool:
    return bool(_RE_DEBITO.search(t) and _RE_CREDITO.search(t))


def _texto_informe_bcra(y: int, m: int) -> str | None:
    pag = _bajar(BCRA_PAGINA.format(mes=MESES[m - 1], anio=y), ok_404=True)
    if pag:
        t = _texto_html(pag)
        if _ambas(t):
            return t
    for patron in BCRA_PDFS:
        cont = _bajar(patron.format(anio=y, mm=m, mes=MESES[m - 1]), firma=b"%PDF", ok_404=True)
        if cont:
            return re.sub(r"\s+", " ", _texto_pdf(
                cont, hasta=lambda t: _ambas(re.sub(r"\s+", " ", t))))
    return None


# Con la red caída, 16 informes a 60 s cada uno pasarían el tope de la corrida (Codex, 4-dic-2026).
PRESUPUESTO_PAGOS_S = 90


def bajar_pagos(meses_atras: int = 16) -> dict[str, dict]:
    y0, m0 = _mes_actual()
    res: dict[str, dict] = {}
    limite = time.monotonic() + PRESUPUESTO_PAGOS_S
    for n in range(0, meses_atras):
        if time.monotonic() > limite:
            logger.warning("BCRA pagos: se agotó el presupuesto de %d s; sigo con lo leído", PRESUPUESTO_PAGOS_S)
            break
        y, m = _retroceder(y0, m0, n)
        try:
            t = _texto_informe_bcra(y, m)
            if t:
                p = parsear_pagos(t, y, m)
                # Se recorre del informe más nuevo al más viejo: si dos traen el mismo
                # período, queda el más nuevo (puede venir revisado).
                res.setdefault(p["periodo"], p)
        except Exception as e:  # noqa: BLE001
            logger.warning("BCRA pagos %04d-%02d: %s", y, m, e)
    if not res:
        raise ValueError("BCRA: ningún informe de pagos minoristas se pudo leer")
    return res


NOTA_PAGOS = ("QUIEBRE DE SERIE. (1) Desde dic-2025 (Com. A 8310) las tarjetas prepagas se informan por separado y "
              "dejan de sumarse a crédito. (2) Desde agosto de 2026 la fuente es el régimen informativo de la Com. A "
              "8310 de los proveedores de servicios de pago adquirentes: el total de operaciones hechas en el país por "
              "residentes y no residentes. Los niveles y las variaciones interanuales de antes y después de esas fechas "
              "no son comparables (p. ej. débito: -8,4 % i.a. en cantidades en julio y +7,1 % en agosto con la nueva "
              "fuente). El informe da cada mes de tarjetas con 1 a 2 meses de rezago.")


def _pagos(directorio=None) -> dict:
    kw = {} if directorio is None else {"directorio": directorio}
    try:
        datos = bajar_pagos()
    except Exception as e:  # noqa: BLE001
        logger.error("consumo pagos BCRA: no se pudo actualizar: %s", e)
        return {k: cr.resumen(cr.leer(k, **kw), False) for k in ("pagos_debito", "pagos_credito")}
    res = {}
    for clave, tipo, nombre in (("pagos_debito", "debito", "Pagos con tarjeta de débito"),
                                ("pagos_credito", "credito", "Pagos con tarjeta de crédito")):
        serie = {p: v[tipo]["millones"] for p, v in datos.items()}
        extras = {"variacion_interanual_cantidad_pct": {p: v[tipo]["ia_cantidad"] for p, v in datos.items()},
                  "variacion_interanual_monto_real_pct": {p: v[tipo]["ia_monto_real"] for p, v in datos.items()}}
        meta = {"clave": clave, "nombre": nombre, "fuente": "BCRA, Informe de Pagos Minoristas",
                "url": "https://www.bcra.gob.ar/publicaciones/informe-de-pagos-minoristas-octubre-de-2026/",
                "unidad": "millones de transacciones", "frecuencia": "mensual", "hogares": True,
                "nota": NOTA_PAGOS}
        res[clave] = _extras_y_serie(meta, lambda s=serie, e=extras: (s, e), directorio, conservar=True)
    return res


# ───────────────────────── manuales ─────────────────────────

def validar_manual(reg: dict) -> dict:
    """Un registro manual tiene que decir de dónde sale cada período: `fuentes_por_periodo`
    con una url https por cada mes de la serie. Levanta ValueError si no."""
    cr.validar(reg)
    if reg["carga"] != "manual":
        raise ValueError(f"{reg['clave']}: no es una carga manual")
    fuentes = reg.get("fuentes_por_periodo")
    if not isinstance(fuentes, dict):
        raise ValueError(f"{reg['clave']}: falta «fuentes_por_periodo»")
    faltan = [p for p in reg["serie"] if not str(fuentes.get(p, "")).startswith("https://")]
    if faltan:
        raise ValueError(f"{reg['clave']}: períodos sin url de fuente: {faltan}")
    sobran = [p for p in fuentes if p not in reg["serie"]]
    if sobran:
        raise ValueError(f"{reg['clave']}: fuentes de períodos que no están en la serie: {sobran}")
    if not str(reg.get("verificado", "")):
        raise ValueError(f"{reg['clave']}: falta la fecha de verificación («verificado»)")
    date.fromisoformat(reg["verificado"])
    return reg


def leer_manual(clave: str, directorio=None) -> dict:
    kw = {} if directorio is None else {"directorio": directorio}
    try:
        reg = cr.leer(clave, **kw)
        if reg is not None:
            validar_manual(reg)
        return cr.resumen(reg, False)
    except Exception as e:  # noqa: BLE001
        logger.error("consumo %s (manual): registro inválido: %s", clave, e)
        return cr.resumen(None, False)


# ───────────────────────── punto de entrada ─────────────────────────

def _actualizar_conservando(meta: dict, bajar, directorio=None) -> dict:
    """Como `cr.actualizar`, pero los períodos que el informe ya no trae (ventana móvil
    de dos o cinco años) se conservan del registro guardado."""
    kw = {} if directorio is None else {"directorio": directorio}
    previo = cr.leer(meta["clave"], **kw)

    def unir():
        nuevo = bajar()
        if not nuevo:
            return nuevo
        return {**((previo or {}).get("serie") or {}), **nuevo}
    return cr.actualizar(meta, unir, **kw)


def _protegida(nombre: str, f, *claves: str) -> dict:
    """Una fuente que revienta no deja sin resumen a las demás."""
    try:
        return f()
    except Exception as e:  # noqa: BLE001
        logger.error("consumo_informes %s: %s", nombre, e)
        return {c: cr.resumen(None, False) for c in claves}


def fetch_consumo_informes(directorio=None) -> dict:
    """{clave: {ultimo, valor, fresco}} de las series de este módulo (automáticas y manuales)."""
    kw = {} if directorio is None else {"directorio": directorio}
    res: dict = {}
    res.update(_protegida("ISSP", lambda: _issp_todas(directorio), *ISSP_COLUMNS))
    res.update(_protegida("INYM", lambda: {"yerba_mercado_interno": _actualizar_conservando(META_YERBA, bajar_yerba, directorio)},
                          "yerba_mercado_interno"))
    res.update(_protegida("INV", lambda: {"vino_mercado_interno": _actualizar_conservando(META_VINO, bajar_vino, directorio)},
                          "vino_mercado_interno"))
    res.update(_protegida("ICP-UP", lambda: {"icp_up": _icp(directorio)}, "icp_up"))
    res.update(_protegida("CILFA", lambda: {"medicamentos_unidades": _extras_y_serie(
        META_CILFA, bajar_cilfa, directorio, conservar=True)}, "medicamentos_unidades"))
    res.update(_protegida("BCRA", lambda: _pagos(directorio), "pagos_debito", "pagos_credito"))
    for clave in MANUALES:
        res[clave] = leer_manual(clave, directorio)
    return res
