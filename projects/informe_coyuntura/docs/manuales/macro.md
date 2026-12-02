# Manual metodológico — cinturón Macro (ITCM)

> **Generado** por `scripts/manual_cinturon.py` desde el código que corre
> (`scripts/itcm.py`) y el frontmatter de los ADR. No editar a mano.
>
> Dice el **método**, no el valor: los números los deriva el pipeline
> (ADR-0156), así que este documento no caduca cuando cambia el dato.

Los ADR responden *por qué* se decidió cada cosa y *cuándo*. Este manual
responde *qué rige hoy*. Para la historia de una decisión, seguí el link
al ADR.

## Dimensiones y pesos

| Dimensión | Peso | Indicadores |
|---|---:|---|
| `estabilidad_monetaria` | 31% | `ipc_total`, `rem_ipc_12m`, `desequilibrio_monetario`, `reservas_brutas`, `reservas_bcra`, `meta_reservas_fmi` |
| `cuentas_fiscales` | 19% | `resultado_primario`, `recaudacion`, `actividad_tributaria` |
| `sector_externo` | 16% | `saldo_comercial_12m`, `tcrm`, `terminos_intercambio` |
| `financiamiento` | 11% | `idc`, `costo_financiamiento_tesoro`, `credito_privado` |
| `actividad` | 23% | `emae_ia`, `emae_difusion`, `ipi_manufacturero`, `iai` |

Suma de pesos: 100%.

## Qué mide cada indicador

### Dimensión `estabilidad_monetaria` (31%)

#### Inflación del mes

`ipc_total`

| | |
|---|---|
| Peso dentro de la dimensión | 50% |
| Peso efectivo en el índice | **15.6%** |
| Procedencia del ancla | `conceptual` — bandas normativas: metas de estabilidad de precios, deliberadamente NO ancladas a la historia para no blanquear la señal (ADR-0120); desde ADR-0367 las anclas caen sobre los cortes de color 1/2/3 % mensual |

**Bandas**: ≤ 0.5 → 100 · 0.5–1.5 → 75.0 · 1.5–2.5 → 50.0 · 2.5–3.5 → 25.0 · > 3.5 → 10

**Lo gobiernan**: [ADR-0077](../adr/0077-ipc-nucleo-serie-acompanante.md) El IPC general se lee junto al núcleo · [ADR-0122](../adr/0122-riesgo-sistemico-del-deflactor-ipc.md) El riesgo sistémico del deflactor IPC, declarado en la metodología · [ADR-0193](../adr/0193-peso-del-desequilibrio-monetario.md) El desequilibrio monetario pesa como las reservas, no como el indicador que reemplazó · [ADR-0367](../adr/0367-la-inflacion-se-pinta-con-los-cortes-de-luis.md) La inflación se pinta con los cortes de Luis

#### Inflación esperada a 12 meses

`rem_ipc_12m`

| | |
|---|---|
| Peso dentro de la dimensión | 17% |
| Peso efectivo en el índice | **5.2%** |
| Procedencia del ancla | `conceptual` — hereda las bandas normativas del ipc_total —misma vara para inflación esperada y realizada— (ADR-0120) |

**Bandas**: ≤ 0.5 → 100 · 0.5–1.5 → 75.0 · 1.5–2.5 → 50.0 · 2.5–3.5 → 25.0 · > 3.5 → 10

**Lo gobiernan**: [ADR-0002](../adr/0002-rem-equivalente-mensual.md) El REM se puntúa por su equivalente mensual (raíz-12), no por nivel absoluto · [ADR-0193](../adr/0193-peso-del-desequilibrio-monetario.md) El desequilibrio monetario pesa como las reservas, no como el indicador que reemplazó · [ADR-0289](../adr/0289-sensibilidad-conserva-transformaciones-y-deflactor.md) Sensibilidad conserva transformaciones y deflactor · [ADR-0367](../adr/0367-la-inflacion-se-pinta-con-los-cortes-de-luis.md) La inflación se pinta con los cortes de Luis · [ADR-0409](../adr/0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) Las reservas netas pasan a «Estabilidad monetaria-inflacionaria»

#### Liquidez en pesos y presión compradora de divisas

`desequilibrio_monetario`

| | |
|---|---|
| Peso dentro de la dimensión | 17% |
| Peso efectivo en el índice | **5.2%** |
| Procedencia del ancla | `convencion` — cortes por percentiles (p0/p25/p50/p75/p100) de cada componente, como pide la sección 7 de la ficha; la matriz A×B y sus cuatro esquinas vienen del documento (ADR-0192) |

**Bandas**: ≤ 20 → 100 · 20–50 → 60 · 50–80 → 35 · > 80 → 10

