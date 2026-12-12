"""Tests unitarios del módulo ITVC-B100 (sin red).

Pinean: los pesos vigentes del cinturón —el doc 260702 arrancó en
35/25/10/15/15 y las enmiendas posteriores están declaradas una por una en los
comentarios de cada assert— y los internos, la agregación por índices rebaseados (sin bandas por componente),
la escala de interpretación, el mapeo lineal a tensión 0-10 (decisión del
usuario: 5 − (ITVC−100)×0,2) y la renormalización ante faltantes.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import itvc

# Fixture con índices base-100 realistas (100 = promedio 4T-2023):
# ingresos = 0,65×87,5 + 0,35×96 = 90,5 · precios = 0,4×95 + 0,6×60 = 74,0
# vulnerabilidad (ADR-0231) = 0,70×mora + 0,30×carga = 63,0
# empleo = 0,45×102 + 0,4×80 + 0,15×96 = 92,3
# confianza (ADR-0034) = 0,45×118 + 0,3×104 + 0,1×110 + 0,1×92 + 0,05×130 = 111,0
# ITVC = 0,35×90,5 + 0,25×74 + 0,10×89 + 0,15×92,3 + 0,15×111,0 = 89,6
EJEMPLO = {
    "brecha_salario_cbt": 87.5,
    "informalidad": 96.0,
    # ADR-0383: variación interanual de la ocupación EPH, +0,5 pp ≈ 101,1.
    "ocupacion_eph": 101.0,
    "ipc_alimentos": 95.0,
    "peso_tarifas": 60.0,
    "mora_familias": 60.0,
    "carga_servicio_deuda_hogares": 70.0,
    "mortalidad_pymes": 102.0,
    "despacho_cemento": 80.0,
    "subocupacion_demandante": 96.0,
    # ADR-0314: `icc_utdt` salió de DIMENSIONES_ITVC y ya no entra acá — el
    # motor lo ignoraría igual si se dejara, porque ninguna dimensión lo
    # declara más.
    "inseguridad": 104.0,
    "sentimiento_digital": 110.0,
    # ADR-0339: puntúan el total y la vacuna (aspiracional). Los dos con el
    # 92,0 del doc para que la aritmética del ejemplo (peso combinado 0,0392)
    # siga siendo comparable.
    "consumo_carnes_total": 92.0,
    "consumo_carne_vacuna": 92.0,
    # ADR-0224: era `patentamiento_motos`. Se conserva el MISMO valor del doc
    # para que la aritmética del ejemplo siga siendo comparable: lo que cambió
    # es qué componente lo lleva, no el número.
    "motorizacion_total": 130.0,
}


def test_itvc_reproduce_ejemplo():
    """El ejemplo del documento, con la salvedad de ADR-0111.

    EJEMPLO es el juego de valores del doc de diseño y NO trae `alquiler_real`,
    que entró a la dimensión de precios después. El motor renormaliza los dos
    componentes restantes (45/35 → 56,25/43,75), así que precios da 75,3 y no
    los 74,0 del doc: la diferencia es la renormalización funcionando, no una
    deriva del cálculo. El resto de las dimensiones queda intacto, que es lo que
    este test cuida.
    """
    r = itvc.calcular_itvc(EJEMPLO)
    dims = r["dimensiones"]
    # ADR-0214: 91,3 → 89,0. `informalidad` (96,0, el mejor de la dimensión
    # después de motos) se fue a empleo, así que lo que queda promedia más
    # bajo. El EJEMPLO tampoco declara `pobreza_nowcast`, así que la
    # dimensión renormaliza sobre los tres que quedan.
    # ADR-0224: 89,0 → 90,3. Motos y autos se fundieron en un componente que
    # pesa la suma de los dos, así que el 130,0 del ejemplo entra con 0,0396 en
    # vez de con 0,0196 y tira la dimensión para arriba.
    # ADR-0328: `ratio_motos_autos` no está en EJEMPLO (None → renormaliza),
    # así que el puntaje de la dimensión no se mueve por su entrada — el
    # mismo comportamiento que ya tenían pobreza_nowcast/alquiler_real.
    # ADR-0373: ingresos queda con salario y pobreza; el EJEMPLO no trae
    # pobreza, así que la dimensión ES la brecha (87,5). Consumo renormaliza
    # sobre carnes y motorización.
    assert dims["ingresos"]["puntaje"] == 87.5
    assert dims["consumo"]["puntaje"] == 111.1
    assert dims["precios"]["puntaje"] == 75.3
    # ADR-0231: mora 70% + carga del servicio de deuda 30%.
    assert dims["vulnerabilidad"]["puntaje"] == 63.0
    # 92,3 → 92,2 al entrar empleo_registrado (ADR-0130): el EJEMPLO no lo
    # declara, así que la dimensión renormaliza sobre los proxies con sus pesos
    # nuevos, que no son exactamente proporcionales por redondeo. Sigue dando
    # 92,2 con ADR-0154 (sale el líder, que el EJEMPLO tampoco declaraba): la
    # renormalización reparte entre los mismos tres.
    # ADR-0214: 92,2 → 94,1 al recibir `informalidad` (96,0), que está por
    # encima del promedio de los proxies.
    # ADR-0383: 94,1 → 99,0. Los cinco proxies están suspendidos y quedan
    # ocupación (101,0 × 0,6) e informalidad (96,0 × 0,4).
    assert dims["empleo"]["puntaje"] == 99.0
    # ADR-0115 la había dejado con ICC + Trends (116,5). ADR-0248 sacó
    # `sentimiento_digital` del índice y su 18,18% pasó al ICC, que quedó
    # solo en la dimensión. ADR-0314 saca también al ICC: la dimensión de
    # confianza y percepción se queda sin NINGÚN componente activo y el motor
    # la salta entera (no aparece en `dimensiones`).
    assert "percepcion" not in dims
    # ADR-0327: tasa_homicidios/tasa_robos no están en EJEMPLO → renormaliza
    # sobre inseguridad sola, mismo puntaje que antes de que entraran.
    assert dims["seguridad"]["puntaje"] == 104.0    # ADR-0115: victimización sola
    # ADR-0214: 87,0 → 86,9. El traslado es NEUTRO sobre el índice cuando
    # están todos los componentes —conserva el peso efectivo de cada uno—,
    # pero el EJEMPLO no declara tres de ellos (pobreza, alquiler, empleo
    # registrado) y la renormalización opera DENTRO de cada dimensión: con
    # huecos, el agrupamiento sí cambia el resultado. La corrida real, con
    # los dieciséis presentes, dio 90,7 antes y 90,7 después.
    # ADR-0224: 86,9 → 87,2, por lo mismo. El ejemplo declara el componente de
    # vehículos con 130,0 y ahora pesa el doble, así que sobre una dimensión a
    # la que le faltan componentes el efecto se amplifica. La corrida real dio
    # 90,7 antes y 90,8 después.
    # ADR-0248: 87,5 → 87,6. ADR-0314: 87,6 → 84,9 — el EJEMPLO no declara
    # `pobreza_nowcast`, `alquiler_real` ni `empleo_registrado`, así que sacar
    # la dimensión de percepción (118,0, la más alta del EJEMPLO) sobre un
    # índice con huecos pesa más que en la corrida real: sobre el snapshot del
    # 15-sep-2026, con los componentes vigentes, el ITVC pasó de 93,0 a 93,1
    # (+0,1; ver ADR-0314 para el detalle).
    # ADR-0373: 84,9 → 86,1. Con datos faltantes la renormalización ocurre
    # dentro de cada mitad de la dimensión partida.
    # ADR-0383: 86,1 → 87,4 (empleo 94,1 → 99,0 al suspenderse los proxies).
    assert r["valor"] == 87.4
    # 87,4: rojo con ADR-0427 (corte 87,5), y desde el 15-nov-2026 la lectura
    # sale del color: «deterioro sustancial» (antes «moderado», corte de 85).
    assert r["banda"] == "deterioro_sustancial"
    assert r["ajustes_aplicados"] == []


def test_pesos_del_documento():
    """35/25/10/15/15 y los internos del doc, con las enmiendas declaradas:
    ADR-0034 en confianza (entra sentimiento_digital 10%), ADR-0111 en precios
    (entra alquiler_real 20%), ADR-0130 en empleo (entra empleo_registrado 35%),
    ADR-0153 en ingresos (entra pobreza_nowcast 25%) y ADR-0154, que es la
    primera que saca componentes en vez de agregarlos (endeudamiento_familiar e
    indice_lider).

    En las altas los existentes CEDEN proporcionalmente y en las bajas los que
    quedan ABSORBEN proporcionalmente; las dos operaciones conservan el orden
    relativo y ninguna toca los pesos NOMINALES de dimensión, que no se
    modificaron nunca."""
    # ADR-0373: «Ingresos y consumo» (0,2806) se parte en ingresos + consumo.
    pesos = {k: d["peso"] for k, d in itvc.DIMENSIONES_ITVC.items()}
    assert pesos == {"ingresos": 0.2016, "consumo": 0.0790, "precios": 0.25,
                     "vulnerabilidad": 0.10, "empleo": 0.2419, "percepcion": 0.0825,
                     "seguridad": 0.045}
    assert abs(sum(pesos.values()) - 1.0) < 1e-9
    d = itvc.DIMENSIONES_ITVC
    # ADR-0153: entra pobreza_nowcast con 25% y los cuatro previos ceden ×0,75
    # conservando su orden relativo.
    # ADR-0214: sale `informalidad` a la dimensión de empleo. Los internos que
    # quedan NO se recalibran: se derivan de los pesos efectivos intactos sobre
    # el nominal nuevo (0,2806), así que cada uno sigue aportando lo mismo al
    # índice — 17,06%, 9,31%, 1,12% y 0,56%.
    # ADR-0223: entra `patentamiento_autos` con 2%, el mismo peso que motos, y
    # los cuatro previos ceden ×0,98 conservando su orden relativo.
    # ADR-0224: motos y autos se funden en `motorizacion_total`, que toma la
    # SUMA de los dos (0,0196 + 0,0200). Los otros tres no se tocan.
    # ADR-0225: entra `consumo_supermercados` con 20% y los CUATRO previos
    # ceden ×0,80. Es el único componente que mide volumen efectivamente
    # comprado. Los decimales de acá salen de `alta_proporcional` aplicada
    # sobre la dimensión tal como la dejó ADR-0224, no de una cuenta a mano.
    # ADR-0322: `consumo_carnes_total` (0,0314 acá) se parte en dos
    # componentes que puntúan por separado, repartidos 0,0205/0,0187 nominal
    # (52,3%/47,7%, la proporción real de la faena al 4T-2023, ajustada en el
    # último dígito para que la cesión ×0,80 siga sumando 1,0 exacto).
    # ADR-0339: vuelven a puntuar el total y la vacuna, 0,0196/0,0196 nominal
    # (mitad y mitad del mismo 0,0392); aviar + porcina sale.
    # ADR-0328: entra `ratio_motos_autos` con 2,5% y los seis anteriores ceden
    # ×0,975 (mismo requisito de exactitud: 2,5% y no 3% es lo que hace que el
    # redondeo a 4 decimales de cada componente siga sumando 1,0 exacto).
    # ADR-0373: la dimensión se parte en dos conservando el peso efectivo de
    # cada componente (los internos de arriba, reescalados a cada mitad).
    assert d["ingresos"]["indicadores"] == {"brecha_salario_cbt": 0.6469,
                                            "pobreza_nowcast": 0.3531}
    # ADR-0448: entran nafta y luz con 0,10 cada una; los cinco de antes ×0,80.
    assert d["consumo"]["indicadores"] == {"consumo_supermercados": 0.5542,
                                           "motorizacion_total": 0.0878,
                                           "ratio_motos_autos": 0.0710,
                                           "consumo_carnes_total": 0.0435,
                                           "consumo_carne_vacuna": 0.0435,
                                           "consumo_naftas": 0.10,
                                           "consumo_electricidad": 0.10}
    antes = {"brecha_salario_cbt": 0.4648, "pobreza_nowcast": 0.2537,
             "consumo_carnes_total": 0.0153, "consumo_carne_vacuna": 0.0153,
             "motorizacion_total": 0.0309, "consumo_supermercados": 0.1950,
             "ratio_motos_autos": 0.0250}
    # ADR-0373 conservó el peso efectivo de cada uno al partir la dimensión.
    # ADR-0448 después hizo ceder ×0,80 a los de «Consumo» (entran nafta y luz);
    # los de «Ingresos» siguen intactos.
    for k, v in antes.items():
        dim = "ingresos" if k in d["ingresos"]["indicadores"] else "consumo"
        efectivo = d[dim]["peso"] * d[dim]["indicadores"][k]
        cesion = 1.0 if dim == "ingresos" else 0.80
        assert abs(efectivo - 0.2806 * v * cesion) < 2e-5, f"{k} cambió su peso efectivo"
    for dim in ("ingresos", "consumo"):
        assert abs(sum(d[dim]["indicadores"].values()) - 1.0) < 1e-9
    # ADR-0154 saca endeudamiento; ADR-0231 agrega carga del servicio de deuda,
    # una señal previa al incumplimiento que complementa la mora.
    assert d["vulnerabilidad"]["indicadores"] == {
        "mora_familias": 0.70,
        "carga_servicio_deuda_hogares": 0.30,
    }
    # ADR-0386: el 20% de la vivienda se reparte entre el alquiler del IPC y el
    # de los avisos de UdeSA; alimentos y servicios no se tocan.
    assert d["precios"]["indicadores"] == {"ipc_alimentos": 0.35, "peso_tarifas": 0.45,
                                           "alquiler_real": 0.10,
                                           "alquiler_udesa_real": 0.10}
    # ADR-0130: entra empleo_registrado con 0,35 y los cuatro proxies ceden ×0,65
    # ADR-0154: sale indice_lider y los cuatro que quedan absorben ÷0,87
    # ADR-0214: entra `informalidad` con su peso efectivo intacto (9,19%) y
    # queda primera. Los otros cuatro tampoco se recalibran: sus internos bajan
    # sólo porque el nominal de la dimensión subió a 0,2419.
    # ADR-0219: entra trabajo_independiente con 10% y los cinco ceden ×0,90,
    # conservando su orden relativo.
    # ADR-0383: entra `ocupacion_eph` (0,5128, 60/40 con informalidad, que
    # conserva su 0,3419) y los cinco restantes ceden ×0,2208 y quedan
    # suspendidos: salen del cálculo, no de la tabla.
    assert d["empleo"]["indicadores"] == {"ocupacion_eph": 0.5128,
                                          "informalidad": 0.3419,
                                          "empleo_registrado": 0.0496,
                                          "mortalidad_pymes": 0.0326,
                                          "despacho_cemento": 0.0297,
                                          "subocupacion_demandante": 0.0113,
                                          "trabajo_independiente": 0.0221}
    # ADR-0314: sale `icc_utdt`. ADR-0345: entra `icg_utdt` en 0,5/0,5 con
    # `sentimiento_digital`, que sigue suspendido (ADR-0248): mientras lo esté,
    # el ICG absorbe su mitad y se lleva la dimensión entera.
    assert d["percepcion"]["indicadores"] == {"icg_utdt": 0.5, "sentimiento_digital": 0.5}
    # ADR-0327: entran `tasa_homicidios` (30% de cesión) y `tasa_robos` (15%
    # de la cesión resultante) del SNIC. inseguridad (IVI, mensual) conserva
    # la mayoría; homicidios pesa más que robos por ser la medida sin
    # subregistro del desglose.
    assert d["seguridad"]["indicadores"] == {"inseguridad": 0.595,
                                             "tasa_homicidios": 0.255,
                                             "tasa_robos": 0.150}
    for dim in d.values():
        assert abs(sum(dim["indicadores"].values()) - 1.0) < 1e-9


def test_no_hay_cards_de_contexto():
    """La categoría «card visible que no puntúa» está dada de baja (ADR-0153).

    El editor la prohibió expresamente: un indicador entra al índice o va a los
    ocultos del snapshot (patrón `*_OCULTOS`, ADR-0022). Este guard existe
    porque el camino de vuelta es de una línea —agregar un nombre a la lista— y
    porque mientras `pobreza_nowcast` estuvo ahí, `publicar.py` le estampaba la
    nota de contexto sin que nada fallara.
    """
    assert itvc.INDICADORES_CONTEXTO == [], (
        f"{itvc.INDICADORES_CONTEXTO} volvería a publicarse como card de contexto: "
        f"si no puntúa va a los ocultos de publicar.py, no acá"
    )


def test_tension_lineal_por_escala_del_doc():
    """tensión = 5 − (ITVC−100)×0,2, acotada: los umbrales del doc calzan."""
    assert itvc.tension_de_itvc(100.0) == 5.0
    assert itvc.tension_de_itvc(110.0) == 3.0
    assert itvc.tension_de_itvc(105.0) == 4.0
    assert itvc.tension_de_itvc(95.0) == 6.0
    assert itvc.tension_de_itvc(85.0) == 8.0
    assert itvc.tension_de_itvc(150.0) == 0.0   # tope inferior de tensión
    assert itvc.tension_de_itvc(40.0) == 10.0   # tope superior


def test_escala_interpretacion():
    """Desde el 15-nov-2026 la lectura en palabras sale del color (ADR-0427):
    una frase por color, con los mismos bordes que pintan el cinturón."""
    import parametrica
    casos = {80.0: "deterioro_sustancial", 87.4: "deterioro_sustancial",
             87.5: "peor_que_al_inicio", 99.9: "peor_que_al_inicio",
             100.0: "igual_o_algo_mejor", 112.4: "igual_o_algo_mejor",
             112.5: "mejora_sustancial", 130.0: "mejora_sustancial"}
    color_de = {"deterioro_sustancial": "rojo", "peor_que_al_inicio": "naranja",
                "igual_o_algo_mejor": "amarillo", "mejora_sustancial": "verde"}
    for v, esperado in casos.items():
        assert itvc.banda_interpretacion(v) == esperado, v
        assert parametrica.color_de_indice_base100(v) == color_de[esperado], v


def test_renormalizacion_ante_faltantes():
    """Sin carnes ni vehículos (fuentes sin dato), la dimensión que renormaliza es
    INGRESOS: ADR-0115 los movió ahí desde la vieja dimensión de confianza.

    Desde ADR-0214 queda apoyada en brecha y pobreza —`informalidad` se fue a
    empleo—, y como el EJEMPLO tampoco declara pobreza, el único que sobrevive
    es la brecha: la dimensión ES su índice (87,5). Que no invente peso sigue
    siendo lo que este test comprueba, y lo verifica la suma de efectivos."""
    valores = dict(EJEMPLO)
    valores["consumo_carne_vacuna"] = None
    valores["consumo_carnes_total"] = None
    valores["motorizacion_total"] = None
    r = itvc.calcular_itvc(valores)
    ing = r["dimensiones"]["ingresos"]
    assert set(ing["indicadores"]) == {"brecha_salario_cbt"}
    assert ing["puntaje"] == 87.5
    pesos = [i["peso_efectivo"] for d in r["dimensiones"].values()
             for i in d["indicadores"].values()]
    assert abs(sum(pesos) - 1.0) <= 0.001


def test_ajuste_manual_del_analista():
    ajustes = {"peso_tarifas": {"puntaje": 80.0, "justificacion": "revisión tarifaria puntual"}}
    r = itvc.calcular_itvc(EJEMPLO, ajustes)
    assert len(r["ajustes_aplicados"]) == 1
    assert (r["ajustes_aplicados"][0]["de"], r["ajustes_aplicados"][0]["a"]) == (60.0, 80.0)
    # EJEMPLO no trae alquiler_real (ADR-0111), así que precios renormaliza
    # sobre los dos componentes del doc: 0,4375×95 + 0,5625×80 = 86,6
    assert r["dimensiones"]["precios"]["puntaje"] == 86.6
    # 90,3 → 90,5 con ADR-0248 → 88,0 con ADR-0314 → 89,2 con ADR-0373: con
    # componentes faltantes, la renormalización ahora ocurre dentro de cada
    # mitad, así que el consumo del EJEMPLO pesa su 7,9% entero.
    # ADR-0383: 89,2 → 90,5 por lo mismo que en el ejemplo.
    assert r["valor"] == 90.5


def test_sin_datos_devuelve_none():
    assert itvc.calcular_itvc({}) is None
    assert itvc.calcular_itvc({k: None for k in EJEMPLO}) is None


# ── La regla de alta, probada como REGLA y no como cinco decimales ───────────
# `alta_proporcional` existe (ADR-0225) para que la cesión no quede escrita a
# mano en el código: los pesos previos de una dimensión cambian cada vez que
# entra o se funde un componente, y unos decimales ya multiplicados quedan
# inválidos en silencio apenas eso pasa.

def test_la_cesion_es_proporcional_y_conserva_el_orden():
    previos = {"a": 0.60, "b": 0.30, "c": 0.10}
    out = itvc.alta_proporcional(previos, "nuevo", 0.20)
    assert out["nuevo"] == 0.20
    assert abs(sum(out.values()) - 1.0) < 1e-9
    # cada previo cedió exactamente ×0,80
    for k, v in previos.items():
        assert abs(out[k] - v * 0.80) < 1e-9
    # y el orden relativo entre ellos no se movió
    assert [k for k in sorted(previos, key=previos.get, reverse=True)] == \
           [k for k in sorted(('a', 'b', 'c'), key=lambda k: out[k], reverse=True)]


def test_la_cesion_se_recalcula_sobre_lo_que_haya():
    """El motivo por el que es función: si otra alta cambió la dimensión, la
    regla sigue valiendo sobre los pesos nuevos sin tocar esta línea."""
    out = itvc.alta_proporcional({"a": 0.5, "b": 0.5}, "nuevo", 0.20)
    assert out == {"a": 0.4, "b": 0.4, "nuevo": 0.20}


def test_un_alta_no_puede_pisar_un_componente_existente():
    import pytest
    with pytest.raises(ValueError):
        itvc.alta_proporcional({"a": 1.0}, "a", 0.20)


def test_un_peso_fuera_de_rango_no_se_acepta():
    import pytest
    for malo in (0.0, 1.0, -0.1, 1.5):
        with pytest.raises(ValueError):
            itvc.alta_proporcional({"a": 1.0}, "nuevo", malo)


def test_el_supermercado_puntua_y_no_es_card_de_contexto():
    """ADR-0216/0153: o integra el índice, o no es card. El supermercado dejó
    de ser ancla de validación justamente para no quedar en ese limbo."""
    comp = {i for dd in itvc.DIMENSIONES_ITVC.values() for i in dd["indicadores"]}
    assert "consumo_supermercados" in comp
