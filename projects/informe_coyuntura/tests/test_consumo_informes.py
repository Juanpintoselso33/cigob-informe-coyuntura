"""Colector de series de consumo desde informes (ADR-0447): parsers sin red y registros manuales.

Los fixtures son recortes chicos de lo que devuelven las fuentes reales (verificadas el
4-dic-2026), con los defectos que traen: miles partidos por un espacio en los PDF del INYM
y del INV, un mes cortado en dos líneas en el ICP-UP, y los distintos verbos del BCRA.
"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

from consumo_carga import cargar  # noqa: E402

ci = cargar("consumo_informes")
cr = cargar("consumo_registro")


# ───────────────────────── ISSP ─────────────────────────

def _filas_issp(n_meses=176, ultimo_titulo="Enero 2012-agosto 2026"):
    enc = ["Período", "ISSP\nNivel general", "Electricidad, gas y agua", "Recolección de residuos",
           "Transporte de pasajeros", "Transporte de carga", "Peajes", "Servicios de Correo ", "Telefonía"]
    filas = [["Cuadro 3"] + [""] * 8, [""] * 9, enc, ["", "Números índice"] + [""] * 7]
    y, m = 2012, 1
    for i in range(n_meses):
        filas.append([datetime(y, m, 1)] + [100.0 + i, 120.0 + i, 130.0, 140.0 + i, 90.0, 150.0, 50.0, 260.0 + i])
        m += 1
        if m == 13:
            y, m = y + 1, 1
    filas.append(["", "", "", "", "", "", "", "", ""])
    filas.append(["Fuente: INDEC", "", "", "", "", "", "", "", ""])
    return filas, f"Cuadro 3. Indicador… Serie desestacionalizada.  {ultimo_titulo}"


def test_issp_lee_las_cuatro_series_por_encabezado():
    filas, titulo = _filas_issp()
    out = ci.parsear_issp(filas, titulo)
    assert set(out) == set(ci.ISSP_COLUMNS)
    assert out["issp_general"]["2012-01"] == 100.0 and out["issp_general"]["2026-08"] == 275.0
    assert out["issp_telefonia"]["2026-08"] == 260.0 + 175
    assert len(out["issp_general"]) == 176


def test_issp_rechaza_si_el_ultimo_mes_no_es_el_del_titulo():
    filas, titulo = _filas_issp(ultimo_titulo="Enero 2012-septiembre 2026")
    with pytest.raises(ValueError, match="título"):
        ci.parsear_issp(filas, titulo)


def test_issp_rechaza_si_cambia_el_encabezado():
    filas, titulo = _filas_issp()
    filas[2][4] = "Transporte aéreo"
    with pytest.raises(ValueError, match="columna"):
        ci.parsear_issp(filas, titulo)


# ───────────────────────── INYM · yerba ─────────────────────────

YERBA = """Cuadro 4.
Yerba Mate a Salida de Molino – Mercado Interno – Histórico
PERIODO 2025 2026
Enero 2 0.169.086 21.400.512
Febrero 19.921.567 1 9.284.754
Marzo 2 3.224.844 -
TOTAL 63.315.497 40.685.266
Valores expresados en Kilogramos.-
"""


def test_yerba_pega_los_miles_partidos_y_valida_los_totales():
    s = ci.parsear_yerba(YERBA)
    assert s["2025-01"] == 20_169_086 and s["2026-02"] == 19_284_754 and s["2025-03"] == 23_224_844
    assert "2026-03" not in s  # «-» es un mes sin dato


def test_yerba_rechaza_si_los_meses_no_suman_el_total():
    with pytest.raises(ValueError, match="total"):
        ci.parsear_yerba(YERBA.replace("40.685.266", "40.685.999"))


def test_yerba_elige_el_informe_mas_reciente_del_indice():
    html = ('<a class="archivos-archivo-texto" href="https://inym.org.ar/descargar.html?archivo=AAA">'
            '<span class="nombre">Septiembre 2026. Estad&iacute;sticas del Sector Yerbatero Argentino</span></a>'
            '<a class="archivos-archivo-texto" href="https://inym.org.ar/descargar.html?archivo=BBB">'
            '<span class="nombre">Octubre 2026. Estad&iacute;sticas del Sector Yerbatero Argentino</span></a>'
            '<a href="/descargar/publicaciones/estadisticas/2025.html">2025</a>')
    assert ci.ultimo_enlace_inym(html) == ("https://inym.org.ar/descargar.html?archivo=BBB", "2026-10")


# ───────────────────────── INV · vino ─────────────────────────

VINO = """MERCADO INTERNO DE VINO POR MES - VARIACIÓN INTERANUAL 2025-2026 - En hectólitros - Datos Provisorios
TOTAL PAIS
MESES
Var. %
2025 2026
Total 2 meses 1.086.898 1.064.405 -2,1
Promedio mensual 543.449 532.203 -2,1
Enero 5 52.420 558.556 1,1
Febrero 5 34.478 505.849 -5,4
Marzo 5 56.809
Fuente: Instituto Nacional de Vitivinicultura
TOTAL 7.460.499 6.049.946
"""


def test_vino_lee_dos_anios_y_valida_el_total_de_n_meses():
    s = ci.parsear_vino(VINO)
    assert s["2025-01"] == 552_420 and s["2026-02"] == 505_849 and s["2025-03"] == 556_809
    assert "2026-03" not in s


def test_vino_rechaza_si_no_suma_el_total():
    with pytest.raises(ValueError, match="suman"):
        ci.parsear_vino(VINO.replace("1.064.405", "1.064.000"))


def test_vino_elige_el_informe_mas_reciente():
    html = ('<a href="https://www.argentina.gob.ar/sites/default/files/2018/10/sep26.pdf">VENTAS DE VINO AL MERCADO '
            'INTERNO - SEPTIEMBRE 2026 (pdf, 2.5 Mb)</a>'
            '<a href="https://www.argentina.gob.ar/sites/default/files/2018/10/oct26.pdf">VENTAS DE VINO AL MERCADO '
            'INTERNO - OCTUBRE 2026 (pdf, 2.5 Mb)</a>')
    assert ci.ultimo_enlace_inv(html)[1] == "2026-10"
    assert ci.ultimo_enlace_inv(html)[0].endswith("oct26.pdf")


# ───────────────────────── ICP-UP ─────────────────────────

def _tabla_icp(omitir=None):
    meses = ["oct- 25", "nov- 25", "dic-25", "ene-26", "feb-26\n", "mar-26", "abr-26", "may-26", "jun-26",
             "jul-26", "ago-26", "sept-26", "oct-26"]
    filas = []
    for i, m in enumerate(meses):
        if omitir == i:
            continue
        filas.append(f"{m} {i - 5},0% {i - 4},5% 1,{i % 10}%")
    return "Tabla 1. Variación\n" + "\n".join(filas) + "\nÍndices de consumo por categoría"


def test_icp_lee_trece_meses_aun_con_el_mes_cortado_en_dos_lineas():
    serie, extras = ci.parsear_icp(_tabla_icp())
    assert len(serie) == 13 and serie["2025-10"] == -4.5 and serie["2026-02"] == 0.5
    assert serie["2026-09"] == 7.5  # «sept-26»
    assert set(extras) == {"variacion_mensual_desestacionalizada_pct", "variacion_acumulada_pct"}


def test_icp_rechaza_si_falta_un_mes():
    with pytest.raises(ValueError, match="faltan meses"):
        ci.parsear_icp(_tabla_icp(omitir=6))


# ───────────────────────── CILFA ─────────────────────────

CILFA = """MERCADO FARMACÉUTICO
En agosto de 2026, las ventas farmacéuticas del mercado total argentino aumentaron un 3,2% en unidades con
respecto al mismo mes del año pasado. En valores, el mercado alcanzó ventas por USD 873 millones.
...
60,8 3,2% 480,5 2,3%
"""


def test_cilfa_lee_mes_unidades_y_variacion():
    assert ci.parsear_cilfa(CILFA) == ("2026-08", 60.8, 3.2)


def test_cilfa_con_caida_toma_el_signo_del_verbo_y_lo_cruza_con_el_cuadro():
    t = CILFA.replace("agosto", "julio").replace("aumentaron un 3,2%", "cayeron un 0,7%").replace(
        "60,8 3,2%", "62,6 -0,7%")
    assert ci.parsear_cilfa(t) == ("2026-07", 62.6, -0.7)


def test_cilfa_rechaza_si_la_frase_y_el_cuadro_no_coinciden():
    with pytest.raises(ValueError, match="frase"):
        ci.parsear_cilfa(CILFA.replace("60,8 3,2%", "60,8 4,9%"))


def test_cilfa_descubre_los_pdf_del_indice():
    html = ('<a href="https://cilfa.org.ar/wp1/wp-content/uploads/2026/11/2026.11.20_CILFA-al-Dia_Noviembre_2026.pdf">'
            '</a><a href="https://cilfa.org.ar/otra.pdf"></a>')
    assert len(ci.enlaces_cilfa(html)) == 1


# ───────────────────────── BCRA ─────────────────────────

def test_pagos_con_verbo_numero_con_signo_y_mes_de_rezago():
    t = ("Débito: se efectuaron 185,8 millones de transacciones por $ 6,8 billones en septiembre (último dato "
         "disponible), con un incremento del 10,5 % i.a. en cantidades y de 15,1 % i.a. en montos reales. "
         "Crédito: se observaron variaciones interanuales de -18,3 % en cantidades y -19,1 % en montos reales, "
         "realizándose 143,3 millones de pagos por $ 9,6 billones.")
    p = ci.parsear_pagos(t, 2026, 10)
    assert p["periodo"] == "2026-09"
    assert p["debito"] == {"millones": 185.8, "ia_cantidad": 10.5, "ia_monto_real": 15.1}
    assert p["credito"] == {"millones": 143.3, "ia_cantidad": -18.3, "ia_monto_real": -19.1}


def test_pagos_disminuciones_son_negativas_y_el_mes_posterior_es_del_anio_anterior():
    t = ("Débito : se efectuaron 162,8 millones de transacciones por $ 4,9 billones de pesos en diciembre (último "
         "dato disponible), con disminuciones de 28,4 % i.a. en cantidades y de 30,1 % i.a. en montos reales. "
         "Crédito: se observaron incrementos interanuales de 7,4 % en cantidades y 1,8 % en montos reales, "
         "realizándose 181,6 millones de pagos por $ 10,6 billones")
    p = ci.parsear_pagos(t, 2026, 1)
    assert p["periodo"] == "2025-12"
    assert p["debito"]["ia_cantidad"] == -28.4 and p["debito"]["ia_monto_real"] == -30.1
    assert p["credito"]["ia_cantidad"] == 7.4


def test_pagos_con_variaciones_del_trae_el_signo_en_el_numero():
    t = ("Débito: se efectuaron 177 millones de transacciones por $ 4,7 billones de pesos en octubre (último dato "
         "disponible), con variaciones del -13,3 % i.a. en cantidades y del -13,3 % i.a. en montos reales. "
         "Crédito: se observaron incrementos interanuales de 7,4 % en cantidades y 1,8 % en montos reales, "
         "realizándose 188,9 millones de pagos por $ 10 billones.")
    assert ci.parsear_pagos(t, 2025, 11)["debito"]["ia_cantidad"] == -13.3


def test_pagos_sin_las_frases_levanta():
    with pytest.raises(ValueError):
        ci.parsear_pagos("nada", 2026, 10)


def test_la_nota_de_pagos_declara_los_dos_quiebres():
    n = ci.NOTA_PAGOS
    assert "A 8310" in n and "dic-2025" in n and "agosto de 2026" in n and "residentes y no residentes" in n
    assert "prepagas" in n


# ───────────────────────── CAME, CAC y OCLA (automáticas desde el 1-ene-2027) ─────────────────────────

CAME = """Resumen ejecutivo
Noviembre 2026
Índice de ventas
Variaciones porcentuales
minoristas
Intermensual
Interanual Acumulada
desestacionalizada
95,5
-1,2 0,8 -1,9
% %
%
Noviembre 2026 Noviembre 2026 Noviembre 2026 Noviembre 2026
Variaciones porcentuales, por rubro. Intermensual
Alimentos y bebidas -4,1% -3,2% -0,7%
1
"""


def test_came_lee_mes_nivel_e_interanual_y_no_los_rubros():
    assert ci.parsear_came(CAME) == ("2026-11", 95.5, -1.2)


@pytest.mark.parametrize("texto", [CAME.replace("95,5\n", ""), CAME.replace("-1,2 0,8 -1,9", "-1,2 0,8"),
                                   CAME.replace("Noviembre 2026\nÍndice", "Índice"), "nada"])
def test_came_rechaza_un_resumen_con_otra_forma(texto):
    with pytest.raises(ValueError, match="CAME"):
        ci.parsear_came(texto)


def test_came_elige_el_ultimo_comunicado_mensual_y_no_el_de_navidad():
    html = ('<a href="/prensa/574311273/navidad-2026-las-ventas-minoristas-subieron-01-frente-al-ano-pasado">'
            '<a href="/prensa/14670/las-ventas-minoristas-pyme-bajaron-38-interanual-en-julio">'
            '<a href="https://www.redcame.org.ar/prensa/574311253/las-ventas-minoristas-pyme-bajaron-12-en-noviembre">')
    assert ci.ultima_nota_came(html).endswith("/prensa/574311253/las-ventas-minoristas-pyme-bajaron-12-en-noviembre")


@pytest.mark.parametrize("href", ["https://www.redcame.org.ar/documentos-online/14773",
                                  "https://www.redcame.org.ar/advf/documentos/2026/11/6aef7b7ee2a1e.pdf"])
def test_came_reconoce_las_dos_formas_de_enlazar_el_informe(href):
    assert ci._RE_CAME_PDF.findall(f'haga <a href="{href}" target="_blank">') == [href]


def _red(monkeypatch, paginas):
    monkeypatch.setattr(ci, "_mes_actual", lambda: (2027, 1))
    monkeypatch.setattr(ci, "_bajar", lambda url, **k: paginas[url].encode())
    monkeypatch.setattr(ci, "_texto_pdf", lambda b, **k: b.decode())


def _red_came(monkeypatch):
    nota = ci.CAME_BASE + "/prensa/9/las-ventas-minoristas-pyme-x"
    _red(monkeypatch, {ci.CAME_LISTADO: '<a href="/prensa/9/las-ventas-minoristas-pyme-x">',
                       nota: '<a href="https://www.redcame.org.ar/documentos-online/1">',
                       "https://www.redcame.org.ar/documentos-online/1": CAME})


def test_came_controla_la_interanual_contra_el_nivel_guardado(monkeypatch):
    _red_came(monkeypatch)
    serie, extras, _ = ci.bajar_came({"2025-11": 96.7})
    assert serie == {"2026-11": 95.5} and extras["interanual_pct"] == {"2026-11": -1.2}
    with pytest.raises(ValueError, match="informe dice"):
        ci.bajar_came({"2025-11": 94.0})
    with pytest.raises(ValueError, match="un año antes"):
        ci.bajar_came({})


CAC = ("En {mes} de 2026 , el Indicador de Consumo (IC) de la Cámara Argentina de Comercio y Servicios (CAC) mostró {ia} "
       "en la comparación interanual (i.a.), y un decrecimiento desestacionalizado de 0,3% frente al mes anterior. "
       "En {mes} el IC registró {ia2} , la cuarta. {rev}")


def _cac(mes="noviembre", ia="una caída de 1,9%", ia2="una caída interanual de 1,9%", rev=""):
    return CAC.format(mes=mes, ia=ia, ia2=ia2, rev=rev)


@pytest.mark.parametrize("ia, ia2, valor", [
    ("una caída de 1,9%", "una caída interanual de 1,9%", -1.9),
    ("un decrecimiento de 1%", "un decrecimiento interanual del 1%", -1.0),
    ("un crecimiento de 2%", "un crecimiento interanual del 2%", 2.0),
    ("una caída de 1,1%", "una variación interanual de -1,1%", -1.1),
])
def test_cac_lee_el_signo_de_la_palabra_o_del_numero(ia, ia2, valor):
    assert ci.parsear_cac(_cac(ia=ia, ia2=ia2)) == ("2026-11", valor, {})


@pytest.mark.parametrize("frase, esperado", [
    ("en octubre el EMAE retrocedió un 1,8% en términos interanuales, mientras que el IC los hizo en 0,6%.", {"2026-10": -0.6}),
    ("para junio el EMAE avanzó un 2,7% en términos interanuales, mientras que el IC retrocedió en 1,2%.", {"2026-06": -1.2}),
    ("en junio el EMAE avanzó un 2,7% en términos interanuales, mientras que el IC cayó 1% interanual.", {"2026-06": -1.0}),
    ("en octubre el EMAE avanzó un 1% en términos interanuales, mientras que el IC osciló en 0,6%.", {}),
])
def test_cac_lee_el_valor_revisado_de_un_mes_anterior(frase, esperado):
    assert ci.parsear_cac(_cac(rev=frase))[2] == esperado


def test_cac_rechaza_si_la_nota_se_contradice_e_ignora_las_ajenas():
    with pytest.raises(ValueError, match="distintas"):
        ci.parsear_cac(_cac(ia2="una caída interanual de 2,9%"))
    with pytest.raises(ValueError, match="forma esperada"):
        ci.parsear_cac("El Indicador de Consumo (IC) no cambió.")
    assert ci.parsear_cac("El consumo de energía creció 3% en la comparación interanual (i.a.)") is None


def test_cac_la_revision_mas_nueva_gana_y_no_reabre_la_historia(monkeypatch, tmp_path):
    rev = "en octubre el EMAE retrocedió un 1,8% en términos interanuales, mientras que el IC lo hizo en 0,6%."
    vieja = _cac("agosto").replace("2026", "2025")
    _red(monkeypatch, {ci.CAC_LISTADO: '<a href="/noticias/z-consumo-oct"><a href="/noticias/a-consumo-nov">'
                                       '<a href="/noticias/consumo-viejo">',
                       ci.CAC_BASE + "/noticias/z-consumo-oct": _cac("octubre", "una caída de 0,4%", "una baja interanual de 0,4%"),
                       ci.CAC_BASE + "/noticias/a-consumo-nov": _cac(rev=rev),
                       ci.CAC_BASE + "/noticias/consumo-viejo": vieja})
    cr.guardar({**ci.META_CAC, "carga": "manual", "serie": {"2026-07": 2.0, "2026-10": -0.4},
                "fuentes_por_periodo": {"2026-07": "https://x.org/j", "2026-10": "https://x.org/o"}}, tmp_path)
    assert ci._conservando(ci.META_CAC, ci.bajar_cac, tmp_path) == {"ultimo": "2026-11", "valor": -1.9, "fresco": True}
    reg = cr.leer("cac_consumo", tmp_path)
    assert reg["serie"] == {"2026-07": 2.0, "2026-10": -0.6, "2026-11": -1.9}
    assert reg["carga"] == "automatica" and reg["url"].endswith("a-consumo-nov")
    assert reg["fuentes_por_periodo"]["2026-10"].endswith("a-consumo-nov")
    assert reg["fuentes_por_periodo"]["2026-07"] == "https://x.org/j"


OCLA = "La comparación interanual ({m}/26 vs {m}/25) indicó una {vol} y {lit} en litros de leche equivalentes."


@pytest.mark.parametrize("m, vol, lit, esperado", [
    ("noviembre", "suba en volumen de productos del 6,2%", "también del 1,7%", ("2026-11", 1.7)),
    ("octubre", "baja en volumen de productos del 0,2%", "también del 0,7%", ("2026-10", -0.7)),
    ("abr", "suba en volumen de productos del -1,9%", "del -2,9%", ("2026-04", -2.9)),
    ("may", "baja en volumen de productos del -0,8%", "una suba del 0,5%", ("2026-05", 0.5)),
    ("agosto", "suba en volumen de productos del +4,4%", "del 1,6%", ("2026-08", 1.6)),
])
def test_ocla_lee_el_signo_en_todas_las_formas_que_uso(m, vol, lit, esperado):
    assert ci.parsear_ocla(OCLA.format(m=m, vol=vol, lit=lit)) == esperado


@pytest.mark.parametrize("texto", [
    OCLA.format(m="abr", vol="suba en volumen de productos del -1,9%", lit="del 2,9%"),  # signo ambiguo
    OCLA.format(m="abr", vol="suba en volumen de productos del 1,9%", lit="del 2,9%").replace("/25", "/24"),
    "nada",
])
def test_ocla_rechaza_lo_que_no_se_puede_leer_sin_adivinar(texto):
    with pytest.raises(ValueError, match="OCLA"):
        ci.parsear_ocla(texto)


# ───────────────────────── manuales ─────────────────────────

def _manual(**cambio):
    reg = {"clave": "prueba", "nombre": "P", "fuente": "F", "url": "https://x.org", "unidad": "% interanual",
           "frecuencia": "mensual", "hogares": True, "carga": "manual", "verificado": "2026-12-04",
           "serie": {"2026-09": -1.2, "2026-10": 0.9},
           "fuentes_por_periodo": {"2026-09": "https://x.org/a", "2026-10": "https://x.org/b"}}
    reg.update(cambio)
    return reg


def test_manual_valido_pasa():
    ci.validar_manual(_manual())


@pytest.mark.parametrize("cambio", [
    {"carga": "automatica"},
    {"fuentes_por_periodo": {"2026-09": "https://x.org/a"}},                       # falta la url de un mes
    {"fuentes_por_periodo": {"2026-09": "https://x.org/a", "2026-10": "x"}},       # url no https
    {"fuentes_por_periodo": {"2026-09": "https://x.org/a", "2026-10": "https://x.org/b",
                             "2026-08": "https://x.org/c"}},                       # fuente de un mes que no está
    {"verificado": ""},
    {"serie": {"2026-10": 0.9, "2026-09": -1.2}},                                  # desordenada
    {"serie": {"2026-13": 1.0}, "fuentes_por_periodo": {"2026-13": "https://x.org"}},
])
def test_manual_rechaza_registros_incompletos(cambio):
    with pytest.raises(ValueError):
        ci.validar_manual(_manual(**cambio))


def test_leer_manual_devuelve_resumen_sin_fresco(tmp_path):
    cr.guardar(_manual(), tmp_path)
    assert ci.leer_manual("prueba", tmp_path) == {"ultimo": "2026-10", "valor": 0.9, "fresco": False}
    assert ci.leer_manual("no_existe", tmp_path) == {"ultimo": None, "valor": None, "fresco": False}


def test_los_manuales_del_repo_tienen_historia_y_fuente_por_periodo():
    for clave in ci.MANUALES:
        reg = cr.leer(clave)
        assert reg is not None, f"falta data/vida/consumo/{clave}.json"
        ci.validar_manual(reg)
        assert len(reg["serie"]) >= 10, clave
        assert reg["hogares"] in (True, False)


# ───────────────────────── punto de entrada ─────────────────────────

def test_sin_red_ninguna_fuente_tumba_la_corrida_y_los_manuales_se_leen(tmp_path, monkeypatch):
    def sin_red(*a, **k):
        raise ConnectionError("sin red")
    monkeypatch.setattr(ci.requests, "get", sin_red)
    for clave in ci.MANUALES:  # manuales: copiados del repo al directorio temporal
        cr.guardar(cr.leer(clave), tmp_path)
    res = ci.fetch_consumo_informes(tmp_path)
    esperadas = set(ci.ISSP_COLUMNS) | set(ci.MANUALES) | {
        "yerba_mercado_interno", "vino_mercado_interno", "icp_up", "medicamentos_unidades",
        "pagos_debito", "pagos_credito", "came_minoristas_pyme", "cac_consumo", "leche_demanda_interna"}
    assert set(res) == esperadas
    for clave in ci.MANUALES:
        assert res[clave]["ultimo"] is not None and res[clave]["fresco"] is False
    assert res["icp_up"] == {"ultimo": None, "valor": None, "fresco": False}


def test_serie_automatica_con_extras_conserva_meses_viejos(tmp_path):
    meta = {"clave": "prueba2", "nombre": "P", "fuente": "F", "url": "https://x.org", "unidad": "u",
            "frecuencia": "mensual", "hogares": False, "nota": ""}
    ci._extras_y_serie(meta, lambda: ({"2026-01": 1.0, "2026-02": 2.0}, {"ia": {"2026-01": 5.0, "2026-02": 6.0}}),
                       tmp_path, conservar=True)
    r = ci._extras_y_serie(meta, lambda: ({"2026-02": 2.5, "2026-03": 3.0}, {"ia": {"2026-02": 6.5, "2026-03": 7.0}}),
                           tmp_path, conservar=True)
    assert r == {"ultimo": "2026-03", "valor": 3.0, "fresco": True}
    reg = cr.leer("prueba2", tmp_path)
    assert reg["serie"] == {"2026-01": 1.0, "2026-02": 2.5, "2026-03": 3.0}
    assert reg["ia"] == {"2026-01": 5.0, "2026-02": 6.5, "2026-03": 7.0}
    assert reg["carga"] == "automatica"


# ── Hallazgos de Codex (4-dic-2026) ──────────────────────────────────────────

def test_pagos_el_informe_mas_nuevo_gana_si_repiten_periodo(monkeypatch):
    monkeypatch.setattr(ci, "_mes_actual", lambda: (2026, 11))
    monkeypatch.setattr(ci, "_texto_informe_bcra", lambda y, m: f"{y}-{m}" if m in (11, 10) else None)
    valores = {(2026, 11): 200.0, (2026, 10): 185.8}

    def parsear(t, y, m):
        return {"periodo": "2026-09", "debito": {"millones": valores[(y, m)]}, "credito": {}}
    monkeypatch.setattr(ci, "parsear_pagos", parsear)
    assert ci.bajar_pagos(3)["2026-09"]["debito"]["millones"] == 200.0


def test_pagos_corta_por_presupuesto_de_tiempo(monkeypatch):
    monkeypatch.setattr(ci, "_mes_actual", lambda: (2026, 11))
    monkeypatch.setattr(ci, "PRESUPUESTO_PAGOS_S", -1)
    llamados = []
    monkeypatch.setattr(ci, "_texto_informe_bcra", lambda y, m: llamados.append(m))
    with pytest.raises(ValueError):
        ci.bajar_pagos(16)
    assert llamados == []


def test_vino_conserva_los_meses_que_el_informe_ya_no_trae(tmp_path):
    meta = {**ci.META_VINO}
    ci._actualizar_conservando(meta, lambda: {"2025-01": 1.0, "2026-10": 2.0}, tmp_path)
    ci._actualizar_conservando(meta, lambda: {"2026-10": 3.0, "2027-01": 4.0}, tmp_path)
    assert cr.leer(meta["clave"], tmp_path)["serie"] == {"2025-01": 1.0, "2026-10": 3.0, "2027-01": 4.0}