**Lo gobiernan**: [ADR-0192](../adr/0192-desequilibrio-monetario-stock-por-flujo.md) Desequilibrio monetario: cruzar el stock que se ve con el flujo que se va · [ADR-0193](../adr/0193-peso-del-desequilibrio-monetario.md) El desequilibrio monetario pesa como las reservas, no como el indicador que reemplazó · [ADR-0252](../adr/0252-la-compra-de-divisas-no-dice-adonde-fue-el-dinero.md) La compra de divisas no dice adónde fue el dinero · [ADR-0257](../adr/0257-los-dos-componentes-el-mismo-regimen-y-el-mismo-peso.md) Los dos componentes, el mismo régimen y el mismo peso · [ADR-0264](../adr/0264-renombrar-no-borra-la-lectura-refutada.md) Renombrar no borra la lectura refutada

#### Reservas brutas

`reservas_brutas`

| | |
|---|---|
| Peso dentro de la dimensión | 5% |
| Peso efectivo en el índice | **1.6%** |
| Procedencia del ancla | `historia_larga` — media y uno y dos desvíos (45.373 / 11.375 millones de dólares) de las reservas brutas a fin de mes de dic-2017 a nov-2023, anterior al mandato; puntajes de tramo del crédito privado (ADR-0428, método de ADR-0404) |

**Bandas**: > 68123 → 100 · 56748–68123 → 85 · 45373–56748 → 65 · 33998–45373 → 45 · 22623–33998 → 25 · ≤ 22623 → 10

**Lo gobiernan**: [ADR-0428](../adr/0428-las-reservas-se-miden-con-tres-indicadores.md) Las reservas se miden con tres indicadores

#### Reservas netas

`reservas_bcra`

| | |
|---|---|
| Peso dentro de la dimensión | 5% |
| Peso efectivo en el índice | **1.6%** |
| Procedencia del ancla | `historia_larga` — media y uno y dos desvíos de las reservas netas estrictas (SDDS) de dic-2017 a nov-2023, 60 cierres de mes recuperados del Internet Archive (ADR-0428) |

**Bandas**: > 28229 → 100 · 19032–28229 → 85 · 9835–19032 → 65 · 638–9835 → 45 · -8559–638 → 25 · ≤ -8559 → 10

**Lo gobiernan**: [ADR-0005](../adr/0005-reservas-netas-a-secas.md) Reservas: netas "a secas" calculadas de la planilla SDDS + Tesoro + Bopreal · [ADR-0286](../adr/0286-reservas-explicita-la-estimacion-y-sus-exclusiones.md) Reservas explicita la estimación y sus exclusiones · [ADR-0287](../adr/0287-reservas-no-sustituye-insumos-faltantes.md) Reservas no sustituye insumos faltantes · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan · [ADR-0409](../adr/0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) Las reservas netas pasan a «Estabilidad monetaria-inflacionaria» · [ADR-0428](../adr/0428-las-reservas-se-miden-con-tres-indicadores.md) Las reservas se miden con tres indicadores

#### Meta de reservas con el Fondo Monetario Internacional (avance)

`meta_reservas_fmi`

| | |
|---|---|
| Peso dentro de la dimensión | 7% |
| Peso efectivo en el índice | **2.2%** |
| Procedencia del ancla | `externa` — meta de acumulación de reservas netas del programa con el FMI (segunda revisión, mayo de 2026: +8.000 millones en 2026), prorrateada al mes; cumplirla (100 %) es el borde del verde y 75 % / 50 % los del amarillo y el naranja (ADR-0428) |

**Bandas**: > 150 → 100 · 100–150 → 75.0 · 75–100 → 50.0 · 50–75 → 25.0 · ≤ 50 → 10

**Lo gobiernan**: [ADR-0428](../adr/0428-las-reservas-se-miden-con-tres-indicadores.md) Las reservas se miden con tres indicadores

### Dimensión `cuentas_fiscales` (19%)

#### Resultado primario del Estado nacional

`resultado_primario`

| | |
|---|---|
| Peso dentro de la dimensión | 50% |
| Peso efectivo en el índice | **9.6%** |
| Procedencia del ancla | `historia_larga` — equilibrio = 50 y uno y dos desvíos (11,9 pp) del resultado sobre la recaudación de ene-2004 a nov-2023 (−23,8 → 10 · −11,9 → 30 · 0 → 50 · 11,9 → 80 · 23,8 → 100); antes de 2015 la serie incluye rentas del BCRA y del FGS (ADR-0403) |

**Bandas**: > 23.8 → 100 · 11.9–23.8 → 80 · 0–11.9 → 50 · -11.9–0 → 30 · ≤ -11.9 → 10

