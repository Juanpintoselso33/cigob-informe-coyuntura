"""Puntúan el TOTAL de las tres carnes y, aparte, la VACUNA (ADR-0339).

ADR-0217 fusionó vacuna+aviar+porcina en un único componente; ADR-0322 lo
partió en vacuna y aviar+porcina. El equipo pedía otra cosa: conservar el total
y sumar la vacuna como indicador aspiracional. La vacuna entra dos veces —dentro
del total y sola— a propósito, con el mismo peso total que ya tenían las carnes.
"""
import json

import pytest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import itvc  # noqa: E402
import publicar  # noqa: E402
import descargar_series  # noqa: E402

SNAPSHOT = json.loads(
    (ROOT / "web" / "src" / "data" / "informe.json").read_text(encoding="utf-8"))
SERIES = json.loads(
    (ROOT / "web" / "src" / "data" / "series.json").read_text(encoding="utf-8"))
DESCARGAR = (ROOT / "scripts" / "descargar_series.py").read_text(encoding="utf-8")
IND = SNAPSHOT["cinturones"]["vida_cotidiana"]["indicadores"]

sys.path.insert(0, str(ROOT / "scripts" / "vida_cotidiana" / "collectors"))
import consumo_carnes  # noqa: E402

# ADR-0392: base del índice (promedio del 4T-2023, kg/hab/año) de cada serie.
BASE_VACUNA = 53.49
BASE_TOTAL = 116.95


def test_puntuan_el_total_y_la_vacuna():
    ingresos = itvc.DIMENSIONES_ITVC["consumo"]["indicadores"]   # ADR-0373
    assert "consumo_carnes_total" in ingresos, "el total de las tres carnes dejó de puntuar"
    assert "consumo_carne_vacuna" in ingresos, "la vacuna (aspiracional) dejó de puntuar"
    assert "consumo_carnes_otras" not in ingresos, (
        "aviar + porcina volvió a puntuar: ya cuenta dentro del total (ADR-0339)")


def test_las_carnes_conservan_el_peso_de_antes_mitad_y_mitad():
    """El total y la vacuna reparten el MISMO 0,0392 que tenían las carnes,
    mitad y mitad: ni más (le quitaría peso al resto de la dimensión sin que
    nadie lo decidiera) ni menos."""
    ingresos = itvc.DIMENSIONES_ITVC["consumo"]["indicadores"]   # ADR-0373
    total, vacuna = ingresos["consumo_carnes_total"], ingresos["consumo_carne_vacuna"]
    assert total == vacuna, f"no es mitad y mitad: total {total}, vacuna {vacuna}"
    motor = ingresos["motorizacion_total"]
    razon_vieja = 0.0396 / 0.0392   # motorización / carnes, antes y después
    razon_nueva = motor / (total + vacuna)
    # 2e-3 y no 1e-3: ADR-0373 reescaló los internos a cuatro decimales sobre
    # una dimensión más chica, y el redondeo mueve la razón 0,001.
    assert abs(razon_nueva - razon_vieja) < 2e-3, (
        f"las carnes no conservan su peso: razón {razon_nueva:.6f}, esperada {razon_vieja:.6f}")


def test_las_dos_cards_existen_y_puntuan():
    """Regla ADR-0153/0216: ninguna card puede quedar sin puntuar."""
    assert "consumo_carnes_total" in IND
    assert "consumo_carne_vacuna" in IND
    assert "consumo_carnes_otras" not in IND, (
        "aviar + porcina volvió como card: ya no puntúa (ADR-0339), así que "
        "sería una card de contexto — prohibido por ADR-0153/0216")
    assert all(i.get("en_indice") for i in IND.values()), (
        "hay cards que no integran el índice: " +
        ", ".join(k for k, i in IND.items() if not i.get("en_indice")))


def test_la_matriz_explica_el_color_de_las_dos_con_texto_propio():
    """Las dos cards comparten los números, pero cada texto habla de SU nivel:
    el total cuenta la composición de las tres carnes; la vacuna, su nivel
    contra ese total. Control negativo: no pueden publicar el mismo párrafo."""
    por_que_vacuna = (IND["consumo_carne_vacuna"].get("semaforo") or {}).get("por_que")
    por_que_total = (IND["consumo_carnes_total"].get("semaforo") or {}).get("por_que")
    assert por_que_vacuna, "consumo_carne_vacuna perdió la matriz que explica su color"
    assert por_que_total, "consumo_carnes_total perdió la matriz que explica su color"
    assert por_que_vacuna != por_que_total, "las dos cards publican el MISMO texto"

    total_valor = IND["consumo_carnes_total"].get("valor")
    assert total_valor is not None
    assert publicar.coma(round(total_valor, 1)) in por_que_total, (
        f"consumo_carnes_total no menciona su propio valor ({total_valor})")
    assert "aviar" in por_que_total.lower() and "porcina" in por_que_total.lower(), por_que_total
    assert por_que_vacuna.startswith("Consumo aparente de carne vacuna")
    assert por_que_total.startswith("Consumo aparente de las tres carnes")


