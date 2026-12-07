"""Colector de consumo desde archivos CSV (ADR-0447). Sin red: CSV chicos con la forma real."""
import sys
from datetime import date
from pathlib import Path

import pytest

from consumo_carga import cargar  # noqa: E402

ca = cargar("consumo_archivos")
cr = cargar("consumo_registro")


@pytest.fixture(autouse=True)
def _fuera_de_github(monkeypatch):
    """En la CI GITHUB_ACTIONS=true haría que `glp` no descargue; las pruebas simulan la Mac."""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

HOY = date(2026, 12, 4)


def _glp_csv(meses):
    """meses: {(ano, mes): [(envase, volumen), ...]}"""
    out = ["razon_social,producto,tipo_actividad,envase,volumen,mes,ano"]
    for (a, m), filas in meses.items():
        for env, v in filas:
            out.append(f"X,Propano,Usuario,{env},{v},{m},{a}")
    return out


def test_glp_suma_solo_garrafas_por_mes():
    lin = _glp_csv({(2026, 8): [("Garrafas", 10), ("Garrafas", 5.5), ("Cilindros", 99), ("Granel", 99)]})
    assert ca.agregar_glp(lin) == {"2026-08": 15.5}


def test_quitar_parciales_saca_mes_en_curso_y_mes_ínfimo():
    serie = {f"2026-{m:02d}": 50000.0 for m in range(1, 10)}
    serie["2026-10"] = 184.0       # incompleto
    serie["2026-12"] = 40000.0     # mes en curso
    out = ca.quitar_parciales(serie, HOY)
    assert "2026-10" not in out and "2026-12" not in out and "2026-09" in out


def test_glp_extremo_a_extremo_deja_afuera_el_parcial(tmp_path):
    meses = {(2026, m): [("Garrafas", 50000)] for m in range(1, 10)}
    meses[(2026, 10)] = [("Garrafas", 184)]
    abrir = lambda url: _glp_csv(meses)  # noqa: E731
    r = ca.glp(abrir, tmp_path, HOY)
    assert r["garrafa_glp"] == {"ultimo": "2026-09", "valor": 50000.0, "fresco": True}
    assert cr.leer("garrafa_glp", tmp_path)["unidad"] == "toneladas"


def _sube_csv(dias):
    """dias: [(fecha, tipo, cantidad, preliminar)]"""
    out = ['DIA_TRANSPORTE,"NOMBRE_EMPRESA","LINEA","AMBA","TIPO_TRANSPORTE","JURISDICCION","PROVINCIA","MUNICIPIO",CANTIDAD,"DATO_PRELIMINAR"']
    for f, t, n, p in dias:
        out.append(f'{f},"E","1","SI","{t}","NACIONAL","CABA","CABA",{n},"{p}"')
    return out


def _mes_completo(a, m, dias, prelim="NO", n=1_000_000):
    return [(f"{a}-{m:02d}-{d:02d}", t, n, prelim) for d in range(1, dias + 1) for t in ("COLECTIVO", "TREN", "SUBTE")]


def test_sube_agrega_por_tipo_en_millones():
    r = ca.agregar_sube(_sube_csv(_mes_completo(2026, 2, 28)))
    assert r["viajes_sube"] == {"2026-02": 84.0}
    assert r["viajes_sube_colectivo"] == {"2026-02": 28.0}
    assert r["viajes_sube_tren"]["2026-02"] == 28.0 and r["viajes_sube_subte"]["2026-02"] == 28.0


def test_sube_excluye_preliminares_y_meses_con_dias_faltantes():
    filas = (_mes_completo(2026, 1, 31) + _mes_completo(2026, 2, 28, prelim="SI")
             + _mes_completo(2026, 3, 30))  # marzo tiene 31: falta un día
    assert list(ca.agregar_sube(_sube_csv(filas))["viajes_sube"]) == ["2026-01"]


def test_sube_un_dia_preliminar_grande_descarta_el_mes_y_filas_sueltas_no():
    filas = _mes_completo(2026, 2, 28)
    chico = list(filas)
    chico[5] = (chico[5][0], chico[5][1], 100, "SI")   # fila suelta, 0,0001 %
    assert list(ca.agregar_sube(_sube_csv(chico))["viajes_sube"]) == ["2026-02"]
    for i in range(30):                                   # ~35 % preliminar
        filas[i] = (filas[i][0], filas[i][1], filas[i][2], "SI")
    assert ca.agregar_sube(_sube_csv(filas))["viajes_sube"] == {}


