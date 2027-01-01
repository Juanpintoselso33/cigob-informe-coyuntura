"""ITVC-B100 — Índice de Tensión del Cinturón de Vida Cotidiana (base 100).

Implementa el "ITVC — versión base 100" (Fundación CIGOB, doc 260702 vida
cotidiana, jul-2026): un índice de SEGUIMIENTO DE GESTIÓN. Los componentes se
rebasean a 100 = promedio del 4º trimestre de 2023, con una excepción vigente:
`peso_tarifas` usa umbrales internacionales de 10% para agua+energía y 5% para
transporte, para no tomar como normal el precio subsidiado de 2023 (ADR-0235).
El ITVC es el promedio ponderado directo de esos índices.

    ITVC > 100 = condiciones por encima de la referencia compuesta
    ITVC < 100 = condiciones por debajo de la referencia compuesta

A diferencia del ITCM/ITCG no hay tablas de bandas: los componentes entran
como índices continuos (la banda solo interpreta el resultado agregado).

La estructura vigente tiene seis dimensiones y contiene modificaciones
documentadas mediante ADR respecto de los cinco pesos del documento original.
DIMENSIONES_ITVC declara pesos nominales; las suspensiones renormalizan los
componentes activos sin cambiar el peso de su dimensión. Polaridades:
las fórmulas de rebase viven en descargar_series (series itvc por
componente) y en publicar (componentes sin serie histórica); acá solo se
agrega, renormaliza e interpreta.

La tensión 0-10 del informe se deriva LINEAL de la escala del doc (decisión
del usuario, jul-2026): tensión = 5 − (ITVC − 100) × 0,2, con tope [0, 10].
Calza exacto: ITVC 110 → 3 · 105 → 4 · 100 → 5 · 95 → 6 · 85 → 8.

Overrides del analista: data/vida/ajustes_itvc.json ({indicador: {puntaje,
justificacion, vigente_hasta}}, mismo mecanismo que ITCM/ITCG — acá el
"puntaje" pisa el índice base-100 del componente).
"""
import math
from datetime import datetime

import parametrica

INF = float("inf")


def alta_proporcional(previos: dict, nuevo: str, peso: float) -> dict:
    """Alta de un componente con CESIÓN PROPORCIONAL de los que ya estaban.

    Es la regla que el cinturón viene aplicando en cada alta —ADR-0130 (35%),
    ADR-0112 (20%), ADR-0153 (25%), ADR-0219 (10%), ADR-0223 (2%), ADR-0225
    (20%)— y hasta ahora se aplicaba a mano, dejando en el código los decimales
    ya multiplicados. Escrita así, la regla se lee en el código en vez de
    quedar implícita en un comentario al lado de cuatro números.

    Que sea una función y no una constante importa por un motivo concreto: los
    pesos previos de una dimensión cambian cuando entra o se funde otro
    componente, y unos decimales calculados a mano quedan inválidos en silencio
    apenas eso pasa. Acá la cesión se recalcula sobre lo que efectivamente haya.

    Los previos ceden un factor (1 − peso) y **conservan su orden relativo**,
    que es la parte que hace que el alta no sea una recalibración encubierta:
    ninguno de los que estaban cambia lo que aporta EN RELACIÓN a los otros.
    El peso NOMINAL de la dimensión no se toca nunca en una alta.
    """
    if not 0.0 < peso < 1.0:
        raise ValueError(f"peso fuera de rango: {peso}")
    if nuevo in previos:
        raise ValueError(f"{nuevo} ya está en la dimensión")
    factor = 1.0 - peso
    out = {k: round(v * factor, 4) for k, v in previos.items()}
    out[nuevo] = peso
    return out

