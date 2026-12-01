"""Motor genérico de los índices paramétricos 0-100 del informe (ITCM, ITCG).

Cada cinturón con paramétrica define SUS tablas (bandas por indicador,
dimensiones con pesos, bandas de interpretación) en su propio módulo
(itcm.py, itcg.py); acá vive el algoritmo común:

  índice = Σ peso_dimensión × Σ (peso_indicador × puntaje_interpolado(valor))

salvo en una dimensión que declare `combinar` (una función de los puntajes de
sus indicadores, que reemplaza al promedio: ADR-0375),

con renormalización de pesos ante faltantes (dentro de cada dimensión entre
los indicadores presentes, y entre dimensiones si alguna queda vacía) y
overrides del analista con vencimiento.

Convención de bordes de banda (uniforme, pineada por tests): cada banda es
(low, high, puntaje) con low EXCLUSIVO y high INCLUSIVO.

PUNTAJE POR INTERPOLACIÓN (ADR-0021, jul-2026): los umbrales institucionales
del doc son ANCLAS — cada banda finita ancla su puntaje en su punto medio y
las abiertas (±inf) en su borde finito; entre anclas el puntaje es lineal y
en los extremos queda plano. Indicadores con un contrato continuo propio
pueden declarar anclas explícitas, sin cambiar la semántica de las tablas
tradicionales. Reemplaza al puntaje escalonado por banda (puntaje_banda, que
se conserva en el contrato público): misma escala institucional, sin
acantilados de umbral — el estudio sombra del ADR-0019 midió que los escalones
duplicaban la incertidumbre del índice y truncaban hasta ±13 puntos por componente.

La tensión 0-10 del informe se deriva como (100 − índice) / 10, así el resto
del pipeline (umbrales, estados, score global) conserva su convención.
"""
import importlib.util
import json
import sys
from pathlib import Path


def _config_raiz():
    """El `config.py` de la raíz, SIN ocupar el nombre `config` en sys.modules.

    `scripts/vida_cotidiana/` tiene su propio `config`, y Python distingue a los
    dos sólo por el nombre: si este módulo hiciera `from config import ...`,
    todo proceso que lo cargue antes que vida cotidiana (descargar_series.py)
    le dejaría a ésta el config equivocado. Pasó el 21-sep-2026 y congeló ~22
    series sin que fallara la corrida (tests/test_config_de_vida_no_se_pisa.py).
    Si el de la raíz ya está cargado como `config`, se reusa."""
    ruta = Path(__file__).resolve().parents[1] / "config.py"
    ya = sys.modules.get("config")
    if ya is not None and Path(getattr(ya, "__file__", "") or "").resolve() == ruta:
        return ya
    spec = importlib.util.spec_from_file_location("_config_raiz", ruta)
    assert spec is not None and spec.loader is not None, ruta
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


UMBRALES = _config_raiz().UMBRALES  # única definición de los cortes de estado

INF = float("inf")


def puntaje_banda(valor: float, bandas: list) -> int:
    """Puntaje de la banda donde cae `valor` (low exclusivo, high inclusivo)."""
    for low, high, puntaje in bandas:
        if low < valor <= high:
            return puntaje
    raise ValueError(f"valor {valor} fuera de toda banda")


def _anclas(bandas: list) -> list:
    """[(valor, puntaje)] ordenado: punto medio de las bandas finitas, borde
    finito de las abiertas."""
    out = []
    for low, high, puntaje in bandas:
        if low == -INF and high == INF:
            continue
        if low == -INF:
            out.append((float(high), float(puntaje)))
        elif high == INF:
            out.append((float(low), float(puntaje)))
        else:
            out.append(((float(low) + float(high)) / 2.0, float(puntaje)))
    return sorted(out)


