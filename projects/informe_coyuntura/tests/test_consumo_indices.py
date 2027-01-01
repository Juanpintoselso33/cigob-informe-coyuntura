"""ADR-0459: nafta y luz por habitante entran a «Consumo»."""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "scripts" / "vida_cotidiana" / "collectors"))

import consumo_indices as ci  # noqa: E402
import itvc  # noqa: E402
import panel_validacion as pnl  # noqa: E402


def _pob(_mes):
    return 1_000_000.0


def _registro(clave):
    return json.dumps({"clave": clave, "nombre": clave, "fuente": "x", "url": "https://x.org/a.csv",
                       "unidad": "u", "frecuencia": "mensual", "hogares": True,
                       "carga": "automatica", "serie": _serie()})


def _serie(desde_anio=2022, hasta="2026-10", valor=10.0):
    out, a, m = {}, desde_anio, 1
    while f"{a}-{m:02d}" <= hasta:
        out[f"{a}-{m:02d}"] = valor
        m += 1
        if m == 13:
            a, m = a + 1, 1
    return out


def test_nivel_por_habitante_y_base_100():
    per_capita, indice = ci.calcular(_serie(), 1_000_000.0, _pob)
    # 12 meses × 10 miles de m³ = 120 millones de litros / 1 millón de habitantes
    assert per_capita["2026-10"] == pytest.approx(120.0)
    assert indice["2023-11"] == pytest.approx(100.0)
    assert indice["2026-10"] == pytest.approx(100.0)


def test_una_caida_se_ve_en_el_indice():
    s = _serie()
    for m in [k for k in s if k >= "2025-11"]:
        s[m] = 8.0
    _, indice = ci.calcular(s, 1.0, _pob)
    assert indice["2026-10"] == pytest.approx(80.0)


def test_sin_base_levanta():
    with pytest.raises(ValueError, match="4T-2023"):
        ci.calcular(_serie(desde_anio=2023), 1.0, _pob)


def test_un_hueco_en_el_ultimo_anio_levanta():
    s = _serie()
    del s["2026-05"]
    with pytest.raises(ValueError, match="doce meses"):
        ci.calcular(s, 1.0, _pob)


def test_componente_lee_lo_guardado(tmp_path):
    for clave in ("naftas_mercado_interno", "electricidad_residencial"):
        (tmp_path / f"{clave}.json").write_text(_registro(clave), encoding="utf-8")
    d = ci.componente("consumo_naftas", tmp_path, pob=_pob)
    assert d["fecha"] == "2026-10" and d["valor"] == 120.0
    assert d["variacion_ia"] == 0.0
    assert min(d["serie"]) == "2023-01"


def test_una_fuente_sin_guardar_no_tumba_la_otra(tmp_path, monkeypatch):
    (tmp_path / "electricidad_residencial.json").write_text(
        _registro("electricidad_residencial"), encoding="utf-8")
    monkeypatch.setattr(ci, "_poblacion", lambda: _pob)
    out = ci.fetch_consumo_indices(tmp_path)
    assert "error" in out["consumo_naftas"]
    assert out["consumo_electricidad"]["valor"] == 120.0


def test_pesos_de_consumo_sin_cambiar_la_dimension():
    dim = itvc.DIMENSIONES_ITVC["consumo"]
    assert dim["peso"] == 0.0790
    ind = dim["indicadores"]
    assert ind["consumo_naftas"] == ind["consumo_electricidad"] == 0.10
    assert sum(ind.values()) == pytest.approx(1.0)
    # los cinco de antes cedieron en proporción (×0,80); el supermercado cierra
    # el redondeo, así que se le tolera el último dígito
    antes = {"consumo_supermercados": 0.6926, "motorizacion_total": 0.1098,
             "ratio_motos_autos": 0.0888, "consumo_carnes_total": 0.0544}
    for k, v in antes.items():
        assert ind[k] == pytest.approx(v * 0.8, abs=2e-4), k


def test_entran_por_series_rebaseadas():
    assert itvc.SERIES_REBASEADAS["consumo_naftas"] == "consumo_naftas"
    assert itvc.SERIES_REBASEADAS["consumo_electricidad"] == "consumo_electricidad"


def test_luz_y_nafta_salieron_del_panel_de_validacion():
    for viejo in ("electricidad_residencial", "ventas_naftas"):
        assert viejo not in pnl.FAMILIA
    assert set(pnl.FACTOR["itvc"]) == {"gas_residencial", "transporte_pasajeros", "gnc", "yerba"}
    for k in ("gnc", "yerba"):
        assert k in pnl.ETIQUETAS and k in pnl.FUENTES


# ── No van hacia atrás (decisión de Juan, 12-dic-2026) ──────────────────────
def _indices_de_prueba():
    comps = {k for d in itvc.DIMENSIONES_ITVC.values() for k in d["indicadores"]}
    out = {k: 100.0 for k in comps}
    out.update({"consumo_supermercados": 90.0, "motorizacion_total": 130.0,
                "ratio_motos_autos": 110.0, "consumo_carnes_total": 95.0,
                "consumo_carne_vacuna": 85.0, "consumo_naftas": 60.0,
                "consumo_electricidad": 140.0})
    return out