# Dimensiones y pesos del doc 260702 (sección III). Las claves de indicador
# son las HISTÓRICAS del cinturón vida (mapeo componente→clave en el ADR-0018):
# I_SRC→brecha_salario_cbt · I_IFL→informalidad · I_IA→ipc_alimentos ·
# I_PT→peso_tarifas · I_EC→endeudamiento_familiar · I_IPI→mortalidad_pymes ·
# I_ISC→despacho_cemento · I_SD→subocupacion_demandante · I_ICC→icc_utdt ·
# I_HD→inseguridad · I_CC→consumo_carne · I_PM→patentamiento_motos.
DIMENSIONES_ITVC = {
    "ingresos": {
        # ADR-0115: recibe consumo_carne y patentamiento_motos, que estaban en
        # la dimensión de percepción sin medir percepción. Sus propias fichas
        # los definen como proxies de poder de compra, y la matriz de
        # redundancia lo confirmó (ADR-0108): motos correlaciona −0,974 con la
        # mora y +0,770 con el salario, y sólo +0,442 con el ICC.
        "nombre": "Ingresos",
        # ADR-0214: baja de 0,3725 a 0,2806 porque `informalidad` se fue a la
        # dimensión de empleo. NO es una recalibración: el peso que se va es
        # exactamente el peso EFECTIVO que el indicador ya tenía (9,19% del
        # índice), así que ninguno de los que quedan cambia lo que aporta y el
        # ITCIS no se mueve. Los nominales de acá se derivan de esos efectivos.
        "peso": 0.2016,   # 0,2806 hasta ADR-0373
        # ADR-0153: entra `pobreza_nowcast` con 25%. Hasta el 30-jul-2026 era una
        # card VISIBLE que no puntuaba, o sea el patrón de "contexto" que el
        # editor dio de baja: no había tercera opción entre entrar al índice e ir
        # a los ocultos.
        #
        # Entra acá y no en macro porque las seis dimensiones del ITCM son
        # condiciones de la economía (estabilidad monetaria, viabilidad fiscal,
        # financiamiento, actividad, competitividad, inversión) y la pobreza no
        # es ninguna: es el resultado social que este cinturón ya mide.
        #
        # EL PESO, fijado antes de mirar el efecto: la pobreza cubre lo que el
        # indicador de salario NO puede ver. `brecha_salario_cbt` compara salario
        # REGISTRADO contra canasta, así que sólo alcanza al empleo formal;
        # pobreza cuenta personas, incluidos los hogares informales y los que no
        # viven de un salario. Esa población es del orden de la que mide
        # `informalidad` (32,9% de la dimensión), así que el peso va en esa banda
        # y por debajo del ancla salarial. 25% es el número redondo de la banda.
        # Los cuatro previos ceden proporcionalmente (×0,75) y conservan su orden.
        #
        # NO es redundante con la brecha salarial, y está medido: r = +0,150 en
        # la matriz publicada (n = 19). Era el solapamiento que había que
        # descartar —los dos comparan ingreso contra canasta— y no aparece.
        #
        # Pero la matriz señala otra cosa que este razonamiento no anticipaba, y
        # queda anotada acá y no sólo en el ADR: en NIVELES la pobreza pasa el
        # umbral de 0,7 con cuatro componentes de otras dimensiones —mora
        # (−0,897), motos (+0,892), empleo registrado (−0,821) e índice líder
        # (−0,748)—. No es una anomalía suya: el cinturón entero muestra 24 pares
        # altos en niveles y ninguno al destendenciar (r medio 0,413 → 0,199), y
        # eso ya está documentado como época en común (ADR-0108). Lo que sí es
        # propio de la pobreza es que sus pares se miden sobre 19 meses y no 32,
        # así que son los menos asentados de la matriz.
        #
        # Por eso entra a ESTA dimensión, donde el solapamiento queda explícito y
        # los pesos lo absorben, y no como dimensión aparte fingiendo
        # independencia.
        # ADR-0223: entra `patentamiento_autos` con 2%, exactamente el peso de
        # las motos. Es el espejo del componente que ya estaba y el peso igual
        # es la única asignación que no afirma, sin haberlo medido, cuál de los
        # dos vehículos dice más del bolsillo. Los cuatro previos ceden
        # proporcionalmente (×0,98) y conservan su orden relativo — la regla de
        # ADR-0130/0153. El peso NOMINAL de la dimensión no se toca.
        #
        # Sobre las series SIN recortar correlacionan +0,894 en niveles y
        # +0,368 en primeras diferencias: el nivel alto es la época en común que
        # ADR-0108 ya documentó para todo el cinturón, no señal repetida. Y
        # desde dic-2025 se separan — autos cae de 136,1 a 125,5 mientras motos
        # sube de 138,2 a 170,5—, que es exactamente lo que una sola de las dos
        # series no podía mostrar.
        #
        # OJO al leer la matriz de redundancia publicada, que dice +0,978 y
        # +0,801 para este par: mide los componentes DESPUÉS del techo de 140, y
        # motos está clavada ahí desde ene-2026, así que el techo borra el tramo
        # en que las dos se separan. Es el único par del cinturón por encima de
        # 0,7 al destendenciar y está declarado en el ADR, con el motivo.
        # ADR-0224: los dos componentes de vehículos se funden en
        # `motorizacion_total`, que toma su peso combinado (0,0196 + 0,0200)
        # SIN tocar a los otros tres. Autos y motos siguen relevándose: son los
        # Componentes A y B de la matriz A×B que explica el color, igual que la
        # vacuna dentro del total de carnes.
        #
        # El motivo es el mismo que en ADR-0217. Con las dos series por
        # separado, una suba de motos admite dos lecturas opuestas —el hogar
        # accedió a su primer vehículo, o bajó de categoría— y el índice no
        # tiene con qué distinguirlas. ADR-0271 rectifica la inferencia de que
        # el total sí las separaría: un flujo agregado creciente es compatible
        # con sustitución en algunos hogares y primeras compras en otros.
        #
        # ADR-0225: entra `consumo_supermercados` con 20%, aplicando la regla
        # de cesión proporcional sobre lo que HAYA en la dimensión — por eso se
        # llama a `alta_proporcional` en vez de dejar acá los decimales ya
        # multiplicados. Los previos ceden ×0,80 y conservan su orden relativo.
        # El peso NOMINAL de la dimensión no se toca.
        #
        # Y esto es exactamente el caso que la función existe para sobrevivir:
        # el alta se escribió cuando la dimensión tenía cinco componentes —los
        # dos vehículos por separado— y ADR-0224 los fundió en el medio. Con los
        # decimales calculados a mano, el merge habría dejado pesos que no suman
        # uno sin que nada avisara; con la regla escrita como regla, la cesión
        # se recalculó sola sobre los cuatro que quedaron.
        #
        # POR QUÉ 20%, fijado antes de mirar el efecto. En esta dimensión
        # `brecha_salario_cbt` mide la CAPACIDAD de comprar y `pobreza_nowcast`
        # cuenta a quién no le alcanza; las dos son estructurales. Los únicos
        # rastros de compra REALIZADA eran la carne y la motorización, que
        # juntos no llegan al 8% de la dimensión y miran una proteína y los
        # vehículos. El supermercado mide la canasta cotidiana entera y con 113
        # meses de historia, así que tiene que pesar bastante más que esos dos
        # y bastante menos que las dos estructurales. 20% es el número redondo
        # de esa banda.
        #
        # ES EL ÚNICO COMPONENTE QUE MIDE VOLUMEN EFECTIVAMENTE COMPRADO. Los
        # otros miden ingreso, precio, empleo, mora, percepción o victimización.
        # Medido antes de incorporarlo: el 43% de su nivel y el 82% de su
        # movimiento mes a mes NO los reproducen las seis dimensiones juntas.
        #
        # Venía de ser el ANCLA de validación externa (ADR-0155) y por eso sale
        # del panel en el mismo movimiento: es la regla que sacó al ICC. Un
        # indicador no puede ser componente y juez del mismo índice.
        #
        # El par que hay que declarar, y no esconder: contra `pobreza_nowcast`
        # da −0,758 en NIVELES (n=20) y −0,093 al destendenciar. Queda por
        # debajo de tres de los cinco pares altos que la pobreza YA tiene, y la
        # matriz del cinturón tiene 42 pares sobre 0,7 sobre 136 — es la época
        # en común de ADR-0108, no señal repetida. En primeras diferencias, que
        # es donde se cuenta dos veces lo que se promedia, su máximo contra
        # cualquier componente es +0,345.
        # ADR-0322: `consumo_carnes_total` se separa en dos componentes que
        # puntúan cada uno por su cuenta — la carne vacuna sola y el resto
        # (aviar+porcina) — y el 0,0392 nominal se reparte SIN tocar a nadie
        # más, en la proporción con la que cada carne pesaba en el total al
        # 4T-2023 (52,3% vacuna / 47,7% resto, medido sobre la faena INDEC
        # rebaseada): 0,0392 × 0,523 ≈ 0,0205 y 0,0392 × 0,477 ≈ 0,0187.
        # Repartir así, y no 50/50, evita que la composición real de lo que se
        # resta del "total" quede subrepresentada. Los cuatro dígitos exactos
        # (0,0205/0,0187 y no 0,0204/0,0188) son los que hacen que la cesión
        # ×0,80 de más abajo, redondeada a 4 decimales EN CADA COMPONENTE por
        # separado, siga sumando exactamente 1,0 en la dimensión — con
        # 0,0204/0,0188 la suma da 0,9999 por el redondeo independiente.
        # ADR-0339 (revisión de Luis, 23-sep-2026): lo que se pidió era el
        # TOTAL de las tres carnes y, aparte, la vacuna como indicador
        # aspiracional. Puntúan `consumo_carnes_total` y `consumo_carne_vacuna`,
        # mitad y mitad del mismo 0,0392; `consumo_carnes_otras` sale del
        # índice. La vacuna entra dos veces —dentro del total y sola— A
        # PROPÓSITO: es lo que la vuelve aspiracional. 0,0196/0,0196 siguen
        # sumando 1,0 tras las dos cesiones redondeadas a 4 decimales.
        # ADR-0328: entra `ratio_motos_autos` con 2,5%, cesión proporcional
        # sobre los seis que ya había (ADR-0130/0153, `alta_proporcional`).
        # Motos por cada auto patentado, INVERTIDO — más motos por auto es
        # DETERIORO (confirmado por el usuario): `motorizacion_total` cuenta
        # patentamientos como señal positiva sin distinguir de qué categoría
        # vienen, y el ratio existe justamente para detectar que ese
        # crecimiento sea un corrimiento hacia el vehículo más barato y no una
        # mejora pareja. El peso queda por debajo del que le queda a
        # `motorizacion_total` tras esta misma cesión (~3,1%): es un control
        # sobre la composición del mismo flujo que ya puntúa, no un dominio
        # nuevo, y no debería pesar más que el total que controla. 2,5% (no
        # 3%) es el valor exacto con el que las dos cesiones encadenadas —
        # ×0,80 de `consumo_supermercados` y ×0,975 de ésta— siguen sumando
        # 1,0 redondeando cada componente a 4 decimales por separado, mismo
        # requisito que fijó los decimales de ADR-0322.
        #
        # CORRECCIÓN (revisión adversarial post-merge, ver ADR-0328): "control
        # sobre la composición" es el mismo encuadre que ADR-0321 corrigió para
        # `recaudacion`/IVA-DGI en el ITCM — es una DESCOMPOSICIÓN del mismo
        # flujo que `motorizacion_total`, no un control independiente. Medido:
        # r = +0,40 en niveles pero r = −0,251 en la matriz de redundancia
        # publicada (que correlaciona MOVIMIENTOS, no niveles) — el mismo boom
        # de motos empuja a `motorizacion_total` hacia el verde y al ratio
        # hacia el rojo EN SIMULTÁNEO, en la misma dimensión: no es doble
        # conteo, es auto-cancelación parcial. El peso de 2,5% (0,7% del
        # ITCIS) ya la acota en magnitud absoluta; no se rediseña el reparto
        # de pesos en esta corrección porque hacerlo exigiría remover una de
        # las dos vistas, y las dos preguntas —nivel del flujo, composición
        # del flujo— siguen siendo dos preguntas distintas (ver ADR-0328).
        #
        # ADR-0373 (revisión de Luis del 22-oct-2026): la dimensión se parte en
        # dos. «Ingresos» queda con el salario y la pobreza, que dicen si el
        # ingreso alcanza; «Consumo» con lo que efectivamente se compra. El
        # reparto conserva el peso efectivo de cada componente: la dimensión de
        # 0,2806 se divide por la parte que ya sumaban adentro —salario y
        # pobreza, 0,4648 + 0,2537 = 0,7185 → 0,2016; el resto, 0,0790— y los
        # pesos internos son los de antes reescalados a cada mitad. El índice
        # de impacto social no se mueve más que por redondeo.
        "indicadores": {"brecha_salario_cbt": 0.6469,
                        "pobreza_nowcast": 0.3531},
    },
    "consumo": {
        "nombre": "Consumo",
        # ADR-0373: los rastros de compra realizada que estaban en
        # «Ingresos y consumo» (ADR-0115, 0223, 0224, 0225, 0328, 0339). Los
        # pesos son los internos de antes divididos por 0,2815, su suma, y
        # redondeados a cuatro decimales cerrando en 1,0 con el supermercado.
        "peso": 0.0790,
        # ADR-0459 (propuesta de Luis, 26-dic-2026): entran nafta y luz por
        # habitante con 10% cada una, «sin cambiar los ponderadores»: el peso
        # de la dimensión queda en 0,0790 y los cinco de antes ceden en
        # proporción (×0,80), redondeados a cuatro decimales cerrando en 1,0
        # con el supermercado.
        "indicadores": {"consumo_supermercados": 0.5542,
                        "motorizacion_total": 0.0878,
                        "ratio_motos_autos": 0.0710,
                        "consumo_carnes_total": 0.0435,
                        "consumo_carne_vacuna": 0.0435,
                        "consumo_naftas": 0.10,
                        "consumo_electricidad": 0.10},
    },
    "precios": {
        "nombre": "Presión de precios",
        "peso": 0.25,
        # ADR-0235 cambia la VARIABLE y el ancla de `peso_tarifas`, no su lugar
        # en el índice: pasa de IPC Regulados/RIPTE contra 4T-2023 a la canasta
        # efectiva del IIEP contra umbrales internacionales por rubro.
        # Conserva el 45% interno fijado antes de esta corrección.
        # ADR-0386 (reunión del 26-oct-2026): entra `alquiler_udesa_real`, el
        # alquiler pedido de los avisos de UdeSA - Mercado Libre deflactado por
        # el IPC. La reunión dejó alimentos y servicios públicos como estaban,
        # así que NO se les cede nada: el 20% que ADR-0111 fijó para el costo de
        # la vivienda (un tercio de los hogares urbanos es inquilino) se reparte
        # mitad y mitad entre las dos miradas del mismo gasto —el alquiler que
        # releva el IPC, que sigue contratos vigentes, y el de los avisos
        # nuevos—. El peso de la dimensión (0,25) y el de alimentos (0,35) y
        # tarifas (0,45) no se tocan.
        "indicadores": {"ipc_alimentos": 0.35, "peso_tarifas": 0.45,
                        "alquiler_real": 0.10, "alquiler_udesa_real": 0.10},
    },
    "vulnerabilidad": {
        "nombre": "Vulnerabilidad financiera",
        "peso": 0.10,
        # ADR-0154: SALE `endeudamiento_familiar` y la dimensión queda apoyada
        # en la mora sola. ADR-0067 había dejado el 50/50 declarado como
        # "provisorio, sujeto a revisión editorial"; ésta es esa revisión.
        #
        # Se va por tres motivos, y el tercero es el que decide:
        #
        # 1. Es redundante. Participa en 6 de los 24 pares altos del cinturón y
        #    su tope es r = +0,943 contra `brecha_salario_cbt`, que es el
        #    componente MÁS PESADO del índice (17,06%). También +0,919 con
        #    alimentos y −0,858 con alquiler.
        # 2. Es el único componente clavado en el techo de winsorización: índice
        #    crudo 171,5 recortado a 140.
        # 3. Y el signo es equívoco. El índice NO está invertido: mide el stock
        #    real de crédito de consumo de familias y lee que crezca como
        #    "acceso al crédito" (así lo dice el fetcher). Con la deuda real
        #    +71,5% sobre la base y la mora multiplicada por 5,6 en el mismo
        #    período, esa lectura no se sostiene: no es más acceso, es consumo
        #    financiado con crédito que no se paga. Y el efecto sobre el tablero
        #    era concreto — el componente en 140 promediaba contra la mora en
        #    17,2 y dejaba la dimensión en 78,6, o sea que TAPABA la señal que
        #    la dimensión existe para dar.
        #
        # ADR-0231: entra la carga del servicio de deuda de los hogares. La
        # mora mide incumplimiento ya materializado; la carga CDF/MS mide qué
        # parte de la masa salarial registrada queda comprometida antes del
        # atraso. En niveles comparten la crisis (+0,883), pero en cambios
        # mensuales apenas +0,182: no es la misma señal repetida. Parte con
        # 30% porque el BCRA la actualiza en lotes semestrales; la mora conserva
        # 70% por ser mensual, directa y más fresca. El peso NOMINAL de la
        # dimensión no cambia.
        "indicadores": {"mora_familias": 0.70,
                        "carga_servicio_deuda_hogares": 0.30},
    },
    "empleo": {
        "nombre": "Empleo",
        # ADR-0214: sube de 0,15 a 0,2419 al recibir `informalidad` con su peso
        # efectivo intacto (9,19%). Pasa a ser la segunda dimensión del índice,
        # y eso es la consecuencia buscada: la informalidad es una condición
        # del EMPLEO —de qué tipo de empleo se consigue—, no del ingreso, y
        # medirla acá es lo que ADR-0033 dejó anotado como pendiente cuando
        # observó que "la informalidad vive en Ingresos".
        "peso": 0.2419,
        # ADR-0112: entra indice_lider con 20%. La dimensión se llama
        # prospectiva pero sus tres componentes describen lo que YA pasó (IPI e
        # ISAC son contemporáneos, la subocupación llega con dos trimestres de
        # rezago). El Índice Líder de la UTDT está construido para anticipar
        # puntos de giro, y es el único componente del cinturón que mira
        # adelante. Los tres existentes ceden proporcionalmente (×0,8),
        # conservando su orden relativo. El peso NOMINAL de la dimensión no se
        # toca.
        #
        # ADR-0130 (2026-07-25): entra `empleo_registrado` con 35% y pasa a ser
        # el componente principal. La dimensión se llamaba "empleo" y NINGUNO de
        # sus cuatro componentes medía empleo: mortalidad_pymes es un proxy de
        # producción (IPI), despacho_cemento uno de construcción (ISAC),
        # subocupacion_demandante mide gente que trabaja poco y busca más, y el
        # líder anticipa giros. El dato directo —asalariados registrados del sector privado,
        # SIPA, mensual— existía y no se estaba usando.
        #
        # Los cuatro existentes ceden proporcionalmente (×0,65) y conservan su
        # orden relativo, mismo procedimiento que ADR-0112. El peso NOMINAL de
        # la dimensión no se toca.
        #
        # ADR-0154: SALE `indice_lider`, y por un motivo distinto al de
        # `endeudamiento_familiar` — el líder NO es redundante (participa en 2
        # de los 24 pares altos, y uno de los dos es justamente con
        # endeudamiento, que se va en el mismo cambio). Se va porque mide otra
        # cosa: es un índice de ciclo macroeconómico construido para anticipar
        # puntos de giro de la ACTIVIDAD, no una condición de la vida cotidiana
        # de los hogares. Era el argumento de ADR-0112 para incorporarlo —"el
        # único componente que mira adelante"— y sigue siendo cierto; lo que
        # cambió es que mirar adelante no lo vuelve parte de este cinturón.
        #
        # No se descarta: pasa a VALIDADOR EXTERNO del ITCM, que es donde su
        # naturaleza encaja, y ahí funciona mejor que el validador que macro
        # tenía (ver ADR-0154 y `correlaciones_itcm`).
        #
        # Los cuatro que quedan ABSORBEN proporcionalmente (÷0,87), regla
        # simétrica de la de las altas, conservando el orden relativo.
        # `informalidad` es el componente más pesado, por encima de
        # `empleo_registrado`, que ADR-0130 había puesto como principal. Es
        # aritmética del traslado —trae 9,19% y el registrado tiene 6,04%—, no
        # una decisión de jerarquía: los dos miden empleo desde los dos lados,
        # cuánto hay y de qué calidad es.
        # ADR-0219: entra `trabajo_independiente` con 10% y los cinco previos
        # ceden proporcionalmente (×0,90), conservando su orden relativo. Es la
        # contracara de `mortalidad_pymes`: una PyME que cierra y reaparece como
        # gente facturando por su cuenta no es lo mismo que una que desaparece.
        # ADR-0383 (reunión del 26-oct-2026): la dimensión «Prospectivas de
        # empleo» pasa a llamarse «Empleo» y se replantea. Entra `ocupacion_eph`
        # —variación interanual de la tasa de empleo de la EPH continua— como
        # principal (60% de lo que puntúa), y `informalidad` queda con el 40%
        # mientras se decide su suerte (el documento de Luis dice «analizar»).
        # Salen, SUSPENDIDOS (ver INDICADORES_SUSPENDIDOS), empleo registrado,
        # empleadores PyME, subocupación demandante, trabajo independiente y
        # construcción. `informalidad` conserva su 0,3419 intacto; el nuevo
        # entra con 0,5128 (= 1,5 × 0,3419, la relación 60/40) y los cinco
        # suspendidos ceden proporcionalmente (×0,2208) para que la tabla siga
        # sumando 1. Con ellos fuera del cálculo el peso NOMINAL de la
        # dimensión (0,2419) no se toca, así que ninguna otra dimensión se mueve.
        "indicadores": {"ocupacion_eph": 0.5128, "informalidad": 0.3419,
                        "empleo_registrado": 0.0496, "mortalidad_pymes": 0.0326,
                        "despacho_cemento": 0.0297, "subocupacion_demandante": 0.0113,
                        "trabajo_independiente": 0.0221},
    },
    "percepcion": {
        # ADR-0115. Antes se llamaba "confianza" y mezclaba tres cosas: ADR-0110
        # arregló el rótulo, esto arregla la estructura. Quedan sólo las dos
        # medidas de ánimo: una encuestada (ICC) y una revelada por conducta de
        # búsqueda (Trends). Consumo se fue a `ingresos` y seguridad a su propia
        # dimensión.
        #
        # ADR-0314: SALE `icc_utdt`. Un indicador no puede ser componente y
        # juez del mismo índice a la vez —la misma regla que sacó a
        # `indice_lider` del ITCM (ADR-0154) y a `consumo_supermercados` del
        # ancla del ITCIS (ADR-0225)— y hasta acá el ICC era las dos cosas:
        # componía la dimensión Y `validacion_externa.py` documentaba en su
        # docstring que por eso NO podía usarlo como ancla. Sacarlo es lo que
        # se la habilita (ver validacion_externa.COMPONENTES y el bloque
        # "ITCIS vs ICC").
        #
        # `sentimiento_digital` sigue suspendido desde ADR-0248 (r adversa
        # contra Ipsos y el propio ICC), así que la dimensión queda sin NINGÚN
        # indicador activo: el motor la salta entera (`if not presentes:
        # continue`) y su 8,25% nominal se redistribuye proporcionalmente
        # entre las cinco dimensiones restantes — el mismo mecanismo de
        # renormalización que ya usa cualquier mes con datos faltantes, sin
        # código nuevo. Medido contra el snapshot del 15-sep-2026: ITVC 93,0 →
        # 93,1 (+0,1), tensión 6,4 → 6,4 (no se mueve al redondeo de una
        # decimal). El peso NOMINAL de la dimensión no se toca — sigue
        # declarado para que quede a la vista que la dimensión está vacía por
        # decisión, no por olvido, y para que un futuro componente de
        # confianza (ver ADR-0314) tenga dónde entrar sin inventar una
        # dimensión nueva.
        # ADR-0345 (7-oct-2026): entra la confianza en el Gobierno de la UTDT
        # (`icg_utdt`), el componente de confianza para el que se dejó
        # reservada esta dimensión. Parte en 0,5/0,5 con `sentimiento_digital`,
        # que sigue suspendido: el mecanismo de ADR-0245 lo saca del cálculo y
        # el ICG absorbe su mitad, así que hoy pesa el 8,25% entero. Si el
        # sentimiento reingresa, el reparto lo fija su propio ADR.
        "nombre": "Confianza y percepción",
        "peso": 0.0825,
        "indicadores": {"icg_utdt": 0.5, "sentimiento_digital": 0.5},
    },
    "seguridad": {
        # ADR-0115. Dimensión propia porque la victimización no es percepción ni
        # consumo: es un hecho.
        #
        # LIMITACIÓN QUE ESTO CIERRA (ADR-0327): hasta acá quedaba con UNA sola
        # pata, el defecto que ADR-0076 ya había corregido en la dimensión de
        # actividad ("el 11% del índice cuelga de un solo dato"). Entran dos
        # componentes del SNIC —homicidios y robos, por NOMBRE y con la
        # `tasa_hechos` que la propia fuente calcula (ADR-0324)— que NO
        # reemplazan al IVI: son complementarios, no redundantes. El IVI es
        # MENSUAL y capta delito denunciado y no denunciado (cifra negra); el
        # SNIC es ANUAL y capta sólo lo denunciado, pero por tipo específico —
        # el IVI no distingue homicidio de hurto.
        #
        # El rezago anual NO descalifica: ya hay tres indicadores vigentes en
        # el snapshot con 244 días de rezago del dato (`velocidad_resolucion`,
        # `iaf_transferencias`, `protocolo_antipiquetes`) y dos con 243
        # (`informalidad`, `subocupacion_demandante`) — el argumento usado
        # ayer para dejar el SNIC fuera del índice ("es anual, no puede
        # puntuar en un tablero mensual") es falso y queda revertido acá
        # (ADR-0327 corrige a ADR-0324/0325).
        #
        # Homicidios y robos NO se promedian entre sí: el homicidio casi no
        # tiene subregistro (hay un cuerpo) y el robo depende de que la
        # víctima denuncie, así que son señales de calidad distinta y entran
        # como dos componentes separados (`alta_proporcional` dos veces).
        # Pesos: inseguridad cede 30% a tasa_homicidios y el resultado cede
        # 15% a tasa_robos → 0,595 / 0,255 / 0,150. El IVI conserva la
        # mayoría por ser mensual y más fresco; homicidios pesa más que robos
        # porque es la medida más confiable del desglose (sin subregistro) y
        # porque la serie de robos tiene una limitación de calidad declarada
        # en su ficha (caída de 2025 inconsistente con Hurtos y Robos
        # agravados del mismo año — ver ficha y ADR-0327).
        "nombre": "Seguridad",
        "peso": 0.045,
        "indicadores": alta_proporcional(
            alta_proporcional({"inseguridad": 1.0}, "tasa_homicidios", 0.30),
            "tasa_robos", 0.15),
    },
}