**Lo gobiernan**: [ADR-0072](../adr/0072-resultado-primario-dimension-fiscal.md) resultado_primario: la dimensión fiscal pasa a medir resultado, no ingresos · [ADR-0127](../adr/0127-la-recaudacion-mide-la-base-imponible-no-la-caja.md) La recaudación mide la base imponible, no la caja: pasa a DGI · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan · [ADR-0403](../adr/0403-el-resultado-primario-se-puntua-por-desvios-de-su-historia.md) El resultado primario se puntúa por desvíos de su historia

#### Base imponible real (nación + Ingresos Brutos interjurisdiccionales)

`recaudacion`

| | |
|---|---|
| Peso dentro de la dimensión | 30% |
| Peso efectivo en el índice | **5.8%** |
| Procedencia del ancla | `conceptual` — anclas sobre el nivel real desestacionalizado de la base imponible (100 = 4T-2023, ADR-0152): pasos de 10 puntos de esa base (80/90/100/110), fijados sobre la grilla y no sobre la distribución observada |

**Bandas**: > 110 → 100 · 100–110 → 85 · 90–100 → 60 · 80–90 → 35 · ≤ 80 → 10

**Lo gobiernan**: [ADR-0003](../adr/0003-recaudacion-interanual-real.md) La recaudación se mide en variación interanual REAL (deflactada) · [ADR-0029](../adr/0029-recaudacion-promedio-movil-3m.md) Recaudación real: promedio móvil de 3 meses sobre IPC cerrado · [ADR-0072](../adr/0072-resultado-primario-dimension-fiscal.md) resultado_primario: la dimensión fiscal pasa a medir resultado, no ingresos · [ADR-0127](../adr/0127-la-recaudacion-mide-la-base-imponible-no-la-caja.md) La recaudación mide la base imponible, no la caja: pasa a DGI · [ADR-0283](../adr/0283-recaudacion-actualiza-gacetillas-comarb.md) Recaudación actualiza las gacetillas COMARB · [ADR-0318](../adr/0318-iva-cheque-entran-como-control-no-como-card.md) IVA-DGI y cheque entran como control de `recaudacion`, no como card · [ADR-0319](../adr/0319-control-tributario-mismo-deflactor-mismo-sentido.md) El control tributario usa el mismo deflactor y compara el mismo sentido · [ADR-0321](../adr/0321-descomposicion-no-control-independiente.md) Es una descomposición del agregado, no un control independiente · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan

#### Actividad tributaria (impuesto al valor agregado + impuesto al cheque)

`actividad_tributaria`

| | |
|---|---|
| Peso dentro de la dimensión | 20% |
| Peso efectivo en el índice | **3.8%** |
| Procedencia del ancla | `historia_larga` — centro en 0 y uno y dos desvíos (10,7 / 21,4 pp) de la variación real del compuesto IVA-DGI + cheque de dic-2017 a nov-2023, anterior al mandato (ADR-0421) |

**Bandas**: > 21.4 → 100 · 10.7–21.4 → 85 · 0–10.7 → 65 · -10.7–0 → 45 · -21.4–-10.7 → 25 · ≤ -21.4 → 10

**Lo gobiernan**: [ADR-0329](../adr/0329-actividad-tributaria-proxy-de-actividad-no-control-fiscal.md) IVA-DGI + cheque puntúan como actividad, no sólo como control fiscal · [ADR-0421](../adr/0421-iva-y-cheque-vuelven-en-cuentas-fiscales.md) La recaudación de IVA y cheque vuelve, en cuentas fiscales

### Dimensión `sector_externo` (16%)

#### Saldo comercial (últimos 12 meses)

`saldo_comercial_12m`

| | |
|---|---|
| Peso dentro de la dimensión | 30% |
| Peso efectivo en el índice | **4.8%** |
| Procedencia del ancla | `historia_larga` — en % del comercio, centro en el equilibrio (0 → 50) y cortes en 1, 1,5 y 2 desvíos (8,48 pp) de ene-2004 a nov-2023; techo institucional 85 (ADR-0120, ADR-0404) |

**Bandas**: > 17 → 85 · 12.7–17 → 75 · 8.5–12.7 → 60 · -8.5–8.5 → 50 · -17–-8.5 → 30 · ≤ -17 → 10

**Lo gobiernan**: [ADR-0056](../adr/0056-suavizado-ajuste-automatico-saldo-comercial.md) Suavizado del ajuste automático de saldo comercial por composición expo/impo · [ADR-0080](../adr/0080-cuenta-corriente-contexto-saldo-comercial.md) La cuenta corriente acompaña al saldo comercial, y el texto público se corrige · [ADR-0275](../adr/0275-ica-vigente-completa-la-api-historica.md) El cuadro ICA vigente completa la API histórica · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan · [ADR-0404](../adr/0404-inversion-credito-y-saldo-comercial-con-cortes-de-la-historia-previa.md) Inversión, crédito y saldo comercial con cortes de la historia previa · [ADR-0409](../adr/0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) Las reservas netas pasan a «Estabilidad monetaria-inflacionaria»