def puntaje_desde_anclas(valor: float, anclas: list | tuple) -> float:
    """Interpola un puntaje 0-100 entre anclas explícitas y satura extremos."""
    a = sorted((float(x), float(puntaje)) for x, puntaje in anclas)
    if not a:
        raise ValueError("se requiere al menos un ancla")
    if valor <= a[0][0]:
        return round(a[0][1], 1)
    if valor >= a[-1][0]:
        return round(a[-1][1], 1)
    for (x0, p0), (x1, p1) in zip(a, a[1:]):
        if x0 <= valor <= x1:
            if x1 == x0:
                return round(p1, 1)
            return round(p0 + (p1 - p0) * (valor - x0) / (x1 - x0), 1)
    return round(a[-1][1], 1)


def puntaje_interpolado(valor: float, bandas: list) -> float:
    """Puntaje continuo 0-100: lineal entre las anclas de la tabla de bandas,
    plano más allá de las anclas extremas (sin extrapolación). Redondeado a 1
    decimal (ADR-0021)."""
    return puntaje_desde_anclas(valor, _anclas(bandas))


def banda_interpretacion(valor: float, bandas_interpretacion: list) -> str:
    for low, high, etiqueta in bandas_interpretacion:
        if low < valor <= high:
            return etiqueta
    raise ValueError(f"índice {valor} fuera de rango")


def tension_de_indice(indice: float) -> float:
    """Tensión 0-10 del cinturón (convención del informe) derivada del índice."""
    return round((100.0 - indice) / 10.0, 1)


# ── Semáforo de 4 colores (ADR-0181) ──────────────────────────────────────────
# El color NO es una escala nueva: es la tensión 0-10 que el informe ya publica,
# partida en cuatro tramos. Por eso sus dos primeros cortes **se derivan de
# `config.UMBRALES`**, los mismos que `estado_de_score` usa para decir "estable /
# en tensión / tensionado", y no se escriben acá.
#
# Hasta ADR-0427 los cortes eran 4/6/8 (puntajes 60/40/20), los bordes de
# BANDAS_INTERPRETACION que eligió ADR-0181; desde el 20-sep-2026 se derivan de
# `UMBRALES` en vez de estar escritos dos veces. Hasta el 20-sep-2026
# el estado cortaba en 3 y el color en 4, así que todo lo que cayera entre 3,0 y
# 4,0 se publicaba con dos etiquetas opuestas —macro, en 3,69, salía «Sin tensión
# relevante» en el titular y «en tensión» como estado—. ADR-0333 movió el umbral
# del estado al borde publicado y ató las dos tablas para que no vuelvan a
# separarse. El tercer corte (hoy 7,5) subdivide "tensionado" y no compite
# con ningún estado.
#
# El color se calcula SIEMPRE sobre la tensión sin redondear. `aporte_score` en
# el snapshot está redondeado a un decimal y usarlo acá rompe el borde: puntaje
# 74,9 da tensión 2,51, que redondeada es 2,5 y saldría verde.
#
# 12-nov-2026 (ADR-0427): cuatro tramos iguales, 2,5 / 5 / 7,5. El tercer
# corte pasa de 8,0 a 7,5; los dos primeros siguen derivados de UMBRALES.
CORTES_SEMAFORO = (("verde", float(UMBRALES["ESTABLE_MAX"])),
                   ("amarillo", float(UMBRALES["EN_TENSION_MAX"])),
                   ("naranja", 7.5), ("rojo", INF))

# Los tres cortes del semáforo en tensión y en puntaje 0-100 (hoy 2,5/5/7,5 y
# 75/50/25). Los indicadores con cortes de color decididos en su propia unidad
# (inflación 1/2/3 %, pobreza, mora, carga de la deuda, votos 129/119/109)
# anclan sus cortes ACÁ y no en números escritos a mano: con ADR-0427 los
# números a mano quedaron apuntando a los bordes viejos (60/40/20) y esas cards
# cambiaron de color aunque el ADR decía que no.
TENSIONES_DE_CORTE = tuple(tope for _, tope in CORTES_SEMAFORO[:3])
PUNTAJES_DE_CORTE = tuple(100.0 - 10.0 * t for t in TENSIONES_DE_CORTE)


