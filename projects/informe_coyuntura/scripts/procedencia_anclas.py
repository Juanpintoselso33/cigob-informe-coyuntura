"""procedencia_anclas.py — de dónde sale cada ancla del proyecto (ADR-0103).

La auditoría del cinturón de gestión (jul-2026, punto 3.2) planteó el riesgo de
CIRCULARIDAD: si las bandas se fijan mirando lo que el gobierno ya logró, es más
fácil que el puntaje tienda a ser alto. Pidió "distinguir, en la documentación
pública, qué bandas están ancladas a un criterio normativo externo y cuáles son
convenciones internas de CIGOB".

Este archivo es esa distinción, ejecutable. No elimina el sesgo —con 36 de 42
indicadores sin historia previa a dic-2023, la calibración interna es
irreducible— pero lo vuelve CONTABLE: cuánto del peso de cada índice descansa en
anclas que sólo pueden validarse contra el período que se está midiendo.
Cubre los cuatro índices: los tres por bandas (ITCM/ITCG/ITCP) y el ITVC
base-100, que se clasifica por su ancla de rebase (ADR-0123).

LAS CATEGORÍAS, de menor a mayor riesgo:

  externa         Referencia verificable fuera del proyecto y ajena al período
                  medido: un estudio publicado, la práctica histórica de otros
                  gobiernos. Es el estándar al que conviene tender.
  documento       Fijada en el documento de diseño del proyecto ANTES de ver los
                  datos. No es externa, pero tampoco se acomodó al resultado.
  conceptual      Anclada a un valor con significado propio —el cero, la
                  paridad, el 100%— y no a un rango observado.
  historia_larga  Calibrada contra la serie propia del indicador, pero incluyendo
                  períodos anteriores a esta gestión.
  convencion      Calibrada mirando el rango observado desde dic-2023. Es el caso
                  que la auditoría señala: defendible y declarado, pero circular.
  sin_declarar    El código no dice de dónde sale. Peor que una convención: una
                  convención invisible.

CÓMO SE LLENÓ: leyendo, uno por uno, los comentarios de BANDAS_* en itcm.py,
itcg.py e itcp.py, y las bases de rebase de itvc.py. Es una clasificación de CRITERIO y una primera pasada — el
editor debería revisarla, sobre todo los casos marcados `convencion`, que son
los que la auditoría pide vigilar.

Uso: python scripts/procedencia_anclas.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import itcm
import itcg
import itcp
import itvc

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "output" / "procedencia_anclas.json"

CATEGORIAS = ("externa", "documento", "conceptual", "historia_larga",
              "convencion", "sin_declarar")

# ── El trinquete (ADR-0105) ─────────────────────────────────────────────────
# Estado medido el 2026-07-20. La regla de anclas nuevas es un orden de
# preferencia —externa · conceptual · historia previa · convención, en ese
# orden— y una regla así se erosiona sola si nadie la mira: cada indicador
# nuevo con anclas de conveniencia es defendible de a uno, y la suma no la
# defiende nadie.
#
# Estos techos hacen que la suma tenga dueño. La suite falla si la fracción
# circular de un índice SUBE, de modo que incorporar un indicador con ancla
# circular obliga a editar este bloque a mano: deja de ser gratis y silencioso
# y pasa a verse en el diff, que es donde se puede discutir.
#
# Bajarlos cuando el número mejore es parte del trabajo: un techo que quedó
# muy por encima del valor real deja de frenar nada.
TECHOS = {
    # ITCM bajó de 0,83 a 0,38 el 2026-07-20 (ADR-0120): las siete bandas
    # sin_declarar pasaron a declarar su origen —normativo o conceptual—, y
    # sin_declarar cayó de 0,45 a 0,00. El techo se baja para FIJAR la mejora:
    # a partir de acá el ITCM no puede volver a subir de 0,38 sin que alguien
    # lo firme. El 0,38 que queda es convención irreducible (idm, iai, icip,
    # costo de financiamiento, crédito real: sin historia previa a dic-2023).
    #
    # SUBE a 0,41 el 2026-08-11 (ADR-0192), y es una decisión tomada, no un
    # efecto lateral: `desequilibrio_monetario` entra con cortes calibrados por
    # percentiles de su propia serie —convención— en el lugar de
    # `presion_dolarizacion`, cuyas anclas venían del documento de diseño. El
    # cambio de fuente de las anclas mueve la fracción circular del ITCM de
    # 38,0% a 40,3%.
    #
    # Se acepta porque la alternativa no existe: los cortes preliminares del
    # documento (verde <500, rojo >3.000 millones) no cierran contra el dato
    # —cero meses verdes en los quince de la ventana— y la propia ficha preveía
    # reemplazarlos por percentiles reales en su sección 7. Preferir un ancla de
    # documento que satura el semáforo no es menos circular, es menos útil.
    #
    # SUBE otra vez a 0,42 el 2026-08-11 (ADR-0193), por el mismo indicador y
    # por la misma razón: al llevar su peso interno de 10% a 20% para que
    # quedara a la altura de las reservas, su ancla de convención pesa el doble
    # y la fracción circular del ITCM pasa de 40,3% a 41,6%. La circularidad se
    # mide ponderada por peso, así que repesar un indicador la mueve aunque
    # ninguna banda cambie.
    # BAJA a 0,33 el 2026-08-25 (ADR-0261/0262/0266). Tres movimientos, y el
    # trinquete obliga a fijar la mejora en el mismo cambio:
    #   · salen `idm` e `icip` del índice —los dos con anclas de convención,
    #     calibradas contra su propio período— así que su circularidad se va
    #     con ellos;
    #   · `costo_financiamiento_tesoro` deja de contarse como convención: sus
    #     cortes son umbrales normativos de una tasa REAL y los dos episodios
    #     que el ADR-0071 citaba servían para validar el rótulo, no para fijar
    #     los cortes. La glosa vieja confundía la validación con el origen.
    # El resultado medido es 32,4%. El techo queda en 0,33 y a partir de acá el
    # ITCM no puede volver a subir sin que alguien lo firme.
    # BAJA a 0,28 el 2026-10-16 (fusión de inversión con actividad, pedido de
    # Juan): el IAI, de ancla de convención, pasa de pesar 12% del ITCM a 6,9%,
    # y su lugar lo toman los indicadores de actividad, de ancla conceptual.
    # Ninguna banda cambió: es puro repeso. Medido: 27,3%.
    # SUBE a 0,39 el 2026-10-20 (ADR-0360), y es una decisión tomada: la
    # competitividad externa (11%) pasa del tipo de cambio real solo, calibrado
    # con 29 años de historia, a un compuesto cuya posición de términos del
    # intercambio sale de percentiles de la ventana desde dic-2023. La
    # dimensión entera pasa de historia larga a convención. Se baja de nuevo
    # si los cortes de los términos del intercambio se recalibran con la
    # historia desde 2004.
    # BAJA a 0,33 el 2026-10-27 (ADR-0375): la matriz pasó a la dimensión y
    # el tipo de cambio real vuelve a contar como historia larga; sólo los
    # términos del intercambio (5,5% efectivo) quedan como convención.
    # BAJA a 0,11 el 2026-10-28 (ADR-0403, ADR-0404): el resultado primario,
    # la inversión física y el crédito privado dejan los cortes puestos sobre
    # el mandato y toman desvíos de 2004-2023, y el saldo comercial pasa de
    # cortes en dólares redondos a desvíos de su historia en % del comercio.
    # Quedan como convención los términos del intercambio y el desequilibrio
    # monetario. Medido: 10,7%.
    "ITCM": {"circular": 0.11, "sin_declarar": 0.01},
    # ITCG y ITCP bajaron el 2026-07-20 (ADR-0121) al declarar el origen de sus
    # bandas sin_declarar: los medidores de avance 0-100 (ITCG) y los indicadores
    # anclados al cero (ITCP: ventaja electoral, quórum, transferencias) eran
    # conceptuales, no convención invisible. NO se reclasificó lo que sí es
    # convención real —reduccion_estado, gasto, rigi, cohesion_bloque, etc.
    # quedan como están—, por eso los tres pisos convergen en ~40% y no bajan
    # más: ése es el núcleo irreducible de indicadores que miden lo que este
    # gobierno hizo, calibrados contra lo que se observó.
    # BAJA a 0,25 el 2026-10-26 (ADR-0364): reduccion_estado deja de ser
    # convención (100 en −12%, el recorte observado) y pasa a la meta externa
    # de 2026 (−25,7%). Medido: 24,8%.
    # SUBE a 0,29 el mismo día (ADR-0365), a sabiendas: entra
    # juicios_trabajo_capital con la escala de litigiosidad_laboral, declarada
    # convención porque su serie (desde 2023) no alcanza para calibrar una
    # propia. Medido: 28,6%.
    # SUBE a 0,33 el mismo día (ADR-0369), a sabiendas: salen los juicios por
    # riesgos del trabajo (historia_larga) y su peso pasa a los de la Justicia
    # del Trabajo, que son convención. Medido: 32,3%.
    # BAJA a 0,29 el 2026-10-27 (ADR-0379): vuelven los juicios por riesgos
    # del trabajo (historia_larga) y la Justicia del Trabajo vuelve a 25%.
    # SUBE a 0,33 el 2026-10-27 (ADR-0385), a sabiendas: los juicios del sistema
    # de riesgos (historia_larga) los reemplaza la siniestralidad laboral, cuya
    # escala es la misma convención. Medido: 32,3%.
    "ITCG": {"circular": 0.33, "sin_declarar": 0.01},
    # ITCP baja a 0,34 el 2026-07-25 (ADR-0126): entra cobertura_judicial con
    # ancla CONCEPTUAL —niveles de cobertura de un cuerpo, no el rango 64-73%
    # observado— y diluye la proporción circular del índice. El techo se baja
    # para fijar la mejora, igual que se hizo con el ITCM en ADR-0120.
    # BAJA a 0,29 el 2026-10-27 (ADR-0377): `desafios_legislativos`, anclado
    # sobre el conteo observado, lo reemplazan dos conteos con ancla
    # conceptual en el cero (vetos insistidos y decretos derogados).
    # SUBE a 0,37 el mismo día (ADR-0378), a sabiendas: `transferencias_no_automaticas`
    # reemplaza a `iaf_transferencias` (conceptual, cortes redondos en el cero)
    # con el mismo 0,40 de la dimensión, y sus cortes -50/-20/+5/+30 se fijaron
    # mirando el rango observado de la gestión (-85% a +38%): el flujo
    # discrecional es demasiado volátil para los ±10 pp del automático, y no
    # hay historia previa comparable ni referencia externa.
    # BAJA a 0,31 el 2026-10-27 (ADR-0390): `conflictividad_nacional` deja los
    # cortes puestos sobre el propio mandato y toma uno y dos desvíos de la
    # variación previa (2020-2023). Medido: 30,4%.
    # BAJA a 0,23 el 2026-10-28 (ADR-0397): `transferencias_no_automaticas`
    # deja los cortes puestos sobre el rango de la gestión y toma uno y dos
    # desvíos de la variación previa (nov-2018 a nov-2023). Medido: 22,3%.
    # BAJA a 0,09 el 2026-10-28 (ADR-0401/0402): `cohesion_bloque` toma media y
    # desvíos del bloque PRO 2016-2018 y `alineamiento_senadores_prov` la
    # mediana de los tres gobiernos anteriores como ancla superior; los dos
    # dejan de calibrarse contra la serie del mandato. Medido: 8,1%.
    # BAJA a 0,01 el 2026-11-04 (ADR-0423): `votos_sobre_bancas`, el único que
    # quedaba con anclas de convención, pasa a la escala de Luis sobre la
    # mayoría absoluta de Diputados (conceptual). Medido: 0,0%.
    "ITCP": {"circular": 0.01, "sin_declarar": 0.01},
    # ITVC entró al registro el 2026-07-20 (ADR-0123) con 0% circular. Desde
    # ADR-0235, diecisiete componentes usan fecha fija y tarifas usa un rango
    # externo; ninguno se calibra contra el período. Techo en 0,01: si
    # algún día un componente del ITVC pasara a anclarse al rango observado,
    # tiene que verse.
    "ITVC": {"circular": 0.01, "sin_declarar": 0.01},
}

# indicador → (categoría, de dónde sale). El segundo campo es lo que hace
# auditable la clasificación: cualquiera puede ir al comentario y discutirla.
PROCEDENCIA = {
    # ── ITCM ────────────────────────────────────────────────────────────────
    "ipc_total": ("conceptual", "bandas normativas: metas de estabilidad de precios, deliberadamente NO ancladas a la historia para no blanquear la señal (ADR-0120); desde ADR-0367 las anclas caen sobre los cortes de color 1/2/3 % mensual"),
    "rem_ipc_12m": ("conceptual", "hereda las bandas normativas del ipc_total —misma vara para inflación esperada y realizada— (ADR-0120)"),
    "desequilibrio_monetario": ("convencion", "cortes por percentiles (p0/p25/p50/p75/p100) de cada componente, como pide la sección 7 de la ficha; la matriz A×B y sus cuatro esquinas vienen del documento (ADR-0192)"),
    "recaudacion": ("conceptual", "anclas sobre el nivel real desestacionalizado de la base imponible (100 = 4T-2023, ADR-0152): pasos de 10 puntos de esa base (80/90/100/110), fijados sobre la grilla y no sobre la distribución observada"),
    "saldo_comercial_12m": ("historia_larga", "en % del comercio, centro en el equilibrio (0 → 50) y cortes en 1, 1,5 y 2 desvíos (8,48 pp) de ene-2004 a nov-2023; techo institucional 85 (ADR-0120, ADR-0404)"),
    "reservas_bcra": ("historia_larga", "media y uno y dos desvíos de las reservas netas estrictas (SDDS) de dic-2017 a nov-2023, 60 cierres de mes recuperados del Internet Archive (ADR-0428)"),
    "reservas_brutas": ("historia_larga", "media y uno y dos desvíos (45.373 / 11.375 millones de dólares) de las reservas brutas a fin de mes de dic-2017 a nov-2023, anterior al mandato; puntajes de tramo del crédito privado (ADR-0428, método de ADR-0404)"),
    "meta_reservas_fmi": ("externa", "meta de acumulación de reservas netas del programa con el FMI (segunda revisión, mayo de 2026: +8.000 millones en 2026), prorrateada al mes; cumplirla (100 %) es el borde del verde y 75 % / 50 % los del amarillo y el naranja (ADR-0428)"),
    "idc": ("conceptual", "anclas en desvíos estándar: +1σ ≈ p84 · −1σ ≈ p16 (ADR-0028)"),
    "emae_ia": ("conceptual", "bandas de crecimiento en torno al cero; el corte de crecimiento nulo cae en p26 de la historia 2021-2023 (ADR-0120)"),
    "cobertura_judicial": ("conceptual", "niveles redondos de cobertura de un cuerpo (>90 completa · 80-90 buena · 70-80 aceptable · 60-70 deficitaria · ≤60 crítica), explícitamente NO calibrados contra el rango observado 64-73%, que es desempeño real y bajo (ADR-0126)"),
    "emae_difusion": ("conceptual", "cortes por CANTIDAD DE SECTORES (14-15 generalizado · 11-13 mayoría amplia · 8-10 ajustada · 5-7 minoría · 0-4 contracción), puestos en el hueco entre valores alcanzables; explícitamente NO se ancló en el 50% de manual porque la mediana histórica argentina es 73,3% (ADR-0124)"),
    "ipi_manufacturero": ("conceptual", "hereda las bandas del EMAE a propósito para dejar ver la brecha industria-actividad, con cita a ADR-0045 (ADR-0076/0079)"),
    # ADR-0360: el tipo de cambio real dejó de puntuar solo. Su posición «a»
    # en la matriz sigue saliendo de los umbrales de historia larga
    # (1997-2026), pero la posición «b» de los términos del intercambio sale de
    # percentiles de la ventana 4T-2023 / 2T-2026: el compuesto hereda la
    # categoría más circular de sus dos componentes, igual que el
    # desequilibrio monetario.
    "tcrm": ("historia_larga", "historia 1997-2026: p10≈75, p25≈87, mediana≈106 — 29 años, cinco gobiernos (vuelve a puntuar solo con ADR-0375)"),
    "terminos_intercambio": ("convencion", "percentiles p0/p25/p50/p75/p100 de 4T-2023 / 2T-2026 —11 trimestres del período medido— llevados a 10-100 (ADR-0360, tarjeta propia desde ADR-0375; la matriz de cuatro esquinas pasó a la dimensión)"),
    "resultado_primario": ("historia_larga", "equilibrio = 50 y uno y dos desvíos (11,9 pp) del resultado sobre la recaudación de ene-2004 a nov-2023 (−23,8 → 10 · −11,9 → 30 · 0 → 50 · 11,9 → 80 · 23,8 → 100); antes de 2015 la serie incluye rentas del BCRA y del FGS (ADR-0403)"),
    # ADR-0266: decía `convencion` y "extremos tomados de dic-2023 y ago-2025",
    # que confundía la VALIDACIÓN con el ORIGEN. Los cortes de ADR-0071 son
    # conceptuales: el 0 es el cero de una tasa real —la frontera de la
    # licuación—, el 6 está cerca del crecimiento potencial (la condición r < g)
    # y el 12 y el 20 son pasos hacia la dinámica explosiva. Ninguno es un
    # percentil, y de hecho ninguno de los dos episodios citados ES un corte:
    # los dos caen en bandas abiertas. Estaban ahí para comprobar que la banda
    # los rotulaba como los rotulaba la prensa, no para fijarla.
    "costo_financiamiento_tesoro": ("conceptual", "umbrales normativos de una tasa REAL: 0 = frontera de la licuación · 6 ≈ crecimiento potencial (r < g) · 12 y 20 hacia la dinámica explosiva (ADR-0071); dic-2023 y ago-2025 se usaron para validar el rótulo, no para fijar los cortes"),
    "iai": ("historia_larga", "uno y dos desvíos robustos (rango intercuartil / 1,349 = 18,9) de la variación interanual de ene-2004 a nov-2023, con el ISAC empalmado; centro en el crecimiento de la población del INDEC, +0,17 (ADR-0341, ADR-0404)"),
    "actividad_tributaria": ("historia_larga", "centro en 0 y uno y dos desvíos (10,7 / 21,4 pp) de la variación real del compuesto IVA-DGI + cheque de dic-2017 a nov-2023, anterior al mandato (ADR-0421)"),
    "credito_privado": ("historia_larga", "centro en 0 y uno y dos desvíos (14,5 / 28,9 pp) de la variación real de ene-2004 a nov-2023; el mandato está fuera de todo ese rango y sigue tocando los extremos (ADR-0404)"),

    # ── ITCG ────────────────────────────────────────────────────────────────
    "cepo_mulc": ("documento", "«brecha sostenida <10-15% = condiciones óptimas de unificación» (doc 260702)"),
    "apertura_comercial": ("documento", "anclas sobre la lineal del documento: 0% → 100 · 15% → 0 (ADR-0021)"),
    "desregulacion_normativa": ("convencion", "el conteo pasa a ser OFICIAL (informe mensual del Min. de Desregulación) pero la vara NO: el organismo no publica meta, así que los cortes en artículos (2.500 / 7.000 / 15.000 / 30.000) los ponemos nosotros — misma limitación que declaraba ADR-0096, con otra fuente para el número (ADR-0125)"),
    "reduccion_estado": ("externa", "meta del Gobierno de recortar otro 10% de la planta en 2026, informada por la prensa citando fuentes oficiales (sin número publicado): −25,7% vs dic-2023 = 100 (ADR-0364). Antes, convención calibrada con el recorte observado"),
    "gasto_funcionamiento": ("convencion", "bandas anchas por el ajuste de 2024, que la propia ficha llama históricamente atípico"),
    # masa_salarial salió del índice por ADR-0186 (a pedido de CIGOB, dudas
    # sobre la exposición de la fuente): su banda sigue existiendo pero ya no
    # pondera, así que no entra acá — mismo criterio que asistencia_directa.
    "reestructuracion_organismos": ("conceptual", "medidor de avance 0-100 hacia el plan de disoluciones/cierres; el 100 es el ancla, no el rango observado (ADR-0121)"),
    "fal_modernizacion_laboral": ("conceptual", "cortes sobre los estados que la escala puede tomar, no sobre el rango observado (ADR-0098)"),
    "privatizaciones": ("documento", "etapas 0-4 definidas en el documento de diseño"),
    "rigi_inversiones": ("convencion", "anclas declaradas por convención —la escala de medidor de avance de concesiones y privatizaciones: 15 → 10 · 25 → 40 · 45 → 65 · 65 → 85 · 75 → 100—, sin calibrar contra el rango observado; reemplaza a la que referenciaba el 22,1% de jun-2026 (ADR-0406). Desde ADR-0419 se aplica a lo aprobado sobre la promesa de US$ 100.000 M"),
    "concesiones_infraestructura": ("conceptual", "tasa de adjudicación km/plan; el 100 (plan adjudicado) es el ancla (ADR-0121)"),
    # asistencia_directa pasó a ser un hito binario (ADR-0362): el problema de
    # calibración que señalaba ADR-0189 (la TDPS ya era 98,3% en 2023) se fue
    # con la TDPS.
    "asistencia_directa": ("conceptual", "hito binario: 100 desde el cese de las unidades de gestión (Res. 84/2024), 0 antes; las bandas sólo se usan en sus extremos (ADR-0362)"),
    "protocolo_antipiquetes": ("convencion", "anclas declaradas por convención —cuartos redondos de la reducción contra 2023: 0 → 10 · 12,5 → 40 · 37,5 → 65 · 62,5 → 85 · 75 → 100—; fijadas mirando la caída observada en la Ciudad de Buenos Aires en 2024-2025, el universo que mide el indicador (ADR-0405 lo había pasado al total nacional; ADR-0408 lo devuelve a la Ciudad)"),
    "libertad_opcion_salud": ("conceptual", "avance por hitos de implementación (25/20/20/20/15); un ancla por escalón y el 100 es la libre elección implementada y funcionando (ADR-0371)"),
    "siniestralidad_laboral": ("convencion", "toma la convención de variación interanual de los juicios (cortes en −15, −5, +5 y +20 %), que reemplaza; la serie de la SRT sólo da seis variaciones anuales y no alcanza para calibrar una escala propia (ADR-0385)"),
    "juicios_trabajo_capital": ("convencion", "toma la escala de litigiosidad_laboral (hoy suspendida; la misma que usa siniestralidad_laboral), que es la misma cuenta sobre otro universo; su serie arranca en 2023 y no alcanza para calibrar una propia (ADR-0365)"),

    # ── ITCP ────────────────────────────────────────────────────────────────
    # Suspendido (ADR-0426) y fuera de la tabla de pesos (ADR-0429); reponer si vuelve:
    # "ratio_dnu": ("externa", "práctica 2011-2023 (tres presidencias, antes del mandato) medida con la regla del indicador —por publicación, sin leyes de tratados, con todos los DNU—: 313 DNU / 872 leyes ≈ 0,36; los cortes de ACIJ (2011-2024: 344 / 1.058 ≈ 0,33) escalados por esa razón (ADR-0058/0059/0415)"),
    "eficacia_legislativa": ("externa", "Directorio Legislativo: 40-50% Macri · 63-67% Alberto Fernández · 75-82% CFK (ADR-0061)"),
    "insistencias_vetos": ("conceptual", "el ancla es el cero —ningún veto insistido por las dos cámaras en 12 meses—; cada insistencia exige dos tercios en las dos cámaras, así que uno ya es amarillo, tres naranja y cuatro o más rojo (ADR-0377)"),
    "rechazos_decretos": ("conceptual", "el ancla es el cero —ningún decreto derogado por las dos cámaras en 12 meses (ley 26.122)—; uno ya es amarillo, tres naranja y cuatro o más rojo (ADR-0377)"),
    "apoyo_empresario": ("conceptual", "el rango TEÓRICO del saldo (−1 a +1) partido en cinco tramos iguales y centrado en el cero —apoya tanto como critica—; no se mira el rango observado, que ni siquiera toca los extremos (ADR-0150)"),
    "apoyo_comercio": ("conceptual", "las mismas anclas del saldo de la industria —el rango TEÓRICO (−1 a +1) en cinco tramos iguales centrado en el cero—, fijadas antes de ver la serie del comercio; no se miró el rango observado, que de hecho toca el extremo +1,0 (ADR-0150, ADR-0380)"),
    "apoyo_campo": ("conceptual", "las mismas anclas del saldo de la industria y del comercio —el rango TEÓRICO (−1 a +1) en cinco tramos iguales centrado en el cero—, fijadas antes de ver la serie del campo (ADR-0150, ADR-0384)"),
    "apoyo_construccion": ("conceptual", "las mismas anclas del saldo de la industria, el comercio y el campo —el rango TEÓRICO (−1 a +1) en cinco tramos iguales centrado en el cero—, fijadas antes de ver la serie de la construcción (ADR-0150, ADR-0391)"),
    # bloqueo_sostenido salió del índice (ADR-0330): no puntúa más, así que no
    # declara procedencia acá (mismo criterio que derrotas_legislativas).
    "transferencias_no_automaticas": ("historia_larga", "nivel real de 12 meses contra 2023 con cortes en uno y dos desvíos (35,9 pp ≈ ±36/±72) de la variación interanual real de las 61 ventanas de nov-2018 a nov-2023, previas al mandato (ADR-0397; antes, convención sobre el rango de la gestión, ADR-0378)"),
    "alineamiento_senadores_prov": ("historia_larga", "anclas mixtas: 25 → 10 y 50 → 65 son conceptuales (un cuarto y la mitad de los votos ajenos coinciden con el oficialismo); 77 → 100 es la mediana de los tres gobiernos anteriores medidos igual (Fernández de Kirchner 2012-2015, Macri 2015-2019, Fernández 2019-2023: 134 meses). Antes, 40/50/60/70 calibradas con la serie propia del mandato (ADR-0038, ADR-0402)"),
    "adhesion_reformas_provincial": ("conceptual", "anclas NO tocadas: la adhesión es un evento irreversible y el rango de hoy es un punto de partida, no el rango final (ADR-0044)"),
    "cohesion_bloque": ("historia_larga", "media y desvíos de la cohesión del bloque PRO de Macri, dic-2015 a dic-2018, medida igual (65/35, 90 días, sólo votaciones divididas): 89,8 → 10 · 93,4 → 40 · 97,0 → 65 · 99,9 → 100. Antes, calibrada contra la serie propia del mandato (ADR-0042/0048, ADR-0401)"),
    "votos_sobre_bancas": ("conceptual", "cortes de Luis en diputados a favor: 129 es la mayoría absoluta de 257 (verde por encima), 119 y 109 escalones de diez votos; puntas en 172 (dos tercios) y 99 (ADR-0423)"),
    "conflictividad_nacional": ("historia_larga", "uno y dos desvíos (14,7 pp) de la variación interanual de 2020-2023, previa al mandato (ADR-0390)"),
    "jornadas_individuales_no_trabajadas_12m": (
        "historia_larga",
        "cortes en los percentiles 5/25/50/75 (4,0 · 5,9 · 7,6 · 9,1 millones) de las 204 ventanas de 12 meses de la serie oficial anteriores al mandato, dic-2006 a nov-2023; no se miró 2024-2026 (ADR-0232, ADR-0388)"),

    # ── ITVC (ADR-0123) ──────────────────────────────────────────────────────
    # El ITVC promedia índices en una escala común. Diecisiete componentes usan
    # una FECHA FIJA; `peso_tarifas` usa umbrales externos de asequibilidad
    # (ADR-0235). Ninguno se calibra contra el rango observado por esta gestión,
    # así que sigue sin anclas de convención. La winsorización a 140
    # (base +40, ADR-0033) es un tope conceptual redondo, no calibrado al
    # boom observado; toca a dos componentes y se anota en su motivo.
    "brecha_salario_cbt": ("conceptual", "rebase base-100 a la fecha fija 4T-2023 (RIPTE/CBT), no al rango observado (ADR-0123)"),
    "ocupacion_eph": ("conceptual", "tasa de empleo contra el mismo trimestre de 2023 (0 pp = 100), cada décima de punto vale 1 punto del índice; ancla en fecha fija antes del mandato (ADR-0383)"),
    "informalidad": ("conceptual", "rebase base-100 a 4T-2023, invertido; ancla en la fecha fija (ADR-0123)"),
    "pobreza_nowcast": ("externa", "cortes fijos (ADR-0425): verde hasta 20% (Uruguay, Paraguay y Chile 16-17%), amarillo hasta 30% (mínimos argentinos 25,7% en 2017 y 28,2% en 2S-2025), naranja hasta 40% (2019-2023), rojo arriba"),
    "ipc_alimentos": ("conceptual", "encarecimiento relativo rebaseado a 4T-2023 (ADR-0033); ancla en fecha fija"),
    "peso_tarifas": ("externa", "canasta IIEP/RIPTE: agua+energía contra 10-15% (Banco Mundial) y transporte contra 5% (ONU-Hábitat), evaluados por separado sin compensación (ADR-0235)"),
    "alquiler_real": ("conceptual", "encarecimiento relativo del alquiler rebaseado a 4T-2023 (ADR-0111)"),
    "alquiler_udesa_real": ("conceptual", "alquiler pedido en los avisos, reconstruido como nivel y deflactado por el IPC, rebaseado a 4T-2023 como el alquiler del IPC: 100 = igual que a fines de 2023, ancla neutra, no calibrada al rango observado (ADR-0386, ADR-0411)"),
    "mora_familias": ("externa", "cortes fijos (ADR-0425): verde hasta 5% (consumo en Chile, México, Colombia, Perú y Uruguay 2,5-5,5%), amarillo hasta 8% (récord de Brasil 8,1%), naranja hasta 12%, rojo arriba"),
    "carga_servicio_deuda_hogares": (
        "externa",
        "cortes fijos (ADR-0425): verde hasta 15%, amarillo hasta 20% (mínimo reciente de Brasil), naranja hasta 30% (umbral de sobreendeudamiento y récord brasileño 29,7%), rojo arriba"),
    "icg_utdt": ("conceptual", "confianza en el Gobierno rebaseada a la fecha fija 4T-2023, sin invertir (ADR-0345)"),
    "mortalidad_pymes": ("conceptual", "nivel del IPI desestacionalizado rebaseado a 4T-2023; ancla en fecha fija"),
    "despacho_cemento": ("conceptual", "nivel del ISAC desestacionalizado rebaseado a 4T-2023; ancla en fecha fija"),
    "subocupacion_demandante": ("conceptual", "subocupación demandante rebaseada a 4T-2023, invertida; ancla en fecha fija"),
    "empleo_registrado": ("conceptual", "asalariados privados registrados (SIPA) rebaseados a 4T-2023, sin invertir (ADR-0130); ancla en fecha fija"),
    # `icc_utdt` YA NO puntúa (ADR-0314): salió del ITCIS y pasó a ancla de
    # validación externa, así que no tiene procedencia que declarar acá — la
    # circularidad no aplica a lo que no compone el índice.
    "sentimiento_digital": ("conceptual",
                            "canasta de 6 búsquedas, cada término rebaseado a su propio 4T-2023 "
                            "y promediado con peso igual, invertida (ADR-0034, ADR-0222); "
                            "ancla en fecha fija"),
    "trabajo_independiente": ("conceptual",
                             "participación rebaseada a 4T-2023; ancla en fecha fija (ADR-0219)"),
    "consumo_carne_vacuna": ("conceptual",
                             "consumo aparente de carne vacuna por habitante (SAGYP) "
                             "rebaseado a 4T-2023; ancla en fecha fija (ADR-0322, ADR-0392)"),
    "consumo_carnes_total": ("conceptual",
                             "consumo aparente de las tres carnes por habitante (SAGYP) "
                             "rebaseado a 4T-2023; ancla en fecha fija (ADR-0339, ADR-0392)"),
    "motorizacion_total": ("conceptual",
                          "autos + motos per cápita, móvil 12m rebaseado a 4T-2023 "
                          "(ADR-0224); ancla en fecha fija. EXENTO del tope de 140: "
                          "a 0,89% de peso el techo acota una compensación que el "
                          "peso ya acota, y contra esta base —deprimida— 140 es el "
                          "nivel de un año normal, no un outlier"),
    "consumo_naftas": ("conceptual",
                       "litros de nafta por habitante, móvil 12m rebaseado a 4T-2023 "
                       "(ADR-0448, misma forma que `motorizacion_total`); ancla en fecha fija"),
    "consumo_electricidad": ("conceptual",
                             "kWh residenciales por habitante, móvil 12m rebaseado a 4T-2023 "
                             "(ADR-0448); ancla en fecha fija. El móvil saca la estación pero "
                             "no un año entero más caluroso o más frío"),
    "consumo_supermercados": ("conceptual", "serie desestacionalizada del INDEC rebaseada a 4T-2023 (ADR-0225); ancla en fecha fija, sin móvil 12m porque la fuente ya la desestacionalizó"),
    "inseguridad": ("conceptual", "IVI rebaseado a 4T-2023 (ADR-0393; antes ene-2024, ADR-0032); ancla en fecha fija, no rango observado"),
    "tasa_homicidios": ("historia_larga",
                       "tasa_hechos del SNIC (ya calculada por la fuente, cada 100.000 hab.), "
                       "serie oficial 2000-2025 (26 años); rebase contra la MEDIANA de esos "
                       "26 años (5,76), corregido: el ancla original (propio 2023, 4,32) se "
                       "declaraba «cerca de la mediana» y en realidad cae en el percentil 11 "
                       "(25% por debajo) — pico 9,21 en 2002, mínimo 3,48 en 2025. Anclar contra "
                       "la mediana de la serie completa, no un año elegido, es lo que corrige la "
                       "circularidad de convención (ADR-0327, corrección post-merge)"),
    "tasa_robos": ("historia_larga",
                  "tasa_hechos del SNIC, misma serie oficial 2000-2025 que homicidios; "
                  "rebase contra la MEDIANA de los 26 años (925,1), corregido: el ancla "
                  "original (propio 2023, 985,1) caía en el percentil 69, sesgando el "
                  "semáforo hacia el verde. Limitación declarada en la ficha: el punto 2025 "
                  "(778,1) tiene una caída interanual que no se pudo confirmar contra un "
                  "informe metodológico del SNIC (ADR-0327, corrección post-merge)"),
    "ratio_motos_autos": ("conceptual",
                         "motos por cada auto patentado, móvil 12m rebaseado a 4T-2023 "
                         "(el mismo colector y la misma base que `motorizacion_total`); "
                         "ancla en fecha fija, no rango observado. La distancia a 100 se "
                         "amortigua a la mitad (factor 0,5) antes de entrar a la escala de "
                         "tensión: sin amortiguar nace saturado en el techo de la escala con "
                         "sólo +38,8% de crecimiento sobre la base (ADR-0328, corrección "
                         "post-merge)"),
}


def _indicadores_del_indice():
    """{indicador: (sigla, peso_efectivo_nominal)} de los que PUNTÚAN hoy.

    El ITVC entra igual que los otros tres pese a no tener bandas: su
    DIMENSIONES_ITVC tiene la misma forma (peso de dimensión × peso interno) y
    sus componentes se clasifican por su ancla de rebase, no por cortes de banda
    (ADR-0123)."""
    out = {}
    for mod, sig in ((itcm, "ITCM"), (itcg, "ITCG"), (itcp, "ITCP"), (itvc, "ITVC")):
        dims = getattr(mod, f"DIMENSIONES_{sig}")
        for dim in dims.values():
            peso_dim = dim["peso"]
            for ind, peso_ind in dim["indicadores"].items():
                out[ind] = (sig, peso_dim * peso_ind)
    return out


def informe() -> dict:
    """Cuánto del peso de cada índice descansa en cada tipo de ancla."""
    indicadores = _indicadores_del_indice()
    por_indice = {}
    faltantes = []
    for ind, (sig, peso) in indicadores.items():
        if ind not in PROCEDENCIA:
            faltantes.append(ind)
            continue
        categoria, motivo = PROCEDENCIA[ind]
        bloque = por_indice.setdefault(sig, {"peso_total": 0.0, "categorias": {}, "detalle": []})
        bloque["peso_total"] += peso
        bloque["categorias"][categoria] = bloque["categorias"].get(categoria, 0.0) + peso
        bloque["detalle"].append({"indicador": ind, "categoria": categoria,
                                  "peso": round(peso, 4), "motivo": motivo})

    for sig, bloque in por_indice.items():
        total = bloque["peso_total"] or 1.0
        bloque["share"] = {c: round(p / total, 3) for c, p in bloque["categorias"].items()}
        # el número que la auditoría pide vigilar
        riesgo = sum(p for c, p in bloque["categorias"].items()
                     if c in ("convencion", "sin_declarar"))
        bloque["share_circular"] = round(riesgo / total, 3)
        bloque["detalle"].sort(key=lambda d: (CATEGORIAS.index(d["categoria"]), -d["peso"]))

    return {"por_indice": por_indice, "sin_clasificar": sorted(faltantes)}


def main():
    r = informe()
    if r["sin_clasificar"]:
        print(f"[WARN] indicadores sin procedencia declarada: {r['sin_clasificar']}")
    print("Procedencia de las anclas — cuánto del peso de cada índice es circular\n")
    for sig, b in sorted(r["por_indice"].items()):
        print(f"{sig}  (riesgo de circularidad: {b['share_circular']:.0%} del peso)")
        for cat in CATEGORIAS:
            if cat in b["share"]:
                print(f"    {cat:15s} {b['share'][cat]:5.0%}")
        print()
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] {SALIDA}")


if __name__ == "__main__":
    main()
