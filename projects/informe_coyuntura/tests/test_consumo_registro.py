"""Registro común de las series de consumo que se guardan sin publicarse (ADR-0447)."""
import sys
from datetime import date
from pathlib import Path

import pytest

from consumo_carga import cargar  # noqa: E402

cr = cargar("consumo_registro")

META = {"clave": "prueba", "nombre": "Prueba", "fuente": "X", "url": "https://x.org/a.csv",
        "unidad": "GWh", "frecuencia": "mensual", "hogares": True, "nota": ""}


def test_guarda_la_serie_ordenada_y_devuelve_solo_el_resumen(tmp_path):
    r = cr.actualizar(META, lambda: {"2026-09": 2, "2026-08": 1}, tmp_path, hoy=date(2026, 12, 4))
    assert r == {"ultimo": "2026-09", "valor": 2.0, "fresco": True}
    reg = cr.leer("prueba", tmp_path)
    assert list(reg["serie"]) == ["2026-08", "2026-09"]
    assert reg["carga"] == "automatica" and reg["actualizado"] == "2026-12-04"


def test_si_la_fuente_falla_sigue_con_lo_guardado(tmp_path):
    cr.actualizar(META, lambda: {"2026-09": 2}, tmp_path)

    def roto():
        raise ConnectionError("caída")
    assert cr.actualizar(META, roto, tmp_path) == {"ultimo": "2026-09", "valor": 2.0, "fresco": False}
    assert cr.actualizar(META, dict, tmp_path)["fresco"] is False


def test_sin_nada_guardado_y_fuente_caida_no_revienta(tmp_path):
    def roto():
        raise ConnectionError("caída")
    assert cr.actualizar(META, roto, tmp_path) == {"ultimo": None, "valor": None, "fresco": False}


@pytest.mark.parametrize("cambio", [
    {"frecuencia": "anual"}, {"hogares": "si"}, {"url": "x"}, {"serie": {}},
    {"serie": {"2026-13": 1}}, {"serie": {"2026-01": float("nan")}}, {"serie": {"2026-T1": 1}},
])
def test_rechaza_registros_mal_formados(cambio):
    with pytest.raises(ValueError):
        cr.validar({**META, "carga": "automatica", "serie": {"2026-01": 1}, **cambio})


def test_trimestral_usa_periodos_de_trimestre():
    cr.validar({**META, "frecuencia": "trimestral", "carga": "automatica", "serie": {"2026-T2": 1}})


def test_los_registros_del_repo_son_validos():
    archivos = sorted(cr.DIR.glob("*.json"))
    for p in archivos:
        reg = cr.leer(p.stem)
        assert reg["clave"] == p.stem