#### Tipo de cambio real

`tcrm`

| | |
|---|---|
| Peso dentro de la dimensión | 35% |
| Peso efectivo en el índice | **5.5%** |
| Procedencia del ancla | `historia_larga` — historia 1997-2026: p10≈75, p25≈87, mediana≈106 — 29 años, cinco gobiernos (vuelve a puntuar solo con ADR-0375) |

**Bandas**: > 110 → 100 · 95–110 → 80 · 85–95 → 60 · 75–85 → 35 · ≤ 75 → 10

**Lo gobiernan**: [ADR-0360](../adr/0360-competitividad-externa-tipo-de-cambio-real-por-terminos-del-intercambio.md) La competitividad externa cruza el tipo de cambio real con los términos del intercambio · [ADR-0375](../adr/0375-competitividad-el-cruce-pasa-a-la-dimension.md) Competitividad: el cruce pasa a la dimensión · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan · [ADR-0409](../adr/0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) Las reservas netas pasan a «Estabilidad monetaria-inflacionaria»

#### Términos del intercambio

`terminos_intercambio`

| | |
|---|---|
| Peso dentro de la dimensión | 35% |
| Peso efectivo en el índice | **5.5%** |
| Procedencia del ancla | `convencion` — percentiles p0/p25/p50/p75/p100 de 4T-2023 / 2T-2026 —11 trimestres del período medido— llevados a 10-100 (ADR-0360, tarjeta propia desde ADR-0375; la matriz de cuatro esquinas pasó a la dimensión) |

**Bandas**: > 148.15 → 100 · 143.63–148.15 → 78 · 140.4–143.63 → 55 · 138.1–140.4 → 32 · ≤ 138.1 → 10

**Lo gobiernan**: [ADR-0375](../adr/0375-competitividad-el-cruce-pasa-a-la-dimension.md) Competitividad: el cruce pasa a la dimensión · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan · [ADR-0409](../adr/0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) Las reservas netas pasan a «Estabilidad monetaria-inflacionaria» · [ADR-0445](../adr/0445-terminos-del-intercambio-desde-la-planilla-del-indec.md) Términos del intercambio: el último trimestre sale de la planilla del INDEC

### Dimensión `financiamiento` (11%)

#### Capacidad prestable

`idc`

| | |
|---|---|
| Peso dentro de la dimensión | 32% |
| Peso efectivo en el índice | **3.4%** |
| Procedencia del ancla | `conceptual` — anclas en desvíos estándar: +1σ ≈ p84 · −1σ ≈ p16 (ADR-0028) |

**Bandas**: > 1 → 100 · 0.5–1 → 85 · -0.5–0.5 → 60 · -1–-0.5 → 35 · ≤ -1 → 10

**Lo gobiernan**: [ADR-0027](../adr/0027-auditoria-idc-rediseno.md) Auditoría adversarial del IdC: hallazgos y opciones de rediseño · [ADR-0028](../adr/0028-idc-z-scores.md) IdC rediseñado: z-scores de nivel contra la propia historia · [ADR-0074](../adr/0074-rebalanceo-idc-credito.md) El crédito otorgado deja de pesar un tercio de la capacidad de prestar · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan

#### Costo real del financiamiento del Tesoro

`costo_financiamiento_tesoro`

| | |
|---|---|
| Peso dentro de la dimensión | 38% |
| Peso efectivo en el índice | **4.0%** |
| Procedencia del ancla | `conceptual` — umbrales normativos de una tasa REAL: 0 = frontera de la licuación · 6 ≈ crecimiento potencial (r < g) · 12 y 20 hacia la dinámica explosiva (ADR-0071); dic-2023 y ago-2025 se usaron para validar el rótulo, no para fijar los cortes |

**Bandas**: > 20 → 15 · 12–20 → 45 · 6–12 → 75 · 0–6 → 100 · -5–0 → 55 · ≤ -5 → 20

**Lo gobiernan**: [ADR-0071](../adr/0071-costo-financiamiento-tesoro.md) costo_financiamiento_tesoro: el precio del financiamiento soberano entra al ITCM · [ADR-0258](../adr/0258-la-reapertura-rinde-su-precio-no-su-cupon.md) Una reapertura rinde lo que dice su precio, no lo que dice su cupón · [ADR-0288](../adr/0288-financiamiento-completa-meses-con-gacetillas.md) Financiamiento completa meses con gacetillas · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan

