import json, subprocess, sys, os
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]   # projects/informe_coyuntura
DATA = ROOT / "web" / "src" / "data"
sys.path.insert(0, str(ROOT))                # para importar config.py
sys.path.insert(0, str(ROOT / "scripts"))
import publicar
import itcm


def test_build_vida_agrega_sentimiento_digital_aunque_trends_falle():
    # Regresión (hallazgo real 2026-07-09): cuando Trends devuelve
    # interes_relativo=None (429/timeout), build_vida omitía la llamada a
    # _add() por completo -- el indicador quedaba AUSENTE del dict, no solo
    # con valor=None, así que _carry_forward (que solo repara claves ya
    # presentes) no podía restaurarlo y sentimiento_digital desaparecía del
    # índice entero.
    raw = {"trends": {"sentimiento_digital": {"interes_relativo": None}},
           "metadata": {"timestamp": "2026-07-09T00:00:00"}}
    enriquecido = publicar.build_vida(raw)
    assert "sentimiento_digital" in enriquecido
    assert enriquecido["sentimiento_digital"]["valor"] is None


def test_build_vida_conserva_la_clave_tarifaria_si_iiep_falla():
    enriquecido = publicar.build_vida({"iiep_tarifas": None})
    assert "peso_tarifas" in enriquecido
    assert enriquecido["peso_tarifas"]["valor"] is None


def test_carry_forward_tarifas_restaura_todos_los_insumos_del_score():
    nuevo = publicar.build_vida({"iiep_tarifas": None})
    previo = {"peso_tarifas": {
        "valor": 14.5,
        "fecha_dato": "2026-08-01",
        "fuente": "IIEP UBA-CONICET",
        "obtenido_en": "2026-08-21T14:14:59",
        "variacion_mensual_pct": -2.1,
        "cobertura_costos_pct": 55.0,
        "transporte_pct_canasta": 43.0,
        "fuente_url": "https://economicas.uba.ar/iiep/reporte-agosto-2026/",
    }}
    restaurado = publicar._carry_forward(nuevo, previo)["peso_tarifas"]
    for campo, valor in previo["peso_tarifas"].items():
        assert restaurado[campo] == valor


def test_macro_input_txt_explica_los_dos_componentes_del_desequilibrio():
    ind = {
        "valor": 50.91,
        "componente_a": 33.5,
        "componente_b": 2066.6,
        "celda": "solo_liquidez",
    }
    assert publicar._macro_input_txt("desequilibrio_monetario", ind) == (
        "tensión 50,91 pts = liquidez privada en pesos transaccionales 33,5% × "
        "compra neta de divisas del sector privado US$ 2066,6 M — "
        "menos pesos transaccionales, sin presión compradora, "
        "medidos contra el régimen abierto"
    )


def test_macro_input_txt_nombra_la_celda_de_presion_alta():
    """La celda donde la composición de la liquidez se ve bien y la compra de
    divisas es alta igual. Es el caso que el indicador existe para exponer, así
    que tiene que quedar dicho en el detalle y no sólo en el número.

    ADR-0252: la etiqueta decía «fuga oculta fuera del sistema» y afirmaba algo
    que el dato no observa — el BCRA estimó que ~80% de esas compras quedó
    depositado localmente. Ahora describe la combinación, no el destino.

    ADR-0257: el cuadrante se llamaba «naranja_rojo». Con las dos esquinas
    cruzadas valiendo lo mismo, un nombre de color afirmaría un orden de
    gravedad que el número de al lado desmiente. Y la lectura declara contra qué
    ventana mide, porque «alta» es una posición y no un nivel."""
    ind = {
        "valor": 77.5,
        "componente_a": 49.96,
        "componente_b": 6545.1,
        "celda": "solo_presion",
    }
    assert publicar._macro_input_txt("desequilibrio_monetario", ind) == (
        "tensión 77,5 pts = liquidez privada en pesos transaccionales 49,96% × "
        "compra neta de divisas del sector privado US$ 6545,1 M — "
        "presión compradora alta pese a liquidez transaccional alta, "
        "medidos contra el régimen abierto"
    )


def test_scoring_itcm_pasa_anclas_explicitas_al_monte_carlo(monkeypatch):
    recibidos = {}

    def robustez(*args, **kwargs):
        recibidos.update(kwargs)
        return {"p05": 0.0, "p95": 100.0}

    monkeypatch.setattr(publicar.sensibilidad, "robustez_compacta", robustez)
    cinturon = {
        "itcm": {
            "dimensiones": {
                "estabilidad_monetaria": {
                    "peso": 1.0,
                    "puntaje": 60.0,
                    "indicadores": {},
                }
            }
        },
        "indicadores": {},
    }

    publicar._scoring_indice(
        cinturon,
        "itcm",
        itcm,
        publicar.MACRO_CONTEXTO,
        publicar._macro_input_txt,
    )

    assert recibidos["anclas"] == itcm.ANCLAS_ITCM


