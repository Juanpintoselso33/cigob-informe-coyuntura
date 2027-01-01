"""
Generador del Informe de Coyuntura — CIGOB
Lee los 5 caches de colectores y produce:
  output/informe.json  — schema v1.0.0 para dev externo
  output/informe.md    — markdown con frontmatter YAML para Drive y reunión

Ejecutar desde projects/informe_coyuntura/: python scripts/generar_informe.py
"""
import sys
import json
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

from config import (PESOS_CINTURONES, UMBRALES, BARBARISMO_MAP, fase_mandato,
                    MANDATO_INICIO, estado_de_score, es_tensionado,
                    cache_es_esperable)
# Reutilizan el motor de scoring vigente para recalcular ITCM/ITCG/ITCP desde
# los valores crudos ya persistidos en el caché (sin red) — ver
# _INDICES_PARAMETRICOS más abajo y el ADR que documenta este cambio.
import macro, gestion, politica, itcm, itcg, itcp, itvc
import series_io
# La dirección de esta importación es al revés del orden del pipeline
# (publicar.py corre DESPUÉS de este script) pero es la única fuente de
# verdad de qué indicador salió del índice sin estar suspendido —
# `publicar.VIDA_OCULTOS`, ADR-0314/0154/0225—. Repetir esa lista acá a mano
# es exactamente el modo de falla del punto 1 de esta misma tanda: dos
# lugares que tienen que decir lo mismo y no hay nada que los ate.
import publicar

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR  = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
CACHE_DIR   = PROJECT_DIR / "output" / "cache"
OUTPUT_DIR  = PROJECT_DIR / "output"

CINTURONES_ESPERADOS = ["macro", "politica", "vida_cotidiana", "gestion"]

SCHEMA_VERSION = "1.2.0"

# Cinturones con índice paramétrico 0-100 (ITCM/ITCG/ITCP): el colector deja
# los VALORES CRUDOS en cache["indicadores"] y, además, el resultado de
# calcular_itc*() que computó AL MOMENTO DEL FETCH. Ese segundo campo queda
# obsoleto si el motor de scoring (itcm.py/itcg.py/itcp.py: bandas, pesos,
# ajustes) cambia sin volver a correr el colector — generar_informe.py antes
# lo copiaba verbatim. Ahora se recalcula acá, con el código VIGENTE, a
# partir de los valores crudos ya persistidos (sin pegarle a ninguna fuente
# externa): mismo patrón que ya usa ITVC en publicar.py (_itvc_indices +
# itvc.calcular_itvc, siempre fresco desde las series persistidas).
_INDICES_PARAMETRICOS = {
    "macro":    ("itcm", macro.calcular_itcm_cinturon,    itcm.tension_de_itcm),
    "gestion":  ("itcg", gestion.calcular_itcg_cinturon,  itcg.tension_de_itcg),
    "politica": ("itcp", politica.calcular_itcp_cinturon, itcp.tension_de_itcp),
}
_ANOTADORES_PARAMETRICOS = {
    'macro': macro.anotar_indicadores,
    'gestion': gestion.anotar_indicadores,
    'politica': politica._anotar_indicadores_itcp,
}

# Vida cotidiana va aparte porque su índice no se arma desde el caché del
# colector sino desde las SERIES persistidas: cada componente es un índice
# base-100 rebaseado contra el 4T-2023. Hasta ADR-0208 eso vivía sólo dentro de
# publicar.py, así que acá se copiaba el score legacy del colector viejo (2,9
# contra los 6,9 reales de agosto de 2026) y el global salía mal en el
# artefacto público. Ahora se calcula con el mismo código.
DIR_SERIES = PROJECT_DIR / "output" / "series"
AJUSTES_ITVC_PATH = PROJECT_DIR / "data" / "vida" / "ajustes_itvc.json"
ITVC_BASELINES_PATH = PROJECT_DIR / "data" / "vida" / "itvc_baselines.json"