# Lectura en palabras = el color del cinturón (revisión de Juan del 15-nov-2026,
# punto E). Era la escala de cinco tramos del documento original (85/95/105/110)
# y, con los cuatro tramos de ADR-0427, la frase y el color se contradecían en
# cuatro franjas (con 108, «mejora moderada» pintada de amarillo). Ahora hay una
# frase por color y la etiqueta sale del mismo `color_de_indice_base100` que
# pinta el cinturón: no pueden separarse. Esta tabla queda sólo para la ficha
# (los bordes 87,5 / 100 / 112,5). OJO: no usarla con
# parametrica.banda_interpretacion, que toma el borde por arriba (100 caería en
# «peor»); el borde va con el color: 100 es amarillo, 87,5 naranja, 112,5 verde.
_I_ROJO, _I_AMARILLO, _I_VERDE = (parametrica.indice_base100_de_tension(t)
                                  for t in reversed(parametrica.TENSIONES_DE_CORTE))
BANDAS_INTERPRETACION = [
    (-INF, _I_ROJO, "deterioro_sustancial"),
    (_I_ROJO, _I_AMARILLO, "peor_que_al_inicio"),
    (_I_AMARILLO, _I_VERDE, "igual_o_algo_mejor"),
    (_I_VERDE, INF, "mejora_sustancial"),
]
_LECTURA_DE_COLOR = {"rojo": "deterioro_sustancial", "naranja": "peor_que_al_inicio",
                     "amarillo": "igual_o_algo_mejor", "verde": "mejora_sustancial"}

