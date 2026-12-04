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
        "pagos_debito", "pagos_credito"}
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
