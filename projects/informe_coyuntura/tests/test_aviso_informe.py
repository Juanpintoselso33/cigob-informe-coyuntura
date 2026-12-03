"""El aviso del Monitor habla poco y sólo cuando pasa algo.

`#informe-de-coyuntura` tuvo 8 mensajes humanos en 60 días. Un resumen diario
lo convertiría en un feed: el bot sería el 88% del canal. Por eso lo que se
prueba acá es, sobre todo, cuándo NO avisa.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from aviso_informe import UMBRAL_SCORE, cambios

BASE = {
    "score_global": 3.9,
    "cinturon_dominante": "vida_cotidiana",
    "riesgo": "político",
    "multicinturon": False,
    "cinturones": {
        "macro": {"score": 3.6, "estado": "en_tension"},
        "politica": {"score": 3.3, "estado": "en_tension"},
        "vida_cotidiana": {"score": 6.1, "estado": "tensionado"},
        "gestion": {"score": 2.7, "estado": "estable"},
    },
}


def variando(**kw):
    d = {**BASE, "cinturones": {k: dict(v) for k, v in BASE["cinturones"].items()}}
    d.update(kw)
    return d


def test_sin_cambios_no_avisa():
    assert cambios(BASE, variando()) == []


def test_un_movimiento_chico_del_score_no_avisa():
    """Un indicador que se actualiza mueve el score unas décimas todos los
    días. Avisar eso es el resumen diario por la ventana."""
    assert cambios(BASE, variando(score_global=BASE["score_global"] + UMBRAL_SCORE / 2)) == []


def test_un_movimiento_grande_del_score_si_avisa():
    ms = cambios(BASE, variando(score_global=BASE["score_global"] + UMBRAL_SCORE))
    assert len(ms) == 1 and "score global" in ms[0]


def test_cambia_el_riesgo_dominante():
    ms = cambios(BASE, variando(riesgo="tecnocrático"))
    assert any("riesgo dominante pasó" in m for m in ms)


def test_cambia_el_cinturon_del_que_sale_el_riesgo():
    ms = cambios(BASE, variando(cinturon_dominante="macro"))
    assert any("sale de *Macro*" in m for m in ms)


def test_un_cinturon_cambia_de_estado():
    otro = variando()
    otro["cinturones"]["gestion"]["estado"] = "en_tension"
    ms = cambios(BASE, otro)
    assert len(ms) == 1 and "Gestión" in ms[0] and "en tensión" in ms[0]


def test_el_score_de_un_cinturon_solo_no_avisa():
    """Mientras no cambie de estado, el número por sí solo no interrumpe."""
    otro = variando()
    otro["cinturones"]["macro"]["score"] = 4.4
    assert cambios(BASE, otro) == []


def test_la_alerta_multicinturon_avisa_al_prenderse_y_al_apagarse():
    assert any("prendió" in m for m in cambios(BASE, variando(multicinturon=True)))
    assert any("apagó" in m for m in cambios(variando(multicinturon=True), BASE))


def test_la_primera_corrida_no_inventa_cambios():
    """Sin estado anterior no hay con qué comparar: el script no llama a
    `cambios`, pero si lo hiciera con un dict vacío no debe romper."""
    assert isinstance(cambios({}, BASE), list)


# --- El vigía (ADR-0446): cards y dimensiones -------------------------------

from aviso_informe import TOPE_CARDS, UMBRAL_TENSION  # noqa: E402


def con_cards(cards: dict, dims: dict | None = None):
    d = variando()
    d["cards"] = {k: {"cinturon": "macro", "valor": 2.17, "unidad": "% mensual",
                      "fecha_dato": "2026-10-01", **v} for k, v in cards.items()}
    d["dimensiones"] = {k: {"cinturon": "macro", "nombre": "Estabilidad", **v}
                        for k, v in (dims or {}).items()}
    return d


def test_una_card_que_cambia_de_color_avisa_con_su_nombre_publico_y_el_dato():
    ms = cambios(con_cards({"ipc_total": {"color": "amarillo", "tension": 4.7}}),
                 con_cards({"ipc_total": {"color": "naranja", "tension": 5.2}}))
    assert len(ms) == 1
    assert "Inflación del mes" in ms[0] and "a *naranja*" in ms[0] and "oct-2026" in ms[0]


def test_un_movimiento_chico_de_una_card_no_avisa():
    ms = cambios(con_cards({"ipc_total": {"color": "amarillo", "tension": 3.0}}),
                 con_cards({"ipc_total": {"color": "amarillo", "tension": 3.0 + UMBRAL_TENSION / 2}}))
    assert ms == []


def test_un_movimiento_grande_sin_cambio_de_color_si_avisa():
    ms = cambios(con_cards({"ipc_total": {"color": "naranja", "tension": 5.0}}),
                 con_cards({"ipc_total": {"color": "naranja", "tension": 5.0 + UMBRAL_TENSION}}))
    assert len(ms) == 1 and "subió su tensión" in ms[0] and "sigue en naranja" in ms[0]


def test_una_dimension_que_cambia_de_color_avisa():
    ms = cambios(con_cards({}, {"macro.estab": {"color": "verde", "tension": 2.4}}),
                 con_cards({}, {"macro.estab": {"color": "amarillo", "tension": 2.6}}))
    assert len(ms) == 1 and "Dimensión *Macro · Estabilidad*" in ms[0]


def test_la_primera_noche_del_vigia_no_avisa_todas_las_cards():
    """El estado guardado antes del vigía no tiene cards: no hay con qué comparar."""
    assert cambios(variando(), con_cards({"ipc_total": {"color": "rojo", "tension": 9.0}})) == []


def test_una_card_nueva_no_avisa():
    assert cambios(con_cards({}), con_cards({"ipc_total": {"color": "rojo", "tension": 9.0}})) == []


def test_muchas_cards_se_resumen_en_un_mensaje_con_tope():
    n = TOPE_CARDS + 5
    ant = con_cards({f"x{i}": {"color": "verde", "tension": 1.0} for i in range(n)})
    act = con_cards({f"x{i}": {"color": "rojo", "tension": 9.0} for i in range(n)})
    ms = cambios(ant, act)
    assert len(ms) == TOPE_CARDS + 1 and ms[-1].startswith("Y 5 cards más")