INTERPRETACION_LEGIBLE = {
    "deterioro_sustancial": "Deterioro sustancial frente al inicio del mandato",
    "peor_que_al_inicio":   "Peor que al inicio del mandato",
    "igual_o_algo_mejor":   "Igual o algo mejor que al inicio del mandato",
    "mejora_sustancial":    "Mejora sustancial frente al inicio del mandato",
}

# VACÍA, y tiene que quedar vacía (ADR-0153).
#
# Era la lista de indicadores que el cinturón publicaba como card VISIBLE sin
# puntuar. Esa categoría —"card de contexto"— está DADA DE BAJA por decisión
# del editor: un indicador o entra al índice, o va a los ocultos del snapshot
# (el patrón de ADR-0022 / `*_OCULTOS` en publicar.py). No hay tercera opción,
# y por eso esto no se vuelve a poblar.
#
# Historia de los dos que estuvieron acá: sentimiento_digital salió al
# incorporarse al índice (ADR-0034) y pobreza_nowcast al entrar a la dimensión
# de ingresos (ADR-0153, que descarta ADR-0113 — el motivo de entonces era que
# el nowcast arranca en 2025 y no llega a la base 4T-2023; se resolvió tomando
# la base de la serie oficial del INDEC y declarando el desvío del empalme).
INDICADORES_CONTEXTO: list[str] = []

