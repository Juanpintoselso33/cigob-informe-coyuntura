# Manual metodológico — cinturón Política (ITCP)

> **Generado** por `scripts/manual_cinturon.py` desde el código que corre
> (`scripts/itcp.py`) y el frontmatter de los ADR. No editar a mano.
>
> Dice el **método**, no el valor: los números los deriva el pipeline
> (ADR-0156), así que este documento no caduca cuando cambia el dato.

Los ADR responden *por qué* se decidió cada cosa y *cuándo*. Este manual
responde *qué rige hoy*. Para la historia de una decisión, seguí el link
al ADR.

## Dimensiones y pesos

| Dimensión | Peso | Indicadores |
|---|---:|---|
| `poder_legislativo` | 39% | `eficacia_legislativa`, `cobertura_judicial`, `insistencias_vetos`, `rechazos_decretos` |
| `alianzas_territoriales` | 20% | `alineamiento_senadores_prov`, `adhesion_reformas_provincial` |
| `cohesion_interna` | 16% | `cohesion_bloque`, `votos_sobre_bancas` |
| `conflicto_social` | 11% | `conflictividad_nacional`, `jornadas_individuales_no_trabajadas_12m` |
| `sector_privado` | 14% | `apoyo_empresario`, `apoyo_comercio`, `apoyo_campo`, `apoyo_construccion` |

Suma de pesos: 100%.

## Qué mide cada indicador

### Dimensión `poder_legislativo` (39%)

#### Eficacia legislativa de proyectos maduros

`eficacia_legislativa`

| | |
|---|---|
| Peso dentro de la dimensión | 55% |
| Peso efectivo en el índice | **21.3%** |
| Familia de lectura | capacidad propia |
| Rezago declarado | 18 meses |
| Procedencia del ancla | `externa` — Directorio Legislativo: 40-50% Macri · 63-67% Alberto Fernández · 75-82% CFK (ADR-0061) |

**Bandas**: > 50 → 100 · 30–50 → 85 · 15–30 → 65 · 5–15 → 40 · ≤ 5 → 10

**Lo gobiernan**: [ADR-0061](../adr/0061-eficacia-legislativa-cohorte-madura.md) eficacia_legislativa: cohorte madura en vez de ventana compartida, anclas contra benchmark histórico externo · [ADR-0063](../adr/0063-eficacia-legislativa-expedientes-jgm.md) eficacia_legislativa: los expedientes JGM (Jefatura de Gabinete) son del Ejecutivo — el Presupuesto era invisible · [ADR-0070](../adr/0070-eficacia-mascara-era-validacion.md) máscara de era para eficacia_legislativa en la reconstrucción del ITCP · [ADR-0422](../adr/0422-el-poder-judicial-se-disuelve-en-poder-legislativo.md) El Poder judicial se disuelve en poder legislativo · [ADR-0429](../adr/0429-el-peso-de-decretos-por-ley-pasa-a-eficacia-legislativa.md) El peso de decretos por ley pasa entero a eficacia legislativa · [ADR-0431](../adr/0431-diputados-sin-portal-de-datos-ventana-de-45-dias.md) Sin el portal de datos de Diputados, eficacia y votos sobre bancas toleran 45 días · [ADR-0432](../adr/0432-eficacia-y-votos-sobre-bancas-se-leen-del-buscador-de-diputados.md) Si el portal de datos de Diputados no responde, eficacia y votos sobre bancas se leen del buscador de proyectos

#### Cobertura de cargos judiciales

`cobertura_judicial`

| | |
|---|---|
| Peso dentro de la dimensión | 20% |
| Peso efectivo en el índice | **7.7%** |
| Familia de lectura | capacidad propia |
| Rezago declarado | 1 meses |
| Procedencia del ancla | `conceptual` — niveles redondos de cobertura de un cuerpo (>90 completa · 80-90 buena · 70-80 aceptable · 60-70 deficitaria · ≤60 crítica), explícitamente NO calibrados contra el rango observado 64-73%, que es desempeño real y bajo (ADR-0126) |

**Bandas**: > 90 → 100 · 80–90 → 85 · 70–80 → 65 · 60–70 → 40 · ≤ 60 → 10

**Lo gobiernan**: [ADR-0126](../adr/0126-el-itcp-abre-la-dimension-poder-judicial.md) El ITCP abre la dimensión del Poder Judicial · [ADR-0144](../adr/0144-el-piloto-de-concursos-corrobora-cobertura-judicial.md) El piloto de concursos corrobora la cobertura judicial · [ADR-0240](../adr/0240-el-numerador-viaja-con-su-fecha.md) El numerador viaja con su fecha · [ADR-0297](../adr/0297-cobertura-excluye-corte-y-renovaciones.md) Cobertura excluye Corte Suprema y renovaciones · [ADR-0298](../adr/0298-cobertura-concilia-movimientos-netos-y-bajas.md) Cobertura concilia movimientos netos y bajas · [ADR-0374](../adr/0374-la-tasa-de-la-corte-y-las-comisiones-del-consejo-salen-del-indice-politico.md) La tasa de la Corte y las comisiones del Consejo salen del índice político · [ADR-0422](../adr/0422-el-poder-judicial-se-disuelve-en-poder-legislativo.md) El Poder judicial se disuelve en poder legislativo

#### Vetos que el Congreso dio vuelta

`insistencias_vetos`

| | |
|---|---|
| Peso dentro de la dimensión | 12% |
| Peso efectivo en el índice | **4.8%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 6 meses |
| Procedencia del ancla | `conceptual` — el ancla es el cero —ningún veto insistido por las dos cámaras en 12 meses—; cada insistencia exige dos tercios en las dos cámaras, así que uno ya es amarillo, tres naranja y cuatro o más rojo (ADR-0377) |

**Bandas**: ≤ 0 → 100 · 0–2 → 60 · 2–4 → 35 · > 4 → 10