def indice_base100_de_tension(tension: float) -> float:
    """Inversa de la fórmula de tensión del índice base-100 (ITVC),
    5 − (índice − 100) × 0,2: en qué índice cae una tensión dada."""
    return 100.0 - (float(tension) - 5.0) * 5.0


# Los mismos tres cortes en la escala base-100 del índice de impacto social
# (hoy 112,5 / 100 / 87,5). Todo texto o tabla que diga dónde empieza cada
# color de ese índice sale de acá: hasta el 13-nov-2026 la tabla de colores
# publicada en cada componente seguía escrita a mano con los bordes viejos
# (105 / 95 / 85).
INDICES_BASE100_DE_CORTE = tuple(indice_base100_de_tension(t) for t in TENSIONES_DE_CORTE)

# Los tramos de color del índice base-100 en el formato de `umbrales` del
# snapshot ({color, desde, hasta}, None en los extremos abiertos), de peor a
# mejor. El borde va con el color mejor (`tension <= tope`): un índice igual a
# `desde` ya es de ese tramo.
TRAMOS_BASE100 = [
    {"color": CORTES_SEMAFORO[3 - i][0],
     "desde": None if i == 0 else INDICES_BASE100_DE_CORTE[3 - i],
     "hasta": None if i == 3 else INDICES_BASE100_DE_CORTE[2 - i]}
    for i in range(4)
]


def color_de_tension(tension: float) -> str:
    """Color del semáforo para una tensión 0-10 (sin redondear)."""
    for color, tope in CORTES_SEMAFORO:
        if tension <= tope:
            return color
    return CORTES_SEMAFORO[-1][0]


def color_en_tramos(valor: float, tramos: list | None) -> str | None:
    """Color del tramo de `tramos` ({color, desde, hasta}) donde cae `valor`.

    Es la tabla que se publica junto a la card, así que el color leído de acá
    no puede contradecirla. El puntaje sale redondeado a un decimal
    (`puntaje_desde_anclas`) y, pintado desde ahí, un valor apenas pasado el
    corte se iba al color de antes: el 1-dic-2026 `desequilibrio_monetario`
    quedó en 75,0x, puntaje 25,0 → naranja, con la tabla diciendo «rojo desde
    75,0», y la corrida nocturna no publicó. Un valor justo en un corte cae en
    los dos tramos y va con el mejor color (ADR-0181). None si no cae en
    ninguno o no hay tabla.
    """
    if not tramos or valor is None:
        return None
    v = float(valor)
    orden = [c for c, _ in CORTES_SEMAFORO]
    colores = [t["color"] for t in tramos
               if (t["desde"] is None or v >= t["desde"])
               and (t["hasta"] is None or v <= t["hasta"])]
    if not colores:
        return None
    return min(colores, key=lambda c: orden.index(c) if c in orden else len(orden))


def tension_de_puntaje(puntaje: float) -> float:
    """Tensión 0-10 equivalente a un puntaje 0-100 (ITCM/ITCG/ITCP), sin
    redondear ni acotar -- un puntaje ya vive en [0, 100] por construcción
    (banda, o promedio ponderado de puntajes que ya viven ahí, como el de
    una dimensión), así que la tensión resultante ya cae sola en [0, 10];
    a diferencia del índice base-100 del ITVC, acá no hace falta acotar."""
    return (100.0 - float(puntaje)) / 10.0


def color_de_puntaje(puntaje: float) -> str:
    """Color de un puntaje 0-100 (ITCM/ITCG/ITCP), vía su tensión equivalente."""
    return color_de_tension(tension_de_puntaje(puntaje))


def color_de_indice_base100(indice: float) -> str:
    """Color de un índice base-100 (ITVC), vía su fórmula de tensión publicada."""
    return color_de_tension(5.0 - (float(indice) - 100.0) * 0.2)


