"""API del INDEC primero, la fuente anterior de respaldo y de control (ADR-0458)."""
import sys
from pathlib import Path

import pytest
import requests

RAIZ = Path(__file__).resolve().parents[1]
for d in ("scripts", "scripts/vida_cotidiana/collectors"):
    sys.path.insert(0, str(RAIZ / d))
import aviso_slack  # noqa: E402
import indec_actividad  # noqa: E402
import indec_api  # noqa: E402
import ipc_alquiler  # noqa: E402

VIEJA = {"2026-08": 10.0, "2026-09": 11.0}
NUEVA = {**VIEJA, "2026-10": 12.0}
PEDIDO = {"x": ("servicio", {"codigo": "0"})}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("INDEC_API_TOKEN", "x.y.z")

    def poner(respuesta):
        def leer(servicio, filtros):
            if isinstance(respuesta, Exception):
                raise respuesta
            return dict(respuesta)
        monkeypatch.setattr(indec_api, "leer", leer)
    return poner


def _pedir(respaldo, **kw):
    return indec_api.con_respaldo("ipi_manufacturero", PEDIDO, respaldo, **kw)["x"]


def _cae():
    raise requests.ConnectionError("sin red")


def test_gana_la_fuente_que_llega_mas_lejos(api):
    api(NUEVA)
    assert _pedir(lambda: {"x": VIEJA}) == NUEVA
    api(VIEJA)
    assert _pedir(lambda: {"x": NUEVA}) == NUEVA


@pytest.mark.parametrize("falla", [indec_api.TokenRechazado("vencido"), requests.Timeout("lenta"),
                                   {"2026-08": 1.0, "2026-10": 1.0}, {"2026-08": 0.0}, {"2999-01": 1.0}])
def test_si_la_api_no_sirve_entra_el_respaldo(api, falla):
    api(falla)
    assert _pedir(lambda: {"x": VIEJA}) == VIEJA


def test_sin_respaldo_alcanza_la_api_y_sin_ninguna_falla(api):
    api(NUEVA)
    assert _pedir(_cae) == NUEVA
    api(requests.Timeout("lenta"))
    with pytest.raises(requests.ConnectionError):
        _pedir(_cae)


def test_si_no_coinciden_avisa_salvo_en_las_que_se_revisan_enteras(api, caplog):
    api(NUEVA)
    otra = {**VIEJA, "2026-09": 11.5}
    assert _pedir(lambda: {"x": otra}, tolerancia=None) == NUEVA and not caplog.records
    assert _pedir(lambda: {"x": otra}) == NUEVA
    [p] = aviso_slack.problemas_cotejo_fuentes(caplog.records[-1].getMessage())
    assert p["clave"] == "cotejo-fuentes:ipi_manufacturero"


def test_el_ipi_y_el_alquiler_piden_la_apertura_correcta():
    """Comparadas con las planillas en todos los meses el 28-dic-2026: ninguna diferencia."""
    assert {f["codigo_CLaNAE_2004"] for _, f in indec_actividad.IPI_API.values()} == {"D"}
    assert ipc_alquiler.PEDIDOS["alquiler"][1]["codigo"] == "04.1.1"
    assert {f["region"] for _, f in ipc_alquiler.PEDIDOS.values()} == {"GBA"}