**Lo gobiernan**: [ADR-0377](../adr/0377-vetos-insistidos-y-decretos-derogados-reemplazan-quorum-y-desafios.md) Vetos insistidos y decretos derogados reemplazan a quórum y desafíos · [ADR-0410](../adr/0410-el-tipo-del-decreto-sale-del-original-y-la-insistencia-de-la-segunda-camara.md) El tipo del decreto sale del original, y la insistencia se fecha en la segunda cámara · [ADR-0422](../adr/0422-el-poder-judicial-se-disuelve-en-poder-legislativo.md) El Poder judicial se disuelve en poder legislativo

#### Decretos derogados por el Congreso

`rechazos_decretos`

| | |
|---|---|
| Peso dentro de la dimensión | 12% |
| Peso efectivo en el índice | **4.8%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 6 meses |
| Procedencia del ancla | `conceptual` — el ancla es el cero —ningún decreto derogado por las dos cámaras en 12 meses (ley 26.122)—; uno ya es amarillo, tres naranja y cuatro o más rojo (ADR-0377) |

**Bandas**: ≤ 0 → 100 · 0–2 → 60 · 2–4 → 35 · > 4 → 10

**Lo gobiernan**: [ADR-0377](../adr/0377-vetos-insistidos-y-decretos-derogados-reemplazan-quorum-y-desafios.md) Vetos insistidos y decretos derogados reemplazan a quórum y desafíos · [ADR-0410](../adr/0410-el-tipo-del-decreto-sale-del-original-y-la-insistencia-de-la-segunda-camara.md) El tipo del decreto sale del original, y la insistencia se fecha en la segunda cámara · [ADR-0422](../adr/0422-el-poder-judicial-se-disuelve-en-poder-legislativo.md) El Poder judicial se disuelve en poder legislativo

### Dimensión `alianzas_territoriales` (20%)

#### Alineamiento de senadores por provincia

`alineamiento_senadores_prov`

| | |
|---|---|
| Peso dentro de la dimensión | 50% |
| Peso efectivo en el índice | **10.2%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 1.5 meses |
| Procedencia del ancla | `historia_larga` — anclas mixtas: 25 → 10 y 50 → 65 son conceptuales (un cuarto y la mitad de los votos ajenos coinciden con el oficialismo); 77 → 100 es la mediana de los tres gobiernos anteriores medidos igual (Fernández de Kirchner 2012-2015, Macri 2015-2019, Fernández 2019-2023: 134 meses). Antes, 40/50/60/70 calibradas con la serie propia del mandato (ADR-0038, ADR-0402) |

**Bandas**: > 77 → 100 · 50–77 → 65 · 25–50 → 10 · ≤ 25 → 10

**Lo gobiernan**: [ADR-0093](../adr/0093-la-dimension-federal-dice-que-no-mide.md) La dimensión federal declara lo que no mide · [ADR-0284](../adr/0284-cohesion-publica-fechas-y-cache-por-camara.md) Cohesión publica fechas y caché por cámara · [ADR-0400](../adr/0400-el-bloque-del-senador-es-el-del-dia-de-la-votacion.md) El bloque del senador es el del día de la votación · [ADR-0402](../adr/0402-el-alineamiento-de-senadores-se-compara-con-la-historia.md) El alineamiento de senadores se compara con la historia

#### Provincias adheridas al régimen de grandes inversiones

`adhesion_reformas_provincial`

| | |
|---|---|
| Peso dentro de la dimensión | 50% |
| Peso efectivo en el índice | **10.2%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 0 meses |
| Procedencia del ancla | `conceptual` — anclas NO tocadas: la adhesión es un evento irreversible y el rango de hoy es un punto de partida, no el rango final (ADR-0044) |

**Bandas**: > 80 → 100 · 60–80 → 85 · 40–60 → 65 · 20–40 → 40 · ≤ 20 → 10

**Lo gobiernan**: [ADR-0044](../adr/0044-adhesion-reformas-provincial-serie-mensual.md) adhesion_reformas_provincial: serie mensual real vía investigación manual de fechas provinciales · [ADR-0304](../adr/0304-adhesion-rigi-completa-catalogo-con-leyes.md) La ley publicada completa el catálogo de adhesiones

### Dimensión `cohesion_interna` (16%)

#### Cohesión del bloque oficialista (ambas cámaras)

`cohesion_bloque`

| | |
|---|---|
| Peso dentro de la dimensión | 50% |
| Peso efectivo en el índice | **8.1%** |
| Familia de lectura | capacidad propia |
| Rezago declarado | 1.5 meses |
| Procedencia del ancla | `historia_larga` — media y desvíos de la cohesión del bloque PRO de Macri, dic-2015 a dic-2018, medida igual (65/35, 90 días, sólo votaciones divididas): 89,8 → 10 · 93,4 → 40 · 97,0 → 65 · 99,9 → 100. Antes, calibrada contra la serie propia del mandato (ADR-0042/0048, ADR-0401) |

**Bandas**: > 99.9 → 100 · 97–99.9 → 65 · 93.4–97 → 40 · 89.8–93.4 → 10 · ≤ 89.8 → 10

**Lo gobiernan**: [ADR-0041](../adr/0041-cohesion-bloque-diputados-cache-permanente-y-serie-mensual.md) cohesion_bloque (Diputados): caché permanente por acta y serie mensual real · [ADR-0284](../adr/0284-cohesion-publica-fechas-y-cache-por-camara.md) Cohesión publica fechas y caché por cámara · [ADR-0376](../adr/0376-votos-sobre-bancas-entra-a-cohesion.md) Los votos ajenos al aprobar leyes entran a la cohesión interna · [ADR-0400](../adr/0400-el-bloque-del-senador-es-el-del-dia-de-la-votacion.md) El bloque del senador es el del día de la votación · [ADR-0401](../adr/0401-la-cohesion-mide-las-votaciones-divididas-contra-la-historia.md) La cohesión mide las votaciones divididas, contra la historia · [ADR-0434](../adr/0434-actas-de-diputados-desde-argentinadatos-si-la-camara-no-las-da.md) Si la Cámara no da un acta de Diputados, se lee de ArgentinaDatos

#### Diputados a favor de las leyes del Ejecutivo

`votos_sobre_bancas`