def _cruces(anclas: list, corte: float) -> list:
    """Valores donde el puntaje interpolado cruza `corte`.

    Son varios cuando la escala no es monótona: costo_financiamiento_tesoro
    (ITCM) tiene el óptimo en el medio y cada corte lo cruza dos veces.
    """
    out = []
    for (x0, p0), (x1, p1) in zip(anclas, anclas[1:]):
        if p0 == p1:
            continue
        if min(p0, p1) <= corte <= max(p0, p1):
            out.append(x0 + (x1 - x0) * (corte - p0) / (p1 - p0))
    return out


def umbrales_en_unidad(indicador: str, escala: "Escala") -> list | None:
    """Tramos de color del indicador, EN LAS UNIDADES DEL VALOR CRUDO.

    Interpola las anclas hacia atrás en los puntajes de corte y devuelve
    [{color, desde, hasta}] ordenado, con None en los extremos abiertos.
    None si el indicador no tiene escala puntuable.

    Se calcula y no se escribe (ADR-0182): un umbral en prosa envejece con el
    dato — las fichas de agosto de 2026 quedaron desactualizadas en una semana.
    """
    if indicador in escala.anclas:
        anclas = sorted((float(x), float(p)) for x, p in escala.anclas[indicador])
    elif indicador in escala.bandas:
        anclas = _anclas(escala.bandas[indicador])
    else:
        return None
    if len(anclas) < 2:
        return None

    # Los puntos donde puede cambiar el color: los cruces de los cortes de
    # CORTES_SEMAFORO llevados a puntaje 0-100 (color_de_puntaje es
    # (100−puntaje)/10, así que el corte de tensión `tope` es el puntaje
    # 100−tope×10). El último corte ("rojo", ∞) no delimita nada: se excluye.
    cortes_puntaje = {100.0 - tope * 10.0 for _, tope in CORTES_SEMAFORO[:-1]}
    quiebres = sorted({round(x, 6)
                       for corte in cortes_puntaje
                       for x in _cruces(anclas, corte)})

    # Fuera del rango de anclas el puntaje es plano, así que el color del
    # primer y del último tramo se evalúa en los bordes.
    limites = [None] + quiebres + [None]
    # Paso para evaluar los tramos abiertos: proporcional al ANCHO de las anclas
    # y no «1.0» crudo. `puntaje_desde_anclas` redondea a 1 decimal, así que en
    # una variable de millones, +1 unidad deja el punto pegado al corte, el
    # puntaje redondea al del corte y el último tramo (rojo) se fusiona con el
    # vecino (jornadas no trabajadas, ADR-0396). Sin extrapolación el puntaje es
    # plano más allá de las anclas y no hay más cruces después del último
    # quiebre, así que cualquier punto más lejos da el color del tramo.
    ancho = anclas[-1][0] - anclas[0][0]
    if not ancho > 0:
        raise ValueError(f"anclas sin ancho (todas en {anclas[0][0]}): no hay tramos que mostrar")
    paso = ancho * 0.1
    tramos = []
    for desde, hasta in zip(limites, limites[1:]):
        if desde is None and hasta is None:
            medio = anclas[0][0]
        elif desde is None:
            medio = hasta - paso
        elif hasta is None:
            medio = desde + paso
        else:
            medio = (desde + hasta) / 2.0
        color = color_de_puntaje(puntaje_desde_anclas(medio, anclas))
        if tramos and tramos[-1]["color"] == color:
            # fusiona tramos contiguos del mismo color — redondeado igual que
            # el path de abajo, o el borde fusionado queda con los 6
            # decimales crudos del quiebre mientras el tramo siguiente lo
            # repite ya redondeado a 4 (visible en costo_financiamiento_tesoro).
            tramos[-1]["hasta"] = None if hasta is None else round(hasta, 4)
            continue
        tramos.append({"color": color,
                       "desde": None if desde is None else round(desde, 4),
                       "hasta": None if hasta is None else round(hasta, 4)})

    # Aplicar la inversa declarada: las anclas de algunos indicadores están en
    # unidades de la banda, no del valor crudo (mismo caso que span_crudo).
    t = escala.transformaciones.get(indicador)
    if isinstance(t, tuple):
        inversa = t[1]
        for tramo in tramos:
            for k in ("desde", "hasta"):
                if tramo[k] is not None:
                    tramo[k] = round(float(inversa(tramo[k])), 4)
        # Si la inversa fuera decreciente, invertiría el orden desde/hasta de
        # cada tramo. Ningún indicador real la ejercita hoy (la única
        # transformación declarada, la de rem_ipc_12m, es creciente), así que
        # reordenar en silencio dejaría en producción una rama sin ningún test
        # que la pise. Preferible fallar fuerte: el día que aparezca una
        # inversa decreciente, hay que sumarle soporte explícito y su test.
        for tramo in tramos:
            if (tramo["desde"] is not None and tramo["hasta"] is not None
                    and tramo["desde"] > tramo["hasta"]):
                raise ValueError(
                    f"{indicador}: la inversa de la transformación invierte el "
                    "orden del tramo (desde > hasta); las inversas decrecientes "
                    "no están soportadas todavía."
                )
    return tramos