def test_las_series_llegan_al_4t_2023():
    for clave in ("consumo_carne_vacuna", "consumo_carnes_total"):
        serie = SERIES.get(clave) or []
        assert len(serie) >= 30, f"{clave}: la serie tiene {len(serie)} puntos"
        assert serie[0]["fecha"][:7] <= "2023-10", (
            f"{clave}: la serie no llega al 4T-2023, que es la base del índice")


def test_el_titular_y_el_puntaje_son_el_mismo_dato():
    """ADR-0392: la tarjeta muestra kilos y la serie que puntúa es el MISMO
    consumo en índice 4T-2023 = 100. Mismo mes, y el cociente entre los dos
    tiene que dar la base. Con la faena (ADR-0217) esto no se cumplía: eran
    dos fuentes y dos meses distintos."""
    for clave, base in (("consumo_carne_vacuna", BASE_VACUNA),
                        ("consumo_carnes_total", BASE_TOTAL)):
        card = IND[clave]
        if card.get("desactualizado") or card.get("valor") is None:
            continue
        ultimo = (SERIES.get(clave) or [])[-1]
        assert card["fecha_dato"][:7] == ultimo["fecha"][:7], (
            f"{clave}: la tarjeta es de {card['fecha_dato'][:7]} y la serie llega a "
            f"{ultimo['fecha'][:7]}")
        implicita = card["valor"] / ultimo["valor"] * 100
        assert abs(implicita - base) <= 0.15, (
            f"{clave}: {card['valor']} kg contra índice {ultimo['valor']} implica una "
            f"base de {implicita:.2f} kg, no {base}: la tarjeta y el puntaje salen "
            "de datos distintos")


def test_la_base_de_la_vacuna_es_el_4t_2023_reconstruido():
    serie = consumo_carnes.series_por_carne({"vacuna": {}, "aviar": {}, "porcina": {}})
    base = sum(serie["vacuna"][m] for m in ("2023-10", "2023-11", "2023-12")) / 3
    assert round(base, 2) == BASE_VACUNA
    # Un dato real de la fuente gana sobre el ancla.
    serie = consumo_carnes.series_por_carne(
        {"vacuna": {"2023-12": 50.0}, "aviar": {}, "porcina": {}})
    assert serie["vacuna"]["2023-12"] == 50.0


LINEAS_BOVINOS = """COMERCIALIZACION
CARNE BOVINA [Miles de PER CAPITA PER CAPITA - Toneladas eq. US$/ton eq.
2025 2 .315 49,92 853.958 4.347
Noviembre 170 44,63 50,28 7 8.495 4.626
Diciembre 197 50,04 49,93 6 7.001 4.828
2026 1 .560 44,95 675.192 5.416
Enero 179 45,49 49,28 6 4.715 5.032
Octubre
""".splitlines()

LINEAS_PORCINOS = """2025
Dic 831.491 76.921 3.341 10.638 1.167 1.875 80.647 20,47 18,90
Total 2025 8.517.433 812.272 53.475 171.771 11.115 16.150 876.075 18,89
2026
Ene 718.124 67.339 3.072 9.496 1.661 1.893 70.433 17,88 18,97
""".splitlines()


def test_los_lectores_toman_el_promedio_movil():
    """Bovinos trae (consumo, per cápita del mes, móvil, exportaciones): el
    móvil es el segundo decimal. Porcinos trae el móvil al final. Un mes sin
    dato (renglón «Octubre» vacío) no entra, y el renglón de año tampoco."""
    v = consumo_carnes._filas_por_mes(LINEAS_BOVINOS, consumo_carnes.MESES_LARGOS, 1)
    assert v == {"2025-11": 50.28, "2025-12": 49.93, "2026-01": 49.28}
    p = consumo_carnes._filas_por_mes(LINEAS_PORCINOS, consumo_carnes.MESES_CORTOS, -1)
    assert p == {"2025-12": 18.90, "2026-01": 18.97}