| | |
|---|---|
| Peso dentro de la dimensión | 50% |
| Peso efectivo en el índice | **8.1%** |
| Familia de lectura | capacidad propia |
| Rezago declarado | 0.5 meses |
| Procedencia del ancla | `conceptual` — cortes de Luis en diputados a favor: 129 es la mayoría absoluta de 257 (verde por encima), 119 y 109 escalones de diez votos; puntas en 172 (dos tercios) y 99 (ADR-0423) |

**Bandas**: > 172 → 100 · 129.1–172 → 60 · 119–129.1 → 40 · 109–119 → 20 · ≤ 109 → 10

**Lo gobiernan**: [ADR-0376](../adr/0376-votos-sobre-bancas-entra-a-cohesion.md) Los votos ajenos al aprobar leyes entran a la cohesión interna · [ADR-0400](../adr/0400-el-bloque-del-senador-es-el-del-dia-de-la-votacion.md) El bloque del senador es el del día de la votación · [ADR-0423](../adr/0423-votos-ajenos-pasa-a-diputados-a-favor-por-mes.md) Votos ajenos pasa a diputados a favor, por mes · [ADR-0431](../adr/0431-diputados-sin-portal-de-datos-ventana-de-45-dias.md) Sin el portal de datos de Diputados, eficacia y votos sobre bancas toleran 45 días · [ADR-0432](../adr/0432-eficacia-y-votos-sobre-bancas-se-leen-del-buscador-de-diputados.md) Si el portal de datos de Diputados no responde, eficacia y votos sobre bancas se leen del buscador de proyectos · [ADR-0434](../adr/0434-actas-de-diputados-desde-argentinadatos-si-la-camara-no-las-da.md) Si la Cámara no da un acta de Diputados, se lee de ArgentinaDatos

### Dimensión `conflicto_social` (11%)

#### Conflictividad social (país)

`conflictividad_nacional`

| | |
|---|---|
| Peso dentro de la dimensión | 60% |
| Peso efectivo en el índice | **6.5%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 7 meses |
| Procedencia del ancla | `historia_larga` — uno y dos desvíos (14,7 pp) de la variación interanual de 2020-2023, previa al mandato (ADR-0390) |

**Bandas**: ≤ -30 → 100 · -30–-15 → 85 · -15–15 → 65 · 15–30 → 40 · > 30 → 10

**Lo gobiernan**: [ADR-0132](../adr/0132-conflictividad-nacional-de-donde-viene-y-sobre-que-actua.md) Conflictividad nacional: de dónde viene y sobre qué actúa · [ADR-0232](../adr/0232-la-intensidad-laboral-complementa-la-calle.md) La intensidad laboral complementa la calle · [ADR-0303](../adr/0303-acled-semana-inicia-el-sabado.md) La semana ACLED empieza el sábado · [ADR-0390](../adr/0390-conflictividad-con-cortes-de-la-historia-previa.md) Conflictividad con cortes de la historia previa · [ADR-0399](../adr/0399-el-rezago-suma-la-demora-de-publicacion.md) El rezago suma la demora de publicación

#### Intensidad de los paros

`jornadas_individuales_no_trabajadas_12m`

| | |
|---|---|
| Peso dentro de la dimensión | 40% |
| Peso efectivo en el índice | **4.3%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 9 meses |
| Procedencia del ancla | `historia_larga` — cortes en los percentiles 5/25/50/75 (4,0 · 5,9 · 7,6 · 9,1 millones) de las 204 ventanas de 12 meses de la serie oficial anteriores al mandato, dic-2006 a nov-2023; no se miró 2024-2026 (ADR-0232, ADR-0388) |

**Bandas**: ≤ 4e+06 → 100 · 4e+06–5.9e+06 → 85 · 5.9e+06–7.6e+06 → 65 · 7.6e+06–9.1e+06 → 40 · > 9.1e+06 → 10

**Lo gobiernan**: [ADR-0232](../adr/0232-la-intensidad-laboral-complementa-la-calle.md) La intensidad laboral complementa la calle · [ADR-0295](../adr/0295-jornadas-exige-doce-meses-calendario.md) Jornadas exige doce meses calendario · [ADR-0388](../adr/0388-jornadas-no-trabajadas-con-escala-que-se-mueve.md) Jornadas no trabajadas con una escala que se mueve · [ADR-0399](../adr/0399-el-rezago-suma-la-demora-de-publicacion.md) El rezago suma la demora de publicación

### Dimensión `sector_privado` (14%)

#### Postura pública de la industria

`apoyo_empresario`

| | |
|---|---|
| Peso dentro de la dimensión | 25% |
| Peso efectivo en el índice | **3.5%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 6 meses |
| Procedencia del ancla | `conceptual` — el rango TEÓRICO del saldo (−1 a +1) partido en cinco tramos iguales y centrado en el cero —apoya tanto como critica—; no se mira el rango observado, que ni siquiera toca los extremos (ADR-0150) |

**Bandas**: > 0.6 → 100 · 0.2–0.6 → 85 · -0.2–0.2 → 65 · -0.6–-0.2 → 40 · ≤ -0.6 → 10