def texto_bandas(bandas: list) -> str:
    """Texto legible de una tabla de bandas, para transparencia en el frontend."""
    partes = []
    for low, high, puntaje in bandas:
        if low == -INF:
            rango = f"≤{_num(high)}"
        elif high == INF:
            rango = f">{_num(low)}"
        elif low < 0 or high < 0:
            # con negativos, el guion de rango se vuelve ilegible ("-12–-8")
            rango = f"{_num(low)} a {_num(high)}"
        else:
            rango = f"{_num(low)}–{_num(high)}"
        partes.append(f"{rango} → {puntaje}")
    return " · ".join(partes)


def _num(x: float) -> str:
    # `:g` pasa a notación científica desde el millón: la escala de jornadas no
    # trabajadas se leía «5e+06» en la web (revisión de Luis, 26-oct-2026).
    if x == int(x) and abs(x) >= 10_000:
        return f"{int(x):,}".replace(",", ".")
    s = f"{x:g}"
    return s.replace(".", ",")


def cargar_ajustes(path: Path, periodo: str) -> dict:
    """Lee los overrides del analista vigentes para `periodo` (YYYY-MM).

    Formato del archivo: {indicador: {puntaje, justificacion, vigente_hasta}}.
    Un ajuste con vigente_hasta < periodo está vencido y se ignora (evita
    overrides zombis). Archivo ausente o vacío → sin ajustes.
    """
    path = Path(path)
    if not path.exists():
        return {}
    # utf-8-sig: tolera el BOM que meten los editores/PowerShell de Windows
    with open(path, encoding="utf-8-sig") as f:
        ajustes = json.load(f)
    return {
        nombre: spec for nombre, spec in ajustes.items()
        if spec.get("vigente_hasta", "9999-12") >= periodo
    }