#### Crédito privado real en pesos

`credito_privado`

| | |
|---|---|
| Peso dentro de la dimensión | 30% |
| Peso efectivo en el índice | **3.2%** |
| Procedencia del ancla | `historia_larga` — centro en 0 y uno y dos desvíos (14,5 / 28,9 pp) de la variación real de ene-2004 a nov-2023; el mandato está fuera de todo ese rango y sigue tocando los extremos (ADR-0404) |

**Bandas**: > 28.9 → 100 · 14.5–28.9 → 85 · 0–14.5 → 65 · -14.5–0 → 45 · -28.9–-14.5 → 25 · ≤ -28.9 → 10

**Lo gobiernan**: [ADR-0074](../adr/0074-rebalanceo-idc-credito.md) El crédito otorgado deja de pesar un tercio de la capacidad de prestar · [ADR-0251](../adr/0251-el-credito-en-pesos-no-se-mezcla-con-el-tipo-de-cambio.md) El crédito en pesos no se mezcla con el tipo de cambio · [ADR-0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) Las cuentas fiscales y el sector externo se separan · [ADR-0404](../adr/0404-inversion-credito-y-saldo-comercial-con-cortes-de-la-historia-previa.md) Inversión, crédito y saldo comercial con cortes de la historia previa

### Dimensión `actividad` (23%)

#### Actividad económica (frente a un año atrás)

`emae_ia`

| | |
|---|---|
| Peso dentro de la dimensión | 42% |
| Peso efectivo en el índice | **9.7%** |
| Procedencia del ancla | `conceptual` — bandas de crecimiento en torno al cero; el corte de crecimiento nulo cae en p26 de la historia 2021-2023 (ADR-0120) |

**Bandas**: > 5 → 100 · 3–5 → 80 · 0–3 → 60 · -2–0 → 40 · -5–-2 → 20 · ≤ -5 → 5

**Lo gobiernan**: [ADR-0076](../adr/0076-ipi-segunda-senal-actividad.md) La dimensión de actividad deja de colgar de un único dato · [ADR-0079](../adr/0079-peso-del-ipi-en-actividad.md) El IPI baja de 35% a 20%: es respaldo, no medida principal

#### Amplitud del crecimiento (sectores en alza)

`emae_difusion`

| | |
|---|---|
| Peso dentro de la dimensión | 14% |
| Peso efectivo en el índice | **3.2%** |
| Procedencia del ancla | `conceptual` — cortes por CANTIDAD DE SECTORES (14-15 generalizado · 11-13 mayoría amplia · 8-10 ajustada · 5-7 minoría · 0-4 contracción), puestos en el hueco entre valores alcanzables; explícitamente NO se ancló en el 50% de manual porque la mediana histórica argentina es 73,3% (ADR-0124) |

**Bandas**: > 90 → 100 · 70–90 → 80 · 50–70 → 60 · 30–50 → 35 · ≤ 30 → 10

**Lo gobiernan**: [ADR-0124](../adr/0124-la-actividad-se-mide-tambien-en-amplitud.md) La actividad se mide también en amplitud: entra la difusión sectorial del EMAE

#### Producción industrial (frente a un año atrás)

`ipi_manufacturero`

| | |
|---|---|
| Peso dentro de la dimensión | 14% |
| Peso efectivo en el índice | **3.2%** |
| Procedencia del ancla | `conceptual` — hereda las bandas del EMAE a propósito para dejar ver la brecha industria-actividad, con cita a ADR-0045 (ADR-0076/0079) |

**Bandas**: > 5 → 100 · 3–5 → 80 · 0–3 → 60 · -2–0 → 40 · -5–-2 → 20 · ≤ -5 → 5

**Lo gobiernan**: [ADR-0076](../adr/0076-ipi-segunda-senal-actividad.md) La dimensión de actividad deja de colgar de un único dato · [ADR-0079](../adr/0079-peso-del-ipi-en-actividad.md) El IPI baja de 35% a 20%: es respaldo, no medida principal · [ADR-0299](../adr/0299-actividad-usa-planillas-originales-vigentes.md) Actividad usa las planillas originales vigentes

#### Inversión física

`iai`

| | |
|---|---|
| Peso dentro de la dimensión | 30% |
| Peso efectivo en el índice | **6.9%** |
| Procedencia del ancla | `historia_larga` — uno y dos desvíos robustos (rango intercuartil / 1,349 = 18,9) de la variación interanual de ene-2004 a nov-2023, con el ISAC empalmado; centro en el crecimiento de la población del INDEC, +0,17 (ADR-0341, ADR-0404) |