# ── Retirados del índice hasta rediseño (ADR-0245 fija el mecanismo) ────────
# Se sacan del CÁLCULO, no de la tabla de pesos: liberan su peso y los que
# quedan en la dimensión lo absorben solos. `publicar.py` los suma a
# VIDA_OCULTOS, así que tampoco se muestran (ADR-0154: si no puntúa, no es card).
INDICADORES_SUSPENDIDOS = {
    "empleo_registrado": {
        "dimension": "empleo",
        "desde": "2026-10",
        "desde_txt": "octubre de 2026",
        "adr": "0383",
        "por_que": "En la reunión del 26-oct-2026 se resolvió que la dimensión de empleo se mida con la ocupación de la EPH y no con el empleo registrado del SIPA, que sólo ve el trabajo formal asalariado privado. Se sigue relevando como archivo.",
        "condicion_reingreso": "Una decisión explícita del equipo que lo vuelva a poner en la dimensión de empleo, con su propio ADR.",
    },
    "mortalidad_pymes": {
        "dimension": "empleo",
        "desde": "2026-10",
        "desde_txt": "octubre de 2026",
        "adr": "0383",
        "por_que": "Fuera de la dimensión de empleo por decisión de la reunión del 26-oct-2026. Los empleadores PyME con cobertura de ART (SRT) no incluyen a los inscriptos sin personal a cargo, que es lo que se quería medir. Se sigue relevando como archivo.",
        "condicion_reingreso": "Una decisión explícita del equipo que lo vuelva a poner en la dimensión de empleo, con su propio ADR.",
    },
    "subocupacion_demandante": {
        "dimension": "empleo",
        "desde": "2026-10",
        "desde_txt": "octubre de 2026",
        "adr": "0383",
        "por_que": "Fuera de la dimensión de empleo por decisión de la reunión del 26-oct-2026: la dimensión pasa a medir cuánta gente trabaja (ocupación EPH). Se sigue relevando como archivo.",
        "condicion_reingreso": "Una decisión explícita del equipo que lo vuelva a poner en la dimensión de empleo, con su propio ADR.",
    },
    "trabajo_independiente": {
        "dimension": "empleo",
        "desde": "2026-10",
        "desde_txt": "octubre de 2026",
        "adr": "0383",
        "por_que": "Fuera de la dimensión de empleo por decisión de la reunión del 26-oct-2026. Mide la composición del empleo registrado, no cuánta gente trabaja. Se sigue relevando como archivo.",
        "condicion_reingreso": "Una decisión explícita del equipo que lo vuelva a poner en la dimensión de empleo, con su propio ADR.",
    },
    "despacho_cemento": {
        "dimension": "empleo",
        "desde": "2026-10",
        "desde_txt": "octubre de 2026",
        "adr": "0383",
        "por_que": "Fuera del índice por decisión de la reunión del 26-oct-2026: la construcción no es empleo y la dimensión pasa a medir la ocupación EPH. Se sigue relevando como archivo.",
        "condicion_reingreso": "Una decisión explícita del equipo que lo vuelva a poner en la dimensión de empleo, con su propio ADR.",
    },
    "sentimiento_digital": {
        "dimension": "percepcion",
        "desde": "2026-08",
        "desde_txt": "agosto de 2026",
        "adr": "0248",
        "por_que": "El volumen de búsquedas no identifica valencia. La "
                   "aritmética era estable y la validación externa, adversa: "
                   "r = −0,788 contra Ipsos post-base, r = −0,126 en niveles y "
                   "+0,082 en cambios contra el ICC de la UTDT en 59 meses, y "
                   "34 de 42 ventanas móviles de 18 meses con el signo opuesto "
                   "al esperado. Buscar «inflación» no dice si a uno le "
                   "preocupa o le alegra.",
        "condicion_reingreso": "Términos o topics predeclarados, varios "
                               "vintages congelados, encuesta objetivo definida "
                               "y validación temporal fuera de muestra. No vale "
                               "reusar la correlación favorable de una canasta "
                               "anterior para validar la actual.",
    },
}


def banda_interpretacion(itvc: float) -> str:
    return _LECTURA_DE_COLOR[parametrica.color_de_indice_base100(itvc)]


def tension_de_itvc(itvc: float) -> float:
    """Tensión 0-10 del cinturón, lineal sobre la escala del doc:
    5 − (ITVC − 100) × 0,2, acotada a [0, 10]."""
    return round(min(10.0, max(0.0, 5.0 - (itvc - 100.0) * 0.2)), 1)


# Desde dónde cuenta la tensión de cada rubro de la canasta IIEP (% del
# salario, referencias internacionales de ADR-0235). NO son el borde del verde:
# cada punto arriba suma 2 de tensión, y el verde llega hasta el primer corte
# del semáforo (tensión 2,5 desde ADR-0427).
REFERENCIA_TARIFAS = {"agua_energia": 10.0, "transporte": 5.0}


def cortes_color_tarifas(rubro: str) -> tuple:
    """(verde hasta, amarillo hasta, naranja hasta) en % del salario para un
    rubro, con la misma cuenta que indice_asequibilidad_tarifas: tensión
    2·(x − referencia), color por los cortes del semáforo
    (`parametrica.TENSIONES_DE_CORTE`). Revisión de Luis
    (7-nov-2026): la card nombraba la referencia como «límite» y el transporte
    en 6,4% parecía pasado de un límite de 5% estando en verde."""
    ref = REFERENCIA_TARIFAS[rubro]
    return tuple(ref + t / 2.0 for t in parametrica.TENSIONES_DE_CORTE)


def indice_asequibilidad_tarifas(carga_salario: float,
                                  transporte_pct_canasta: float) -> float:
    """Canasta IIEP → escala común del ITCIS (ADR-0235).

    Evalúa agua+energía y transporte por separado y conserva la peor señal.
    Centralizar esta cuenta evita que la serie que puntúa y la explicación de
    la card puedan implementar fórmulas distintas sin que nadie lo note.
    """
    carga = float(carga_salario)
    participacion = float(transporte_pct_canasta)
    if carga <= 0:
        raise ValueError(f"carga tarifaria fuera de rango: {carga}")
    if not 0 <= participacion <= 100:
        raise ValueError(f"participación del transporte fuera de rango: {participacion}")
    transporte = carga * participacion / 100.0
    agua_energia = carga - transporte
    t_ae = min(10.0, max(0.0, 2.0 * (agua_energia - REFERENCIA_TARIFAS["agua_energia"])))
    t_transporte = min(10.0, max(0.0, 2.0 * (transporte - REFERENCIA_TARIFAS["transporte"])))
    return round(125.0 - 5.0 * max(t_ae, t_transporte), 1)


# ── Cortes fijos en lugar de la base 4T-2023 (ADR-0425) ────────────────────
# Tres componentes dejan de compararse contra fines de 2023, que engaña en los
# tres: en 2023 casi no había crédito (la mora y la carga eran bajas por eso) y
# la pobreza de la base (41,7 %) era de crisis. Se puntúan contra niveles fijos,
# como la inflación con los cortes de Luis (ADR-0367). Menos es mejor en los
# tres. (verde hasta, amarillo hasta, naranja hasta); arriba del último, rojo.
CORTES_FIJOS_ITVC = {
    # Verde = el nivel de la región (Uruguay, Paraguay, Chile 16-17 %); amarillo
    # hasta 30 (lo mejor de la Argentina: 25,7 % en 2017, 28,2 % a fines de
    # 2025); naranja hasta 40 (2019-2023); rojo, crisis. Juan, 4-nov-2026.
    "pobreza_nowcast": (20.0, 30.0, 40.0),
    # Comparables con 90 días de mora en consumo: 2,5-5,5 % (Chile, México,
    # Colombia, Perú, Uruguay); 8,1 % es el récord de Brasil.
    "mora_familias": (5.0, 8.0, 12.0),
    # 20 % es el mínimo reciente de Brasil (comprometimento de renda); 30 %, el
    # umbral de sobreendeudamiento de la literatura y casi su récord (29,7 %).
    "carga_servicio_deuda_hogares": (15.0, 20.0, 30.0),
}


def indice_por_cortes(valor: float, cortes: tuple) -> float:
    """Valor → índice de la escala común del ITCIS con los cortes de color en
    su lugar: cada corte cae en la tensión del borde del semáforo
    (`parametrica.TENSIONES_DE_CORTE`; con ADR-0427, 2,5 / 5 / 7,5 → índices
    112,5 / 100 / 87,5). Lineal entre cortes; por debajo del primero sigue la
    pendiente del segundo tramo hasta tensión 0 (125) y por encima del último,
    la del último hasta tensión 10 (75). El borde va con el color mejor: un
    valor igual al corte del verde es verde."""
    c1, c2, c3 = (float(c) for c in cortes)
    t1, t2, t3 = parametrica.TENSIONES_DE_CORTE
    v = float(valor)
    if v <= c1:
        t = t1 - (t2 - t1) * (c1 - v) / (c2 - c1)
    elif v <= c2:
        t = t1 + (t2 - t1) * (v - c1) / (c2 - c1)
    elif v <= c3:
        t = t2 + (t3 - t2) * (v - c2) / (c3 - c2)
    else:
        t = t3 + (t3 - t2) * (v - c3) / (c3 - c2)
    t = min(10.0, max(0.0, t))
    # Se trunca hacia el color peor, no se redondea: con redondeo, una mora de
    # 5,01 % daba 104,97 → 105,0 y quedaba verde (Codex, 4-nov-2026). El 1e-9
    # evita que 105,0 calculado como 104,99999… caiga un décimo.
    return math.floor((125.0 - 5.0 * t) * 10 + 1e-9) / 10


def umbrales_cortes_fijos(indicador: str) -> list | None:
    """Tramos de color en la unidad del valor, para la card (mismo formato
    que parametrica.umbrales_en_unidad)."""
    cortes = CORTES_FIJOS_ITVC.get(indicador)
    if not cortes:
        return None
    c1, c2, c3 = cortes
    return [{"color": "verde", "desde": None, "hasta": c1},
            {"color": "amarillo", "desde": c1, "hasta": c2},
            {"color": "naranja", "desde": c2, "hasta": c3},
            {"color": "rojo", "desde": c3, "hasta": None}]