class Escala:
    """Todo lo necesario para convertir un valor CRUDO en puntaje, junto.

    Existe porque puntuar exige saber tres cosas —qué bandas, si hay anclas
    explícitas, y si el valor se transforma antes— y mientras se pasaran por
    separado, alguien olvidaba una. Pasó CUATRO veces (ADR-0082), la última
    dentro del arreglo de la tercera: la matriz de redundancia llamaba a la
    función correcta pero sin las transformaciones, y volvió a publicar un
    número equivocado.

    Con la escala armada una sola vez por índice, olvidarse una parte deja de
    ser posible: no hay parámetro que omitir.
    """

    __slots__ = ("bandas", "anclas", "transformaciones")

    def __init__(self, bandas: dict, anclas: dict | None = None,
                 transformaciones: dict | None = None):
        self.bandas = bandas or {}
        self.anclas = anclas or {}
        self.transformaciones = transformaciones or {}

    def puntaje(self, valor, indicador: str) -> float:
        """Puntaje 0-100 del valor crudo del indicador."""
        return puntaje_de(valor, indicador, self.bandas, self.anclas,
                          self.transformaciones)

    def span_crudo(self, indicador: str) -> float | None:
        """Ancho entre anclas finitas, EN LAS UNIDADES DEL VALOR CRUDO.

        Lo usa la simulación de sensibilidad, que perturba el valor crudo: si
        el indicador se transforma antes de puntuar, sus anclas están en
        unidades de la banda y hay que traerlas con la inversa declarada."""
        if indicador in self.anclas:
            ancs = [float(x) for x, _ in self.anclas[indicador]]
        elif indicador in self.bandas:
            inf = float("inf")
            ancs = [a for b in self.bandas[indicador] for a in b[:2] if abs(a) != inf]
        else:
            return None
        t = self.transformaciones.get(indicador)
        if isinstance(t, tuple):
            ancs = [t[1](a) for a in ancs]
        return (max(ancs) - min(ancs)) if ancs else None

    def puntuable(self, indicador: str) -> bool:
        return indicador in self.bandas or indicador in self.anclas


def puntaje_de(valor, indicador: str, bandas_por_indicador: dict,
               anclas_por_indicador: dict | None = None,
               transformaciones_por_indicador: dict | None = None) -> float:
    """Puntaje de banda de UN indicador, a partir de su valor CRUDO.

    Único camino de "valor de la serie" a "puntaje". Resuelve las dos cosas que
    hay que saber para puntuar, y que antes vivían separadas:

      1. QUÉ ESCALA. Algunos indicadores tienen anclas explícitas que NO
         coinciden con los puntos medios de sus bandas: `desequilibrio_monetario`
         con valor 75 da 18,3 puntos por bandas y 25 por anclas.
      2. SI EL VALOR SE TRANSFORMA ANTES. `rem_ipc_12m` se publica como
         expectativa ANUAL (24,2%) y se puntúa por su equivalente MENSUAL
         (1,82%), contra bandas mensuales.

    Las dos cosas se olvidaron en producción, tres veces entre las dos (ADR-0082
    documenta los casos). Mientras la información necesaria para puntuar viva en
    un lado y el acto de puntuar en otro, la próxima es cuestión de tiempo: acá
    están juntas, y el motor pasa por esta función.
    """
    anclas_por_indicador = anclas_por_indicador or {}
    transformaciones_por_indicador = transformaciones_por_indicador or {}
    if indicador in transformaciones_por_indicador:
        t = transformaciones_por_indicador[indicador]
        directa = t[0] if isinstance(t, tuple) else t
        valor = directa(float(valor))
    if indicador in anclas_por_indicador:
        return puntaje_desde_anclas(float(valor), anclas_por_indicador[indicador])
    return puntaje_interpolado(float(valor), bandas_por_indicador[indicador])


def sin_suspendidos(valores: dict, suspendidos: dict | set | None) -> dict:
    """Saca del cálculo los indicadores suspendidos, sin tocar la tabla de pesos.

    Un indicador suspendido **libera su peso**, y los que quedan en su dimensión
    se reparten ese hueco solos: es exactamente lo que `calcular_indice` ya hace
    con un indicador sin dato, así que suspender es hacerlo ver como ausente
    (ADR-0245).

    La alternativa —borrarlo de `DIMENSIONES_*` y reescribir a mano los pesos de
    sus pares— es la que se usó en ago-2026 para `masa_salarial`. Funciona, pero
    tiene dos costos: los pesos renormalizados quedan escritos como si fueran de
    diseño, y reponer el indicador obliga a recalcular los originales de memoria.
    Acá el peso de diseño sigue a la vista y reponerlo es sacar una línea.
    """
    if not suspendidos:
        return valores
    return {k: v for k, v in valores.items() if k not in suspendidos}