**Bandas**: > 37.97 → 100 · 19.07–37.97 → 80 · -18.73–19.07 → 60 · -37.63–-18.73 → 35 · ≤ -37.63 → 10

**Lo gobiernan**: [ADR-0010](../adr/0010-capitulo-inversion-iai-icip.md) Capítulo Inversión: IAI (físico) e ICIP (digital) como 6ª dimensión del ITCM · [ADR-0293](../adr/0293-iai-comparte-la-composicion-mensual.md) IAI comparte la composición mensual · [ADR-0299](../adr/0299-actividad-usa-planillas-originales-vigentes.md) Actividad usa las planillas originales vigentes · [ADR-0300](../adr/0300-iai-completa-bienes-de-capital-originales.md) IAI completa los bienes de capital originales · [ADR-0301](../adr/0301-historia-macro-deriva-componentes-del-motor.md) La historia macro deriva sus componentes del motor · [ADR-0341](../adr/0341-la-inversion-fisica-se-mide-contra-el-crecimiento-de-la-poblacion.md) La inversión física se mide contra el crecimiento de la población · [ADR-0404](../adr/0404-inversion-credito-y-saldo-comercial-con-cortes-de-la-historia-previa.md) Inversión, crédito y saldo comercial con cortes de la historia previa

## Se releva y no puntúa

Estos indicadores se siguen scrapeando y cacheando, pero están fuera
del índice y fuera del tablero. Sus bandas quedan como referencia
histórica.

- `badlar` — Tasa de plazo fijo de bancos privados grandes (declarado como contexto)
- `base_monetaria` — Base monetaria (declarado como contexto)
- `icip` — Pagos de servicios digitales y productividad (declarado como contexto)
- `idm` — Brecha de crecimiento real entre el dinero total (M3) y el dinero de uso diario (M2) (declarado como contexto)
- `prestamos_privados` — Préstamos al sector privado (declarado como contexto)
- `tc_mayorista` — Tipo de cambio mayorista (declarado como contexto)
- `tcr_terminos_intercambio` — Tipo de cambio real y términos del intercambio (declarado como contexto)

## Decisiones abiertas

4 ADR vigentes de este cinturón declaran algo pendiente de decisión editorial. No son trabajo técnico: son llamadas que sólo puede hacer el editor.

> La detección lee la prosa, así que **sobre-reporta a propósito**: si un ADR anota un pendiente y lo resuelve unos párrafos más abajo, sigue apareciendo acá. Se prefiere ese error al contrario —perder una decisión realmente abierta—. La marca ⚠️ sí es firme: sale de las relaciones declaradas entre ADR, no de adivinar sobre el texto.

- **[ADR-0076](../adr/0076-ipi-segunda-senal-actividad.md)** — La dimensión de actividad deja de colgar de un único dato
  <br>intercambiable con lo que ya hay. **Queda como candidata abierta y evaluada**,
- **[ADR-0120](../adr/0120-el-itcm-declara-el-origen-de-sus-bandas.md)** — El ITCM declara el origen de sus bandas, y baja del 83% al 38% de circularidad
  <br>- Queda pendiente de otros frentes, no de éste: el ITCM sigue sin ancla
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0121, ADR-0404. Verificar antes de tratarlo como abierto.
- **[ADR-0158](../adr/0158-validacion-del-itcm-por-puntos-de-giro.md)** — El ITCM se valida por puntos de giro, no sólo por correlación
  <br>- **Queda pendiente** el régimen socioeconómico para los otros tres cinturones.
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0159. Verificar antes de tratarlo como abierto.
- **[ADR-0192](../adr/0192-desequilibrio-monetario-stock-por-flujo.md)** — Desequilibrio monetario: cruzar el stock que se ve con el flujo que se va
  <br>- El peso definitivo dentro de la dimensión queda pendiente de definir con Diego.
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0193. Verificar antes de tratarlo como abierto.

## Todos los ADR vigentes de este cinturón

67 en total. El índice completo, con los superados y rechazados, está en [docs/adr/README.md](../adr/README.md).

