"""La confianza de la UTDT se completa con lo difundido si la planilla no se puede leer (ADR-0455)."""
import json
import sys
from pathlib import Path

import pytest
import requests

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import descargar_series as ds  # noqa: E402

PREVIA = [["2026-10-01", "icg_utdt", "1.955"], ["2026-11-01", "icg_utdt", "2.035"]]


def _403():
    raise requests.HTTPError("403 Client Error: Forbidden for url: https://www.utdt.edu/x")


@pytest.fixture
def previa(monkeypatch, tmp_path):
    filas = [list(f) for f in PREVIA]
    monkeypatch.setattr(ds, "_filas_previas", lambda c, i: filas)
    ruta = tmp_path / "r.json"
    ruta.write_text(json.dumps({"icg_utdt": [{"fecha": "2026-12-01", "valor": 1.94}]}), encoding="utf-8")
    monkeypatch.setattr(ds, "UTDT_PUBLICADO", ruta)
    return filas


def test_el_registro_tiene_fuente_y_cita_con_el_valor():
    d = json.loads(ds.UTDT_PUBLICADO.read_text(encoding="utf-8"))
    for ind in ("icg_utdt", "icc_utdt"):
        for x in d[ind]:
            assert x["url"].startswith("https://") and str(x["valor"]).replace(".", ",") in x["cita"]
            assert x["fecha"].endswith("-01")


def test_si_la_planilla_se_lee_manda_la_planilla(previa):
    assert ds._con_lo_publicado("icg_utdt", lambda: [["2026-12-01", 1.939]], 3) == [["2026-12-01", 1.939]]


def test_con_403_suma_el_mes_difundido_y_la_corrida_siguiente_lo_conserva(previa, capsys):
    s = ds._con_lo_publicado("icg_utdt", _403, 3)
    assert s == [["2026-10-01", 1.955], ["2026-11-01", 2.035], ["2026-12-01", 1.94]]
    import aviso_slack
    assert "utdt.edu" in aviso_slack.fuentes_caidas(capsys.readouterr().out)      # sigue avisando
    previa.append(["2026-12-01", "icg_utdt", "1.94"])
    assert ds._con_lo_publicado("icg_utdt", _403, 3) == s


def test_un_cambio_de_formato_o_un_registro_viejo_siguen_fallando(previa):
    def roto():
        raise ValueError("listado ICG sin XLS")
    with pytest.raises(ValueError):
        ds._con_lo_publicado("icg_utdt", roto, 3)
    previa.append(["2027-01-01", "icg_utdt", "2.0"])
    with pytest.raises(requests.HTTPError):
        ds._con_lo_publicado("icg_utdt", _403, 3)