def indicadores_vigentes(dimensiones: dict, suspendidos: dict | set | None) -> dict:
    """{dimensión: {indicador: peso}} de lo que HOY puntúa (ADR-0245).

    Desde que suspender dejó de borrar el indicador de `DIMENSIONES_*`, esa
    tabla ya no contesta «¿esto puntúa?»: contesta «¿cuánto pesaría si
    puntuara?». Todo lo que necesite lo primero —el generador de manuales, las
    matrices de redundancia, los tests que hablan de componentes vivos— tiene
    que pasar por acá, o va a documentar como componente algo que no lo es.

    Los pesos que devuelve son los de DISEÑO, sin renormalizar: quien necesite
    los efectivos los tiene en el resultado de `calcular_indice`.
    """
    fuera = set(suspendidos or ())
    out = {}
    for dkey, dim in dimensiones.items():
        vivos = {i: p for i, p in dim["indicadores"].items() if i not in fuera}
        if vivos:
            out[dkey] = vivos
    return out


def pesos_con_bloques(pesos: dict, pesos_diseno: dict, bloques=()) -> dict:
    """Pesos de los presentes con los BLOQUES aplicados (ADR-0428, 14-nov-2026):
    si falta un miembro de un bloque, su peso de diseño se reparte entre los
    miembros presentes en proporción a sus pesos, en vez de irse al resto de la
    dimensión. `pesos` son los de los presentes (pueden venir perturbados, como
    en sensibilidad.py); `pesos_diseno`, la tabla completa de la dimensión."""
    out = dict(pesos)
    for bloque in bloques:
        en_bloque = [k for k in bloque if k in out]
        if en_bloque and len(en_bloque) < len(bloque):
            total = sum(pesos_diseno[k] for k in bloque)
            vistos = sum(pesos_diseno[k] for k in en_bloque)
            for k in en_bloque:
                out[k] = out[k] * total / vistos
    return out


def puntaje_dimension(puntajes: dict, pesos: dict, grupos=()) -> tuple:
    """Puntaje de una dimensión y los indicadores que realmente entraron.

    Promedio ponderado de `puntajes` con `pesos` (se renormaliza sobre los
    presentes). Un GRUPO es un conjunto de indicadores que se cruzan con una
    regla propia en vez de promediarse (ADR-0375: la matriz de tipo de cambio
    real × términos del intercambio): entra a la dimensión con el peso que
    suman sus miembros y el puntaje de su `combinar`. Un grupo incompleto no se
    calcula —un promedio de lo que quede sería otro índice— y sus miembros
    presentes quedan afuera. Devuelve (puntaje | None, claves usadas).
    """
    claves = set(puntajes)
    for g in grupos:
        ids = set(g["indicadores"])
        if claves & ids and not ids <= claves:
            claves -= ids
    if not claves:
        return None, set()
    suma = sum(pesos[k] for k in claves)
    total = 0.0
    cubiertos: set = set()
    for g in grupos:
        ids = set(g["indicadores"])
        if ids <= claves:
            total += sum(pesos[k] for k in ids) / suma * g["combinar"]({k: puntajes[k] for k in ids})
            cubiertos |= ids
    for k in puntajes:
        if k in claves and k not in cubiertos:
            total += puntajes[k] * (pesos[k] / suma)
    return total, claves