def cargar_ajustes(path, periodo: str) -> dict:
    """Overrides del analista vigentes para `periodo` (ver parametrica)."""
    return parametrica.cargar_ajustes(path, periodo)


# Componentes que entran al índice desde un mes dado y NO hacia atrás
# (ADR-0459, decisión de Juan del 12-dic-2026). Para un período anterior la
# dimensión usa los componentes y pesos de entonces. Por eso el mes publicado y
# el archivo, que se rearman con el método vigente (ADR-0359), no cambian.
VIGENTES_DESDE = {
    "consumo_naftas": "2026-12",
    "consumo_electricidad": "2026-12",
}
INDICADORES_ANTES = {
    "consumo": {"consumo_supermercados": 0.6926,
                "motorizacion_total": 0.1098,
                "ratio_motos_autos": 0.0888,
                "consumo_carnes_total": 0.0544,
                "consumo_carne_vacuna": 0.0544},
}


def fuera_de_vigencia(periodo: str | None) -> set:
    """Componentes que todavía no integraban el índice en `periodo` (AAAA-MM)."""
    if not periodo:
        return set()
    return {k for k, desde in VIGENTES_DESDE.items() if periodo[:7] < desde}


_DIMENSIONES_COMPLETAS = DIMENSIONES_ITVC


def dimensiones_de(periodo: str | None) -> dict:
    """Las dimensiones con los componentes y pesos que rigen en `periodo` (sin
    período, los del mes del reloj)."""
    if not periodo:
        return DIMENSIONES_ITVC
    if not fuera_de_vigencia(periodo):
        return _DIMENSIONES_COMPLETAS
    return {k: ({**d, "indicadores": INDICADORES_ANTES[k]} if k in INDICADORES_ANTES else d)
            for k, d in _DIMENSIONES_COMPLETAS.items()}


# Un mes anterior se rearma con el reloj de ese mes (archivo.py): ahí las tablas
# que leen los demás módulos (matriz, dispersión, robustez) son las de entonces.
DIMENSIONES_ITVC = dimensiones_de(datetime.now().strftime("%Y-%m"))


def calcular_itvc(indices: dict, ajustes: dict | None = None,
                  periodo: str | None = None) -> dict | None:
    """Agrega los índices base-100 por componente ({clave: índice} — None se
    ignora) en el ITVC-B100, renormalizando pesos ante faltantes (dentro de
    cada dimensión y entre dimensiones), con overrides del analista.

    Los de `INDICADORES_SUSPENDIDOS` se sacan acá y no de la tabla de pesos
    (ADR-0245), así que la reconstrucción histórica de `validacion_externa`
    tampoco los usa: la serie del índice queda homogénea con la card.

    Devuelve la misma forma que calcular_itcm/itcg ({valor, banda,
    banda_legible, dimensiones, ajustes_aplicados}; `puntaje_banda` guarda el
    índice sin override y `puntaje_aplicado` el vigente) para que el resto
    del pipeline y la web lo consuman genérico. None sin ningún componente.
    """
    ajustes = ajustes or {}
    indices = parametrica.sin_suspendidos(indices, INDICADORES_SUSPENDIDOS)
    resultado_dims = {}
    ajustes_aplicados = []

    for dkey, dim in dimensiones_de(periodo).items():
        presentes = {}
        for ikey, peso in dim["indicadores"].items():
            valor = indices.get(ikey)
            if valor is None:
                continue
            indice = round(float(valor), 1)
            aplicado = indice
            if ikey in ajustes:
                aplicado = ajustes[ikey]["puntaje"]
                ajustes_aplicados.append({
                    "indicador": ikey,
                    "de": indice,
                    "a": aplicado,
                    "justificacion": ajustes[ikey].get("justificacion", ""),
                    "origen": ajustes[ikey].get("origen", "manual"),
                })
            presentes[ikey] = {"peso": peso, "puntaje_banda": indice,
                               "puntaje_aplicado": aplicado}
        if not presentes:
            continue
        suma_pesos = sum(i["peso"] for i in presentes.values())
        for info in presentes.values():
            info["peso_renorm"] = info["peso"] / suma_pesos
        puntaje_dim = sum(i["puntaje_aplicado"] * i["peso_renorm"] for i in presentes.values())
        resultado_dims[dkey] = {
            "nombre": dim["nombre"],
            "peso": dim["peso"],
            "puntaje": round(puntaje_dim, 1),
            "indicadores": presentes,
        }

    if not resultado_dims:
        return None

    suma_dim = sum(d["peso"] for d in resultado_dims.values())
    itvc = 0.0
    for d in resultado_dims.values():
        d["peso_efectivo"] = round(d["peso"] / suma_dim, 4)
        itvc += d["puntaje"] * d["peso"] / suma_dim
        for info in d["indicadores"].values():
            info["peso_efectivo"] = round(info["peso_renorm"] * d["peso"] / suma_dim, 4)
            del info["peso_renorm"]
    itvc = round(itvc, 1)

    etiqueta = banda_interpretacion(itvc)
    return {
        "valor": itvc,
        "banda": etiqueta,
        "banda_legible": INTERPRETACION_LEGIBLE[etiqueta],
        "dimensiones": resultado_dims,
        "ajustes_aplicados": ajustes_aplicados,
    }


# ── Construcción de los índices base-100 desde las series ────────────────────
# Vivía dentro de publicar.py, que era el único que sabía armar el ITVC. Por eso
# generar_informe.py publicaba un score legacy de vida cotidiana y los dos
# artefactos del informe decían números distintos (ADR-0206). Acá es importable
# por los dos, que es lo que cierra la causa (ADR-0208).

BASE_MESES = ("2023-10", "2023-11", "2023-12")
WINSOR_TOPE = 140.0   # techo de componentes B100 (ADR-0033) — SOLO techo:
                           # un boom (motos 166,7) no compra compensación
                           # ilimitada; las crisis NO se recortan — se señalizan
                           # con el flag de dimensión crítica (ADR-0020)

# ── La excepción al techo, ACOTADA a un componente (ADR-0224) ────────────────
#
# El techo de 140 rige para todos los componentes y está declarado en la ficha
# del ITCIS. Esto NO lo levanta: exime a uno solo, con dos motivos medidos.
#
# 1. A su peso, el techo protege contra algo que no puede pasar.
#    `motorizacion_total` pesa 0,89% del índice. Lo máximo que puede comprar
#    por encima del techo son 0,27 puntos de ITCIS, y eso exigiría que el
#    componente llegara a 170. El techo existe para que un boom no compre
#    compensación ILIMITADA en una agregación lineal; acá la compensación ya
#    está acotada por el peso, que es el mecanismo del que el techo es un
#    sustituto grueso.
#
# 2. Contra la base 4T-2023, 140 no marca un outlier: marca un año normal.
#    El 4T-2023 fue el fondo del congelamiento previo a la devaluación, o sea
#    una base DEPRIMIDA. Medido sobre 2011-2019 y rebaseado a esa misma base,
#    el 64% de los meses del total de motorización habrían superado 140 (y el
#    84% de los de autos solos), con máximos de 206,7 para el total y 213,4
#    para autos. El criterio del JRC que ADR-0033 cita recorta un puñado de
#    valores extremos —del orden del percentil 95—, no dos tercios de la
#    distribución. Winsorizar acá no controla outliers: censura el rango
#    normal, y convierte al componente en una constante justo cuando empieza a
#    decir algo.
#
# Lo que esta excepción NO decide: si el techo de 140 sigue siendo el número
# correcto PARA EL RESTO de los componentes, dado que todos comparten la misma
# base deprimida. El problema es más grande que este componente y merece su
# propio ADR; acá no se resuelve. `sentimiento_digital` y todos los demás
# siguen con techo.
WINSOR_EXENTOS = frozenset({"motorizacion_total"})

# Serie transformada (ya rebaseada en descargar_series) → indicador del cinturón
SERIES_REBASEADAS = {
    "itvc_alimentos":     "ipc_alimentos",
    # Índice de asequibilidad por componente: 100 = tensión 5. No se rebasea;
    # agua+energía y transporte llegan contra sus propias anclas (ADR-0235).
    "itvc_tarifas":       "peso_tarifas",
    "itvc_alquiler":      "alquiler_real",
    # ADR-0386 y ADR-0411: 100 x base / alquiler real contra el 4T-2023, igual
    # que `itvc_alquiler`; el nivel nominal de UdeSA se reconstruye con las
    # variaciones publicadas y los meses sin nivel no tienen punto.
    "itvc_alquiler_udesa": "alquiler_udesa_real",
    "itvc_isac":          "despacho_cemento",
    "itvc_pobreza":       "pobreza_nowcast",
    # Consumo aparente por habitante de SAGYP (ADR-0392; antes, faena del
    # INDEC): ya llegan en base 100 = 4T-2023, así que no se re-rebasean (ADR-0322). Puntúan el total de las
    # tres carnes y la vacuna sola (ADR-0339).
    "consumo_carnes_total": "consumo_carnes_total",
    "consumo_carne_vacuna": "consumo_carne_vacuna",
    # Autos + motos per cápita por acumulado móvil 12m: el colector ya la
    # entrega en base 100 = 4T-2023 (ADR-0224), como la de carnes.
    "motorizacion_total": "motorizacion_total",
    # ADR-0459: misma forma que la motorización; llegan ya en base 100.
    "consumo_naftas": "consumo_naftas",
    "consumo_electricidad": "consumo_electricidad",
}