def test_sube_no_rebaja_anios_cerrados_y_si_el_actual_y_el_anterior(tmp_path):
    for c in ca.META_SUBE:
        cr.guardar({**{"clave": c, "nombre": "x", "fuente": "x", "url": "https://x.org", "unidad": "u",
                       "frecuencia": "mensual", "hogares": True, "carga": "automatica"},
                    "serie": {f"2020-{m:02d}": 1.0 for m in range(1, 13)}}, tmp_path)
    pedidos = []

    def abrir(url):
        pedidos.append(url)
        anio = int(url[-8:-4])
        return _sube_csv(_mes_completo(anio, 1, 31))
    r = ca.sube(abrir, tmp_path, HOY)
    assert not any(u.endswith("2020.csv") for u in pedidos)
    assert any(u.endswith("2026.csv") for u in pedidos) and any(u.endswith("2025.csv") for u in pedidos)
    assert cr.leer("viajes_sube", tmp_path)["serie"]["2020-06"] == 1.0
    assert r["viajes_sube"]["ultimo"] == "2026-01" and r["viajes_sube"]["fresco"]


def _comb_csv(filas):
    out = ["anio,mes,bandera,producto,provincia,vol_m3,indice_tiempo,canal_de_comercializacion"]
    for ind, prod, vol, canal in filas:
        out.append(f"{ind[:4]},{ind[5:]},YPF,{prod},BUENOS AIRES,{vol},{ind},{canal}")
    return out


def test_combustibles_suma_solo_canal_al_publico():
    n, g = ca.agregar_combustibles(_comb_csv([
        ("2026-09", "Nafta (súper) entre 92 y 95 Ron", 100, "Al público"),
        ("2026-09", "Nafta (premium) de más de 95 Ron", 50, "Al público"),
        ("2026-09", "Nafta (súper) entre 92 y 95 Ron", 7, "Agro"),
        ("2026-09", "Gas Oil Grado 2", 30, "Al público"),
        ("2026-09", "Gas Oil Grado 3", 20, "Al público"),
        ("2026-09", "Gas Oil Grado 2", 9, "Transporte de cargas")]))
    assert n == {"2026-09": 150.0} and g == {"2026-09": 50.0}


def _meses(n_meses, valor, hasta=(2026, 9)):
    a, m = hasta
    out, p = {}, f"{a}-{m:02d}"
    for _ in range(n_meses):
        out[p] = valor
        p = ca._mes_anterior(p)
    return out


def test_banda_acepta_serie_plausible():
    s = _meses(14, 800_000.0)
    assert ca.validar_banda(s, ca.BANDAS["naftas"], HOY)["2026-09"] == 800_000.0


def test_banda_rechaza_unidades_rotas_aunque_el_ultimo_mes_parezca_bueno():
    s = _meses(20, 15_000_000.0, hasta=(2026, 9))
    s["2026-10"] = 1_138_000.0  # en banda pero aislado
    with pytest.raises(ValueError):
        ca.validar_banda(s, ca.BANDAS["naftas"], HOY)


def test_combustibles_con_unidades_rotas_no_guarda_nada(tmp_path):
    filas = [(p, "Nafta (súper) entre 92 y 95 Ron", 15_000_000, "Al público") for p in _meses(14, 0)]
    r = ca.combustibles(lambda u: _comb_csv(filas), tmp_path, HOY)
    assert r["naftas_al_publico"] == {"ultimo": None, "valor": None, "fresco": False}
    assert not (tmp_path / "naftas_al_publico.json").exists()


def test_una_fuente_caida_no_tumba_a_las_otras(tmp_path):
    meses = {(2026, m): [("Garrafas", 50000)] for m in range(1, 10)}

    def abrir(url):
        if "dat-ab-usos" in url or "volumenes_en_eess" in url:
            raise ConnectionError("caída")
        return _glp_csv(meses)
    r = ca.fetch_consumo_archivos(tmp_path, HOY, abrir)
    assert r["garrafa_glp"]["fresco"] is True and r["garrafa_glp"]["ultimo"] == "2026-09"
    assert r["viajes_sube"]["fresco"] is False
    assert set(r) == {"garrafa_glp", "viajes_sube",
                      "viajes_sube_colectivo", "viajes_sube_tren", "viajes_sube_subte"}


def test_resolver_url_lee_la_pagina_y_cae_al_respaldo():
    pag = ['<a href="https://d.x/resource/abc/download/ventas_de_fraccionadores_de_glp.csv">']
    assert ca.resolver_url("p", ca.ARCHIVO_GLP, "resp", lambda u: pag) == pag[0][9:-2]

    def roto(u):
        raise ConnectionError()
    assert ca.resolver_url("p", ca.ARCHIVO_GLP, "resp", roto) == "resp"


def test_glp_en_github_no_intenta_la_descarga(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    def no_abrir(url):
        raise AssertionError("no debería conectarse a datos.energia.gob.ar")
    r = ca.glp(no_abrir, tmp_path, date(2026, 12, 7))
    assert r == {"garrafa_glp": {"ultimo": None, "valor": None, "fresco": False}}