**Lo gobiernan**: [ADR-0145](../adr/0145-apoyo-empresario-la-fuente-sirve-la-metrica-no.md) Apoyo empresario: la fuente sirve, la métrica no · [ADR-0148](../adr/0148-apoyo-empresario-con-uia-la-metrica-funciona.md) Apoyo empresario: con UIA, la métrica funciona · [ADR-0149](../adr/0149-detector-de-postura-empresaria.md) Detector de postura empresaria · [ADR-0150](../adr/0150-apoyo-empresario-entra-al-itcp.md) Apoyo empresario entra al ITCP, y el bug que lo encontró · [ADR-0151](../adr/0151-el-corpus-estaba-truncado-y-la-codificacion-se-rehace.md) El corpus estaba truncado: `apoyo_empresario` se recodifica entero · [ADR-0265](../adr/0265-una-dimension-no-promete-vias-que-ya-no-puntuan.md) Una dimensión no promete vías que ya no puntúan · [ADR-0310](../adr/0310-apoyo-empresario-vuelve-con-el-corpus-cerrado.md) El saldo empresario vuelve al ITCP con el corpus cerrado · [ADR-0332](../adr/0332-una-camara-que-calla-no-dispara-nada.md) Una cámara que calla no dispara nada, y el saldo sigue saliendo · [ADR-0334](../adr/0334-aea-sale-del-perimetro-y-el-rotulo-dice-uia.md) AEA sale del perímetro y el rótulo dice lo que mide · [ADR-0335](../adr/0335-el-saldo-empresario-necesita-tres-comunicados.md) El saldo empresario necesita al menos tres comunicados · [ADR-0372](../adr/0372-la-brecha-de-obra-publica-sale-del-indice-politico.md) La brecha de obra pública sale del índice político · [ADR-0380](../adr/0380-mas-camaras-en-la-postura-empresaria.md) Más cámaras en la postura empresaria: entra el comercio · [ADR-0391](../adr/0391-la-construccion-y-las-autopartistas-entran-a-la-postura-empresaria.md) La construcción y las autopartistas entran a la postura empresaria

#### Postura pública del comercio

`apoyo_comercio`

| | |
|---|---|
| Peso dentro de la dimensión | 25% |
| Peso efectivo en el índice | **3.5%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 6 meses |
| Procedencia del ancla | `conceptual` — las mismas anclas del saldo de la industria —el rango TEÓRICO (−1 a +1) en cinco tramos iguales centrado en el cero—, fijadas antes de ver la serie del comercio; no se miró el rango observado, que de hecho toca el extremo +1,0 (ADR-0150, ADR-0380) |

**Bandas**: > 0.6 → 100 · 0.2–0.6 → 85 · -0.2–0.2 → 65 · -0.6–-0.2 → 40 · ≤ -0.6 → 10

**Lo gobiernan**: [ADR-0380](../adr/0380-mas-camaras-en-la-postura-empresaria.md) Más cámaras en la postura empresaria: entra el comercio · [ADR-0391](../adr/0391-la-construccion-y-las-autopartistas-entran-a-la-postura-empresaria.md) La construcción y las autopartistas entran a la postura empresaria · [ADR-0452](../adr/0452-las-fechas-de-la-cac-son-las-de-cada-nota.md) Las fechas de los comunicados de la CAC son las de cada nota

#### Postura pública del campo

`apoyo_campo`

| | |
|---|---|
| Peso dentro de la dimensión | 25% |
| Peso efectivo en el índice | **3.5%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 6 meses |
| Procedencia del ancla | `conceptual` — las mismas anclas del saldo de la industria y del comercio —el rango TEÓRICO (−1 a +1) en cinco tramos iguales centrado en el cero—, fijadas antes de ver la serie del campo (ADR-0150, ADR-0384) |

**Bandas**: > 0.6 → 100 · 0.2–0.6 → 85 · -0.2–0.2 → 65 · -0.6–-0.2 → 40 · ≤ -0.6 → 10

**Lo gobiernan**: [ADR-0384](../adr/0384-el-campo-entra-a-la-postura-empresaria.md) El campo entra a la postura empresaria · [ADR-0391](../adr/0391-la-construccion-y-las-autopartistas-entran-a-la-postura-empresaria.md) La construcción y las autopartistas entran a la postura empresaria · [ADR-0453](../adr/0453-la-sra-se-lee-con-un-lector-externo-si-el-sitio-rechaza.md) La SRA se lee con un lector externo si su sitio rechaza al colector

#### Postura pública de la construcción

`apoyo_construccion`

| | |
|---|---|
| Peso dentro de la dimensión | 25% |
| Peso efectivo en el índice | **3.5%** |
| Familia de lectura | tensión externa |
| Rezago declarado | 6 meses |
| Procedencia del ancla | `conceptual` — las mismas anclas del saldo de la industria, el comercio y el campo —el rango TEÓRICO (−1 a +1) en cinco tramos iguales centrado en el cero—, fijadas antes de ver la serie de la construcción (ADR-0150, ADR-0391) |

**Bandas**: > 0.6 → 100 · 0.2–0.6 → 85 · -0.2–0.2 → 65 · -0.6–-0.2 → 40 · ≤ -0.6 → 10

**Lo gobiernan**: [ADR-0391](../adr/0391-la-construccion-y-las-autopartistas-entran-a-la-postura-empresaria.md) La construcción y las autopartistas entran a la postura empresaria

## Se releva y no puntúa

Estos indicadores se siguen scrapeando y cacheando, pero están fuera
del índice y fuera del tablero. Sus bandas quedan como referencia
histórica.

- `bloqueo_sostenido` — Bloqueo legislativo sostenido (declarado como contexto)
- `brecha_obra_publica` — Brecha de expectativas: obra pública frente a privada
- `cohesion_bloque_senado` — Cohesión del bloque de La Libertad Avanza (Senado, fusionado)
- `comisiones_caidas` — Comisiones sin sanción (declarado como contexto)
- `derrotas_legislativas` — Derrotas legislativas del Ejecutivo (declarado como contexto)
- `desafios_legislativos` — Normas desafiadas en el recinto
- `gobernadores_alineamiento` — Alineamiento de gobernadores (retirado)
- `iaf_transferencias` — Armonía federal (transferencias)
- `judicializacion` — Densidad de menciones cautelares en sumarios del Sistema Argentino de Información Jurídica
- `movilizacion_cepa` — Tensión social (Centro de Economía Política Argentina) (declarado como contexto)
- `paralisis_denuncias` — Actividad de las comisiones de control
- `produccion_legislativa` — Producción legislativa del Congreso
- `protestas_caba` — Protestas en la Ciudad de Buenos Aires (Proyecto de Datos de Ubicación y Eventos de Conflictos Armados) (declarado como contexto)
- `ratio_dnu` — Decretos de necesidad y urgencia por ley
- `rotacion_gabinete` — Rotación del gabinete (declarado como contexto)
- `transferencias_no_automaticas` — Transferencias no automáticas a provincias
- `velocidad_resolucion` — Tasa de resolución de la Corte
- `veto_quorum` — Sesiones caídas por falta de quórum