def test_antes_de_diciembre_no_integran_el_indice():
    assert itvc.fuera_de_vigencia("2026-11") == {"consumo_naftas", "consumo_electricidad"}
    assert itvc.fuera_de_vigencia("2026-12") == set()
    assert itvc.fuera_de_vigencia("2027-03") == set()
    assert itvc.fuera_de_vigencia(None) == set()
    nov = itvc.calcular_itvc(_indices_de_prueba(), periodo="2026-11")
    dic = itvc.calcular_itvc(_indices_de_prueba(), periodo="2026-12")
    assert "consumo_naftas" not in nov["dimensiones"]["consumo"]["indicadores"]
    assert "consumo_naftas" in dic["dimensiones"]["consumo"]["indicadores"]
    assert nov["valor"] != dic["valor"]


def test_noviembre_da_lo_mismo_que_con_los_pesos_de_antes(monkeypatch):
    """El mes publicado y el archivo se rearman con el método vigente
    (ADR-0359): ahí rigen los cinco de antes con sus pesos de entonces."""
    nov = itvc.calcular_itvc(_indices_de_prueba(), periodo="2026-11")
    viejos = {"consumo_supermercados": 0.6926, "motorizacion_total": 0.1098,
              "ratio_motos_autos": 0.0888, "consumo_carnes_total": 0.0544,
              "consumo_carne_vacuna": 0.0544}
    dims = {k: dict(d) for k, d in itvc.DIMENSIONES_ITVC.items()}
    dims["consumo"] = {**dims["consumo"], "indicadores": viejos}
    monkeypatch.setattr(itvc, "DIMENSIONES_ITVC", dims)
    antes = itvc.calcular_itvc({k: v for k, v in _indices_de_prueba().items()
                                if k not in ("consumo_naftas", "consumo_electricidad")})
    assert nov == antes


def test_los_litros_de_la_card_no_se_publican_como_indice():
    import publicar
    store = {"consumo_naftas": {"2026-12": 225.0}, "otro": {"2026-12": 1.0}}
    assert set(publicar.fusionar_historico({}, store)) == {"otro"}


def test_un_punto_viejo_en_litros_no_entra_a_la_historia(tmp_path, monkeypatch):
    import validacion_externa as ve
    snap = tmp_path / "series.json"
    snap.write_text(json.dumps({"consumo_naftas": [{"fecha": "2026-12-01", "valor": 225.0}]}),
                    encoding="utf-8")
    monkeypatch.setattr(ve, "SERIES", snap)
    monkeypatch.setattr(ve.publicar, "build_series",
                        lambda: {"consumo_naftas": [{"fecha": "2026-10-01", "valor": 92.9}]})
    assert [p["valor"] for p in ve.cargar_series()["consumo_naftas"]] == [92.9]


def test_el_panel_de_un_mes_anterior_conserva_luz_y_nafta():
    """Un mes publicado se rearma con el reloj de ese mes (archivo.py): ahí la
    luz y la nafta no integran el índice y siguen siendo contraste."""
    import subprocess
    codigo = (
        "import datetime as d\n"
        "class R(d.datetime):\n"
        "    @classmethod\n"
        "    def now(cls, tz=None): return cls(2026, 11, 30, 23)\n"
        "d.datetime = R\n"
        "import panel_validacion as p\n"
        "assert set(p.FACTOR['itvc']) == {'electricidad_residencial', 'gas_residencial',"
        " 'transporte_pasajeros', 'ventas_naftas'}\n"
        "assert not {'gnc', 'yerba'} & set(p.FAMILIA)\n"
        "import itvc\n"
        "assert itvc.DIMENSIONES_ITVC['consumo']['indicadores'] == itvc.INDICADORES_ANTES['consumo']\n"
        "assert 'consumo_naftas' in itvc.dimensiones_de('2026-12')['consumo']['indicadores']\n"
        "assert p.VOLUMENES_TXT == 'luz, gas, transporte, combustible'\n")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ / "scripts",
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_las_fichas_nuevas_no_se_ven_antes_de_diciembre():
    fichas = (RAIZ / "web" / "src" / "lib" / "fichas.ts").read_text(encoding="utf-8")
    for clave in itvc.VIGENTES_DESDE:
        cuerpo = fichas.split(f"  {clave}: {{\n", 1)[1].split("\n  },\n", 1)[0]
        assert f'desde: "{itvc.VIGENTES_DESDE[clave]}"' in cuerpo, clave
    for pagina in ("[id].astro", "index.astro"):
        texto = (RAIZ / "web" / "src" / "pages" / "metodologia" / pagina).read_text(encoding="utf-8")
        assert "idsDeFichas(informe.period)" in texto, pagina
