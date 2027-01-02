"""La planilla de prensa de Economía completa la recaudación de datos.gob.ar (ADR-0461)."""
import io
import sys
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recaudacion_economia as m  # noqa: E402

DGI = "172.3_SOTAL_DDGI_M_0_0_12"
FILAS = [   # nov-26, nov-25, oct-26: los del cuadro real de noviembre de 2026
    ("   IVA DGI", 4708752.3, 3605728.0, 4984924.1),
    ("Derechos de Exportación", 942787.2, 240206.5, 870052.2),
    ("Derechos de Importación y Tasa Estadistica", 651904.6, 598429.3, 723107.9),
    ("Créditos y Débitos en Cta. Cte.", 1562022.7, 1249678.3, 1631977.4),
    ("Subtotal DGI", 11734006.1, 8971757.5, 12566384.7),
    ("Subtotal DGA  (5)", 3717729.3, 2800613.5, 4008752.8),
    ("Sistema Seguridad Social", 5046504.2, 3825860.9, 5033063.9),
    ("Total recursos tributarios", 20498239.7, 15598231.9, 21608201.3),
]


def _xlsx(filas=FILAS) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["RECAUDACION TRIBUTARIA. NOVIEMBRE DE 2026 (1)"])
    ws.append([None, None, None, "Dif. %"])
    ws.append(["Concepto", "Nov. '26", "Nov. '25", "Nov. '26 /", "Oct.'26", "Nov. '26 /", "Ene-Nov '26"])
    ws.append([None, None, None, "Nov. '25", None, "Oct.'26"])
    for e, a, b, c in filas:
        ws.append([e, a, b, 30.0, c, -5.0, 999.0])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_lee_los_tres_niveles_y_no_las_variaciones_ni_el_acumulado():
    f = m.parsear(_xlsx())
    assert f["subtotal dgi"] == {"2026-11": 11734006.1, "2025-11": 8971757.5, "2026-10": 12566384.7}
    assert set(m.SERIES.values()) <= set(f)


def test_si_falta_una_fila_o_no_cierra_no_se_usa():
    with pytest.raises(ValueError, match="iva dgi"):
        m.parsear(_xlsx(FILAS[1:]))
    with pytest.raises(ValueError, match="no cierra"):
        m.parsear(_xlsx(FILAS[:-1] + [("Total recursos tributarios", 1.0, 2.0, 3.0)]))


def test_los_enlaces_salen_del_texto_y_solo_de_argentina_gob_ar():
    html = """<a href="/sites/default/files/2026-noviembre_1.xlsx">Último: noviembre 2026</a>
      <a href="/economia/ingresospublicos/2026-recaudacion">2026</a>
      <a href="/sites/default/files/2026_112026.xlsx">Año 2026</a>"""
    base = "https://www.argentina.gob.ar"
    assert m.descubrir(html) == (f"{base}/sites/default/files/2026-noviembre_1.xlsx",
                                 f"{base}/economia/ingresospublicos/2026-recaudacion")
    with pytest.raises(ValueError):
        m.descubrir('<a href="https://otro.com/sites/default/files/x.xlsx">Último: noviembre</a>')
    assert m.del_anio("""<a href="/sites/default/files/o.xlsx">Octubre</a>
      <a href="/sites/default/files/n.xlsx">Noviembre</a>""") == [
        f"{base}/sites/default/files/n.xlsx", f"{base}/sites/default/files/o.xlsx"]


@pytest.fixture
def con_cuadro(monkeypatch):
    monkeypatch.setattr(m, "planilla", lambda: m.parsear(_xlsx()))


def test_completa_noviembre_y_no_toca_las_demas_series(con_cuadro):
    api = [["2026-10-01", 12566384.657], ["2026-09-01", 12002998.05]]
    assert m.con_planilla(DGI, api, 2) == [["2026-11-01", 11734006.1], ["2026-10-01", 12566384.657]]
    assert m.con_planilla("otra", api, 2) is api


def test_si_no_coinciden_o_queda_un_hueco_sigue_la_api(con_cuadro, capsys):
    distinta = [["2026-10-01", 9.0e6], ["2026-09-01", 12002998.05]]
    assert m.con_planilla(DGI, distinta, 5) == distinta
    hueco = [["2026-08-01", 1.0], ["2025-11-01", 8971757.5]]     # falta septiembre
    assert m.con_planilla(DGI, hueco, 5) == hueco
    assert capsys.readouterr().out.count("se usa sólo datos.gob.ar") == 2


def test_si_la_planilla_no_responde_sigue_la_api(monkeypatch):
    def caida():
        raise OSError("sin red")
    monkeypatch.setattr(m, "planilla", caida)
    api = [["2026-10-01", 1.0]]
    assert m.con_planilla(DGI, api, 5) == api


def test_la_planilla_del_anio_que_falla_no_tira_la_del_mes(monkeypatch):
    class R:
        def __init__(self, c): self.content, self.text = c, c
    def bajar(url):
        if url == m.PAGINA:
            return R('<a href="/sites/default/files/n.xlsx">Último: noviembre 2026</a>'
                     '<a href="/economia/ingresospublicos/2026-x">2026</a>')
        if url.endswith("n.xlsx"):
            return R(_xlsx())
        raise OSError("404")
    monkeypatch.setattr(m, "_bajar", bajar)
    m.planilla.cache_clear()
    try:
        assert m.planilla()["iva dgi"]["2026-11"] == 4708752.3
    finally:
        m.planilla.cache_clear()