## Decisiones abiertas

12 ADR vigentes de este cinturón declaran algo pendiente de decisión editorial. No son trabajo técnico: son llamadas que sólo puede hacer el editor.

> La detección lee la prosa, así que **sobre-reporta a propósito**: si un ADR anota un pendiente y lo resuelve unos párrafos más abajo, sigue apareciendo acá. Se prefiere ese error al contrario —perder una decisión realmente abierta—. La marca ⚠️ sí es firme: sale de las relaciones declaradas entre ADR, no de adivinar sobre el texto.

- **[ADR-0094](../adr/0094-lectura-por-partes-del-itcp.md)** — El ITCP se puede leer por partes: tensión, capacidad y recursos
  <br>como decisión editorial pendiente.
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0132, ADR-0171. Verificar antes de tratarlo como abierto.
- **[ADR-0132](../adr/0132-conflictividad-nacional-de-donde-viene-y-sobre-que-actua.md)** — Conflictividad nacional: de dónde viene y sobre qué actúa
  <br>quedó anotado como pendiente editorial si el indicador **corresponde al cinturón
- **[ADR-0134](../adr/0134-paralisis-de-denuncias-la-fuente-sirve-y-el-dato-contradice-la-hipotesis.md)** — Parálisis de denuncias: la fuente sirve, y el dato contradice la hipótesis
  <br>2. **No se incorpora todavía ningún indicador al ITCP.** Faltan dos decisiones
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0166, ADR-0168, ADR-0268. Verificar antes de tratarlo como abierto.
- **[ADR-0135](../adr/0135-cautelares-judicializacion-si-bloqueo-no.md)** — Cautelares: judicialización sí, bloqueo cautelar no
  <br>- **Judicialización: viable** — queda como candidata construible. La densidad cautelar normalizada en jurisdicción Federal + Nacional nace discriminando: rango ×3,5, historia desde 2016 para calibrar 
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0166, ADR-0168. Verificar antes de tratarlo como abierto.
- **[ADR-0136](../adr/0136-apoyo-publico-de-camaras-el-problema-es-a-quien-le-hablan.md)** — Apoyo público de las cámaras: el problema es a quién le hablan
  <br>- Queda pendiente y explícito que **SRA y AmCham no se pudieron evaluar** por
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0139. Verificar antes de tratarlo como abierto.
- **[ADR-0137](../adr/0137-agenda-comun-el-cociente-se-mueve-por-el-denominador.md)** — Agenda común: el cociente se mueve por el denominador
  <br>3. **Queda pendiente la decisión editorial de orientación**, igual que en
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0166, ADR-0168. Verificar antes de tratarlo como abierto.
- **[ADR-0139](../adr/0139-correccion-tres-imposibles-que-no-lo-eran.md)** — Corrección: tres "imposibles" que no lo eran
  <br>3. **No se incorpora todavía ninguno**, por la misma razón que ADR-0134/0135/0137:
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0166, ADR-0168. Verificar antes de tratarlo como abierto.
- **[ADR-0147](../adr/0147-el-universo-de-un-caso-era-un-artefacto.md)** — El universo de un caso era un artefacto de la consulta
  <br>- **Suspender la decisión editorial pendiente, no responderla** — elegida: no tiene sentido decidir si el ITCP admite un indicador de evento antes de saber cuántos eventos hay.
- **[ADR-0148](../adr/0148-apoyo-empresario-con-uia-la-metrica-funciona.md)** — Apoyo empresario: con UIA, la métrica funciona
  <br>2. **NO se incorpora todavía al ITCP.** Falta la **segunda pasada de codificación
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0150. Verificar antes de tratarlo como abierto.
- **[ADR-0166](../adr/0166-regla-de-orientacion-para-indicadores-de-control.md)** — La orientación de un indicador sale de la pregunta que responde
  <br>dice explícitamente: *"No se incorpora todavía ninguno, por la misma razón que
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0168. Verificar antes de tratarlo como abierto.
- **[ADR-0334](../adr/0334-aea-sale-del-perimetro-y-el-rotulo-dice-uia.md)** — AEA sale del perímetro y el rótulo dice lo que mide
  <br>otra decisión (ver arriba) y queda pendiente.
- **[ADR-0432](../adr/0432-eficacia-y-votos-sobre-bancas-se-leen-del-buscador-de-diputados.md)** — Si el portal de datos de Diputados no responde, eficacia y votos sobre bancas se leen del buscador de proyectos
  <br>- Lo que el buscador no sabe queda pendiente, no se adivina.

## Todos los ADR vigentes de este cinturón

122 en total. El índice completo, con los superados y rechazados, está en [docs/adr/README.md](../adr/README.md).

