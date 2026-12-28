"""El vigía avisa si la corrida nocturna no arranca, y sólo entonces (ADR-0456)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import vigia_corrida as v  # noqa: E402

MEDIODIA = datetime(2026, 12, 29, 15, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("creada, avisa", [
    ("2026-12-29T03:00:32Z", False),      # anduvo anoche
    ("2026-12-28T15:36:08Z", False),      # a mano ayer a la tarde: los datos son de ayer
    ("2026-12-28T03:00:32Z", True),       # la de anoche no arrancó
])
def test_avisa_solo_si_la_de_anoche_no_arranco(creada, avisa):
    assert bool(v.mensaje("active", creada, MEDIODIA)) is avisa


def test_un_workflow_desactivado_avisa_aunque_haya_corrido_anoche():
    t = v.mensaje("disabled_inactivity", "2026-12-29T03:00:32Z", MEDIODIA)
    assert "desactivada" in t and "activarla" in t


def test_sin_ninguna_corrida_avisa():
    assert "no figura ninguna corrida" in v.mensaje("active", None, MEDIODIA)


def test_si_slack_no_recibe_el_aviso_el_job_falla(monkeypatch):
    monkeypatch.setattr(v, "_api", lambda r: {"state": "active", "workflow_runs": []})
    monkeypatch.setattr(v.aviso_slack, "publicar", lambda t: "")
    assert v.main() == 1
    monkeypatch.setattr(v.aviso_slack, "publicar", lambda t: "ts")
    assert v.main() == 0


def test_corre_en_otro_workflow_y_no_depende_del_muestreo():
    w = yaml.safe_load((RAIZ.parents[1] / ".github/workflows/piquetes-poll.yml").read_text(encoding="utf-8"))
    job = w["jobs"]["vigia"]
    assert "needs" not in job and job["permissions"]["actions"] == "read"
    assert any("vigia_corrida.py" in str(p.get("run")) for p in job["steps"])
