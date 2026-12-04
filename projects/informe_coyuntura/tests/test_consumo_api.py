"""Series de consumo bajadas de la API/CSV, sin red (ADR-0447)."""
import sys
from pathlib import Path

import pytest

from consumo_carga import cargar  # noqa: E402

ca = cargar("consumo_api")
cr = cargar("consumo_registro")

CUERPO_MENSUAL = {"count": 3, "data": [["2026-07-01", 100.5], ["2026-08-01", None], ["2026-09-01", 120.25]]}
CUERPO_TRIM = {"count": 2, "data": [["2026-01-01", 10.0], ["2026-04-01", 11.0]]}
CSV_ENACOM = "anio,trimestre,banda_ancha_fija,dial_up,total\n2026,1,13530765,10972,13541737\n2026,2,13757527,10910,13768437\n2026,3,,,\n"


def test_periodo_mensual_y_trimestral():
    assert ca.periodo("2026-09-01", "mensual") == "2026-09"
    assert [ca.periodo(f"2026-{m:02d}-01", "trimestral") for m in (1, 4, 7, 10)] == [
        "2026-T1", "2026-T2", "2026-T3", "2026-T4"]


def test_serie_api_parsea_y_salta_los_nulos(monkeypatch):
    monkeypatch.setattr(ca, "_pedir_api", lambda i: CUERPO_MENSUAL)
    assert ca.serie_api("x", "mensual") == {"2026-07": 100.5, "2026-09": 120.25}


def test_serie_enacom_salta_filas_vacias():
    assert ca.serie_enacom(CSV_ENACOM, "banda_ancha_fija") == {"2026-T1": 13530765.0, "2026-T2": 13757527.0}


def _simular(monkeypatch, caidas=()):
    def api(i):
        if i in caidas:
            raise ConnectionError("caída")
        return CUERPO_TRIM if i.startswith("4.2_") else CUERPO_MENSUAL
    monkeypatch.setattr(ca, "_pedir_api", api)
    def texto(url):
        if url == ca.CSV_COMBUSTIBLES:
            return "indice_tiempo,naftas,gasoil\n2026-10-01,810.0,1150.0\n"
        return CSV_ENACOM.replace("banda_ancha_fija", "operativos") if "moviles" in url else CSV_ENACOM
    monkeypatch.setattr(ca, "_pedir_texto", texto)


def test_todas_se_guardan_y_validan(monkeypatch, tmp_path):
    _simular(monkeypatch)
    r = ca.fetch_consumo_api(tmp_path)
    assert set(r) == set(ca.SERIES_API) | set(ca.SERIES_ENACOM) | set(ca.SERIES_CSV)
    assert all(v["fresco"] for v in r.values())
    assert r["electricidad_residencial"] == {"ultimo": "2026-09", "valor": 120.25, "fresco": True}
    assert r["consumo_privado"]["ultimo"] == "2026-T2"
    assert r["lineas_moviles"]["ultimo"] == "2026-T2"
    for clave in r:
        assert cr.leer(clave, tmp_path)["clave"] == clave


def test_una_serie_caida_no_tumba_a_las_demas(monkeypatch, tmp_path):
    _simular(monkeypatch, caidas={"364.3_GNCGNC__3", "4.2_MGCP_2004_T_25"})
    r = ca.fetch_consumo_api(tmp_path)
    assert r["gnc"] == {"ultimo": None, "valor": None, "fresco": False}
    assert r["consumo_privado"]["fresco"] is False
    assert r["gas_residencial"]["fresco"] and r["internet_fija_accesos"]["fresco"]


def test_caida_conserva_lo_guardado(monkeypatch, tmp_path):
    _simular(monkeypatch)
    ca.fetch_consumo_api(tmp_path)
    _simular(monkeypatch, caidas={"364.3_GNCGNC__3"})
    assert ca.fetch_consumo_api(tmp_path)["gnc"] == {"ultimo": "2026-09", "valor": 120.25, "fresco": False}


@pytest.mark.parametrize("clave", list(ca.SERIES_API) + list(ca.SERIES_ENACOM))
def test_meta_completa(clave):
    meta = (ca.SERIES_API.get(clave) or (None, ca.SERIES_ENACOM.get(clave, (0, 0, None))[2]))[1]
    for c in ("nombre", "fuente", "url", "unidad", "frecuencia", "hogares", "nota"):
        assert c in meta and meta[c] != ""
    assert meta["url"].startswith("https://")


def test_combustibles_leen_la_columna_del_csv_y_saltean_vacios():
    texto = ("indice_tiempo,naftas,gasoil\n2026-09-01,807.4,1100.5\n"
             "2026-10-01,810.0,1150.0\n2026-11-01,,\n")
    assert ca.serie_csv_columna(texto, "naftas") == {"2026-09": 807.4, "2026-10": 810.0}
    assert ca.serie_csv_columna(texto, "gasoil")["2026-10"] == 1150.0
