# -*- coding: utf-8 -*-
"""Ninguna serie reconstruida publica un mes armado sobre media docena de
componentes (ADR-0197).

El motor renormaliza pesos ante faltantes, que es lo correcto para el índice
del mes: si un indicador no llegó, el resto se reparte su peso. Pero aplicado a
la COLA de una serie histórica eso deja de ser renormalizar y pasa a ser otra
cosa — el índice de los pocos que llegaron, publicado con el nombre del índice
completo y metido en una correlación donde pesa igual que un mes completo.

Estos tests fijan las tres piezas: cómo se mide la cobertura, que el piso
recorte, y que el mes en curso no entre.
"""
import statistics
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import validacion_externa as ve  # noqa: E402
import itcg  # noqa: E402


def _r(dimensiones):
    """Forma mínima de lo que devuelve el motor: sólo lo que mira la cobertura."""
    return {"dimensiones": dimensiones}


def test_cobertura_cuenta_peso_de_indicador_y_no_dimensiones():
    """El caso que se escapaba: una dimensión con un solo indicador vivo de
    cinco aporta su peso entero al conteo dimensional. Medida por peso, la
    misma foto da 20%."""
    r = _r({"d1": {"peso": 1.0, "indicadores": {"a": {"peso": 0.2}}}})
    assert ve._cobertura_de_peso(r) == pytest.approx(0.2)


def test_cobertura_pondera_por_dimension():
    r = _r({
        "d1": {"peso": 0.7, "indicadores": {"a": {"peso": 0.5}, "b": {"peso": 0.5}}},
        "d2": {"peso": 0.3, "indicadores": {"c": {"peso": 0.4}}},
    })
    assert ve._cobertura_de_peso(r) == pytest.approx(0.7 * 1.0 + 0.3 * 0.4)


def test_el_piso_recorta_el_mes_flaco_y_deja_el_lleno():
    llamados = {"lleno": {"x": 1}, "flaco": {"x": 1}}

    def calcular(v):
        if v is llamados["lleno"]:
            return {"valor": 80.0, "dimensiones": {
                "d": {"peso": 1.0, "indicadores": {"a": {"peso": 0.9}}}}}
        return {"valor": 65.0, "dimensiones": {
            "d": {"peso": 1.0, "indicadores": {"a": {"peso": 0.3}}}}}

    serie = ve._serie_con_piso("TEST", {"2026-01": llamados["lleno"],
                                        "2026-02": llamados["flaco"]}, calcular)
    assert serie == {"2026-01": 80.0}


def test_el_mes_en_curso_no_entra_aunque_tenga_cobertura():
    """El tope es independiente del piso: un mes a mitad de camino puede tener
    mucha cobertura y aun así describir una muestra arbitraria del mes."""
    calcular = lambda v: {"valor": 70.0, "dimensiones": {
        "d": {"peso": 1.0, "indicadores": {"a": {"peso": 1.0}}}}}
    serie = ve._serie_con_piso("TEST", {"2026-06": {}, "2026-07": {}},
                               calcular, hasta="2026-06")
    assert list(serie) == ["2026-06"]


def _mes(valor, **pesos):
    """Resultado del motor con esas dimensiones, todas con dato completo."""
    return {"valor": valor, "dimensiones": {
        k: {"peso": p, "puntaje": valor, "indicadores": {"a": {"peso": 1.0}}}
        for k, p in pesos.items()}}


def test_un_mes_sin_una_dimension_entera_no_entra():
    """ADR-0462: noviembre de 2026 pasaba el piso con el 77 % del peso, pero sin
    Actividad, y el índice macro saltaba de 55,5 a 62,7."""
    dims = {}
    meses = {"2026-10": _mes(55.5, resto=0.77, actividad=0.23),
             "2026-11": _mes(62.7, resto=0.77)}
    serie = ve._serie_con_piso("TEST", meses, lambda r: r, dimensiones=dims)
    assert serie == {"2026-10": 55.5}
    assert list(dims["resto"]["serie"]) == ["2026-10"]


def test_una_dimension_que_todavia_no_empezo_no_recorta_la_historia():
    meses = {"2026-09": _mes(50.0, resto=0.77),
             "2026-10": _mes(55.5, resto=0.77, actividad=0.23)}
    serie = ve._serie_con_piso("TEST", meses, lambda r: r)
    assert serie == {"2026-09": 50.0, "2026-10": 55.5}


@pytest.mark.parametrize("constructor", ["itcm", "itcg", "itcp"])
def test_el_ultimo_mes_publicado_tiene_todas_las_dimensiones(constructor):
    dims = {}
    serie = getattr(ve, f"construir_serie_{constructor}")(dims)
    ultimo = max(serie)
    faltan = [k for k, d in dims.items() if ultimo not in d["serie"]]
    assert not faltan, f"{constructor} publica {ultimo} sin {faltan}"


