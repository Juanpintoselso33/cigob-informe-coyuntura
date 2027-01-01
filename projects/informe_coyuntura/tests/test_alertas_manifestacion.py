"""Muestreo de alertas de manifestación: los dos canales y el formato desconocido."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gestion

# Forma real de cada canal (1-ene-2027), con textos de ejemplo.
COLECTIVOS = {"_header": {}, "_entity": [
    {"_id": "29", "_alert": {"_cause": 2, "_header_text": {"_translation": [
        {"_text": " Línea 29 desviada por manifestación"}]}, "_description_text": None}},
    {"_id": "60", "_alert": {"_cause": 2, "_header_text": {"_translation": [
        {"_text": "Recorrido en actualización"}]}}}]}
SUBTES = {"header": {}, "entity": [
    {"id": "Alert_LineaB", "alert": {"cause": 5, "header_text": {"translation": [
        {"text": "Línea B interrumpida"}]}}}]}


class _R:
    def __init__(self, cuerpo):
        self.cuerpo = cuerpo

    def raise_for_status(self):
        pass

    def json(self):
        return self.cuerpo


@pytest.fixture
def canales(monkeypatch, tmp_path):
    store = tmp_path / "piquetes.json"
    monkeypatch.setattr(gestion, "PIQUETES_STORE_PATH", store)
    monkeypatch.setattr(gestion, "_ba_credenciales", lambda: ("a", "b"))

    def armar(colectivos, subtes):
        monkeypatch.setattr(gestion.requests, "get", lambda url, **k: _R(
            colectivos if "colectivos" in url else subtes))
        res = gestion.actualizar_alertas_manifestacion()
        return res, (json.loads(store.read_text(encoding="utf-8")) if store.exists() else None)
    return armar


def test_lee_los_dos_canales_aunque_nombren_distinto_los_campos(canales):
    res, store = canales(COLECTIVOS, SUBTES)
    assert res["nuevas"] == 2
    assert store["dias"][res["fecha"]] == {
        "colectivos:29": "Línea 29 desviada por manifestación",
        "subtes:Alert_LineaB": "Línea B interrumpida"}


def test_la_misma_alerta_no_se_cuenta_dos_veces(canales):
    canales(COLECTIVOS, SUBTES)
    res, _ = canales(COLECTIVOS, SUBTES)
    assert (res["nuevas"], res["total_dia"]) == (0, 2)


def test_un_formato_desconocido_no_cuenta_como_dia_sin_alertas(canales):
    res, store = canales({"alertas": []}, {"error": "x"})
    assert res is None and store is None


@pytest.mark.parametrize("texto, es", [
    ("Desvío por marcha a Plaza de Mayo", True), ("Puesta en marcha del nuevo ramal", False),
    ("Servicio con marcha reducida", False), ("Corte por piquete", True)])
def test_marcha_del_servicio_no_es_una_protesta(texto, es):
    alerta = {"cause": 2, "header_text": {"translation": [{"text": texto}]}}
    assert gestion._alerta_es_manifestacion(alerta) is es
