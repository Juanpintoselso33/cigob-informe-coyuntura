"""Patentamientos comerciales desde los archivos anuales de la DNRPA (ADR-0460)."""
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import macro


def _zip(meses: dict, cierre: dict | None = None) -> bytes:
    """{"2026-01": n comerciales} -> archivo anual con esos y otros tantos autos."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ym, n in meses.items():
            dia = (cierre or {}).get(ym, "28")
            filas = ["automotor_tipo_descripcion,fecha_inscripcion_inicial"]
            filas += [f"PICK-UP,{ym}-{dia}"] * n + [f"SEDAN 4 PUERTAS,{ym}-10"] * n
            z.writestr(f"dnrpa-inscripciones-iniciales-autos-{ym.replace('-', '')}.csv", "\n".join(filas))
    return b.getvalue()


def test_cuenta_solo_los_comerciales_de_cada_mes():
    assert macro._contar_patentamientos_zip(_zip({"2026-01": 5, "2026-02": 7}), 2026) == {"2026-01": 5, "2026-02": 7}


def test_el_mes_mas_nuevo_a_medio_cargar_falla_y_uno_viejo_corto_no():
    with pytest.raises(ValueError, match="incompleto"):
        macro._contar_patentamientos_zip(_zip({"2026-01": 5, "2026-02": 7}, {"2026-02": "11"}), 2026)
    # marzo de 2020 termina el 19, por la cuarentena
    assert macro._contar_patentamientos_zip(
        _zip({"2020-01": 5, "2020-02": 5, "2020-03": 2, "2020-04": 1}, {"2020-03": "19"}), 2020)["2020-03"] == 2


def test_un_mes_que_falta_en_el_medio_falla():
    with pytest.raises(ValueError, match="meses"):
        macro._contar_patentamientos_zip(_zip({"2026-01": 5, "2026-03": 7}), 2026)


@pytest.fixture
def dnrpa(monkeypatch, tmp_path):
    ruta = tmp_path / "pat.json"
    ruta.write_text(json.dumps({"2026-05": 12652}), encoding="utf-8")      # formato anterior
    monkeypatch.setattr(macro, "PATENTAMIENTOS_PATH", ruta)
    fuente = {"2025": ["a", _zip({f"2025-{k:02d}": 10 for k in range(1, 13)})], "2026": ["a", _zip({"2026-01": 9})]}
    bajados = []

    class R:
        def __init__(self, url):
            self.anio = url[-8:-4]

        def raise_for_status(self):
            pass

        def json(self):
            return {"result": {"resources": [
                {"url": f"https://x/autos-{a}.zip", "last_modified": v[0]} for a, v in fuente.items()]
                + [{"url": "https://x/autos-202601.csv", "last_modified": "z"}]}}

        @property
        def content(self):
            bajados.append(self.anio)
            return fuente[self.anio][1]
    monkeypatch.setattr(macro.requests, "get", lambda url, **k: R(url))
    return fuente, bajados


def test_baja_solo_lo_que_la_fuente_volvio_a_publicar(dnrpa):
    fuente, bajados = dnrpa
    meses = macro.actualizar_patentamientos_comerciales()
    assert len(meses) == 13 and bajados == ["2025", "2026"]
    fuente["2026"] = ["b", _zip({"2026-01": 9, "2026-02": 12})]
    assert macro.actualizar_patentamientos_comerciales()["2026-02"] == 12
    assert bajados == ["2025", "2026", "2026"]


def test_un_archivo_que_pierde_meses_no_borra_lo_guardado(dnrpa):
    fuente, _ = dnrpa
    fuente["2026"] = ["b", _zip({"2026-01": 9, "2026-02": 12})]
    macro.actualizar_patentamientos_comerciales()
    fuente["2026"] = ["c", _zip({"2026-01": 9})]
    assert macro.actualizar_patentamientos_comerciales()["2026-02"] == 12