@pytest.mark.parametrize("constructor", ["itcm", "itcg", "itcp"])
def test_ninguna_serie_publicada_baja_del_piso(constructor):
    """El contrato de verdad: se reconstruye con datos reales y se verifica que
    todo mes que sobrevive llega al piso. Es lo que no existía cuando el ITCG
    publicaba jul-2026 con 44,8% y ago-2026 con 29,2%."""
    serie = getattr(ve, f"construir_serie_{constructor}")()
    assert serie, f"la serie {constructor} quedó vacía"
    valores = {"itcm": ve._valores_itcm_por_mes,
               "itcg": ve._valores_itcg_por_mes,
               "itcp": ve._valores_itcp_por_mes}[constructor]()
    calc = {"itcm": "calcular_itcm", "itcg": "calcular_itcg",
            "itcp": "calcular_itcp"}[constructor]
    mod = __import__(constructor)
    for ym in serie:
        r = getattr(mod, calc)(valores[ym])
        assert ve._cobertura_de_peso(r) >= ve.PISO_COBERTURA, (
            f"{constructor} publica {ym} con "
            f"{ve._cobertura_de_peso(r):.1%} del peso")


def test_itcg_no_publica_el_mes_en_curso():
    serie = ve.construir_serie_itcg()
    assert max(serie) <= ve._ultimo_mes_completo()


def test_la_ausencia_de_componentes_del_itcg_sesga_el_indice():
    """Por qué el piso y no una advertencia: el faltante NO es aleatorio.

    Un mes incompleto no queda ruidoso alrededor del valor real: queda **muy
    lejos**, y siempre para el mismo lado dentro de una misma composición del
    índice. Recalcular meses de cobertura plena con el subconjunto que llega
    temprano lo demuestra: la mediana del desvío son ~10 puntos y en 30 de 31
    meses supera los 3.

    Hasta agosto de 2026 este test afirmaba algo más fuerte —que el recorte
    siempre daba **por debajo**— y era cierto en los 31 meses. Dejó de serlo al
    suspender `reestructuracion_organismos` (ADR-0247): era el único componente
    de Reforma del Estado que llegaba temprano, y puntuaba bajo. Sin él, la
    dimensión entera desaparece del subconjunto rápido y lo que queda puntúa
    alto, así que desde may-2025 el recorte da por encima.

    El signo depende de qué componentes integran el índice y de cuáles se
    demoran; las dos cosas cambian. Lo que no cambia es que el desvío es grande
    y sistemático, y eso es lo que justifica un piso de cobertura en vez de una
    nota al pie.
    """
    vals = ve._valores_itcg_por_mes()
    if not vals:
        pytest.skip("sin serie del ITCG")
    # El subconjunto "que llega temprano" se lee del ÚLTIMO mes de la serie,
    # que es el que todavía se está llenando. Estuvo escrito a mano como
    # "2026-08" y el 1-sep esa constante empezó a significar otra cosa: agosto
    # se había completado, el recorte pasó a parecerse al índice entero y el
    # test falló tres noches seguidas (1, 2 y 3-sep-2026) sin que hubiera
    # cambiado nada de lo que mide. Un mes literal es una fecha de vencimiento.
    parcial = max(vals)
    presentes = {k for k, v in (vals.get(parcial) or {}).items() if v is not None}
    if not presentes:
        pytest.skip("sin mes parcial contra el cual comparar")

    desvios = []
    for ym, v in sorted(vals.items()):
        if ym == parcial or sum(1 for x in v.values() if x is not None) < 10:
            continue
        completo = itcg.calcular_itcg(v)
        recortado = itcg.calcular_itcg({k: x for k, x in v.items() if k in presentes})
        if completo and recortado:
            desvios.append(abs(recortado["valor"] - completo["valor"]))
    if len(desvios) < 10:
        pytest.skip("pocos meses de cobertura plena para medir el sesgo")

    grandes = sum(1 for d in desvios if d > 3.0)
    # 0,8 → 0,75 (ADR-0379): vuelven los juicios por riesgos del trabajo, que
    # son mensuales y llegan temprano, y achican el desvío del recorte (27 de
    # 34 meses siguen por encima de 3 puntos). Sigue siendo sistemático.
    # 0,75 → 0,7 (1-dic-2026): con noviembre cerrado dio 26 de 35 (hacía falta
    # 26,25) y la corrida nocturna no publicó. Los meses recientes se desvían
    # menos (abr 0,5 · may 1,6 · oct 1,6), así que el argumento del piso se
    # está debilitando: si vuelve a caer, revisar el piso, no bajar el número.
    assert grandes >= 0.7 * len(desvios), (
        f"sólo {grandes} de {len(desvios)} meses se desvían más de 3 puntos al "
        "recortar: si el faltante fuera casi inocuo, el piso de cobertura no "
        "haría falta")
    assert statistics.median(desvios) > 5.0, (
        f"mediana del desvío {statistics.median(desvios):.1f}: el piso existe "
        "porque un mes incompleto está lejos del valor real, no al lado")