def test_el_lector_aviar_usa_la_columna_del_movil(tmp_path):
    import io
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["AÑO", "Faena", "Producción", "Consumo Aparente per capita",
               "Consumo Aparente per capita promedio móvil"])
    filas = []
    for anio in ("2024", 2025):     # el año viene como texto o como número
        filas += [[anio, 1, 1, 47.0, 46.0]] + [[m.capitalize(), 1, 1, 45.0, 46.0 + i / 100]
                                               for i, m in enumerate(consumo_carnes.MESES_LARGOS)]
    filas += [[2026, 1, 1, 47.0, 47.7], ["Enero", 1, 1, 49.9, 46.16], ["Febrero", None, None, None, None]]
    for f in filas:
        ws.append(f)
    buf = io.BytesIO()
    wb.save(buf)
    a = consumo_carnes.parsear_aviar(buf.getvalue())
    assert a["2024-01"] == 46.0 and a["2025-12"] == 46.11 and a["2026-01"] == 46.16
    assert "2026-02" not in a


def test_el_registro_de_la_tarjeta_es_el_ultimo_mes_con_las_tres():
    serie = {"vacuna": {"2025-09": 50.0, "2026-09": 45.0},
             "aviar": {"2025-09": 47.0, "2026-09": 47.0, "2026-10": 48.0},
             "porcina": {"2025-09": 18.0, "2026-09": 20.0}}
    r = consumo_carnes.registro_del_mes(serie)
    assert r["mes"] == "2026-09" and r["total"] == 112.0
    assert r["variaciones"]["vacuna"] == -10.0
    assert r["variaciones"]["total"] == round((112 / 115 - 1) * 100, 2)


def test_cada_serie_suma_sus_propias_carnes():
    """El riesgo que ADR-0322 dice evitar: que `consumo_carnes_otras` sume
    también la vacuna (que entraría dos veces al ITCIS). Se mira directo qué
    carnes recibe la función que arma cada serie."""
    categorias_por_llamada = []

    def _fake(categorias):
        categorias_por_llamada.append(tuple(categorias))
        return [["2023-10-01", 100.0]]

    import unittest.mock as mock
    with mock.patch.object(descargar_series, "_fetch_consumo_indice", side_effect=_fake):
        descargar_series.fetch_carne_vacuna_indice_serie()
        descargar_series.fetch_carnes_otras_indice_serie()
        descargar_series.fetch_carnes_total_serie()

    assert categorias_por_llamada == [
        ("vacuna",), ("aviar", "porcina"), ("vacuna", "aviar", "porcina")]
    assert "INDEC — faena" not in DESCARGAR, "la carne volvió a la faena del INDEC"


def test_bovinos_con_la_tabla_por_columnas_de_nov_2026(monkeypatch):
    """La edición de noviembre de 2026 del PDF de bovinos (datos de octubre)
    sale de pdfplumber por columnas y con las letras separadas: el lector
    viejo no encontraba «COMERCIALIZACION» y la vacuna quedó en septiembre.
    Texto recortado de la edición real: dos años, columna de consumo per cápita
    del mes y después la del promedio móvil, que es la que se toma."""
    meses25 = ["n e ro", "e b re ro", "a rz o", "b ril", "a y o", "u n io", "u lio",
               "g o s to", "e p tie m b re", "c tu b re", "o v ie m b re", "ic ie m b re"]
    movil = ["4 8 ,8 8", "4 9 ,4 9", "5 0 ,0 8", "5 0 ,6 7", "5 0 ,6 3", "5 1 ,2 1",
             "5 1 ,0 6", "5 0 ,8 6", "5 0 ,8 1", "5 0 ,5 5", "5 0 ,2 8", "4 9 ,9 3",
             "4 9 ,2 8", "4 8 ,8 7", "4 8 ,5 5", "4 7 ,9 4", "4 7 ,3 6", "4 7 ,2 3",
             "4 6 ,7 4", "4 6 ,1 9", "4 5 ,8 3", "4 5 ,2 6"]
    texto = "\n".join(
        ["C O M E R C IA L IZ A C IÓ N", "H A C IE N D A E N P IE",
         "C O M E R C IA L IZ A C IO N", "C A R N E B O V IN A", "2 0 2 5", *meses25,
         "2 0 2 6", *meses25[:10], "a r ia c ió n %", "P E R C A P IT A",
         "[k g ./ h a b ita n te / a ñ o ]", "4 9 ,9 2", "5 3 ,3 6", "O",
         "P E R C A P IT A -", "P R O M E D IO M O V IL", "[k g ./ h a b ita n te / a ñ o ]",
         *movil, "-1 0 ,4 6", "-1 ,2 4", "E X P O R T A C"])
    monkeypatch.setattr(consumo_carnes, "_texto_pdf", lambda b: texto)
    r = consumo_carnes.parsear_bovinos(b"")
    assert len(r) == 22
    assert r["2025-01"] == 48.88 and r["2026-10"] == 45.26

    # Revisión de Codex (1-dic-2026): una celda ilegible corría los valores y
    # octubre salía −10,46 (una variación porcentual); una etiqueta de mes
    # perdida corría los meses. Las dos tienen que rechazar la lectura entera.
    ilegible = texto.replace("4 9 ,4 9", "4 9 ,4")
    monkeypatch.setattr(consumo_carnes, "_texto_pdf", lambda b: ilegible)
    with pytest.raises(ValueError):
        consumo_carnes.parsear_bovinos(b"")
    sin_febrero = texto.replace("e b re ro\n", "", 1)
    assert sin_febrero != texto
    monkeypatch.setattr(consumo_carnes, "_texto_pdf", lambda b: sin_febrero)
    with pytest.raises(ValueError):
        consumo_carnes.parsear_bovinos(b"")