def calcular_indice(valores: dict, ajustes: dict | None, bandas_por_indicador: dict,
                    dimensiones: dict, bandas_interpretacion: list,
                    interpretacion_legible: dict,
                    anclas_por_indicador: dict | None = None,
                    transformaciones_por_indicador: dict | None = None) -> dict | None:
    """Calcula el índice 0-100 a partir de {indicador: valor} (None se ignora).

    Renormaliza pesos ante faltantes: dentro de cada dimensión entre los
    indicadores presentes, y entre dimensiones si alguna queda vacía
    (consistente con el "ignorar ausencias" del resto del informe).

    Devuelve {valor, banda, banda_legible, dimensiones, ajustes_aplicados} o
    None si no hay ningún indicador del índice disponible. `peso_efectivo` por
    indicador es el peso final post-renormalización (suman 1.0 entre los
    presentes).
    """
    ajustes = ajustes or {}
    anclas_por_indicador = anclas_por_indicador or {}
    resultado_dims = {}
    ajustes_aplicados = []

    for dkey, dim in dimensiones.items():
        presentes = {}
        for ikey, peso in dim["indicadores"].items():
            valor = valores.get(ikey)
            if valor is None:
                continue
            p_banda = puntaje_de(
                valor, ikey, bandas_por_indicador, anclas_por_indicador,
                transformaciones_por_indicador
            )
            p_aplicado = p_banda
            if ikey in ajustes:
                p_aplicado = ajustes[ikey]["puntaje"]
                ajustes_aplicados.append({
                    "indicador": ikey,
                    "de": p_banda,
                    "a": p_aplicado,
                    "justificacion": ajustes[ikey].get("justificacion", ""),
                    "origen": ajustes[ikey].get("origen", "manual"),
                })
            presentes[ikey] = {"peso": peso, "puntaje_banda": p_banda,
                               "puntaje_aplicado": p_aplicado,
                               # valor crudo puntuado contra la banda: lo consumen
                               # el estudio de interpolación (ADR-0019, Decisión 3)
                               # y cualquier auditoría del snapshot
                               "valor": round(float(valor), 4)}
        if not presentes:
            continue
        # Un BLOQUE (ADR-0428, 14-nov-2026) es un conjunto de indicadores que
        # computan como uno solo: si falta alguno, su peso queda dentro del
        # bloque en vez de irse al resto de la dimensión. A diferencia de un
        # grupo, un bloque incompleto SÍ se calcula: es un promedio, no un cruce.
        # `peso` sigue siendo el de diseño (la cobertura de validacion_externa
        # mide contra él); el bloque sólo cambia el peso con que se calcula.
        pesos_calc = pesos_con_bloques({k: i["peso"] for k, i in presentes.items()},
                                       dim["indicadores"], dim.get("bloques", ()))
        puntaje_dim, usados = puntaje_dimension(
            {k: i["puntaje_aplicado"] for k, i in presentes.items()},
            pesos_calc, dim.get("grupos", ()))
        if puntaje_dim is None:
            continue
        presentes = {k: i for k, i in presentes.items() if k in usados}
        suma_pesos = sum(pesos_calc[k] for k in presentes)
        for k, info in presentes.items():
            info["peso_renorm"] = pesos_calc[k] / suma_pesos
        resultado_dims[dkey] = {
            "nombre": dim["nombre"],
            "peso": dim["peso"],
            "puntaje": round(puntaje_dim, 1),
            "indicadores": presentes,
        }

    if not resultado_dims:
        return None

    suma_dim = sum(d["peso"] for d in resultado_dims.values())
    indice = 0.0
    for d in resultado_dims.values():
        d["peso_efectivo"] = round(d["peso"] / suma_dim, 4)
        indice += d["puntaje"] * d["peso"] / suma_dim
        for info in d["indicadores"].values():
            info["peso_efectivo"] = round(info["peso_renorm"] * d["peso"] / suma_dim, 4)
            del info["peso_renorm"]
    indice = round(indice, 1)

    etiqueta = banda_interpretacion(indice, bandas_interpretacion)
    return {
        "valor": indice,
        "banda": etiqueta,
        "banda_legible": interpretacion_legible[etiqueta],
        "dimensiones": resultado_dims,
        "ajustes_aplicados": ajustes_aplicados,
    }