- [0012](../adr/0012-reconstruccion-series-historicas.md) — Reconstrucción de series históricas para indicadores sin histórico (backfill)
- [0036](../adr/0036-itcp-parametrica-politica.md) — ITCP: el cinturón de política se puntúa con la paramétrica de 5 dimensiones (decisión editorial, sin doc CIGOB)
- [0038](../adr/0038-alineamiento-senadores-recalibracion-bandas.md) — alineamiento_senadores_prov: recalibración de anclas ITCP con backfill mensual real
- [0039](../adr/0039-cohesion-bloque-senado-recalibracion-bandas.md) — cohesion_bloque_senado: recalibración de anclas ITCP con backfill mensual real
- [0040](../adr/0040-cohesion-bloque-diputados-desbloqueo-pdf.md) — cohesion_bloque (Diputados): desbloqueado vía endpoint PDF directo, sin evadir el anti-bot de la SPA
- [0041](../adr/0041-cohesion-bloque-diputados-cache-permanente-y-serie-mensual.md) — cohesion_bloque (Diputados): caché permanente por acta y serie mensual real
- [0042](../adr/0042-cohesion-bloque-diputados-recalibracion-bandas.md) — cohesion_bloque (Diputados): recalibración de bandas ITCP con backfill mensual real
- [0043](../adr/0043-protestas-caba-recalibracion-bandas.md) — protestas_caba: recalibración de bandas ITCP con la serie ACLED ya existente
- [0044](../adr/0044-adhesion-reformas-provincial-serie-mensual.md) — adhesion_reformas_provincial: serie mensual real vía investigación manual de fechas provinciales
- [0045](../adr/0045-comisiones-caidas-recalibracion-bandas.md) — comisiones_caidas: recalibración de bandas ITCP (saturación en espejo)
- [0046](../adr/0046-derrotas-legislativas-itcp.md) — `derrotas_legislativas`: nuevo indicador del ITCP (vetos insistidos + decretos rechazados, fusionados)
- [0047](../adr/0047-rotacion-gabinete-itcp.md) — rotacion_gabinete: la rotación ministerial entra al ITCP (pata ejecutiva de cohesión interna)
- [0048](../adr/0048-revision-editorial-cinturon-politica.md) — Revisión editorial del cinturón política: rotación y protestas a contexto, cohesión fusionada en un compuesto bicameral
- [0052](../adr/0052-conflictividad-nacional-acled.md) — Conflicto social del ITCP: `conflictividad_nacional` (ACLED país entero) reemplaza a `movilizacion_cepa`
- [0058](../adr/0058-ratio-dnu-ventana-movil-12m.md) — ratio_dnu: ventana móvil de 365 días (reemplaza al acumulado del año calendario)
- [0059](../adr/0059-ratio-dnu-no-recalibrar-anclas.md) — ratio_dnu: se revierte la recalibración de anclas de ADR-0058
- [0060](../adr/0060-generar-informe-recalcula-indices-desde-crudo.md) — generar_informe.py recalcula ITCM/ITCG/ITCP desde los valores crudos, no confía en el caché del colector
- [0061](../adr/0061-eficacia-legislativa-cohorte-madura.md) — eficacia_legislativa: cohorte madura en vez de ventana compartida, anclas contra benchmark histórico externo
- [0063](../adr/0063-eficacia-legislativa-expedientes-jgm.md) — eficacia_legislativa: los expedientes JGM (Jefatura de Gabinete) son del Ejecutivo — el Presupuesto era invisible
- [0064](../adr/0064-comisiones-caidas-contexto-oculto.md) — comisiones_caidas sale del ITCP a seguimiento interno (fuente ciega a las sanciones del Senado)
- [0066](../adr/0066-iaf-transferencias-solo-provincias.md) — iaf_transferencias: el CSV RON incluye la porción del Tesoro Nacional y la ANSES — se filtra a provincias
- [0069](../adr/0069-bloqueo-sostenido-indicador.md) — bloqueo_sostenido: la cara ganada del pulso legislativo entra al ITCP
- [0070](../adr/0070-eficacia-mascara-era-validacion.md) — máscara de era para eficacia_legislativa en la reconstrucción del ITCP
- [0082](../adr/0082-un-solo-camino-al-puntaje.md) — Un solo camino del valor crudo al puntaje
- [0085](../adr/0085-redundancia-en-los-tres-indices.md) — La redundancia interna se mide en los tres índices, y en cambios además de niveles
- [0088](../adr/0088-dimension-sector-privado.md) — El ITCP incorpora una dimensión de sector privado
- [0089](../adr/0089-desafios-en-lugar-de-derrotas.md) — Desafíos legislativos en lugar de derrotas legislativas
- [0090](../adr/0090-que-pregunta-responde-el-ratio-dnu.md) — Qué pregunta responde el ratio DNU (y por qué no se agrega "éxito por decreto")
- [0091](../adr/0091-veto-quorum-contaba-mal-el-fracaso.md) — El indicador de quórum contaba mal el fracaso
- [0092](../adr/0092-el-informe-declara-su-propio-rezago.md) — El informe declara de cuándo es la foto que muestra
- [0093](../adr/0093-la-dimension-federal-dice-que-no-mide.md) — La dimensión federal declara lo que no mide
- [0094](../adr/0094-lectura-por-partes-del-itcp.md) — El ITCP se puede leer por partes: tensión, capacidad y recursos
- [0095](../adr/0095-la-brecha-cambia-de-signo-segun-el-gobierno.md) — La brecha de obra pública cambia de signo según el gobierno
- [0099](../adr/0099-el-indice-declara-de-que-fecha-es-cada-dato.md) — El índice declara de qué fecha es cada dato
- [0117](../adr/0117-deriva-en-los-otros-indices.md) — Los otros tres índices: sólo el ITCG tenía deriva
- [0121](../adr/0121-itcg-e-itcp-declaran-el-origen-de-sus-bandas.md) — El ITCG y el ITCP declaran el origen de sus bandas; los tres convergen en ~40%
- [0126](../adr/0126-el-itcp-abre-la-dimension-poder-judicial.md) — El ITCP abre la dimensión del Poder Judicial
- [0131](../adr/0131-protocolo-de-codificacion-para-el-bloque-judicial.md) — SAIJ es automatizable, contar no: el protocolo de codificación
- [0132](../adr/0132-conflictividad-nacional-de-donde-viene-y-sobre-que-actua.md) — Conflictividad nacional: de dónde viene y sobre qué actúa
- [0134](../adr/0134-paralisis-de-denuncias-la-fuente-sirve-y-el-dato-contradice-la-hipotesis.md) — Parálisis de denuncias: la fuente sirve, y el dato contradice la hipótesis
- [0135](../adr/0135-cautelares-judicializacion-si-bloqueo-no.md) — Cautelares: judicialización sí, bloqueo cautelar no
- [0136](../adr/0136-apoyo-publico-de-camaras-el-problema-es-a-quien-le-hablan.md) — Apoyo público de las cámaras: el problema es a quién le hablan
- [0137](../adr/0137-agenda-comun-el-cociente-se-mueve-por-el-denominador.md) — Agenda común: el cociente se mueve por el denominador
- [0138](../adr/0138-exito-corporativo-y-velocidad-el-sumario-no-tiene-los-campos.md) — Éxito corporativo y velocidad: el sumario no tiene los campos
- [0139](../adr/0139-correccion-tres-imposibles-que-no-lo-eran.md) — Corrección: tres "imposibles" que no lo eran
- [0140](../adr/0140-el-dato-existe-y-esta-mejor-modelado-de-lo-que-suponiamos.md) — El dato existe y está mejor modelado de lo que suponíamos
- [0141](../adr/0141-detector-de-novedades-judiciales-de-la-csjn.md) — Detector de novedades judiciales de la CSJN
- [0144](../adr/0144-el-piloto-de-concursos-corrobora-cobertura-judicial.md) — El piloto de concursos corrobora la cobertura judicial
- [0145](../adr/0145-apoyo-empresario-la-fuente-sirve-la-metrica-no.md) — Apoyo empresario: la fuente sirve, la métrica no
- [0146](../adr/0146-reglamentacion-irrazonable-si-cuenta.md) — «Reglamentación irrazonable» sí cuenta como veto de constitucionalidad
- [0147](../adr/0147-el-universo-de-un-caso-era-un-artefacto.md) — El universo de un caso era un artefacto de la consulta
- [0148](../adr/0148-apoyo-empresario-con-uia-la-metrica-funciona.md) — Apoyo empresario: con UIA, la métrica funciona
- [0149](../adr/0149-detector-de-postura-empresaria.md) — Detector de postura empresaria
- [0150](../adr/0150-apoyo-empresario-entra-al-itcp.md) — Apoyo empresario entra al ITCP, y el bug que lo encontró
- [0151](../adr/0151-el-corpus-estaba-truncado-y-la-codificacion-se-rehace.md) — El corpus estaba truncado: `apoyo_empresario` se recodifica entero
- [0161](../adr/0161-el-contraste-externo-es-un-factor-comun-no-una-variable.md) — El contraste externo es un factor común, no una variable suelta
- [0166](../adr/0166-regla-de-orientacion-para-indicadores-de-control.md) — La orientación de un indicador sale de la pregunta que responde
- [0168](../adr/0168-los-cuatro-indicadores-desbloqueados-entran-al-itcp.md) — Los cuatro indicadores desbloqueados entran al ITCP
- [0170](../adr/0170-judicializacion-y-paralisis-pasan-a-fuente-viva.md) — Judicialización y parálisis de denuncias pasan a fuente viva
- [0171](../adr/0171-la-lectura-por-partes-no-ordena-empates.md) — La lectura por partes no ordena empates
- [0172](../adr/0172-la-serie-termina-donde-esta-la-card.md) — La serie termina donde está la card
- [0183](../adr/0183-rediseno-del-cinturon-politico.md) — Rediseño del cinturón político según el documento de agosto: registrado, no aplicado
- [0232](../adr/0232-la-intensidad-laboral-complementa-la-calle.md) — La intensidad laboral complementa la calle
- [0239](../adr/0239-el-deflactor-lo-pondera-el-flujo-no-el-calendario.md) — El deflactor lo pondera el flujo, no el calendario
- [0240](../adr/0240-el-numerador-viaja-con-su-fecha.md) — El numerador viaja con su fecha
- [0241](../adr/0241-un-dnu-es-un-tipo-juridico-no-una-frase.md) — Un DNU es un tipo jurídico, no una frase
- [0255](../adr/0255-el-corpus-de-saij-no-identifica-al-ejecutivo.md) — El corpus de SAIJ no identifica al Ejecutivo
- [0263](../adr/0263-la-ficha-describe-el-metodo-que-corre.md) — La ficha describe el método que corre
- [0265](../adr/0265-una-dimension-no-promete-vias-que-ya-no-puntuan.md) — Una dimensión no promete vías que ya no puntúan
- [0268](../adr/0268-el-slug-no-define-una-sesion.md) — El slug no define una sesión
- [0276](../adr/0276-sin-desafios-no-hay-tasa-de-bloqueo.md) — Sin desafíos no hay tasa de bloqueo
- [0281](../adr/0281-tasa-de-resolucion-no-es-duracion-judicial.md) — Tasa de resolución no es duración judicial
- [0284](../adr/0284-cohesion-publica-fechas-y-cache-por-camara.md) — Cohesión publica fechas y caché por cámara
- [0295](../adr/0295-jornadas-exige-doce-meses-calendario.md) — Jornadas exige doce meses calendario
- [0297](../adr/0297-cobertura-excluye-corte-y-renovaciones.md) — Cobertura excluye Corte Suprema y renovaciones
- [0298](../adr/0298-cobertura-concilia-movimientos-netos-y-bajas.md) — Cobertura concilia movimientos netos y bajas
- [0302](../adr/0302-expectativas-construccion-fecha-y-calendario.md) — Expectativas de construcción: horizonte y calendario
- [0303](../adr/0303-acled-semana-inicia-el-sabado.md) — La semana ACLED empieza el sábado
- [0304](../adr/0304-adhesion-rigi-completa-catalogo-con-leyes.md) — La ley publicada completa el catálogo de adhesiones
- [0306](../adr/0306-produccion-legislativa-meses-completos.md) — Producción legislativa: doce meses completos y leyes distintas
- [0307](../adr/0307-ratio-dnu-ventana-inclusiva.md) — Ratio DNU: 365 fechas incluidas
- [0308](../adr/0308-sesiones-y-sanciones-fuera-del-catalogo.md) — Sesiones y sanciones fuera del catálogo
- [0310](../adr/0310-apoyo-empresario-vuelve-con-el-corpus-cerrado.md) — El saldo empresario vuelve al ITCP con el corpus cerrado
- [0312](../adr/0312-votometro-traduce-el-semaforo-de-luis.md) — El votómetro traduce el semáforo que pidió Luis, no ya los márgenes simétricos
- [0330](../adr/0330-bloqueo-sostenido-sale-del-indice-y-del-tablero.md) — bloqueo_sostenido sale del índice y del tablero: enmudecer en el extremo no es una card
- [0332](../adr/0332-una-camara-que-calla-no-dispara-nada.md) — Una cámara que calla no dispara nada, y el saldo sigue saliendo
- [0334](../adr/0334-aea-sale-del-perimetro-y-el-rotulo-dice-uia.md) — AEA sale del perímetro y el rótulo dice lo que mide
- [0335](../adr/0335-el-saldo-empresario-necesita-tres-comunicados.md) — El saldo empresario necesita al menos tres comunicados
- [0344](../adr/0344-el-votometro-sale-del-monitor.md) — El Votómetro sale del Monitor
- [0353](../adr/0353-armonia-federal-a-doce-meses-moviles.md) — La armonía federal se mide a doce meses móviles
- [0358](../adr/0358-quorum-caido-de-la-oposicion-no-cuenta.md) — Una sesión caída que pidió la oposición no cuenta como Congreso trabado
- [0372](../adr/0372-la-brecha-de-obra-publica-sale-del-indice-politico.md) — La brecha de obra pública sale del índice político
- [0374](../adr/0374-la-tasa-de-la-corte-y-las-comisiones-del-consejo-salen-del-indice-politico.md) — La tasa de la Corte y las comisiones del Consejo salen del índice político
- [0376](../adr/0376-votos-sobre-bancas-entra-a-cohesion.md) — Los votos ajenos al aprobar leyes entran a la cohesión interna
- [0377](../adr/0377-vetos-insistidos-y-decretos-derogados-reemplazan-quorum-y-desafios.md) — Vetos insistidos y decretos derogados reemplazan a quórum y desafíos
- [0378](../adr/0378-transferencias-no-automaticas-reemplazan-a-las-automaticas.md) — Las transferencias no automáticas reemplazan a las automáticas
- [0380](../adr/0380-mas-camaras-en-la-postura-empresaria.md) — Más cámaras en la postura empresaria: entra el comercio
- [0384](../adr/0384-el-campo-entra-a-la-postura-empresaria.md) — El campo entra a la postura empresaria
- [0388](../adr/0388-jornadas-no-trabajadas-con-escala-que-se-mueve.md) — Jornadas no trabajadas con una escala que se mueve
- [0390](../adr/0390-conflictividad-con-cortes-de-la-historia-previa.md) — Conflictividad con cortes de la historia previa
- [0391](../adr/0391-la-construccion-y-las-autopartistas-entran-a-la-postura-empresaria.md) — La construcción y las autopartistas entran a la postura empresaria
- [0397](../adr/0397-las-transferencias-no-automaticas-se-miden-contra-2023.md) — Las transferencias no automáticas se miden contra 2023
- [0398](../adr/0398-la-produccion-legislativa-no-cuenta-leyes-vetadas.md) — La producción legislativa no cuenta las leyes vetadas
- [0399](../adr/0399-el-rezago-suma-la-demora-de-publicacion.md) — El rezago suma la demora de publicación
- [0400](../adr/0400-el-bloque-del-senador-es-el-del-dia-de-la-votacion.md) — El bloque del senador es el del día de la votación
- [0401](../adr/0401-la-cohesion-mide-las-votaciones-divididas-contra-la-historia.md) — La cohesión mide las votaciones divididas, contra la historia
- [0402](../adr/0402-el-alineamiento-de-senadores-se-compara-con-la-historia.md) — El alineamiento de senadores se compara con la historia
- [0410](../adr/0410-el-tipo-del-decreto-sale-del-original-y-la-insistencia-de-la-segunda-camara.md) — El tipo del decreto sale del original, y la insistencia se fecha en la segunda cámara
- [0415](../adr/0415-ratio-dnu-sin-tratados-y-con-todos-los-dnu.md) — Decretos de necesidad y urgencia por ley: sin tratados, con todos los decretos y bandas recalibradas
- [0420](../adr/0420-sector-privado-pasa-a-llamarse-sector-empresarial.md) — La dimensión «Sector privado» pasa a llamarse «Sector empresarial»
- [0422](../adr/0422-el-poder-judicial-se-disuelve-en-poder-legislativo.md) — El Poder judicial se disuelve en poder legislativo
- [0423](../adr/0423-votos-ajenos-pasa-a-diputados-a-favor-por-mes.md) — Votos ajenos pasa a diputados a favor, por mes
- [0426](../adr/0426-decretos-por-ley-y-transferencias-no-automaticas-salen-del-indice.md) — Decretos por ley y transferencias no automáticas salen del índice
- [0429](../adr/0429-el-peso-de-decretos-por-ley-pasa-a-eficacia-legislativa.md) — El peso de decretos por ley pasa entero a eficacia legislativa
- [0431](../adr/0431-diputados-sin-portal-de-datos-ventana-de-45-dias.md) — Sin el portal de datos de Diputados, eficacia y votos sobre bancas toleran 45 días
- [0432](../adr/0432-eficacia-y-votos-sobre-bancas-se-leen-del-buscador-de-diputados.md) — Si el portal de datos de Diputados no responde, eficacia y votos sobre bancas se leen del buscador de proyectos
- [0433](../adr/0433-movilizacion-cepa-pasa-a-promedio-mensual-de-casos.md) — Movilización (CEPA) pasa a medir el promedio mensual de casos
- [0434](../adr/0434-actas-de-diputados-desde-argentinadatos-si-la-camara-no-las-da.md) — Si la Cámara no da un acta de Diputados, se lee de ArgentinaDatos
- [0435](../adr/0435-produccion-legislativa-desde-la-base-abierta-de-infoleg.md) — Si el catálogo de Diputados no responde, la producción legislativa sale de la base abierta de InfoLeg
- [0436](../adr/0436-comisiones-caidas-desde-el-buscador-con-cache-incremental.md) — Comisiones caídas sale del buscador de Diputados, con una caché incremental
- [0452](../adr/0452-las-fechas-de-la-cac-son-las-de-cada-nota.md) — Las fechas de los comunicados de la CAC son las de cada nota
- [0453](../adr/0453-la-sra-se-lee-con-un-lector-externo-si-el-sitio-rechaza.md) — La SRA se lee con un lector externo si su sitio rechaza al colector