- [0002](../adr/0002-rem-equivalente-mensual.md) — El REM se puntúa por su equivalente mensual (raíz-12), no por nivel absoluto
- [0003](../adr/0003-recaudacion-interanual-real.md) — La recaudación se mide en variación interanual REAL (deflactada)
- [0005](../adr/0005-reservas-netas-a-secas.md) — Reservas: netas "a secas" calculadas de la planilla SDDS + Tesoro + Bopreal
- [0008](../adr/0008-tcrm-itcrm-bcra.md) — El TCRM usa el ITCRM oficial del BCRA, no la serie discontinuada de INDEC
- [0009](../adr/0009-idm-y-tcrm-en-el-itcm.md) — Índice de Desequilibrio Monetario (real-real i.a.) y el TCRM como 5ª dimensión del ITCM
- [0010](../adr/0010-capitulo-inversion-iai-icip.md) — Capítulo Inversión: IAI (físico) e ICIP (digital) como 6ª dimensión del ITCM
- [0022](../adr/0022-credito-real-y-contexto-oculto.md) — Crédito privado real al ITCM; los monetarios nominales quedan ocultos
- [0027](../adr/0027-auditoria-idc-rediseno.md) — Auditoría adversarial del IdC: hallazgos y opciones de rediseño
- [0028](../adr/0028-idc-z-scores.md) — IdC rediseñado: z-scores de nivel contra la propia historia
- [0029](../adr/0029-recaudacion-promedio-movil-3m.md) — Recaudación real: promedio móvil de 3 meses sobre IPC cerrado
- [0053](../adr/0053-transparencia-y-agregados-monetarios-idm.md) — Transparencia y agregados monetarios del IDM
- [0056](../adr/0056-suavizado-ajuste-automatico-saldo-comercial.md) — Suavizado del ajuste automático de saldo comercial por composición expo/impo
- [0057](../adr/0057-canal-informal-cripto-presion-dolarizacion.md) — Canal informal (dólar cripto) en la presión de dolarización
- [0071](../adr/0071-costo-financiamiento-tesoro.md) — costo_financiamiento_tesoro: el precio del financiamiento soberano entra al ITCM
- [0072](../adr/0072-resultado-primario-dimension-fiscal.md) — resultado_primario: la dimensión fiscal pasa a medir resultado, no ingresos
- [0074](../adr/0074-rebalanceo-idc-credito.md) — El crédito otorgado deja de pesar un tercio de la capacidad de prestar
- [0075](../adr/0075-redundancia-interna-itcm.md) — Se publica cuánta información distinta aporta cada componente del ITCM
- [0076](../adr/0076-ipi-segunda-senal-actividad.md) — La dimensión de actividad deja de colgar de un único dato
- [0077](../adr/0077-ipc-nucleo-serie-acompanante.md) — El IPC general se lee junto al núcleo
- [0078](../adr/0078-error-compartido-del-deflactor.md) — El error del deflactor deja de tratarse como independiente
- [0079](../adr/0079-peso-del-ipi-en-actividad.md) — El IPI baja de 35% a 20%: es respaldo, no medida principal
- [0080](../adr/0080-cuenta-corriente-contexto-saldo-comercial.md) — La cuenta corriente acompaña al saldo comercial, y el texto público se corrige
- [0083](../adr/0083-presion-dolarizacion-maximo.md) — La presión de dolarización pasa a ser el máximo de sus dos canales
- [0106](../adr/0106-linea-de-base-diciembre-2023.md) — El ITCM publica su punto de partida
- [0120](../adr/0120-el-itcm-declara-el-origen-de-sus-bandas.md) — El ITCM declara el origen de sus bandas, y baja del 83% al 38% de circularidad
- [0122](../adr/0122-riesgo-sistemico-del-deflactor-ipc.md) — El riesgo sistémico del deflactor IPC, declarado en la metodología
- [0124](../adr/0124-la-actividad-se-mide-tambien-en-amplitud.md) — La actividad se mide también en amplitud: entra la difusión sectorial del EMAE
- [0127](../adr/0127-la-recaudacion-mide-la-base-imponible-no-la-caja.md) — La recaudación mide la base imponible, no la caja: pasa a DGI
- [0152](../adr/0152-la-recaudacion-mide-nivel-no-variacion.md) — La recaudación pasa a medir NIVEL, y suma los impuestos provinciales
- [0158](../adr/0158-validacion-del-itcm-por-puntos-de-giro.md) — El ITCM se valida por puntos de giro, no sólo por correlación
- [0192](../adr/0192-desequilibrio-monetario-stock-por-flujo.md) — Desequilibrio monetario: cruzar el stock que se ve con el flujo que se va
- [0193](../adr/0193-peso-del-desequilibrio-monetario.md) — El desequilibrio monetario pesa como las reservas, no como el indicador que reemplazó
- [0238](../adr/0238-la-tirea-no-se-estima-se-lee.md) — La TIREA no se estima, se lee
- [0251](../adr/0251-el-credito-en-pesos-no-se-mezcla-con-el-tipo-de-cambio.md) — El crédito en pesos no se mezcla con el tipo de cambio
- [0252](../adr/0252-la-compra-de-divisas-no-dice-adonde-fue-el-dinero.md) — La compra de divisas no dice adónde fue el dinero
- [0253](../adr/0253-pagar-la-nube-no-es-capitalizar.md) — Pagar la nube no es capitalizar
- [0254](../adr/0254-la-brecha-m3-m2-no-es-oferta-menos-demanda.md) — La brecha M3–M2 no es oferta menos demanda
- [0257](../adr/0257-los-dos-componentes-el-mismo-regimen-y-el-mismo-peso.md) — Los dos componentes, el mismo régimen y el mismo peso
- [0258](../adr/0258-la-reapertura-rinde-su-precio-no-su-cupon.md) — Una reapertura rinde lo que dice su precio, no lo que dice su cupón
- [0261](../adr/0261-la-brecha-m3-m2-no-tiene-signo.md) — La brecha M3–M2 no tiene signo, así que no puntúa
- [0262](../adr/0262-dos-insumos-que-necesitan-signos-opuestos.md) — Dos insumos que necesitan signos opuestos
- [0264](../adr/0264-renombrar-no-borra-la-lectura-refutada.md) — Renombrar no borra la lectura refutada
- [0275](../adr/0275-ica-vigente-completa-la-api-historica.md) — El cuadro ICA vigente completa la API histórica
- [0283](../adr/0283-recaudacion-actualiza-gacetillas-comarb.md) — Recaudación actualiza las gacetillas COMARB
- [0286](../adr/0286-reservas-explicita-la-estimacion-y-sus-exclusiones.md) — Reservas explicita la estimación y sus exclusiones
- [0287](../adr/0287-reservas-no-sustituye-insumos-faltantes.md) — Reservas no sustituye insumos faltantes
- [0288](../adr/0288-financiamiento-completa-meses-con-gacetillas.md) — Financiamiento completa meses con gacetillas
- [0289](../adr/0289-sensibilidad-conserva-transformaciones-y-deflactor.md) — Sensibilidad conserva transformaciones y deflactor
- [0293](../adr/0293-iai-comparte-la-composicion-mensual.md) — IAI comparte la composición mensual
- [0299](../adr/0299-actividad-usa-planillas-originales-vigentes.md) — Actividad usa las planillas originales vigentes
- [0300](../adr/0300-iai-completa-bienes-de-capital-originales.md) — IAI completa los bienes de capital originales
- [0301](../adr/0301-historia-macro-deriva-componentes-del-motor.md) — La historia macro deriva sus componentes del motor
- [0318](../adr/0318-iva-cheque-entran-como-control-no-como-card.md) — IVA-DGI y cheque entran como control de `recaudacion`, no como card
- [0319](../adr/0319-control-tributario-mismo-deflactor-mismo-sentido.md) — El control tributario usa el mismo deflactor y compara el mismo sentido
- [0321](../adr/0321-descomposicion-no-control-independiente.md) — Es una descomposición del agregado, no un control independiente
- [0329](../adr/0329-actividad-tributaria-proxy-de-actividad-no-control-fiscal.md) — IVA-DGI + cheque puntúan como actividad, no sólo como control fiscal
- [0341](../adr/0341-la-inversion-fisica-se-mide-contra-el-crecimiento-de-la-poblacion.md) — La inversión física se mide contra el crecimiento de la población
- [0360](../adr/0360-competitividad-externa-tipo-de-cambio-real-por-terminos-del-intercambio.md) — La competitividad externa cruza el tipo de cambio real con los términos del intercambio
- [0367](../adr/0367-la-inflacion-se-pinta-con-los-cortes-de-luis.md) — La inflación se pinta con los cortes de Luis
- [0375](../adr/0375-competitividad-el-cruce-pasa-a-la-dimension.md) — Competitividad: el cruce pasa a la dimensión
- [0387](../adr/0387-cuentas-fiscales-y-sector-externo-se-separan.md) — Las cuentas fiscales y el sector externo se separan
- [0403](../adr/0403-el-resultado-primario-se-puntua-por-desvios-de-su-historia.md) — El resultado primario se puntúa por desvíos de su historia
- [0404](../adr/0404-inversion-credito-y-saldo-comercial-con-cortes-de-la-historia-previa.md) — Inversión, crédito y saldo comercial con cortes de la historia previa
- [0409](../adr/0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) — Las reservas netas pasan a «Estabilidad monetaria-inflacionaria»
- [0421](../adr/0421-iva-y-cheque-vuelven-en-cuentas-fiscales.md) — La recaudación de IVA y cheque vuelve, en cuentas fiscales
- [0428](../adr/0428-las-reservas-se-miden-con-tres-indicadores.md) — Las reservas se miden con tres indicadores
- [0445](../adr/0445-terminos-del-intercambio-desde-la-planilla-del-indec.md) — Términos del intercambio: el último trimestre sale de la planilla del INDEC