def test_con_las_tres_fuentes_caidas_la_card_sale_de_lo_acumulado(monkeypatch, tmp_path):
    """Del 24 al 28-dic-2026 SAGYP dio 404 en las tres: la card cayó a CICCRA
    (agosto) mientras la serie seguía en octubre."""
    def caida(*a, **k):
        raise consumo_carnes.requests.HTTPError("404")
    esperado = consumo_carnes.registro_del_mes(consumo_carnes.series_por_carne())
    monkeypatch.setattr(consumo_carnes, "_bajar", caida)
    salida = consumo_carnes.fetch_consumo_carnes()
    leido = salida.pop("obtenido_en")
    assert salida == esperado
    # y no dice que se leyó hoy: lleva la fecha de la última lectura de verdad
    assert leido == consumo_carnes.ultima_lectura()
    # Sin nada acumulado no hay de dónde sacarlo: tiene que fallar.
    monkeypatch.setattr(consumo_carnes, "STORE", tmp_path / "no_existe.json")
    with pytest.raises(RuntimeError):
        consumo_carnes.fetch_consumo_carnes()


def test_la_fecha_de_lectura_es_la_de_la_carne_mas_atrasada(monkeypatch, tmp_path):
    store = tmp_path / "carnes.json"
    viejo = "2026-12-30T17:00:00"
    store.write_text(json.dumps({"_meta": {"leido": {c: viejo for c in consumo_carnes.CARNES}},
                                 **{c: {"2026-10": 20.0} for c in consumo_carnes.CARNES}}), encoding="utf-8")
    monkeypatch.setattr(consumo_carnes, "STORE", store)
    monkeypatch.setattr(consumo_carnes, "_bajar", lambda url: b"x")
    monkeypatch.setattr(consumo_carnes, "parsear_bovinos", lambda b: {"2026-11": 45.48})
    monkeypatch.setattr(consumo_carnes, "parsear_porcinos", lambda b: {"2026-11": 21.03})

    def aviar_caida():
        raise consumo_carnes.requests.HTTPError("404")
    monkeypatch.setattr(consumo_carnes, "_bajar_aviar", aviar_caida)
    consumo_carnes.actualizar_store()
    assert consumo_carnes.leidas()["vacuna"] > viejo and consumo_carnes.leidas()["aviar"] == viejo
    assert consumo_carnes.ultima_lectura() == viejo
    monkeypatch.setattr(consumo_carnes, "_bajar_aviar", lambda: b"x")
    monkeypatch.setattr(consumo_carnes, "parsear_aviar", lambda b: {"2026-11": 47.2})
    consumo_carnes.actualizar_store()
    assert consumo_carnes.ultima_lectura() > viejo


def test_avisa_a_los_diez_dias_y_no_antes():
    from datetime import datetime
    avisos = []
    leido = "2026-12-30T17:00:00"
    assert not consumo_carnes.avisar_si_caida(leido, datetime(2027, 1, 9, 18), lambda *a: avisos.append(a))
    assert not consumo_carnes.avisar_si_caida(None, datetime(2027, 1, 9), lambda *a: avisos.append(a))
    assert consumo_carnes.avisar_si_caida(leido, datetime(2027, 1, 12), lambda *a: avisos.append(a))
    assert len(avisos) == 1 and avisos[0][1] == "última lectura de Agricultura: 2026-12-30"


def test_la_card_lleva_la_fecha_real_de_lectura():
    import publicar
    leido = "2026-12-30T17:00:00"
    carnes = {**consumo_carnes.registro_del_mes(consumo_carnes.series_por_carne()), "obtenido_en": leido}
    cards = publicar.build_vida({"consumo_carnes": carnes})
    assert cards["consumo_carne_vacuna"]["obtenido_en"] == cards["consumo_carnes_total"]["obtenido_en"] == leido


def test_una_caida_larga_no_frena_la_publicacion_de_enero():
    import importlib.util
    spec = importlib.util.spec_from_file_location("config_raiz", Path(__file__).resolve().parents[1] / "config.py")
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    for card in ("consumo_carne_vacuna", "consumo_carnes_total"):
        assert config.DIAS_SIN_FETCH[card] == 45