def test_acumular_historico_purga_indicador_sustituido(monkeypatch, tmp_path):
    historico = tmp_path / "indicadores.json"
    historico.write_text(
        json.dumps({
            "dolarizacion_depositos": {"2026-06": 29.07},
            "presion_dolarizacion": {"2026-07": 45.24},
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(publicar, "HISTORICO_PATH", historico)
    informe = {
        "cinturones": {
            "macro": {
                "indicadores": {
                    "desequilibrio_monetario": {"valor": 50.91},
                }
            }
        }
    }

    store = publicar.acumular_historico(informe)

    assert "dolarizacion_depositos" not in store
    assert "presion_dolarizacion" not in store
    assert list(store["desequilibrio_monetario"].values()) == [50.91]


def test_carry_forward_restaura_sentimiento_digital_ausente_de_trends():
    enriquecido = {"sentimiento_digital": {"valor": None, "fecha_dato": None, "fuente": None}}
    previo = {"sentimiento_digital": {"valor": 5.8, "fecha_dato": "2026-07-08", "fuente": "Google Trends"}}
    resultado = publicar._carry_forward(enriquecido, previo)
    assert resultado["sentimiento_digital"]["valor"] == 5.8
    assert resultado["sentimiento_digital"]["fecha_dato"] == "2026-07-08"


def test_el_snapshot_declara_la_procedencia_de_cada_indicador():
    informe = {
        "cinturones": {
            "macro": {"indicadores": {"ipc_total": {"valor": 1.0}}},
            "politica": {"indicadores": {
                "apoyo_empresario": {"valor": 0.0},
                "desafios_legislativos": {"valor": 3.0},
                "velocidad_resolucion": {"valor": 85.7},
                "veto_quorum": {"valor": 0.0},
            }},
            "gestion": {"indicadores": {
                "reestructuracion_organismos": {"valor": 24.4},
                "fal_modernizacion_laboral": {"valor": 50.0},
                "protocolo_antipiquetes": {"valor": 74.2},
                "privatizaciones": {"valor": 50.0},
            }},
        }
    }

    resultado = publicar.anotar_metodo_obtencion(informe)

    assert resultado["cinturones"]["macro"]["indicadores"]["ipc_total"]["metodo_obtencion"] == "automatico"
    metodos = {
        clave: indicador["metodo_obtencion"]
        for cinturon in resultado["cinturones"].values()
        for clave, indicador in cinturon["indicadores"].items()
    }
    assert {k for k, v in metodos.items() if v == "semiautomatico"} == {
        "apoyo_empresario",
        "desafios_legislativos",
        "reestructuracion_organismos",
        "fal_modernizacion_laboral",
        "protocolo_antipiquetes",
        "veto_quorum",
    }
    assert {k for k, v in metodos.items() if v == "manual"} == {
        "velocidad_resolucion",
        "privatizaciones",
    }


def test_ninguna_excepcion_de_procedencia_apunta_a_un_indicador_que_ya_no_existe():
    """El default de `anotar_metodo_obtencion` es «automatico», así que una clave
    que dejó de existir —los renombres son frecuentes: `patentamiento_motos` →
    `motorizacion_total`, `presion_dolarizacion` → `desequilibrio_monetario`— no
    rompe nada: el dato de carga manual pasa a badgearse como automático en la
    web y a sumar al contador de /metodologia. El snapshot publicado es el
    contrato: si la clave no está ahí, la excepción quedó muerta."""
    snapshot = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    publicados = {
        clave
        for cinturon in snapshot["cinturones"].values()
        for clave in (cinturon.get("indicadores") or {})
    }

    # Un indicador suspendido (ADR-0245) no se publica, así que su excepción no
    # puede badgear mal a nadie; y tiene que sobrevivir para el día que vuelva.
    # Lo que este test caza es la clave MUERTA por un renombre, que es otra cosa.
    import itcg
    import itcp
    import itvc
    suspendidos = set(itcp.INDICADORES_SUSPENDIDOS) | set(itcg.INDICADORES_SUSPENDIDOS) \
        | set(itvc.INDICADORES_SUSPENDIDOS)
    huerfanas = sorted(set(publicar.METODO_OBTENCION_EXCEPCIONES) - publicados - suspendidos)

    assert not huerfanas, (
        "estas excepciones de procedencia no corresponden a ningún indicador "
        "publicado, así que su dato se declara «automático» en la web sin que "
        "nada avise: " + ", ".join(huerfanas))


def test_el_snapshot_publicado_declara_la_procedencia_que_dictan_las_excepciones():
    """La otra mitad: que el snapshot en disco esté efectivamente anotado. Sin
    esto, `anotar_metodo_obtencion` podría dejar de llamarse en `main()` y los
    badges volverían a «Automático» con los tests en verde."""
    snapshot = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    declarado = {
        clave: indicador.get("metodo_obtencion")
        for cinturon in snapshot["cinturones"].values()
        for clave, indicador in (cinturon.get("indicadores") or {}).items()
        if isinstance(indicador, dict)
    }

    assert declarado and all(v is not None for v in declarado.values()), (
        "hay indicadores publicados sin `metodo_obtencion`: la web no puede "
        "decir cómo se obtuvo el dato")
    import itcg
    import itcp
    import itvc
    suspendidos = set(itcp.INDICADORES_SUSPENDIDOS) | set(itcg.INDICADORES_SUSPENDIDOS) \
        | set(itvc.INDICADORES_SUSPENDIDOS)
    for clave, esperado in publicar.METODO_OBTENCION_EXCEPCIONES.items():
        # Con `.get`: si la clave ya no se publica lo dice el test de arriba,
        # que es el dueño de ese caso; acá el mensaje tiene que seguir siendo
        # legible en vez de reventar con un KeyError.
        if clave in suspendidos:
            continue          # no se publica: no hay badge que verificar
        assert declarado.get(clave) == esperado, (
            f"{clave} se publica como {declarado.get(clave)!r} y la excepción "
            f"declara {esperado!r}")


def test_la_validacion_itcp_deriva_el_conteo_de_la_composicion(monkeypatch):
    meses = {f"2025-{m:02d}": float(m) for m in range(1, 13)}
    monkeypatch.setattr(publicar, "_cargar_validacion", lambda: {
        "serie_itcp": meses,
        "epu_argentina_mensual": meses,
        "correlaciones_itcp": {
            "niveles (ITCP vs EPU Argentina)": {"r": -0.4, "n": 12},
            "primeras diferencias (ITCP vs EPU)": {"r": -0.2, "n": 11},
            "niveles, sin la dimensión de sector privado": {"r": -0.3},
        },
    })
    bloque = {
        "dimensiones": {
            "uno": {"indicadores": {"a": {}, "b": {}}},
            "dos": {"indicadores": {"c": {}}},
        }
    }

    publicar._validacion_itcp(bloque)

    assert "3 componentes" in bloque["validacion"]["sub"]


def test_validacion_itvc_toma_la_clave_real_del_ancla_icc(monkeypatch):
    """ADR-0314: `validacion_externa.py` calcula el ancla ICC bajo una
    clave de texto y `publicar.py` la busca por ese mismo nombre — nada los
    ata. Un rename de un lado sin el otro deja `icc_niv` en `None` y el
    párrafo del ICC desaparece del bloque publicado sin que nada lo note:
    exactamente lo que pasó en el PR #29 (la clave vieja que quedó en
    `publicar.py` era `"discriminante: ITVC sin ICC vs ICC (niveles)"`, la
    real es `"ITCIS vs ICC UTDT (niveles)"`). Este test lee la clave real
    del código fuente de `validacion_externa.py` -no la copia a mano- y
    prueba que `_validacion_itvc` efectivamente la encuentra.
    """
    import re
    fuente = (ROOT / "scripts" / "validacion_externa.py").read_text(encoding="utf-8")
    m = re.search(r'"(ITCIS vs ICC UTDT \(niveles\))":', fuente)
    assert m, "validacion_externa.py ya no declara la clave del ancla ICC en niveles"
    clave = m.group(1)

    meses = {f"2024-{mes:02d}": 100.0 + mes for mes in range(1, 13)}
    monkeypatch.setattr(publicar, "_cargar_validacion", lambda: {
        "serie_itvc": meses,
        "panel_validacion": {"itvc": {"factor": {
            "r_niveles": 0.2, "r_diferencias": 0.1, "n": 12,
            "pares": [[k, 100.0, 1.0] for k in meses],
        }}},
        "correlaciones": {clave: {"r": -0.258, "n": 32}},
    })

    bloque = {}
    publicar._validacion_itvc(bloque, {})

    conclusion = bloque["validacion"]["conclusion"]
    assert "−0,258" in conclusion, (
        "el ancla ICC (ADR-0314) no llegó al texto publicado del ITCIS: "
        f"conclusion={conclusion!r}"
    )


def test_un_crudo_de_vida_mas_viejo_no_reemplaza_el_snapshot_publicado(tmp_path):
    viejo = tmp_path / "vida_cotidiana_20260812_1035.json"
    viejo.write_text("{}", encoding="utf-8")
    assert publicar._elegir_crudo_vida(
        [str(viejo)], "vida_cotidiana_20260813_0352.json") is None


def test_el_crudo_de_vida_igual_o_mas_nuevo_si_se_publica(tmp_path):
    actual = tmp_path / "vida_cotidiana_20260813_0352.json"
    actual.write_text("{}", encoding="utf-8")
    assert publicar._elegir_crudo_vida(
        [str(actual)], "vida_cotidiana_20260813_0352.json") == actual


def test_el_crudo_de_vida_esta_en_el_git_add_del_cron():
    workflow = (ROOT.parents[1] / ".github" / "workflows" /
                "data-pipeline.yml").read_text(encoding="utf-8")
    assert "scripts/vida_cotidiana/data/vida_cotidiana_*.json" in workflow


def test_publicar_no_toca_el_arbol_cuando_se_le_redirige_la_salida(tmp_path):
    """El guardián de ADR-0178: si alguien saca el redirect, esto lo caza acá y
    no tres archivos de test más adelante como una falla incomprensible."""
    import hashlib

    vigilados = [DATA / "informe.json", DATA / "series.json",
                 ROOT / "data" / "historico" / "indicadores.json"]
    antes = {p: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in vigilados if p.exists()}
    assert antes, "no hay snapshot publicado contra el cual comparar"

    salida = tmp_path / "data"
    salida.mkdir()
    for p in vigilados:
        if p.exists():
            (salida / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")

    subprocess.run([sys.executable, "scripts/publicar.py"], cwd=ROOT, check=True,
                   env={**os.environ, "CIGOB_SALIDA_WEB": str(salida)})

    movidos = [p.name for p, h in antes.items()
               if hashlib.sha256(p.read_bytes()).hexdigest() != h]
    assert not movidos, (
        f"publicar.py escribió en el árbol pese al redirect: {movidos}. "
        f"Los tests que corran después van a leer esto en vez del snapshot "
        f"publicado (ADR-0178).")
    assert (salida / "informe.json").exists(), "tampoco escribió donde se le pidió"


def test_publicar_genera_snapshot(tmp_path):
    """Corre publicar.py de verdad, pero FUERA del árbol (ADR-0178).

    Hasta el 5-ago-2026 escribía sobre web/src/data/ y data/historico/, así que
    los tests posteriores —de este archivo y de otros— leían lo que este había
    dejado en vez del snapshot publicado. Con el snapshot desactualizado, el
    gate veía diez fallas G3 fantasma y test_macro_itcm_reconcilia y
    test_puntaje_unico_camino pasaban solos y fallaban en conjunto.

    El temporal se SIEMBRA con el snapshot y el histórico vigentes: publicar.py
    los lee para el carry-forward, y con el directorio vacío el test estaría
    ejercitando un camino (primera corrida, sin previo) que no es el real."""
    salida = tmp_path / "data"
    salida.mkdir()
    for origen, destino in ((DATA / "informe.json", "informe.json"),
                            (DATA / "series.json", "series.json"),
                            (ROOT / "data" / "historico" / "indicadores.json",
                             "indicadores.json")):
        if origen.exists():
            (salida / destino).write_text(origen.read_text(encoding="utf-8"),
                                          encoding="utf-8")

    entorno = {**os.environ, "CIGOB_SALIDA_WEB": str(salida)}
    subprocess.run([sys.executable, "scripts/publicar.py"], cwd=ROOT,
                   check=True, env=entorno)
    informe = json.loads((salida / "informe.json").read_text(encoding="utf-8"))
    series = json.loads((salida / "series.json").read_text(encoding="utf-8"))

    # 4 cinturones presentes (ADR-0205: espíritu de época salió del tablero)
    assert set(informe["cinturones"]) == {"macro", "politica", "vida_cotidiana",
                                          "gestion"}

    # vida_cotidiana enriquecido: al menos 10 indicadores (no los 3 legacy)
    vida = informe["cinturones"]["vida_cotidiana"]["indicadores"]
    assert len(vida) >= 10, f"vida cotidiana solo tiene {len(vida)} indicadores"
    # ADR-0339: el total de las tres carnes y la vacuna publican card cada uno;
    # aviar + porcina ya no es card.
    # ADR-0314: `icc_utdt` salió del índice y pasó a VIDA_OCULTOS —igual que
    # `indice_lider`—, así que ya no es card.
    assert "consumo_carne_vacuna" in vida and "consumo_carnes_total" in vida
    assert "consumo_carnes_otras" not in vida and "icc_utdt" not in vida

    # cada indicador tiene la forma mínima
    for cint in informe["cinturones"].values():
        for ind in cint["indicadores"].values():
            assert "unidad" in ind and "fecha_dato" in ind and "desactualizado" in ind

    # series: dict de listas {fecha, valor} ordenadas asc
    assert isinstance(series, dict) and "tcrm" in series
    fechas = [p["fecha"] for p in series["tcrm"]]
    assert fechas == sorted(fechas)


def test_espiritu_epoca_no_volvio_al_tablero():
    """El inverso del test que había acá hasta ADR-0205.

    Era `test_espiritu_epoca_presente_y_coherente` y verificaba que el 5º
    cinturón publicara sólo la intención migratoria (ADR-0049). El cinturón
    salió del tablero: era provisorio, tenía un solo indicador y aun así
    ponderaba el 20% del global, tirándolo sistemáticamente para abajo (era el
    más bajo de los cinco). Se conserva el chequeo dado vuelta porque el
    camino de vuelta es un merge de una rama vieja, no una decisión: si
    reaparece, que falle acá y no en la página."""
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    assert "espiritu_epoca" not in informe["cinturones"], (
        "volvió el cinturón de espíritu de época al snapshot publicado; "
        "si es a propósito, va con un ADR que supersede al 0205")
    for cint in informe["cinturones"].values():
        assert "indice_intencion_migratoria" not in cint["indicadores"], (
            "volvió indice_intencion_migratoria: se retiró con su cinturón "
            "(ADR-0205), no se mudó a otro")


def test_politica_itcp_reconcilia():
    """Política: la suma ponderada de los puntajes ITCP (peso_efectivo) reproduce
    el ITCP publicado, la tensión del cinturón es (100 − ITCP)/10 y los pesos de
    dimensión son los del ADR-0036 (política es, con esta corrida, el último de
    los 4 cinturones automatizados en pasar de promedio simple a paramétrica)."""
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    c = informe["cinturones"]["politica"]
    assert c.get("itcp"), "política sin bloque itcp"
    itcp_val = c["itcp"]["valor"]

    en_indice = {k: i for k, i in c["indicadores"].items() if i.get("en_indice")}
    contexto = {k: i for k, i in c["indicadores"].items() if i.get("en_indice") is False and i.get("estado") != "sin_universo"}
    # ADR-0048 (revisión editorial 2026-07-10) + ADR-0052 (2026-07-11): 11
    # indicadores puntúan (la cohesión es UNA card, el compuesto bicameral;
    # conflictividad_nacional reemplaza a movilizacion_cepa en conflicto
    # social).
    # rotacion_gabinete, protestas_caba, movilizacion_cepa y
    # comisiones_caidas (ADR-0064) quedan OCULTOS del snapshot
    # (POLITICA_OCULTOS, mismo criterio ADR-0022 que los monetarios de
    # macro): se siguen relevando y cacheando, pero el tablero solo muestra
    # lo que integra las dimensiones.
    # cohesion_bloque_senado ya no existe como card (fusionado).
    # ADR-0088 (2026-07-19): entra brecha_obra_publica en la dimensión nueva
    # sector_privado — el único actor del objetivo declarado que no tenía
    # ningún indicador propio.
    # 13 desde 2026-07-25 (ADR-0126: entra cobertura_judicial con la dimensión
    # nueva del Poder Judicial, el otro actor de veto que no se medía).
    # 14 desde 2026-07-27 (ADR-0150): entra apoyo_empresario y sector_privado
    # deja de tener un solo indicador — lo que ADR-0088 había dejado anotado
    # como pendiente al crear la dimensión.
    # 18 desde 2026-07-31 (ADR-0168): entran los cuatro que ADR-0166 desbloqueó
    # al fijar la orientación — produccion_legislativa al bloque legislativo y
    # judicializacion, velocidad_resolucion y paralisis_denuncias al judicial,
    # que deja de colgar de un solo dato.
    # 19 desde ADR-0232: entra la intensidad laboral oficial en conflicto social.
    # 19 → 17: salieron `apoyo_empresario` (ADR-0246) y `judicializacion` (ADR-0255)
    # 17 → 18: vuelve `apoyo_empresario` con el corpus cerrado (ADR-0310)
    # 18 → 17 (ADR-0330): sale `bloqueo_sostenido` — un indicador que enmudece
    # en el extremo del fenómeno que mide (cero desafíos en la ventana) no es
    # una card; su contenido pasa a la explicación de `desafios_legislativos`.
    # 17 → 16 (ADR-0344): sale `votometro_ventaja_lla` con su dimensión.
    # 16 → 15 (ADR-0372): sale `brecha_obra_publica` de sector privado.
    # 15 → 16 (ADR-0380): entra `apoyo_comercio` a sector privado.
    # 16 → 15 (tanda 27-oct): −2 Poder judicial (ADR-0374), +1 votos_sobre_bancas
    # (ADR-0376); vetos/decretos (ADR-0377) y transferencias (ADR-0378) son 1 a 1.
    # 15 → 16 (ADR-0384): entra `apoyo_campo` a sector privado (tercer sector).
    # 16 → 17 (ADR-0391): entra `apoyo_construccion` a sector privado (cuarto sector).
    # 17 → 16 (ADR-0422): sale `produccion_legislativa`; la cobertura de cargos
    # sólo cambia de dimensión.
    # 16 → 14 desde el 12-nov-2026 (ADR-0426): salen ratio_dnu y transferencias_no_automaticas.
    assert len(c["indicadores"]) == 14
    assert "bloqueo_sostenido" not in c["indicadores"]
    assert "votometro_ventaja_lla" not in c["indicadores"]
    assert "produccion_legislativa" not in c["indicadores"]
    assert len(en_indice) == 14
    assert "apoyo_comercio" in en_indice and "apoyo_campo" in en_indice
    assert "apoyo_construccion" in en_indice
    assert "produccion_legislativa" not in en_indice, "suspendida (ADR-0422)"
    # ADR-0374: la tasa de la Corte y las comisiones del Consejo salen.
    assert "velocidad_resolucion" not in en_indice and "paralisis_denuncias" not in en_indice
    # ADR-0255: `judicializacion` sale del índice — el corpus de SAIJ no
    # identifica causas contra el Ejecutivo. ADR-0246 sacó `apoyo_empresario`
    # y ADR-0310 lo repuso con el corpus cerrado.
    assert "judicializacion" not in en_indice
    assert "apoyo_empresario" in en_indice
    assert "brecha_obra_publica" not in en_indice
    # ADR-0089: derrotas sale del índice, entra desafíos en su lugar.
    # ADR-0377: desafíos y quórum salen; entran vetos insistidos y decretos derogados.
    assert "desafios_legislativos" not in en_indice and "veto_quorum" not in en_indice
    assert "derrotas_legislativas" not in en_indice
    # ADR-0426: decretos por ley y transferencias no automáticas, suspendidos.
    assert "ratio_dnu" not in en_indice and "transferencias_no_automaticas" not in en_indice
    faltantes = {"eficacia_legislativa", "insistencias_vetos",
                 "alineamiento_senadores_prov",
                 "adhesion_reformas_provincial", "cohesion_bloque", "conflictividad_nacional",
                 "jornadas_individuales_no_trabajadas_12m", "votos_sobre_bancas",
                 "rechazos_decretos", "apoyo_comercio"} - set(en_indice)
    assert not faltantes, f"faltan indicadores que no deberían faltar: {faltantes}"
    assert contexto == {}, f"política no debería publicar contexto: {set(contexto)}"
    for oculto in ("rotacion_gabinete", "protestas_caba", "movilizacion_cepa",
                   "comisiones_caidas", "cohesion_bloque_senado", "derrotas_legislativas"):
        assert oculto not in c["indicadores"], f"{oculto} debería estar oculto del snapshot"
    # El compuesto expone su composición por cámara (patrón Fondo de Cese)
    assert set(c["indicadores"]["cohesion_bloque"].get("componentes", {})) >= {"diputados"}

    ponderado = sum(i["puntaje_itcp"] * i["peso_efectivo"] for i in en_indice.values())
    assert abs(ponderado - itcp_val) <= 0.15, f"ponderado {ponderado} != ITCP {itcp_val}"
    assert abs(c["score"] - round((100 - itcp_val) / 10, 1)) <= 0.05

    # Pesos de dimensión: 30/25/20/15/10 desde ADR-0036, reponderados a
    # 25/22/18/12/8 + 15 el 2026-07-19 (ADR-0088) al incorporarse el sector
    # privado, y a 21/19/15/10/7 + 13 + 15 el 2026-07-25 (ADR-0126) al
    # incorporarse el Poder Judicial. En los dos casos las dimensiones previas
    # cedieron PROPORCIONALMENTE, de modo que su orden relativo se conserva.
    pesos = {k: d["peso"] for k, d in c["itcp"]["dimensiones"].items()}
    # ADR-0344: sale imagen_voto (0,07) y las seis restantes la absorben en
    # proporción (÷0,93); el orden relativo no cambia.
    # ADR-0422: se disuelve poder_judicial y su 0,1613 pasa a poder legislativo.
    assert pesos == {"poder_legislativo": 0.3871, "alianzas_territoriales": 0.2043,
                     "cohesion_interna": 0.1613, "conflicto_social": 0.1075,
                     "sector_privado": 0.1398}
    assert abs(sum(pesos.values()) - 1.0) < 1e-9

    for k, i in en_indice.items():
        assert i.get("aporte_score") is not None, f"{k} integra el índice sin aporte_score"
        assert abs(i["aporte_score"] - round((100 - i["puntaje_itcp"]) / 10, 1)) <= 0.05


def test_macro_itcm_reconcilia():
    """Macro: la suma ponderada de los puntajes ITCM (peso_efectivo) reproduce
    el ITCM publicado, la tensión del cinturón es (100 − ITCM)/10 y los
    indicadores de contexto no aportan al score."""
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    c = informe["cinturones"]["macro"]
    assert c.get("itcm"), "macro sin bloque itcm"
    itcm_val = c["itcm"]["valor"]

    en_indice = {k: i for k, i in c["indicadores"].items() if i.get("en_indice")}
    contexto = {k: i for k, i in c["indicadores"].items() if i.get("en_indice") is False}
    # 17 desde 2026-07-25 (ADR-0124: entra emae_difusion a la dimensión
    # actividad). **15 desde 2026-08-25**: salen `idm` (ADR-0261, ninguna de las
    # seis referencias externas pudo firmar la dirección de su banda) e `icip`
    # (ADR-0262, su compuesto suma con el mismo signo dos insumos que
    # necesitarían signos opuestos). **16 desde 2026-09-16** (ADR-0329): entra
    # `actividad_tributaria` (IVA-DGI + cheque como proxy de actividad).
    # **15 desde 2026-10-26** (ADR-0368): vuelve a salir, repetía al EMAE.
    # **16 desde 2026-10-27** (ADR-0375): el compuesto de competitividad pasa a
    # dos tarjetas, tipo de cambio real y términos del intercambio.
    # **17 desde 2026-11-03** (ADR-0421): vuelve `actividad_tributaria`, ahora
    # en cuentas fiscales.
    # **19 desde 2026-11-13** (ADR-0428): las reservas pasan a tres tarjetas
    # (entran `reservas_brutas` y `meta_reservas_fmi`).
    assert len(en_indice) == 19, f"esperaba 19 indicadores en el índice, hay {len(en_indice)}"
    # ADR-0022: los monetarios nominales quedan OCULTOS del snapshot (siguen en
    # pipeline como insumos de IdC/TCRM); su señal entra vía credito_privado.
    assert contexto == {}, f"macro no debería publicar contexto: {set(contexto)}"
    # ADR-0266: la lista se DERIVA de `itcm.INDICADORES_CONTEXTO`, así que basta
    # con anotar ahí una baja para que deje de publicarse. Se enumera igual
    # porque este test cuida el resultado, no el mecanismo.
    for oculto in ("badlar", "prestamos_privados", "base_monetaria",
                   "tc_mayorista", "idm", "icip"):
        assert oculto not in c["indicadores"], f"{oculto} debería estar oculto"
    assert "credito_privado" in en_indice
    desequilibrio = en_indice["desequilibrio_monetario"]
    assert desequilibrio["peso_efectivo"] == 0.052   # 20% de una dimensión de 26% (ADR-0193)
    assert desequilibrio["aporte_input_txt"] == publicar._macro_input_txt(
        "desequilibrio_monetario", desequilibrio
    )
    series = json.loads((DATA / "series.json").read_text(encoding="utf-8"))
    for sustituido in ("dolarizacion_depositos", "presion_dolarizacion"):
        assert sustituido not in series
    serie_desequilibrio = series["desequilibrio_monetario"]
    # Arranca en la apertura del cepo y no en dic-2023 como el resto: antes de
    # eso el componente de fuga no tiene lectura interpretable (ADR-0192).
    assert serie_desequilibrio[0]["fecha"][:7] == "2025-04"
    assert serie_desequilibrio[-1]["valor"] == desequilibrio["valor"]

    # ADR-0375/0387: el tipo de cambio real y los términos del intercambio no se
    # promedian, se cruzan: el grupo entra con el puntaje de la matriz y con el
    # peso que suman sus dos tarjetas, no con el de cada una.
    grupos = [g for d in itcm.DIMENSIONES_ITCM.values() for g in d.get("grupos", ())]
    en_grupo = {k for g in grupos for k in g["indicadores"]}
    ponderado = sum(i["puntaje_itcm"] * i["peso_efectivo"] for k, i in en_indice.items()
                    if k not in en_grupo)
    for g in grupos:
        ids = g["indicadores"]
        if all(k in en_indice for k in ids):
            ponderado += (g["combinar"]({k: en_indice[k]["puntaje_itcm"] for k in ids})
                          * sum(en_indice[k]["peso_efectivo"] for k in ids))
    assert abs(ponderado - itcm_val) <= 0.15, f"ponderado {ponderado} != ITCM {itcm_val}"
    assert abs(c["score"] - round((100 - itcm_val) / 10, 1)) <= 0.05

    for k, i in contexto.items():
        assert i.get("aporte_score") is None, f"{k} es contexto pero tiene aporte_score"
    for k, i in en_indice.items():
        assert i.get("aporte_score") is not None, f"{k} integra el índice sin aporte_score"
        assert abs(i["aporte_score"] - round((100 - i["puntaje_itcm"]) / 10, 1)) <= 0.05


def test_validacion_itcm_declara_cobertura_vigente():
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    itcm_bloque = informe["cinturones"]["macro"]["itcm"]
    sub = itcm_bloque["validacion"]["sub"]
    # El recuento se DERIVA de la composición vigente: escrito a mano quedaba
    # viejo con cada indicador nuevo (pasó al entrar costo_financiamiento_tesoro,
    # cuando el texto seguía diciendo "once de sus trece").
    total = sum(len(d["indicadores"]) for d in itcm_bloque["dimensiones"].values())
    validacion = json.loads((DATA.parents[2] / "output" / "validacion_externa.json").read_text(encoding="utf-8"))
    activos = {k for d in itcm_bloque["dimensiones"].values() for k in d["indicadores"]}
    observados = set(validacion["componentes_historia_itcm"])
    assert "iai" in observados
    usados = len(activos & observados)
    assert f"{usados} de sus {total} componentes" in sub, sub
    assert "sin el capítulo inversión" not in sub
    assert "ICIP" not in sub
    assert "la cobertura varía entre meses" in sub


def test_gestion_itcg_reconcilia():
    """Gestión: la suma ponderada de los puntajes ITCG (peso_efectivo) reproduce
    el ITCG publicado, la tensión del cinturón es (100 − ITCG)/10 y los
    indicadores de contexto no aportan al score. ADR-0023: litigiosidad SRT
    puntúa (resultado de la reforma laboral, 30% de la dimensión)."""
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    c = informe["cinturones"]["gestion"]
    assert c.get("itcg"), "gestión sin bloque itcg"
    itcg_val = c["itcg"]["valor"]

    en_indice = {k: i for k, i in c["indicadores"].items() if i.get("en_indice")}
    contexto = {k: i for k, i in c["indicadores"].items() if i.get("en_indice") is False}
    # ADR-0189: todo lo que gestión publica, puntúa. Son 14 — los 13 que ya
    # puntuaban más `asistencia_directa`, que vuelve al cálculo: el ITCG mide
    # avance de propuestas y un índice de avance no puede descartar las
    # cumplidas. `masa_salarial` sigue sin puntuar (duda metodológica sin
    # saldar, ADR-0186) y por eso ahora tampoco se publica.
    # 14 → 13: salió `reestructuracion_organismos` (ADR-0247)
    # 13 → 14: entra `juicios_trabajo_capital` (ADR-0365)
    # 14 → 13: sale `litigiosidad_laboral` (ADR-0369)
    # 13 → 14: vuelve `litigiosidad_laboral` (ADR-0379)
    # 14 → 14: `litigiosidad_laboral` sale y entra `siniestralidad_laboral` (ADR-0385)
    assert len(en_indice) == 14, f"esperaba 14 indicadores en el índice, hay {len(en_indice)}"
    assert contexto == {}, ("gestión no publica indicadores que no puntúen: "
                            f"{sorted(contexto)}")
    assert len(c["indicadores"]) == 14, "el snapshot no debe traer cards sin puntaje"
    assert "asistencia_directa" in en_indice, "la promesa cumplida puntúa (ADR-0189)"
    assert "juicios_trabajo_capital" in en_indice and "siniestralidad_laboral" in en_indice
    assert "litigiosidad_laboral" not in c["indicadores"], "suspendida: no es card (ADR-0385)"
    # Los cuatro que no puntúan quedan OCULTOS del snapshot (GESTION_OCULTOS):
    # los 2 de contexto por ADR-0051, y la promesa cumplida y el suspendido por
    # ADR-0189. Nada de esto deja de medirse — colector, stores y series siguen
    # corriendo como seguimiento interno, y las razones de no puntuar siguen
    # documentadas en itcg.INDICADORES_{CONTEXTO,CUMPLIDOS,SUSPENDIDOS}.
    for oculto in ("alertas_manifestacion", "protestas_caba", "masa_salarial", "litigiosidad_laboral"):
        assert oculto not in c["indicadores"], f"{oculto} debería estar oculto del snapshot"

    ponderado = sum(i["puntaje_itcg"] * i["peso_efectivo"] for i in en_indice.values())
    assert abs(ponderado - itcg_val) <= 0.15, f"ponderado {ponderado} != ITCG {itcg_val}"
    assert abs(c["score"] - round((100 - itcg_val) / 10, 1)) <= 0.05

    # Los pesos de dimensión del doc 260702 llegan publicados: 35/25/15/15/10.
    pesos = {k: d["peso"] for k, d in c["itcg"]["dimensiones"].items()}
    assert pesos == {"reformas_economicas": 0.35, "reforma_estado": 0.25,
                     "reforma_laboral": 0.15, "privatizaciones_inversion": 0.15,
                     "social_orden": 0.10}

    for k, i in contexto.items():
        assert i.get("aporte_score") is None, f"{k} es contexto pero tiene aporte_score"
    for k, i in en_indice.items():
        assert i.get("aporte_score") is not None, f"{k} integra el índice sin aporte_score"
        assert abs(i["aporte_score"] - round((100 - i["puntaje_itcg"]) / 10, 1)) <= 0.05


def test_pesos_por_fase_del_mandato():
    """Marco Conceptual: en los primeros años del mandato, gestión pesa más
    que en la fase de consolidación. Ambos sets suman 1.

    Eran cinco cinturones y la afirmación cubría también a espíritu de época,
    que salió del tablero con ADR-0205. Los pesos de consolidación se
    renormalizaron conservando la relación entre los cuatro que quedan, así que
    la desigualdad de gestión sigue siendo la misma afirmación del marco."""
    from datetime import date
    from config import (pesos_cinturones, fase_mandato, PESOS_FASE_TEMPRANA,
                        PESOS_FASE_CONSOLIDACION, PESOS_CINTURONES)
    assert abs(sum(PESOS_FASE_TEMPRANA.values()) - 1.0) < 1e-9
    assert abs(sum(PESOS_FASE_CONSOLIDACION.values()) - 1.0) < 1e-9
    assert fase_mandato(date(2024, 6, 1)) == "temprana"
    assert fase_mandato(date(2027, 12, 9)) == "temprana"     # < 4 años
    assert fase_mandato(date(2027, 12, 11)) == "consolidacion"
    assert pesos_cinturones(date(2024, 6, 1)) is PESOS_FASE_TEMPRANA
    assert pesos_cinturones(date(2028, 1, 1)) is PESOS_FASE_CONSOLIDACION
    # gestión pesa más en la fase temprana que en la de consolidación
    for k in ("gestion",):
        assert PESOS_FASE_TEMPRANA[k] > PESOS_FASE_CONSOLIDACION[k]
    assert set(PESOS_CINTURONES) == {"macro", "politica", "vida_cotidiana",
                                     "gestion"}, (
        "el tablero es de CUATRO cinturones desde ADR-0205; si vuelve a haber "
        "cinco, tiene que ser con un ADR y no por un merge")


def test_score_global_reconcilia_con_pesos():
    """El score global debe ser el promedio ponderado de los 4 cinturones."""
    from config import PESOS_CINTURONES
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    num = sum(c["score"] * PESOS_CINTURONES.get(k, 0.0)
              for k, c in informe["cinturones"].items())
    den = sum(PESOS_CINTURONES.get(k, 0.0) for k in informe["cinturones"])
    esperado = round(num / den, 1)
    assert abs(esperado - informe["score_global"]) <= 0.1, \
        f"global {informe['score_global']} != ponderado {esperado}"


def test_vida_itvc_reconcilia():
    """Vida: la suma ponderada de los índices base-100 (peso_efectivo)
    reproduce el ITVC publicado y la tensión del cinturón es
    5 − (ITVC−100)×0,2. Desde el ADR-0034 todos los indicadores puntúan
    (sentimiento digital dejó de ser contexto); desde el ADR-0067 son 14
    (la mora salió del compuesto de endeudamiento como indicador propio)."""
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    c = informe["cinturones"]["vida_cotidiana"]
    assert c.get("itvc"), "vida sin bloque itvc"
    itvc_val = c["itvc"]["valor"]

    en_indice = {k: i for k, i in c["indicadores"].items() if i.get("en_indice")}
    # 16: ADR-0111 sumó alquiler_real a precios y ADR-0112 indice_lider a
    # empleo. El conteo exacto es deliberado: es el guard que en su momento
    # detectó a sentimiento_digital desapareciendo del snapshot sin que nada
    # más fallara.
    # 17 desde 2026-07-25 (ADR-0130: entra empleo_registrado, el único
    # componente de la dimensión de empleo que mide empleo).
    # 18 desde 2026-07-30 (ADR-0153: entra pobreza_nowcast a la dimensión de
    # ingresos; era una card visible que no puntuaba, patrón dado de baja).
    # 16 el mismo día (ADR-0154: salen endeudamiento_familiar e indice_lider).
    # 17 desde 2026-08-21 (ADR-0219: entra trabajo_independiente, la
    # contracara del cierre de PyMEs).
    # 18 el mismo día (ADR-0223: entra patentamiento_autos, el espejo de las
    # motos — con motos solas, subir el patentamiento siempre se leía como
    # mejora, y la moto es el sustituto barato del auto).
    # 17 desde 2026-08-21 (ADR-0224: los dos vehículos se funden en
    # motorizacion_total. El espejo de ADR-0223 duró un día como componente
    # propio: la pregunta que planteaba —¿compran más o bajan de categoría?— se
    # contesta con la SUMA, no con las dos series compitiendo por el signo).
    # 18 el mismo día (ADR-0225: entra consumo_supermercados, que era el ancla
    # de validación externa del cinturón. Mide condiciones materiales del
    # hogar, así que integra el índice en vez de juzgarlo — y es el único
    # componente que mide volumen efectivamente comprado).
    # 19 desde ADR-0231: entra carga del servicio de deuda en vulnerabilidad.
    # 19 → 18: salió `sentimiento_digital` (ADR-0248)
    # 18 → 17: salió `icc_utdt`, que pasó a ancla externa (ADR-0314)
    # 17 → 18: `consumo_carnes_total` se parte en `consumo_carne_vacuna` +
    # `consumo_carnes_otras`, que puntúan cada uno por su cuenta (ADR-0322;
    # desde ADR-0339 son el total y la vacuna — la cuenta no cambia)
    # 18 → 21: entran `tasa_homicidios` + `tasa_robos` (ADR-0327, dimensión de
    # seguridad) y `ratio_motos_autos` (ADR-0328, dimensión de ingresos).
    # 21 → 22: entra `icg_utdt` en la dimensión de percepción (ADR-0345).
    # 22 → 18 (ADR-0383): Empleo; salen cinco y entra la ocupación de la EPH.
    # 18 → 19 (ADR-0386): entra `alquiler_udesa_real` a precios. Este test lee
    # el snapshot versionado: queda rojo hasta la próxima corrida que lo
    # regenere (no hay nada que arreglar en el código).
    # 19 → 21 (ADR-0448): entran `consumo_naftas` y `consumo_electricidad` a
    # consumo, desde el informe de diciembre de 2026.
    assert len(en_indice) == 21, f"esperaba 21 componentes en el índice, hay {len(en_indice)}"

    ponderado = sum(i["indice_itvc"] * i["peso_efectivo"] for i in en_indice.values())
    assert abs(ponderado - itvc_val) <= 0.2, f"ponderado {ponderado} != ITVC {itvc_val}"
    esperado = round(min(10.0, max(0.0, 5.0 - (itvc_val - 100.0) * 0.2)), 1)
    assert abs(c["score"] - esperado) <= 0.05

    # Los pesos de dimensión llegan publicados. Ya no son los 35/25/10/15/15 del
    # doc 260702: ADR-0115 partió la dimensión de confianza en percepción y
    # ADR-0214: ingresos 0,3725→0,2806 y empleo 0,15→0,2419 al mudarse
    # `informalidad`, que se lleva su peso EFECTIVO (9,19%) intacto. El ITCIS
    # no se movió: los nominales cambian, lo que cada componente aporta no.
    # seguridad y mudó consumo a ingresos, repartiendo los pesos nominales de
    # modo que el peso EFECTIVO de cada indicador quedara idéntico.
    # ADR-0314: `percepcion` ya no se publica — se quedó sin ningún componente
    # activo (salió `icc_utdt`; `sentimiento_digital` sigue suspendido desde
    # ADR-0248) y el motor la salta entera, igual que cualquier dimensión sin
    # datos. Su 8,25% nominal sigue declarado en `itvc.DIMENSIONES_ITVC` —no
    # se reparte a mano— así que la suma de los `peso` NOMINALES publicados
    # queda en 0,9175 y no en 1,0: es `peso_efectivo` el que renormaliza y
    # sigue sumando uno (se verifica más abajo).
    # ADR-0345: `percepcion` vuelve a publicarse con `icg_utdt`, así que los
    # nominales publicados vuelven a sumar 1,0.
    pesos = {k: d["peso"] for k, d in c["itvc"]["dimensiones"].items()}
    # ADR-0373: «Ingresos y consumo» (0,2806) se parte en ingresos + consumo.
    assert pesos == {"ingresos": 0.2016, "consumo": 0.0790, "precios": 0.25,
                     "vulnerabilidad": 0.10, "empleo": 0.2419, "percepcion": 0.0825,
                     "seguridad": 0.045}
    assert abs(sum(pesos.values()) - 1.0) < 1e-9
    pesos_efectivos = {k: d["peso_efectivo"] for k, d in c["itvc"]["dimensiones"].items()}
    assert abs(sum(pesos_efectivos.values()) - 1.0) < 1e-3

    for k, i in en_indice.items():
        assert i.get("aporte_score") is not None, f"{k} integra el índice sin aporte_score"

    # El valor, el índice y el aporte cambian cada mes que el IIEP publica: se
    # verifica que card y serie digan lo mismo, no un mes congelado (el 14,5 de
    # agosto rompió la suite el 23-sep-2026, cuando salió septiembre).
    servicios = c["indicadores"]["peso_tarifas"]
    assert servicios["unidad"] == "% del salario registrado promedio"
    assert servicios["en_indice"] is True
    assert isinstance(servicios["indice_itvc"], (int, float))
    # 0,1125 → 0,1226 con ADR-0314 (`precios` absorbía el hueco de
    # `percepcion`) → 0,1125 de nuevo con ADR-0345, que la vuelve a llenar.
    assert servicios["peso_efectivo"] == 0.1125
    assert servicios["aporte_score"] is not None
    assert isinstance(servicios["transporte_pct_canasta"], (int, float))
    assert "agua+energía" in servicios["aporte_formula"] and "transporte" in servicios["aporte_formula"]
    assert "4T-2023" not in servicios["aporte_formula"]
    assert "Instituto Interdisciplinario de Economía Política (IIEP)" in servicios["fuente"]
    serie_servicios = json.loads((DATA / "series.json").read_text(encoding="utf-8"))["peso_tarifas"]
    assert len(serie_servicios) >= 9
    assert serie_servicios[0] == {"fecha": "2025-12-01", "valor": 11.1}
    assert serie_servicios[-1] == {"fecha": servicios["fecha_dato"][:10], "valor": servicios["valor"]}


def _card_tarifas(**extra):
    card = {"valor": 14.5, "transporte_pct_canasta": 43.0, "fecha_dato": "2026-08-01"}
    card.update(extra)
    return {"indicadores": {"peso_tarifas": card}}


def test_tarifas_no_mezcla_card_y_score_de_meses_distintos():
    """Un mes distinto tira el componente del índice; no lo publica mal."""
    cinturon = _card_tarifas()
    series = {"itvc_tarifas": [{"fecha": "2026-07-01", "valor": 115.0}]}
    degradada = publicar._series_tarifas_alineadas_con_card(cinturon, series)
    assert "itvc_tarifas" not in degradada
    assert "card 2026-08" in cinturon["indicadores"]["peso_tarifas"]["desalineacion_serie"]


def test_una_desalineacion_de_tarifas_no_mata_la_publicacion():
    """Era un `raise` y `aplicar_scoring` no lo envuelve, así que un mes de
    desfasaje —alcanzable con un timeout de `descargar_series`— dejaba la
    corrida nocturna sin escribir nada. Degradar es publicable; abortar no."""
    cinturon = _card_tarifas()
    publicar._series_tarifas_alineadas_con_card(cinturon, {"itvc_tarifas": []})
    assert cinturon["indicadores"]["peso_tarifas"]["desalineacion_serie"]


def test_tarifas_recalcula_el_score_desde_los_datos_visibles():
    cinturon = _card_tarifas()
    correcto = {"itvc_tarifas": [{"fecha": "2026-08-01", "valor": 112.6}]}
    assert publicar._series_tarifas_alineadas_con_card(cinturon, correcto) == correcto
    assert "desalineacion_serie" not in cinturon["indicadores"]["peso_tarifas"]

    cinturon = _card_tarifas()
    mutado = {"itvc_tarifas": [{"fecha": "2026-08-01", "valor": 115.0}]}
    degradada = publicar._series_tarifas_alineadas_con_card(cinturon, mutado)
    assert "itvc_tarifas" not in degradada
    assert "115.0 fuera del rango" in cinturon["indicadores"]["peso_tarifas"]["desalineacion_serie"]


def test_el_redondeo_de_la_card_no_cuenta_como_desalineacion():
    """`build_vida` guarda la carga con `round(valor, 1)` y la serie se arma sin
    redondear. Con transporte al 43% de la canasta, esos 0,05 de carga valen
    0,215 puntos de índice: contra la tolerancia fija de 0,05 que había antes,
    el guard se disparaba por redondeo y mataba la publicación.

    Este test FALLA con la comparación vieja (`abs(pub − esperado) > 0.05`):
    112,5 y 112,8 salen de cargas —14,54 y 14,46— que redondean a la card 14,5.
    """
    for indice_serie in (112.5, 112.8):
        cinturon = _card_tarifas()
        series = {"itvc_tarifas": [{"fecha": "2026-08-01", "valor": indice_serie}]}
        alineadas = publicar._series_tarifas_alineadas_con_card(cinturon, series)
        assert alineadas["itvc_tarifas"] == series["itvc_tarifas"], indice_serie
        assert "desalineacion_serie" not in cinturon["indicadores"]["peso_tarifas"]


def test_una_card_sin_desglose_publica_en_vez_de_reventar():
    """`_carry_forward` restaura sólo los campos que el snapshot previo tenía,
    así que un previo anterior al desglose devuelve el titular sin
    `transporte_pct_canasta`. Recalcular ahí hacía `float(None)` → TypeError,
    y encima sobre los datos exactos para los que existe el texto de fórmula
    sin desglose, que quedaba inalcanzable. El mes se coteja igual."""
    cinturon = _card_tarifas(transporte_pct_canasta=None)
    series = {"itvc_tarifas": [{"fecha": "2026-08-01", "valor": 112.6}]}
    alineadas = publicar._series_tarifas_alineadas_con_card(cinturon, series)
    assert alineadas["itvc_tarifas"] == series["itvc_tarifas"]
    assert "desalineacion_serie" not in cinturon["indicadores"]["peso_tarifas"]

    # Sin desglose el mes sigue mandando: si no coincide, se cae igual.
    cinturon = _card_tarifas(transporte_pct_canasta=None)
    publicar._series_tarifas_alineadas_con_card(
        cinturon, {"itvc_tarifas": [{"fecha": "2026-07-01", "valor": 112.6}]})
    assert cinturon["indicadores"]["peso_tarifas"]["desalineacion_serie"]


def test_el_rango_de_tarifas_no_es_tan_ancho_que_no_guarde_nada():
    """La contracara: ensanchar la tolerancia no puede volver inerte al guard.
    La banda que admite la card mide 0,5 puntos —±0,215 de propagar el
    redondeo de la carga, más el decimal con que redondea el propio índice—,
    así que un índice a un punto de distancia sigue siendo desalineación."""
    piso, techo = publicar._rango_indice_compatible_con_card(14.5, 43.0)
    assert (piso, techo) == (112.4, 112.9)
    cinturon = _card_tarifas()
    series = {"itvc_tarifas": [{"fecha": "2026-08-01", "valor": 113.6}]}
    publicar._series_tarifas_alineadas_con_card(cinturon, series)
    assert cinturon["indicadores"]["peso_tarifas"]["desalineacion_serie"]


def test_robustez_publicada_encierra_el_valor():
    """ADR-0019: los tres índices publican su rango de robustez p05-p95
    (Monte Carlo con semilla fija) y el valor puntual cae dentro del rango."""
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    for ck, clave in (("macro", "itcm"), ("gestion", "itcg"), ("vida_cotidiana", "itvc")):
        bloque = informe["cinturones"][ck].get(clave)
        assert bloque and bloque.get("robustez"), f"{clave}: sin bloque de robustez"
        r = bloque["robustez"]
        assert r["p05"] <= bloque["valor"] <= r["p95"], \
            f"{clave}: valor {bloque['valor']} fuera del rango [{r['p05']}, {r['p95']}]"
        t_lo, t_hi = r["tension_rango"]
        assert t_lo <= t_hi and 0 <= t_lo and t_hi <= 10


def test_dimensiones_criticas_marcadas():
    """ADR-0020: toda dimensión publicada trae el flag 'critica' según la
    regla, y las dos críticas vigentes conocidas quedan señaladas. Desde el
    15-nov-2026 crítica = rojo de la escala de cuatro tramos (ADR-0427): < 25 en
    índices por bandas · < 87,5 en base-100. Los umbrales se leen de publicar.py:
    escritos acá a mano (30 y 85) frenaron la corrida del 21 al 24-nov-2026
    cuando vulnerabilidad subió a 85,6."""
    assert publicar.UMBRAL_CRITICO_BANDAS == 25 and publicar.UMBRAL_CRITICO_BASE100 == 87.5
    bandas, base100 = publicar.UMBRAL_CRITICO_BANDAS, publicar.UMBRAL_CRITICO_BASE100
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    for ck, clave, umbral in (("macro", "itcm", bandas), ("gestion", "itcg", bandas),
                              ("vida_cotidiana", "itvc", base100)):
        for dk, d in informe["cinturones"][ck][clave]["dimensiones"].items():
            assert "critica" in d, f"{clave}.{dk}: sin flag critica"
            assert d["critica"] == (d["puntaje"] < umbral), \
                f"{clave}.{dk}: critica={d['critica']} con puntaje {d['puntaje']} (umbral {umbral})"
    # reforma_laboral salió de "crítica" el 2026-07-20 (ADR-0098) y volvió a
    # subir el 2026-07-26 (ADR-0142), en los dos casos SIN QUE CAMBIARA LA
    # REALIDAD: primero el FAL pasó a medirse en tres etapas (10 → 30,8) y
    # después a medir sus dos actos fundamentales (30,8 → 100), con lo que la
    # dimensión fue de ~39 a 79,7. El umbral de 30 no se movió en ninguno de
    # los dos casos —mismo criterio que ADR-0045 con las anclas—: lo que se
    # movió fue el indicador, por decisión editorial y declarada.
    laboral = informe["cinturones"]["gestion"]["itcg"]["dimensiones"]["reforma_laboral"]
    assert not laboral["critica"], "reforma_laboral no debería estar marcada crítica con la escala nueva"
    assert informe["cinturones"]["vida_cotidiana"]["itvc"]["dimensiones"]["vulnerabilidad"]["critica"]


def test_mora_y_carga_sostienen_la_vulnerabilidad():
    """Vulnerabilidad (D3 del ITVC) después de ADR-0231.

    ADR-0067 había separado la mora del compuesto I_EC y las dejó 50/50 con el
    endeudamiento, declarando el reparto como provisorio. ADR-0154 saca el
    endeudamiento —redundante (+0,943 con la brecha salarial), clavado en el
    techo de winsorización y de signo equívoco—. ADR-0231 incorpora la carga
    CDF/MS como señal previa al incumplimiento, con 30%.

    Este test cuida las dos mitades: que el endeudamiento NO se publique como
    card (patrón de ocultos, no card de contexto) y que la mora siga siendo la
    card cuyo titular ES el último punto de su serie.
    """
    informe = json.loads((DATA / "informe.json").read_text(encoding="utf-8"))
    series = json.loads((DATA / "series.json").read_text(encoding="utf-8"))
    vida = informe["cinturones"]["vida_cotidiana"]["indicadores"]

    assert "endeudamiento_familiar" not in vida, (
        "endeudamiento salió del ITVC: va a los ocultos del snapshot, no se "
        "publica como card sin puntuar"
    )
    assert "indice_lider" not in vida, "el índice líder también salió (ADR-0154)"
    # la serie sigue viva: es seguimiento interno, y la del líder además es
    # insumo del validador externo del ITCM
    assert series.get("itvc_endeudamiento"), "la serie de endeudamiento no debe borrarse"
    assert series.get("indice_lider"), "la serie del líder es insumo de validacion_externa"

    mora = vida.get("mora_familias")
    assert mora, "falta la card de mora_familias"
    serie_mora = series.get("mora_familias") or []
    assert serie_mora, "falta la serie mora_familias"
    assert mora["valor"] == serie_mora[-1]["valor"]   # titular = último punto
    assert mora.get("en_indice"), "la mora debe puntuar en el ITVC"
    assert mora.get("indice_itvc") is not None

    carga = vida.get("carga_servicio_deuda_hogares")
    assert carga, "falta la card de carga_servicio_deuda_hogares"
    serie_carga = series.get("carga_servicio_deuda_hogares") or []
    assert serie_carga, "falta la serie carga_servicio_deuda_hogares"
    assert carga["valor"] == serie_carga[-1]["valor"]
    assert carga.get("en_indice")
    assert carga.get("indice_itvc") is not None

    dim = informe["cinturones"]["vida_cotidiana"]["itvc"]["dimensiones"]["vulnerabilidad"]
    assert set(dim["indicadores"]) == {
        "mora_familias", "carga_servicio_deuda_hogares"}
    assert dim["indicadores"]["mora_familias"]["peso"] == 0.70
    assert dim["indicadores"]["carga_servicio_deuda_hogares"]["peso"] == 0.30

def test_la_card_de_consistencia_se_publica_aunque_no_haya_pares_altos(monkeypatch, tmp_path):
    """Bug de la auditoría de código: _redundancia_itcm hacía return si
    pares_altos estaba vacío, así que la sección desaparecía justo cuando tenía
    la mejor noticia para dar — 'ningún par se mueve al unísono' es un
    resultado positivo, no la ausencia de resultado."""
    import json as _json
    import publicar as _pub

    archivo = tmp_path / "validacion_externa.json"
    archivo.write_text(_json.dumps({"redundancia_itcm": {
        "umbral": 0.7, "n_indicadores": 14, "n_pares": 91,
        "r_abs_medio": 0.21, "share_altos": 0.0, "share_bajos": 0.62,
        "matriz": {}, "pares_altos": [], "pares_cruzados": 0,
    }}), encoding="utf-8")
    monkeypatch.setattr(_pub, "VALIDACION_EXTERNA_PATH", archivo)

    bloque = {}
    _pub._redundancia_itcm(bloque)

    assert "redundancia" in bloque, "la card no se publicó sin pares altos"
    assert bloque["redundancia"]["top"] == []
    assert "Ningún par supera el umbral" in bloque["redundancia"]["conclusion"]


def test_familias_no_ordenan_empates():
    """La card de lectura por partes llegó a afirmar que «lo más flojo del
    cinturón es tensión externa (63,2)» con capacidad propia en 63,5: tres
    décimas presentadas como hallazgo (ADR-0171). El guard que existía comparaba
    el peor contra el MEJOR —brecha 11,7, pasaba— y no veía el empate de abajo.
    """
    snap = json.loads((ROOT / "web" / "src" / "data" / "informe.json").read_text(encoding="utf-8"))
    for ckey, cin in snap.get("cinturones", {}).items():
        for bloque in cin.values():
            if not isinstance(bloque, dict):
                continue
            fam = bloque.get("familias")
            if not fam or len(fam.get("familias", [])) < 3:
                continue
            orden = sorted(fam["familias"], key=lambda f: f["puntaje"])
            hueco = round(orden[1]["puntaje"] - orden[0]["puntaje"], 1)
            texto = fam.get("conclusion", "")
            if hueco < 2.0:
                assert "empatad" in texto, (
                    f"{ckey}: las dos familias más flojas difieren {hueco} puntos "
                    f"({orden[0]['nombre']} {orden[0]['puntaje']} vs "
                    f"{orden[1]['nombre']} {orden[1]['puntaje']}) y la card las ordena: "
                    f"«{texto[:120]}…»")
            else:
                assert "lo más flojo" in texto, (
                    f"{ckey}: hay una diferencia real de {hueco} puntos y la card "
                    "no la nombra")


@pytest.mark.parametrize("total,var_total,posicion", [
    (110.0, 4.0, "por debajo de"),  # Puede crecer debajo de la referencia.
    (114.0, -2.0, "por encima de"),  # Puede caer encima de la referencia.
    (112.8, 0.0, "igual a"),
])
def test_carne_separa_nivel_variacion_y_fuente_del_color(total, var_total, posicion):
    otras = total - 46.8
    texto = publicar._por_que_carne(
        "consumo_carne_vacuna", 46.8, otras, total,
        {"vacuna": -8.4, "aviar": 0.2, "porcina": 10.1, "total": var_total})
    assert posicion in texto
    assert f"{publicar.coma(var_total)}% interanual" in texto
    assert "no identifican sustitución" in texto
    assert "comparan este mismo consumo con el de fines de 2023" in texto
    assert "Combinación inesperada" not in texto
    assert "Sustitución, no menos proteína" not in texto


@pytest.mark.parametrize("vacuna,otras,total,variaciones", [
    (46.8, 63.2, 0, {"vacuna": 1, "total": 2}),
    (120, -10, 110, {"vacuna": 1, "total": 2}),
    (46.8, 63.2, 110, {"vacuna": 1}),
    (46.8, 63.2, float("nan"), {"vacuna": 1, "total": 2}),
])
def test_carne_no_inventa_lectura_sin_composicion_valida(vacuna, otras, total, variaciones):
    assert publicar._por_que_carne("consumo_carne_vacuna", vacuna, otras, total, variaciones) is None
    assert publicar._por_que_carne("consumo_carnes_total", vacuna, otras, total, variaciones) is None