def rebase_movil12(series, skey):
    """Índice base-100 por ACUMULADO MÓVIL de 12 meses (ADR-0024): promedio de
    los últimos 12 meses de la serie vs el promedio de las ventanas móviles que
    terminan en el 4T-2023. Desestacionaliza flujos con calendario fuerte
    (motos: enero ≈ 2× junio) — misma lógica que la carne (CICCRA ya publica
    su PM-12m). Si la serie no alcanza para las ventanas base, devuelve None
    (cae al fallback de baselines)."""
    serie = series.get(skey) or []
    vals = {p["fecha"][:7]: p["valor"] for p in serie if p.get("valor")}
    yms = sorted(vals)

    def ventana(fin):
        i = yms.index(fin) if fin in yms else -1
        if i < 11:
            return None
        win = yms[i - 11:i + 1]
        # 12 meses CONSECUTIVOS (sin huecos): compara el rango real
        a0, m0 = int(win[0][:4]), int(win[0][5:7])
        af, mf = int(win[-1][:4]), int(win[-1][5:7])
        if (af * 12 + mf) - (a0 * 12 + m0) != 11:
            return None
        return sum(vals[k] for k in win) / 12.0

    bases = [v for v in (ventana(f) for f in BASE_MESES) if v]
    actual = ventana(yms[-1]) if yms else None
    if not bases or not actual:
        return None
    return round(actual / (sum(bases) / len(bases)) * 100.0, 1)


def indice_de_cortes_fijos(series, skey):
    """Índice del ÚLTIMO punto de la serie con los cortes fijos (ADR-0425)."""
    serie = [p for p in (series.get(skey) or []) if p.get("valor") is not None]
    if not serie:
        return None
    return indice_por_cortes(serie[-1]["valor"], CORTES_FIJOS_ITVC[skey])


def rebase_de_serie(series, skey, invertido=False, base_meses=None, base_valor=None):
    """Índice base-100 del ÚLTIMO punto de una serie vs su promedio 4T-2023.
    En series trimestrales el 4T-2023 es un único punto (2023-10), que coincide
    naturalmente con la base del doc; en mensuales, el promedio oct-nov-dic.
    `base_meses` permite una base DECLARADA distinta (ej. IVI: enero de 2024,
    conservada por continuidad; el archivo 2023 se recuperó en ADR-0273).

    `base_valor` (ADR-0327, corrección) permite una base NUMÉRICA explícita en
    vez de mirar una fecha: hace falta para series donde anclar contra UN AÑO
    elegido —aunque sea "el más reciente disponible cuando se fijó la
    convención"— es la circularidad que `procedencia_anclas.py` existe para
    contar. Si se pasa, `base_meses` se ignora por completo."""
    serie = series.get(skey) or []
    if not serie:
        return None
    if base_valor is not None:
        base = base_valor
    else:
        vals = {p["fecha"][:7]: p["valor"] for p in serie}
        base_vals = [vals[m] for m in (base_meses or BASE_MESES) if vals.get(m) is not None]
        if not base_vals:
            return None
        base = sum(base_vals) / len(base_vals)
    ult = serie[-1]["valor"]
    if not ult or not base:
        return None
    return round((base / ult if invertido else ult / base) * 100.0, 1)


# ADR-0383: el indicador `ocupacion_eph` es la tasa de empleo de la EPH menos
# la del mismo trimestre de 2023, en puntos porcentuales. Decisión de Juan del
# 27-oct-2026: la tasa casi no se mueve (en 20 años, salvo la pandemia, cambió
# menos de un punto por año casi siempre) y la encuesta tiene error de unas
# décimas, así que se lee con lupa: cada décima de punto vale 1 punto del
# índice (un punto de tasa, cientos de miles de puestos, vale 10). 0 = 100.
PUNTOS_POR_PP_EMPLEO = 10.0


def indice_de_ocupacion(pp):
    """Diferencia contra el mismo trimestre de 2023 (pp) → índice base 100.
    0 pp = 100; +0,4 pp = 104; −0,8 pp = 92. NO invertido."""
    return round(100.0 + float(pp) * PUNTOS_POR_PP_EMPLEO, 1)


def indice_ocupacion_eph(series):
    serie = series.get("ocupacion_eph") or []
    if not serie or serie[-1].get("valor") is None:
        return None
    return indice_de_ocupacion(serie[-1]["valor"])


def mediana_de_serie(series, skey):
    """Mediana de TODOS los puntos históricos de una serie (no sólo el
    último). Sirve de ancla para series con historia larga y sin tendencia
    estructural sostenida (tasa_homicidios/tasa_robos, ADR-0327 corrección):
    anclar contra un AÑO puntual —aunque sea uno "representativo"— es
    exactamente la circularidad de convención que `procedencia_anclas.py`
    pide declarar; la mediana de los 26 años disponibles no depende de cuál
    año se mire primero."""
    vals = sorted(p["valor"] for p in (series.get(skey) or []) if p.get("valor") is not None)
    n = len(vals)
    if n == 0:
        return None
    mitad = n // 2
    return vals[mitad] if n % 2 else (vals[mitad - 1] + vals[mitad]) / 2.0


# ADR-0328 corrección: `ratio_motos_autos` mide la COMPOSICIÓN del MISMO flujo
# que `motorizacion_total` (autos + motos patentados) — es una descomposición,
# no un control independiente (mismo precedente que ADR-0321 sienta para
# `recaudacion`/IVA-DGI en el ITCM). Por eso comparte el problema estructural
# que ya motivó la excepción de `motorizacion_total` al techo de 140
# (ADR-0033/0224): su rango propio es mucho más ancho que el ±25% que la
# pendiente fija de `tension_de_itvc` (0,2) puede mostrar sin saturar.
#
# Sin amortiguar, el ratio nace en índice 72,1 (tensión 10,58, saturada en el
# techo de la escala 0-10) con sólo un +38,8% de crecimiento sobre su propia
# base 4T-2023 — nace SIN margen para seguir mostrando que la tendencia
# continúa, exactamente el defecto que la revisión adversarial señaló ("no
# discrimina hacia arriba").
#
# FACTOR_AMORTIGUACION_RATIO_MOTOS_AUTOS comprime la distancia a 100 a la
# mitad ANTES de que la pendiente fija la lea: reversible en una sola
# constante, mismo espíritu que `invertido`. Con 0,5 el mismo dato de hoy da
# índice 86,0 (tensión 7,8: naranja cuando se escribió, rojo con los cortes de
# ADR-0427; en cualquier caso ya no saturado) y el ratio sólo vuelve a
# saturar si LLEGA A DUPLICAR su base (+100%), no con un +25%.
FACTOR_AMORTIGUACION_RATIO_MOTOS_AUTOS = 0.5


def rebase_amortiguado(series, skey, invertido=False, base_meses=None, factor=1.0):
    """Como `rebase_de_serie`, pero comprime la distancia a 100 por `factor`
    antes de devolverla. `factor=1.0` es exactamente `rebase_de_serie` (sin
    efecto); ver `FACTOR_AMORTIGUACION_RATIO_MOTOS_AUTOS` para el caso que la
    motiva."""
    idx = rebase_de_serie(series, skey, invertido=invertido, base_meses=base_meses)
    if idx is None:
        return None
    return round(100.0 + (idx - 100.0) * factor, 1)


