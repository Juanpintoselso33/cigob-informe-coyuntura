"""Una fuente que no se deja leer llega a Slack en la tercera corrida (ADR-0454).

Las líneas son las del log real del 28-dic-2026, cuando la Rural y Di Tella llevaban
una semana rechazando al colector sin que saliera un aviso.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import aviso_slack  # noqa: E402

UTDT = """16:06:10 ERROR   collectors.utdt_icc — ICC UTDT FAIL: 403 Client Error: Forbidden for url: https://www.utdt.edu/listado_contenidos.php?id_item_menu=16458
[WARN] vida_cotidiana.icc_utdt: respuesta vacía. Usando cache.
  [WARN] Nowcast pobreza: listado UTDT no disponible (403 Client Error: Forbidden for url: https://www.utdt.edu/pr); serie del store
  [ERR] icg_utdt: 403 Client Error: Forbidden for url: https://www.utdt.edu/listado_contenidos.php?id_item_menu=28756 -- se conservan las filas anteriores  0s
"""
SRA = "  [WARN] apoyo/SRA: 403 Client Error: Forbidden for url: https://www.sra.ar/comunicacion/?page=1\n"
CON_REEMPLAZO = """  [WARN] eficacia_legislativa: CKAN de Diputados sin respuesta (403 Client Error: Forbidden for url: https://datos.hcdn.gob.ar/api); se usa el buscador de proyectos
[WARN] politica.judicializacion: 403 Client Error: Forbidden for url: https://www.saij.gob.ar/busqueda. Usando cache.
[WARN] macro.tcr_terminos_intercambio: último mes del tipo de cambio real 2026-09 fuera del rezago admisible. Usando cache.
"""
FIN = "::notice::series exit=0\n"


@pytest.fixture
def slack(monkeypatch):
    enviados = []
    monkeypatch.setattr(aviso_slack, "publicar", lambda t, **k: enviados.append((t, k)) or f"ts{len(enviados)}")
    monkeypatch.setattr(aviso_slack, "editar", lambda ts, t: "")
    return enviados


def _correr(monkeypatch, tmp_path, modo, log):
    (tmp_path / "log").write_text(log, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", modo, "--log", str(tmp_path / "log"), "--pasos", "- Gate",
                                      "--archivo-estado", str(tmp_path / "estado.json")])
    assert aviso_slack.main() == 0
    return json.loads((tmp_path / "estado.json").read_text(encoding="utf-8"))["problemas"]


def test_se_agrupa_por_sitio_y_no_por_indicador():
    f = aviso_slack.fuentes_caidas(UTDT + SRA)
    assert set(f) == {"utdt.edu", "sra.ar"}
    assert set(f["utdt.edu"]["sujetos"]) == {"icc_utdt", "pobreza_nowcast", "icg_utdt"}


def test_lo_que_tiene_reemplazo_o_ya_esta_decidido_no_cuenta():
    assert aviso_slack.fuentes_caidas(CON_REEMPLAZO) == {}


def test_una_camara_cuenta_aunque_el_error_no_sea_de_red():
    log = "  [WARN] apoyo/SRA: listado de la SRA con tarjetas que no se pueden leer: cambió el HTML\n"
    [p] = aviso_slack.problemas_fuentes(log)
    assert "SRA sin sus comunicados nuevos" in p["cuerpo"][0]


def test_sale_en_la_tercera_corrida_y_una_corrida_caida_tambien_cuenta(monkeypatch, tmp_path, slack):
    def de_la_rural():
        return [t for t, _ in slack if "`sra.ar`" in t]
    _correr(monkeypatch, tmp_path, "degradado", SRA + FIN)
    _correr(monkeypatch, tmp_path, "fallo", SRA + FIN)
    assert not de_la_rural()
    _correr(monkeypatch, tmp_path, "fallo", SRA + FIN)
    assert len(de_la_rural()) == 1 and "no se puede leer" in de_la_rural()[0]
    assert "fuente:sra.ar" not in _correr(monkeypatch, tmp_path, "degradado", FIN)
    assert "se vuelve a leer" in de_la_rural()[-1]


def test_una_corrida_cortada_antes_del_final_no_da_la_fuente_por_recuperada(monkeypatch, tmp_path, slack):
    _correr(monkeypatch, tmp_path, "degradado", SRA + FIN)
    assert "fuente:sra.ar" in _correr(monkeypatch, tmp_path, "fallo", "::notice::macro exit=0\n")
    assert "fuente:sra.ar" not in _correr(monkeypatch, tmp_path, "fallo", FIN)