def _recalcular_itvc(indicadores: dict) -> tuple[float | None, dict | None]:
    """(tensión, resultado) del ITVC desde las series, o (None, None).

    `indicadores` es el caché del colector, que hoy trae tres: se pasa igual
    porque `indices_desde_series` lo usa para tres fallbacks de baseline, que
    sólo entran cuando falta la serie del componente. Con las series completas
    —el caso normal— el resultado no depende de este argumento: verificado el
    2026-08-15, da 90,3 igual con el caché de 3 que con los 17 enriquecidos.
    Ése es el único camino por el que este script y publicar.py podrían
    separarse, y lo cubre `test_artefactos_coherentes.py`.
    """
    try:
        series = series_io.build_series(DIR_SERIES)
    except OSError:
        return None, None
    if not series:
        return None, None
    try:
        baselines = json.loads(ITVC_BASELINES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        baselines = {}
    indices = itvc.indices_desde_series(indicadores, series, baselines)
    indices.pop("_winsor", None)
    periodo = datetime.now().strftime("%Y-%m")
    ajustes = itvc.cargar_ajustes(AJUSTES_ITVC_PATH, periodo)
    resultado = itvc.calcular_itvc(indices, ajustes, periodo)
    if not resultado:
        return None, None
    return itvc.tension_de_itvc(resultado["valor"]), resultado


def _recalcular_indice(nombre: str, indicadores: dict, score_cache: float) -> tuple[float, dict | None]:
    """(score, resultado) recalculados con el código vigente, o el score
    cacheado sin bloque de índice si `nombre` no tiene paramétrica (vida
    cotidiana, espíritu de época) o si no hay ningún valor utilizable."""
    if nombre == "vida_cotidiana":
        tension, resultado = _recalcular_itvc(indicadores)
        return (tension, resultado) if tension is not None else (score_cache, None)
    if nombre not in _INDICES_PARAMETRICOS:
        return score_cache, None
    _, calcular, tension_de = _INDICES_PARAMETRICOS[nombre]
    resultado = calcular(indicadores)
    if resultado is None:
        return score_cache, None
    # Los metadatos de las tarjetas deben pertenecer al mismo cálculo nuevo,
    # no al motor/ajuste que estaba vigente al descargar el caché.
    _ANOTADORES_PARAMETRICOS[nombre](indicadores, resultado)
    return tension_de(resultado["valor"]), resultado


# ── Contrato de suspensión en el artefacto crudo (ADR-0259) ───────────────────
# ADR-0245 sacó a los suspendidos del CÁLCULO, y `publicar.py` los saca del
# snapshot público. Entre esas dos capas quedó `output/informe.json`, que se
# arma copiando el caché del colector tal cual: ahí `judicializacion` seguía
# diciendo `en_indice: true` con `peso_efectivo: 0.03` y `puntaje_itcp: 54,4`
# —los de la última corrida en que sí puntuó— y `apoyo_empresario` seguía
# diciendo `en_indice: true`. Ninguno aportaba nada al índice; el artefacto
# afirmaba que sí.
#
# El contrato, en una línea: **un indicador suspendido se conserva como ARCHIVO
# y nunca como componente vigente**. Conserva su valor, su fuente, su fecha y su
# dimensión de origen; pierde todo lo que sólo tiene sentido en algo que puntúa
# (`en_indice`, `peso_efectivo`, `puntaje_*`) y gana el bloque `suspendido` con
# el motivo y la condición de reingreso.
#
# Se aplica ACÁ, en el último paso antes de escribir el artefacto, y no en cada
# colector: `gestion.py` ya lo hacía bien para sus dos casos y `politica.py` no
# lo hacía para ninguno, que es exactamente el modo de falla de una regla que
# hay que acordarse de repetir. Recorriendo `INDICADORES_SUSPENDIDOS` de cada
# índice, la próxima suspensión no necesita tocar nada de este archivo.
_MODULOS_INDICE = {
    "macro":          itcm,
    "politica":       itcp,
    "gestion":        itcg,
    "vida_cotidiana": itvc,
}

# Campos que sólo significan algo en un componente VIGENTE del índice. Se
# borran, no se ponen en cero: la ausencia es la forma que el artefacto ya usa
# para todo lo que no puntúa (`rotacion_gabinete` y los demás de contexto nunca
# tuvieron estas claves), y un `peso_efectivo: 0` sería una segunda convención
# para el mismo hecho, además de un número que se suma, se promedia y se
# grafica. `puntaje_*` va por prefijo a propósito: enumerar `puntaje_itcm`,
# `puntaje_itcp`… es lo que se olvida cuando aparece una sigla nueva.
CAMPOS_VIGENTES_A_BORRAR = ("peso_efectivo", "peso", "aporte_score")
PREFIJOS_VIGENTES_A_BORRAR = ("puntaje_", "indice_")


def _es_campo_de_componente_vigente(clave: str) -> bool:
    return (clave in CAMPOS_VIGENTES_A_BORRAR
            or clave.startswith(PREFIJOS_VIGENTES_A_BORRAR))


def suspendidos_de(cinturon: str) -> dict:
    """`INDICADORES_SUSPENDIDOS` del índice del cinturón, o {}.

    `getattr` con default y no acceso directo: `itcm` hoy no tiene tabla, y el
    día que la tenga esto la toma sin que haya que venir a editarlo.
    """
    modulo = _MODULOS_INDICE.get(cinturon)
    return dict(getattr(modulo, "INDICADORES_SUSPENDIDOS", None) or {})


def retirados_de(cinturon: str, indicadores: dict) -> list[str]:
    """Indicadores presentes en el caché de `cinturon` que salieron del índice
    sin estar suspendidos (ADR-0314: `icc_utdt` deja el ITCIS y pasa a ancla
    de validación externa, pero el colector lo sigue relevando).

    Distinto de `suspendidos_de`: un suspendido tiene motivo y ADR declarados
    en `INDICADORES_SUSPENDIDOS` y conserva el bloque `suspendido` completo
    (ADR-0259); un retirado no tiene esa metadata en el módulo del índice —la
    tiene en `publicar.VIDA_OCULTOS` y en su ficha—, así que acá sólo se avisa
    que no compone el índice, sin inventar un motivo que este script no sabe.
    Hoy sólo se resuelve para `vida_cotidiana`: es el único cinturón con esta
    categoría (`indice_lider`, `endeudamiento_familiar`, `icc_utdt`); los
    otros tres usan `publicar.*_OCULTOS` para CONTEXTO/CUMPLIDOS, que son
    categorías distintas y no "salió del índice sin avisar".
    """
    if cinturon != "vida_cotidiana":
        return []
    ocultos = publicar.VIDA_OCULTOS - set(suspendidos_de(cinturon))
    return [ind for ind in ocultos if ind in indicadores]


def marcar_suspendidos(cinturon: str, indicadores: dict) -> list[str]:
    """Aplica el contrato de archivo a los suspendidos del cinturón (ADR-0259).

    Devuelve las claves efectivamente marcadas, en orden. Un suspendido que no
    está en el caché no se inventa: el contrato es sobre lo que se publica.
    """
    marcados = []
    for nombre, meta in suspendidos_de(cinturon).items():
        ind = indicadores.get(nombre)
        if not isinstance(ind, dict):
            continue
        for clave in [k for k in ind if _es_campo_de_componente_vigente(k)]:
            del ind[clave]
        ind["en_indice"] = False
        # La dimensión de origen se conserva: es parte del archivo (dónde
        # pesaba), no una afirmación de vigencia.
        if meta.get("dimension"):
            ind["dimension"] = meta["dimension"]
        ind["suspendido"] = dict(meta)
        marcados.append(nombre)
    return marcados


def verificar_que_ninguno_puntua(cinturon: str, resultado_indice: dict | None) -> None:
    """El otro lado del contrato: un suspendido tampoco puede estar DENTRO del
    bloque del índice, con peso y puntaje propios.

    Hoy no puede pasar —`calcular_itc*()` filtra con `parametrica.sin_suspendidos`
    antes de calcular— y justamente por eso conviene la guarda: el día que un
    índice nuevo se olvide de llamarlo, el artefacto saldría con el suspendido
    puntuando y nada lo diría. Falla fuerte porque publicar eso es peor que no
    publicar.
    """
    if not resultado_indice:
        return
    suspendidos = set(suspendidos_de(cinturon))
    if not suspendidos:
        return
    colados = sorted(
        ikey
        for dim in resultado_indice.get("dimensiones", {}).values()
        for ikey in dim.get("indicadores", {})
        if ikey in suspendidos
    )
    if colados:
        raise ValueError(
            f"{cinturon}: {', '.join(colados)} está suspendido y sin embargo "
            "aparece puntuando dentro del índice. El punto de entrada del "
            "índice tiene que filtrar con parametrica.sin_suspendidos() "
            "(ADR-0245/0259)."
        )


# La definición vive en config.estado_de_score: es la misma que usa publicar y
# la misma con la que se cuenta la alerta.
_estado = estado_de_score


def _dias_sin_fetch(vals: dict) -> int | None:
    """Días desde el último fetch exitoso, según el sello `obtenido_en` (ADR-0191).

    Devuelve None si no hay sello o no se puede leer: sin medición no se le
    concede ventana a nadie, así que el indicador cuenta como desactualizado.
    """
    sello = vals.get("obtenido_en")
    if not sello:
        return None
    try:
        return (datetime.now().date() - datetime.fromisoformat(str(sello)).date()).days
    except (ValueError, TypeError):
        return None


def load_caches() -> dict[str, dict]:
    caches = {}
    for cinturon in CINTURONES_ESPERADOS:
        path = CACHE_DIR / f"{cinturon}.json"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                caches[cinturon] = json.load(f)
        else:
            print(f"[WARN] generar_informe: cache {cinturon}.json no encontrado. Cinturón ausente.")
    return caches


def calcular_score_global(cinturones_data: dict) -> float:
    """Score global ponderado según PESOS_CINTURONES en config.py."""
    peso_total = 0.0
    score_sum  = 0.0
    for nombre, data in cinturones_data.items():
        peso = PESOS_CINTURONES.get(nombre, 0.0)
        score_sum  += data["score"] * peso
        peso_total += peso
    return round(score_sum / peso_total, 1) if peso_total else 5.0


def marcar_alerta_multicinturon(cinturones_data: dict) -> None:
    """Marca `alerta: multicinturon` en los cinturones que dispararon la
    alerta, con el mismo criterio que la cuenta (`es_tensionado`). Acá quedaba
    el `>= EN_TENSION_MAX + 1` que ADR-0195 descartó para `detectar_barbarismo`:
    con ADR-0427 dejaba sin marca a un cinturón entre 5 y 6 que sí contaba
    para la alerta (antes, entre 6 y 7)."""
    for data in cinturones_data.values():
        if es_tensionado(data["score"]):
            data["alerta"] = "multicinturon"


def detectar_barbarismo(cinturones_data: dict) -> tuple[str | None, str | None, bool]:
    """
    Retorna (barbarismo_activo, cinturon_dominante, alerta_multicinturon).
    Regla matusiana: nunca apretar 3 cinturones a la vez.
    barbarismo_activo = cinturón con score más alto que supera umbral de tensión.
    alerta_multicinturon = True si 2+ cinturones están "tensionados", con el
    MISMO criterio que `_estado` — no uno propio: cuando acá decía
    `score >= EN_TENSION_MAX + 1` había una zona muerta entre 6 y 7 (ADR-0195;
    hoy sería entre 5 y 6, con los cortes de ADR-0427).

    `cinturon_dominante` es la CLAVE del cinturón que produjo el barbarismo, y
    se publica junto a él porque el nombre del barbarismo no alcanza para
    encontrarlo: BARBARISMO_MAP manda DOS cinturones a "político" (`politica` y
    `vida_cotidiana`). En agosto de 2026 la portada anunciaba "Riesgo dominante:
    Político" con Impacto social en 6,1 y Política en 3,3 y verde — el lector
    buscaba la card Política, la encontraba entre las más flojas, y el veredicto
    parecía contradecir a su propia tabla (ADR-0237). El número estaba bien; lo
    que faltaba era decir de dónde salía. Sin este campo la web tenía que
    re-derivarlo, que es exactamente la clase de duplicación que el ADR-0208
    dejó como lección.
    """
    tensionados = [
        (nombre, data["score"])
        for nombre, data in cinturones_data.items()
        if es_tensionado(data["score"])
    ]
    en_tension_o_mas = [
        (nombre, data["score"])
        for nombre, data in cinturones_data.items()
        if data["score"] > UMBRALES["ESTABLE_MAX"]
    ]

    alerta_multicinturon = len(tensionados) >= 2

    if not en_tension_o_mas:
        return None, None, alerta_multicinturon

    dominante = max(en_tension_o_mas, key=lambda x: x[1])[0]
    barbarismo = BARBARISMO_MAP.get(dominante)
    return barbarismo, dominante, alerta_multicinturon


def construir_informe(caches: dict) -> dict:
    """Construye el payload JSON v1.0.0 a partir de los caches."""
    # `.astimezone()` y no `.now()` a secas: este sello es la CLAVE DE CORRIDA
    # del archivo histórico en BigQuery, y un timestamp sin offset lo lee como
    # UTC. En la CI eso salía bien de casualidad (el runner corre en UTC); una
    # corrida manual desde una máquina en ART quedaba 3 horas adelantada. Ver
    # ADR-0203, que mide el daño: 3 de 11 corridas archivadas.
    #
    # `.astimezone()` sella con el offset de la máquina —`-03:00` acá, `+00:00`
    # en el runner— sin hardcodear zona. El reloj de pared no cambia, así que
    # los consumidores que cortan el string (`[:10]`, `[:19]`, `.slice(0,10)`)
    # siguen viendo exactamente lo mismo.
    now = datetime.now().astimezone()
    period = now.strftime("%Y-%m")

    cinturones_data: dict = {}
    flags: list = []

    for nombre in CINTURONES_ESPERADOS:
        if nombre not in caches:
            flags.append(f"cache_ausente:{nombre}")
            continue

        cache = caches[nombre]
        indicadores = cache.get("indicadores", {})
        score, resultado_indice = _recalcular_indice(nombre, indicadores, cache.get("score", 5.0))
        verificar_que_ninguno_puntua(nombre, resultado_indice)

        # El artefacto crudo se arma DESPUÉS del cálculo, así que acá ya se sabe
        # qué quedó afuera: los suspendidos pasan a archivo (ADR-0259).
        suspendidos = marcar_suspendidos(nombre, indicadores)

        # Un retirado no está suspendido (`marcar_suspendidos` no lo toca) pero
        # tampoco compone el índice: sin este bloque quedaba con `en_indice`
        # ausente -eso ya estaba bien- pero DENTRO de la tabla de vigentes del
        # .md/.json, indistinguible de un componente real (hallazgo real:
        # `icc_utdt` listado como "fresco" en `output/informe.md` el
        # 15-sep-2026, un día después de ADR-0314). No se le borra ningún
        # campo -nunca tuvo `peso_efectivo`/`puntaje_itvc` para empezar- sólo
        # se marca para que la tabla lo saque de "vigentes".
        for ind_retirado in retirados_de(nombre, indicadores):
            indicadores[ind_retirado]["retirado_del_indice"] = True

        # Detectar indicadores desactualizados. Los que tienen ventana
        # DECLARADA y siguen adentro no entran: andan por caché a propósito y
        # el flag diario tapaba a los que sí están rotos (ADR-0210). Cuando se
        # pasan de la ventana, G2b corta la publicación.
        #
        # Los suspendidos tampoco entran, por el mismo motivo de fondo: no
        # alimentan ningún puntaje ni ninguna card, así que su frescura no
        # tiene consecuencia y avisar por ella es ruido diario sobre un dato
        # que ya nadie usa. `judicializacion` es el caso vivo — SAIJ bloquea a
        # los runners casi todas las noches (ADR-0175) y el indicador está
        # suspendido desde ADR-0255.
        #
        # Los de contexto (`INDICADORES_CONTEXTO` del módulo del índice) y los
        # retirados tampoco entran, por la misma razón: se siguen relevando
        # como seguimiento interno pero no puntúan ni son card. Antes llenaban
        # el aviso de atrasos con `comisiones_caidas`, `derrotas_legislativas`
        # y `bloqueo_sostenido` (pedido del 12-nov-2026).
        contexto = set(getattr(_MODULOS_INDICE.get(nombre),
                               "INDICADORES_CONTEXTO", None) or [])
        desactualizados = [
            ind for ind, vals in indicadores.items()
            if vals.get("desactualizado", False)
            and ind not in suspendidos
            and ind not in contexto
            and not vals.get("retirado_del_indice", False)
            and not cache_es_esperable(ind, _dias_sin_fetch(vals))
        ]
        if desactualizados:
            flags.append(f"desactualizado:{nombre}:{','.join(desactualizados)}")

        cinturones_data[nombre] = {
            "score":              score,
            "estado":             _estado(score),
            "barbarismo_riesgo":  BARBARISMO_MAP.get(nombre),
            "indicadores":        indicadores,
            "alerta":             None,
        }
        if resultado_indice:
            # vida cotidiana no está en _INDICES_PARAMETRICOS: su índice se
            # arma desde las series, no desde el caché (ver _recalcular_itvc).
            clave = ("itvc" if nombre == "vida_cotidiana"
                     else _INDICES_PARAMETRICOS[nombre][0])
            cinturones_data[nombre][clave] = resultado_indice

    barbarismo_activo, cinturon_dominante, alerta_multicinturon = \
        detectar_barbarismo(cinturones_data)

    if alerta_multicinturon:
        marcar_alerta_multicinturon(cinturones_data)

    score_global = calcular_score_global(cinturones_data)

    return {
        "schema_version":       SCHEMA_VERSION,
        "generated_at":         now.isoformat(),
        "period":               period,
        "score_global":         score_global,
        "ponderacion": {
            "fase":           fase_mandato(),
            "mandato_inicio": MANDATO_INICIO.isoformat(),
            "pesos":          PESOS_CINTURONES,
        },
        "cinturones":           cinturones_data,
        "barbarismo_activo":    barbarismo_activo,
        "cinturon_dominante":   cinturon_dominante,
        "alerta_multicinturon": alerta_multicinturon,
        "flags":                flags,
    }


def escribir_json(informe: dict) -> None:
    path = OUTPUT_DIR / "informe.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(informe, f, ensure_ascii=False, indent=2, default=str)
    print(f"[OK] informe.json → {path}")


def _emoji_estado(estado: str) -> str:
    return {"estable": "🟢", "en_tension": "🟡", "tensionado": "🔴"}.get(estado, "⚪")


def escribir_md(informe: dict) -> None:
    """Genera informe.md con frontmatter YAML y sección por cinturón."""
    path = OUTPUT_DIR / "informe.md"
    period     = informe["period"]
    generated  = informe["generated_at"][:19].replace("T", " ")
    score_g    = informe["score_global"]
    barbarismo = informe["barbarismo_activo"] or "ninguno"
    dominante  = informe.get("cinturon_dominante")
    alerta     = informe["alerta_multicinturon"]
    flags      = informe["flags"]

    lines: list[str] = []

    # Frontmatter YAML
    lines.append("---")
    lines.append(f"periodo: \"{period}\"")
    lines.append(f"generado: \"{generated}\"")
    lines.append(f"score_global: {score_g}")
    lines.append(f"barbarismo_activo: \"{barbarismo}\"")
    lines.append(f"cinturon_dominante: \"{dominante or 'ninguno'}\"")
    lines.append(f"alerta_multicinturon: {str(alerta).lower()}")
    lines.append(f"schema_version: \"{SCHEMA_VERSION}\"")
    lines.append("---")
    lines.append("")

    lines.append(f"# Informe de Coyuntura — {period}")
    lines.append("")
    # La CLAVE, sin maquillar: `.title()` daría "Vida Cotidiana", que es el
    # nombre público que ADR-0190 dio de baja. El .md es artefacto de ingesta
    # y ahí el identificador correcto es la clave del snapshot.
    dominante_txt = ""
    if dominante:
        score_dom = (informe["cinturones"].get(dominante) or {}).get("score")
        dominante_txt = f" ({dominante}"
        dominante_txt += f", {score_dom}/10)" if score_dom is not None else ")"
    lines.append(f"**Score global:** {score_g}/10  |  "
                 f"**Riesgo dominante:** {barbarismo}{dominante_txt}")

    if alerta:
        lines.append("")
        lines.append("> **ALERTA MATUSIANA:** Dos o más cinturones tensionados simultáneamente.")
        lines.append("> Riesgo de decisión desequilibrada. No apretar tres cinturones a la vez.")

    lines.append("")
    lines.append("## Cinturones")
    lines.append("")

    for nombre, data in informe["cinturones"].items():
        estado   = data["estado"]
        score    = data["score"]
        barb     = data["barbarismo_riesgo"] or "—"
        emoji    = _emoji_estado(estado)
        lines.append(f"### {emoji} {nombre.replace('_', ' ').title()} — score {score}/10 ({estado})")
        lines.append(f"*Riesgo de barbarismo: {barb}*")
        lines.append("")
        # Los suspendidos salen de la tabla principal y van a una propia,
        # rotulada (ADR-0259): compartir tabla con los vigentes es afirmar que
        # son el mismo tipo de cosa, y el .md es artefacto de ingesta — lo lee
        # quien no tiene el resto del contexto a mano.
        # Un retirado (ADR-0314) tampoco es "el mismo tipo de cosa" que un
        # vigente, por la misma razón que un suspendido no lo es: no compone
        # el índice. Se separa igual, antes de calcular `vigentes`.
        retirados  = {i: v for i, v in data["indicadores"].items()
                      if v.get("retirado_del_indice") and not v.get("suspendido")}
        vigentes   = {i: v for i, v in data["indicadores"].items()
                      if not v.get("suspendido") and not v.get("retirado_del_indice")}
        suspendidos = {i: v for i, v in data["indicadores"].items() if v.get("suspendido")}

        lines.append("| Indicador | Valor | Unidad | Fecha | Estado |")
        lines.append("|---|---|---|---|---|")
        for ind, vals in vigentes.items():
            valor       = vals.get("valor", "N/A")
            unidad      = vals.get("unidad", "")
            fecha       = vals.get("fecha_dato", "")
            desact      = "⚠ cache" if vals.get("desactualizado") else "fresco"
            valor_extra = vals.get("valor_brecha_vs_ipc")
            valor_str   = str(valor)
            if valor_extra is not None:
                valor_str += f" (brecha {valor_extra:+.2f}pp)"
            lines.append(f"| {ind} | {valor_str} | {unidad} | {fecha} | {desact} |")
        lines.append("")

        if suspendidos:
            lines.append("**Suspendidos — archivo histórico, NO integran el índice "
                         "ni el score de arriba:**")
            lines.append("")
            lines.append("| Indicador | Último valor | Unidad | Fecha | Suspendido desde | Motivo |")
            lines.append("|---|---|---|---|---|---|")
            for ind, vals in suspendidos.items():
                meta   = vals.get("suspendido") or {}
                desde  = meta.get("desde_txt") or meta.get("desde") or "—"
                adr    = f" (ADR-{meta['adr']})" if meta.get("adr") else ""
                # Una celda de tabla Markdown no sobrevive ni a un salto de
                # línea ni a un `|`. Los motivos son prosa libre escrita en el
                # ADR de turno: hoy ninguno tiene ninguna de las dos cosas, y
                # el día que las tenga la tabla se partiría en silencio.
                motivo = " ".join(str(meta.get("por_que", "")).split()).replace("|", "\\|")
                lines.append(f"| {ind} | {vals.get('valor', 'N/A')} | "
                             f"{vals.get('unidad', '')} | {vals.get('fecha_dato', '')} | "
                             f"{desde}{adr} | {motivo} |")
            lines.append("")

        if retirados:
            lines.append("**Retirados del índice — el colector lo sigue relevando "
                         "pero ya NO compone el índice ni el score de arriba** "
                         "(distinto de suspendido: no tiene motivo de reingreso "
                         "porque no va a volver a puntuar; puede ser ancla de "
                         "validación externa. Ver `publicar.VIDA_OCULTOS` y la "
                         "ficha metodológica del indicador):")
            lines.append("")
            lines.append("| Indicador | Último valor | Unidad | Fecha |")
            lines.append("|---|---|---|---|")
            for ind, vals in retirados.items():
                lines.append(f"| {ind} | {vals.get('valor', 'N/A')} | "
                             f"{vals.get('unidad', '')} | {vals.get('fecha_dato', '')} |")
            lines.append("")

    if flags:
        lines.append("## Advertencias")
        lines.append("")
        for flag in flags:
            lines.append(f"- `{flag}`")
        lines.append("")

    lines.append("---")
    lines.append(f"*Generado por CIGOB — {generated} — schema {SCHEMA_VERSION}*")

    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] informe.md   → {path}")


def main() -> None:
    caches  = load_caches()
    if not caches:
        print("[ERROR] Sin caches disponibles. Correr primero los colectores.")
        sys.exit(2)

    informe = construir_informe(caches)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    escribir_json(informe)
    escribir_md(informe)

    total = len(CINTURONES_ESPERADOS)
    found = len(caches)
    score = informe["score_global"]
    barb  = informe["barbarismo_activo"] or "ninguno"
    alrt  = informe["alerta_multicinturon"]
    print(f"[OK] informe: score_global={score} cinturones={found}/{total} barbarismo={barb} alerta={alrt}")

    sys.exit(0 if found == total else 1)


if __name__ == "__main__":
    main()