def indices_desde_series(vida_ind, series, baselines=None):
    """Índices base-100 por componente del ITVC (None = componente sin dato).

    `series` es {indicador: [{fecha, valor}, ...]} y `vida_ind` los indicadores
    del cinturón (hoy sin uso: ya no quedan respaldos a constante).
    `baselines` (sin uso; se conserva la firma) es el contenido ya leído de `data/vida/itvc_baselines.json`:
    se recibe como dict y no como ruta a propósito, para que este módulo siga
    sin conocer el layout del repo y lo puedan importar tanto publicar.py como
    generar_informe.py (ADR-0208)."""
    idx = {}
    for skey, ikey in SERIES_REBASEADAS.items():
        serie = series.get(skey) or []
        idx[ikey] = serie[-1]["valor"] if serie else None
    # Rebase directo desde las series oficiales existentes
    idx["brecha_salario_cbt"] = rebase_de_serie(series, "brecha_salario_cbt")
    # Mora del crédito familiar (ADR-0067): % de cartera irregular, invertido
    # (más mora = peor).
    # Desde ADR-0425, contra cortes fijos y no contra 4T-2023.
    idx["mora_familias"] = indice_de_cortes_fijos(series, "mora_familias")
    # Carga del servicio de deuda sobre la masa salarial registrada (ADR-0231):
    # más ingreso comprometido en cuotas e intereses = peor capacidad de pago.
    idx["carga_servicio_deuda_hogares"] = indice_de_cortes_fijos(
        series, "carga_servicio_deuda_hogares")
    # Confianza en el Gobierno de la UTDT (ADR-0345): escala 0-5, NO invertida
    # (más confianza es mejor), rebaseada a 4T-2023 como todos los componentes.
    idx["icg_utdt"] = rebase_de_serie(series, "icg_utdt")
    # `icc_utdt` YA NO se rebasea acá (ADR-0314): salió de DIMENSIONES_ITVC y
    # pasó a ancla de validación externa en validacion_externa.py, que lee su
    # serie cruda —no este índice base-100—. (`icg_utdt`, que también era ancla
    # externa, es componente desde ADR-0345: se rebasea arriba.)
    idx["ocupacion_eph"] = indice_ocupacion_eph(series)
    idx["subocupacion_demandante"] = rebase_de_serie(series, "subocupacion_demandante", invertido=True)
    # Empleo registrado privado (ADR-0130): NO invertido — más empleo es mejor.
    # Es el único componente de la dimensión que mide empleo de verdad; los
    # otros tres son proxies (producción, construcción, subocupacion_demandante) — el
    # líder salió del cinturón en ADR-0154.
    idx["empleo_registrado"] = rebase_de_serie(series, "empleo_registrado")
    # ADR-0218: cierre neto de PyMEs — empleadores de hasta 50 trabajadores
    # con cobertura de ART (SRT). NO invertido: menos empleadores es peor.
    # Reemplaza al IPI industrial, que llevaba el nombre `mortalidad_pymes`
    # sin medir mortalidad ni PyMEs.
    idx["mortalidad_pymes"] = rebase_de_serie(series, "mortalidad_pymes")
    # ADR-0219: participación del trabajo independiente en el empleo
    # registrado, INVERTIDA. Un empleo que se corre del salario al trabajo
    # por cuenta propia pierde aportes patronales, indemnización y
    # estabilidad, aunque siga siendo registrado.
    idx["trabajo_independiente"] = rebase_de_serie(series, "trabajo_independiente",
                                                  invertido=True)
    # Informalidad TRIMESTRAL (52.2_ASDJ, barrido vida 2/13): la 303.1 murió en
    # 2020 pero la 52.2 sigue viva — base = 4T-2023 exacto (punto 2023-10),
    # invertida (menos informalidad = mejora). Reemplaza la excepción anual.
    idx["informalidad"] = rebase_de_serie(series, "informalidad", invertido=True)
    # ADR-0217: el que puntúa es el consumo TOTAL de carnes, no la vacuna
    # sola. La vacuna sigue relevándose —es el Componente A de la ficha y la
    # mitad de la matriz A×B que explica el color— pero ya no arma índice: una
    # caída suya puede ser sustitución hacia pollo y cerdo, y leerla como
    # pérdida de acceso a proteína es el falso positivo que la ficha vino a
    # desarmar.
    #
    # ADR-0224: motos y autos YA NO arman índice. El que puntúa es
    # `motorizacion_total`, que entra por SERIES_REBASEADAS más arriba porque
    # el colector ya lo entrega en base 100 = 4T-2023 —incluida la ventana
    # móvil de 12 meses de ADR-0024, que ahí se aplica a la suma de los dos
    # vehículos y no a cada uno—. Las dos series se siguen bajando: son los
    # Componentes A y B de la matriz A×B que explica el color.
    #
    # ADR-0225: ventas en supermercados a precios constantes. NO invertido —
    # más volumen comprado es mejor. Rebase directo y sin móvil 12m: la serie
    # que publica el INDEC YA viene desestacionalizada, así que la ventana
    # móvil sólo agregaría un rezago de medio año sobre algo que no tiene
    # calendario que sacar. Es la misma regla que dejó ADR-0155 — usar la
    # desestacionalizada de la fuente antes que suavizarla acá.
    idx["consumo_supermercados"] = rebase_de_serie(series, "consumo_supermercados")
    #
    # Inseguridad (SNIC anual: su serie emite el total del año en YYYY-12, así
    # el 4T-2023 resuelve al año 2023 — la excepción declarada del doc).
    # IVI: base 4T-2023 como el resto (ADR-0393). Hasta ahí era ene-2024
    # (ADR-0032), porque no se tenían los informes de 2023; ADR-0273 los
    # recuperó.
    idx["inseguridad"] = rebase_de_serie(series, "inseguridad", invertido=True)
    # ADR-0327, CORRECCIÓN (revisión adversarial post-merge): el ancla original
    # rebaseaba contra el propio 2023 — la base por defecto (oct/nov/dic)
    # resuelve sola a ese año porque la serie del SNIC sólo tiene un punto por
    # año, en YYYY-12. El ADR afirmaba que 2023 "cae cerca de la mediana" de
    # los 26 años (4,32 vs. mediana ~5,7); medido, 4,32 está en el PERCENTIL 11
    # de la serie 2000-2025 (25% por debajo de la mediana), no cerca de ella —
    # y anclar contra un año puntual elegido es, además, exactamente la
    # convención circular que `procedencia_anclas.py` existe para contar.
    #
    # Se ancla contra la MEDIANA de los 26 años en vez del año 2023. INVERTIDO:
    # menos tasa = mejora. `tasa_hechos` la calcula el SNIC, no se reconstruye
    # con población propia.
    idx["tasa_homicidios"] = rebase_de_serie(
        series, "tasa_homicidios", invertido=True,
        base_valor=mediana_de_serie(series, "tasa_homicidios"))
    idx["tasa_robos"] = rebase_de_serie(
        series, "tasa_robos", invertido=True,
        base_valor=mediana_de_serie(series, "tasa_robos"))
    # ADR-0328, CORRECCIÓN: motos por cada auto patentado, INVERTIDO — más
    # motos por auto es deterioro (confirmado por el usuario), así que se
    # rebasea igual que `mora_familias`: la base va arriba del cociente y una
    # suba del ratio hoy da un índice por DEBAJO de 100. Reversible en una
    # línea: sacar `invertido=True` invierte la lectura completa.
    #
    # Se amortigua con FACTOR_AMORTIGUACION_RATIO_MOTOS_AUTOS (ver su
    # comentario, arriba): sin amortiguar, el componente nace saturado en el
    # techo de tensión de la escala y no puede mostrar que la tendencia sigue.
    idx["ratio_motos_autos"] = rebase_amortiguado(
        series, "ratio_motos_autos", invertido=True,
        factor=FACTOR_AMORTIGUACION_RATIO_MOTOS_AUTOS)
    # Sentimiento digital (ADR-0034): canasta mensual Trends de ventana fija —
    # el cociente intra-consulta es inmune a la renormalización. Invertido:
    # más búsquedas de inflación/precios = más urgencia percibida.
    idx["sentimiento_digital"] = rebase_de_serie(series, "sentimiento_digital",
                                                       invertido=True)
    # SIN respaldo para `inseguridad`: antes, si faltaba la serie del IVI, se
    # dividía la constante de itvc_baselines.json (2.435.858 HECHOS delictivos
    # del SNIC 2023) por el valor actual (% de HOGARES víctimas): unidades y
    # fuentes incompatibles, que daba índices absurdos (hasta 8.922.556,8 antes
    # del tope). Si falta la serie, el componente queda None y el motor
    # renormaliza, como con cualquier otro componente sin dato. El rebase a
    # 4T-2023 del IVI (ADR-0393) ya está arriba, con la unidad correcta.
    # ADR-0224: `patentamiento_motos` salió del respaldo por la misma razón.
    # WINSORIZACIÓN ASIMÉTRICA (ADR-0033, tratamiento de outliers JRC): los
    # componentes B100 se acotan al TECHO de 140 — un boom puntual no debe
    # comprar compensación ilimitada en la agregación lineal. SIN piso
    # deliberadamente: las crisis (endeudamiento 31,7) no se recortan, se
    # señalizan (flag crítica, ADR-0020). El crudo queda en _winsor para la
    # nota del modal. Los de WINSOR_EXENTOS se saltean: ver el bloque de
    # arriba, donde está escrito por qué y por qué no es un permiso general.
    idx["_winsor"] = {}
    for ikey, v in list(idx.items()):
        if ikey.startswith("_") or v is None or ikey in WINSOR_EXENTOS:
            continue
        if v > WINSOR_TOPE:
            idx["_winsor"][ikey] = v
            idx[ikey] = WINSOR_TOPE
    return idx
