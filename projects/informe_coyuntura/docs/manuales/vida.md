# Manual metodológico — cinturón Impacto social (ITCIS)

> **Generado** por `scripts/manual_cinturon.py` desde el código que corre
> (`scripts/itvc.py`) y el frontmatter de los ADR. No editar a mano.
>
> Dice el **método**, no el valor: los números los deriva el pipeline
> (ADR-0156), así que este documento no caduca cuando cambia el dato.

Los ADR responden *por qué* se decidió cada cosa y *cuándo*. Este manual
responde *qué rige hoy*. Para la historia de una decisión, seguí el link
al ADR.

## Dimensiones y pesos

| Dimensión | Peso | Indicadores |
|---|---:|---|
| `ingresos` | 20% | `brecha_salario_cbt`, `pobreza_nowcast` |
| `consumo` | 8% | `consumo_supermercados`, `motorizacion_total`, `ratio_motos_autos`, `consumo_carnes_total`, `consumo_carne_vacuna`, `consumo_naftas`, `consumo_electricidad` |
| `precios` | 25% | `ipc_alimentos`, `peso_tarifas`, `alquiler_real`, `alquiler_udesa_real` |
| `vulnerabilidad` | 10% | `mora_familias`, `carga_servicio_deuda_hogares` |
| `empleo` | 24% | `ocupacion_eph`, `informalidad` |
| `percepcion` | 8% | `icg_utdt` |
| `seguridad` | 4% | `inseguridad`, `tasa_homicidios`, `tasa_robos` |

Suma de pesos: 100%.

## Cómo puntúa este cinturón

A diferencia de los índices por bandas, acá **no hay tabla de cortes**:
cada componente ya es un índice base 100 = 4T-2023 (ADR-0018), y el
número que se promedia es el índice mismo. La conversión a puntaje es
la **identidad**, no una escala ausente (ADR-0108).

Por eso el cinturón no tiene anclas que calibrar contra el período: su
ancla es una fecha fija, el arranque del mandato, así que no hay cortes
donde colar una calibración (ADR-0123).

## Qué mide cada indicador

### Dimensión `ingresos` (20%)

#### Salario real frente a la canasta básica

`brecha_salario_cbt`

| | |
|---|---|
| Peso dentro de la dimensión | 65% |
| Peso efectivo en el índice | **13.0%** |
| Procedencia del ancla | `conceptual` — rebase base-100 a la fecha fija 4T-2023 (RIPTE/CBT), no al rango observado (ADR-0123) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones

#### Pobreza (estimación mensual)

`pobreza_nowcast`

| | |
|---|---|
| Peso dentro de la dimensión | 35% |
| Peso efectivo en el índice | **7.1%** |
| Procedencia del ancla | `externa` — cortes fijos (ADR-0425): verde hasta 20% (Uruguay, Paraguay y Chile 16-17%), amarillo hasta 30% (mínimos argentinos 25,7% en 2017 y 28,2% en 2S-2025), naranja hasta 40% (2019-2023), rojo arriba |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0113](../adr/0113-nowcast-de-pobreza.md) La pobreza se publica, con la única fuente mensual que existe · [ADR-0114](../adr/0114-pobreza-oficial-acompana-al-nowcast.md) La pobreza oficial acompaña al nowcast en el mismo gráfico · [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones · [ADR-0394](../adr/0394-la-pobreza-del-indec-se-fecha-al-inicio-de-su-semestre.md) La pobreza del INDEC se fecha al inicio de su semestre · [ADR-0424](../adr/0424-el-grafico-de-pobreza-arranca-en-la-base.md) El gráfico de pobreza arranca en la base · [ADR-0425](../adr/0425-pobreza-mora-y-carga-de-deuda-con-cortes-fijos.md) Pobreza, mora y carga de la deuda con cortes fijos

### Dimensión `consumo` (8%)

#### Ventas en supermercados

`consumo_supermercados`

| | |
|---|---|
| Peso dentro de la dimensión | 55% |
| Peso efectivo en el índice | **4.4%** |
| Procedencia del ancla | `conceptual` — serie desestacionalizada del INDEC rebaseada a 4T-2023 (ADR-0225); ancla en fecha fija, sin móvil 12m porque la fuente ya la desestacionalizó |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0225](../adr/0225-el-supermercado-deja-de-validar-el-indice-y-pasa-a-integrarlo.md) El supermercado deja de validar el índice y pasa a integrarlo · [ADR-0243](../adr/0243-la-base-del-indice-la-declara-la-fuente.md) La base del índice la declara la fuente · [ADR-0256](../adr/0256-la-serie-sale-del-indec-no-de-su-espejo.md) La serie sale del INDEC, no de su espejo · [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones · [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse

#### Motorización total

`motorizacion_total`

| | |
|---|---|
| Peso dentro de la dimensión | 9% |
| Peso efectivo en el índice | **0.7%** |
| Procedencia del ancla | `conceptual` — autos + motos per cápita, móvil 12m rebaseado a 4T-2023 (ADR-0224); ancla en fecha fija. EXENTO del tope de 140: a 0,89% de peso el techo acota una compensación que el peso ya acota, y contra esta base —deprimida— 140 es el nivel de un año normal, no un outlier |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0224](../adr/0224-puntua-la-motorizacion-total-no-cada-vehiculo.md) Puntúa la motorización total, no cada vehículo por su lado · [ADR-0271](../adr/0271-patentamientos-no-identifican-trayectorias-de-hogares.md) Los patentamientos no identifican trayectorias de hogares · [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones · [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse

#### Ratio motos/autos

`ratio_motos_autos`

| | |
|---|---|
| Peso dentro de la dimensión | 7% |
| Peso efectivo en el índice | **0.6%** |
| Procedencia del ancla | `conceptual` — motos por cada auto patentado, móvil 12m rebaseado a 4T-2023 (el mismo colector y la misma base que `motorizacion_total`); ancla en fecha fija, no rango observado. La distancia a 100 se amortigua a la mitad (factor 0,5) antes de entrar a la escala de tensión: sin amortiguar nace saturado en el techo de la escala con sólo +38,8% de crecimiento sobre la base (ADR-0328, corrección post-merge) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0328](../adr/0328-ratio-motos-autos-puntua-como-indicador-propio.md) El ratio motos/autos entra a puntuar como indicador propio · [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones · [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse

#### Consumo total de carnes per cápita

`consumo_carnes_total`

| | |
|---|---|
| Peso dentro de la dimensión | 4% |
| Peso efectivo en el índice | **0.3%** |
| Procedencia del ancla | `conceptual` — consumo aparente de las tres carnes por habitante (SAGYP) rebaseado a 4T-2023; ancla en fecha fija (ADR-0339, ADR-0392) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0216](../adr/0216-o-integra-el-indice-o-no-es-card.md) O integra el índice, o no es card · [ADR-0217](../adr/0217-puntua-el-acceso-total-a-proteina-no-la-vacuna.md) Puntúa el acceso total a proteína, no la carne vacuna · [ADR-0267](../adr/0267-una-fuente-caida-degrada-no-desaparece.md) Una fuente caída degrada el indicador, no lo hace desaparecer · [ADR-0339](../adr/0339-puntua-el-total-de-carnes-y-la-vacuna-aparte.md) Puntúan el total de las tres carnes y, aparte, la vacuna · [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones · [ADR-0392](../adr/0392-la-carne-puntua-el-consumo-no-la-faena.md) La carne puntúa el consumo, no la faena · [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse

#### Consumo de carne vacuna per cápita

`consumo_carne_vacuna`

| | |
|---|---|
| Peso dentro de la dimensión | 4% |
| Peso efectivo en el índice | **0.3%** |
| Procedencia del ancla | `conceptual` — consumo aparente de carne vacuna por habitante (SAGYP) rebaseado a 4T-2023; ancla en fecha fija (ADR-0322, ADR-0392) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0339](../adr/0339-puntua-el-total-de-carnes-y-la-vacuna-aparte.md) Puntúan el total de las tres carnes y, aparte, la vacuna · [ADR-0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) Ingresos y consumo se parten en dos dimensiones · [ADR-0392](../adr/0392-la-carne-puntua-el-consumo-no-la-faena.md) La carne puntúa el consumo, no la faena · [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse

#### Consumo de nafta

`consumo_naftas`

| | |
|---|---|
| Peso dentro de la dimensión | 10% |
| Peso efectivo en el índice | **0.8%** |
| Procedencia del ancla | ⚠ sin registrar — correr `procedencia_anclas.py` |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse · [ADR-0459](../adr/0459-nafta-y-luz-entran-a-consumo-desde-diciembre.md) Nafta y luz entran a «Consumo» desde diciembre

#### Consumo de luz de los hogares

`consumo_electricidad`

| | |
|---|---|
| Peso dentro de la dimensión | 10% |
| Peso efectivo en el índice | **0.8%** |
| Procedencia del ancla | ⚠ sin registrar — correr `procedencia_anclas.py` |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) Nafta y luz vuelven a guardarse sin publicarse · [ADR-0459](../adr/0459-nafta-y-luz-entran-a-consumo-desde-diciembre.md) Nafta y luz entran a «Consumo» desde diciembre

### Dimensión `precios` (25%)

#### Alimentos frente al IPC general

`ipc_alimentos`

| | |
|---|---|
| Peso dentro de la dimensión | 35% |
| Peso efectivo en el índice | **8.8%** |
| Procedencia del ancla | `conceptual` — encarecimiento relativo rebaseado a 4T-2023 (ADR-0033); ancla en fecha fija |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0033](../adr/0033-itvc-doble-conteo-y-winsorizacion.md) ITVC: doble conteo salario/comida eliminado y winsorización asimétrica · [ADR-0430](../adr/0430-la-card-de-alimentos-muestra-cuanto-subio-sobre-el-ipc.md) La card de alimentos muestra cuánto subió la comida por encima del IPC

#### Canasta de servicios públicos / salario

`peso_tarifas`

| | |
|---|---|
| Peso dentro de la dimensión | 45% |
| Peso efectivo en el índice | **11.2%** |
| Procedencia del ancla | `externa` — canasta IIEP/RIPTE: agua+energía contra 10-15% (Banco Mundial) y transporte contra 5% (ONU-Hábitat), evaluados por separado sin compensación (ADR-0235) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0235](../adr/0235-regulados-frente-al-salario-no-es-peso-de-tarifas.md) La canasta de servicios puntúa contra asequibilidad, no contra 2023

#### Alquiler real, contratos vigentes (INDEC)

`alquiler_real`

| | |
|---|---|
| Peso dentro de la dimensión | 10% |
| Peso efectivo en el índice | **2.5%** |
| Procedencia del ancla | `conceptual` — encarecimiento relativo del alquiler rebaseado a 4T-2023 (ADR-0111) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0111](../adr/0111-alquiler-real-entra-al-itvc.md) El costo del alquiler entra al cinturón; pobreza y expectativas no · [ADR-0291](../adr/0291-alquiler-usa-la-planilla-original.md) Alquiler usa la planilla original · [ADR-0386](../adr/0386-el-alquiler-real-entra-a-precios.md) El alquiler de UdeSA – Mercado Libre entra a precios · [ADR-0411](../adr/0411-los-dos-alquileres-se-leen-como-nivel-real-contra-el-4t-2023.md) Los dos alquileres se leen como nivel real contra el 4T-2023

#### Alquiler real, avisos (Universidad de San Andrés – Mercado Libre)

`alquiler_udesa_real`

| | |
|---|---|
| Peso dentro de la dimensión | 10% |
| Peso efectivo en el índice | **2.5%** |
| Procedencia del ancla | `conceptual` — alquiler pedido en los avisos, reconstruido como nivel y deflactado por el IPC, rebaseado a 4T-2023 como el alquiler del IPC: 100 = igual que a fines de 2023, ancla neutra, no calibrada al rango observado (ADR-0386, ADR-0411) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0386](../adr/0386-el-alquiler-real-entra-a-precios.md) El alquiler de UdeSA – Mercado Libre entra a precios · [ADR-0411](../adr/0411-los-dos-alquileres-se-leen-como-nivel-real-contra-el-4t-2023.md) Los dos alquileres se leen como nivel real contra el 4T-2023

### Dimensión `vulnerabilidad` (10%)

#### Mora de las familias

`mora_familias`

| | |
|---|---|
| Peso dentro de la dimensión | 70% |
| Peso efectivo en el índice | **7.0%** |
| Procedencia del ancla | `externa` — cortes fijos (ADR-0425): verde hasta 5% (consumo en Chile, México, Colombia, Perú y Uruguay 2,5-5,5%), amarillo hasta 8% (récord de Brasil 8,1%), naranja hasta 12%, rojo arriba |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0067](../adr/0067-mora-familias-indicador-propio.md) la mora de las familias sale del compuesto de endeudamiento y puntúa como indicador propio del ITVC · [ADR-0231](../adr/0231-la-carga-de-deuda-anticipa-la-mora.md) La carga de deuda anticipa la mora · [ADR-0272](../adr/0272-el-anexo-bancario-con-http-200-puede-estar-viejo.md) Un anexo bancario con HTTP 200 puede estar viejo · [ADR-0425](../adr/0425-pobreza-mora-y-carga-de-deuda-con-cortes-fijos.md) Pobreza, mora y carga de la deuda con cortes fijos

#### Carga del servicio de deuda

`carga_servicio_deuda_hogares`

| | |
|---|---|
| Peso dentro de la dimensión | 30% |
| Peso efectivo en el índice | **3.0%** |
| Procedencia del ancla | `externa` — cortes fijos (ADR-0425): verde hasta 15%, amarillo hasta 20% (mínimo reciente de Brasil), naranja hasta 30% (umbral de sobreendeudamiento y récord brasileño 29,7%), rojo arriba |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0231](../adr/0231-la-carga-de-deuda-anticipa-la-mora.md) La carga de deuda anticipa la mora · [ADR-0425](../adr/0425-pobreza-mora-y-carga-de-deuda-con-cortes-fijos.md) Pobreza, mora y carga de la deuda con cortes fijos

### Dimensión `empleo` (24%)

#### Ocupación (Encuesta Permanente de Hogares)

`ocupacion_eph`

| | |
|---|---|
| Peso dentro de la dimensión | 60% |
| Peso efectivo en el índice | **14.5%** |
| Procedencia del ancla | `conceptual` — tasa de empleo contra el mismo trimestre de 2023 (0 pp = 100), cada décima de punto vale 1 punto del índice; ancla en fecha fija antes del mandato (ADR-0383) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0383](../adr/0383-la-prospectiva-de-empleo-pasa-a-empleo.md) La prospectiva de empleo pasa a «Empleo» · [ADR-0389](../adr/0389-el-padron-de-empleadores-de-arca-acompana-a-la-ocupacion.md) El padrón de empleadores de ARCA acompaña a la ocupación · [ADR-0412](../adr/0412-el-padron-de-arca-se-guarda-y-no-se-publica.md) El padrón de ARCA se guarda y no se publica

#### Informalidad laboral (asalariados sin ningún aporte)

`informalidad`

| | |
|---|---|
| Peso dentro de la dimensión | 40% |
| Peso efectivo en el índice | **9.7%** |
| Procedencia del ancla | `conceptual` — rebase base-100 a 4T-2023, invertido; ancla en la fecha fija (ADR-0123) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0214](../adr/0214-la-informalidad-es-una-condicion-del-empleo.md) La informalidad es una condición del empleo, no del ingreso · [ADR-0383](../adr/0383-la-prospectiva-de-empleo-pasa-a-empleo.md) La prospectiva de empleo pasa a «Empleo» · [ADR-0413](../adr/0413-informalidad-mide-asalariados-sin-aportes-propios.md) La informalidad cuenta sólo al asalariado sin aportes propios

### Dimensión `percepcion` (8%)

#### Confianza en el Gobierno

`icg_utdt`

| | |
|---|---|
| Peso dentro de la dimensión | 100% |
| Peso efectivo en el índice | **8.2%** |
| Procedencia del ancla | `conceptual` — confianza en el Gobierno rebaseada a la fecha fija 4T-2023, sin invertir (ADR-0345) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0345](../adr/0345-la-confianza-en-el-gobierno-entra-al-indice-de-impacto-social.md) La confianza en el Gobierno entra al índice de impacto social

### Dimensión `seguridad` (4%)

#### Victimización

`inseguridad`

| | |
|---|---|
| Peso dentro de la dimensión | 60% |
| Peso efectivo en el índice | **2.7%** |
| Procedencia del ancla | `conceptual` — IVI rebaseado a 4T-2023 (ADR-0393; antes ene-2024, ADR-0032); ancla en fecha fija, no rango observado |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0032](../adr/0032-inseguridad-ivi-mensual.md) Inseguridad: del SNIC anual al IVI mensual (LICIP-UTDT) · [ADR-0273](../adr/0273-victimizacion-descubre-el-portal-vigente-y-enlaces-relativos.md) Victimización descubre el portal vigente y enlaces relativos · [ADR-0327](../adr/0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) Homicidios y robos del SNIC entran a puntuar en la dimensión de seguridad · [ADR-0393](../adr/0393-la-victimizacion-se-rebasea-al-4t-2023.md) La victimización se rebasea al 4T-2023

#### Tasa de homicidios dolosos

`tasa_homicidios`

| | |
|---|---|
| Peso dentro de la dimensión | 26% |
| Peso efectivo en el índice | **1.1%** |
| Procedencia del ancla | `historia_larga` — tasa_hechos del SNIC (ya calculada por la fuente, cada 100.000 hab.), serie oficial 2000-2025 (26 años); rebase contra la MEDIANA de esos 26 años (5,76), corregido: el ancla original (propio 2023, 4,32) se declaraba «cerca de la mediana» y en realidad cae en el percentil 11 (25% por debajo) — pico 9,21 en 2002, mínimo 3,48 en 2025. Anclar contra la mediana de la serie completa, no un año elegido, es lo que corrige la circularidad de convención (ADR-0327, corrección post-merge) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0327](../adr/0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) Homicidios y robos del SNIC entran a puntuar en la dimensión de seguridad

#### Tasa de robos (rapiñas)

`tasa_robos`

| | |
|---|---|
| Peso dentro de la dimensión | 15% |
| Peso efectivo en el índice | **0.7%** |
| Procedencia del ancla | `historia_larga` — tasa_hechos del SNIC, misma serie oficial 2000-2025 que homicidios; rebase contra la MEDIANA de los 26 años (925,1), corregido: el ancla original (propio 2023, 985,1) caía en el percentil 69, sesgando el semáforo hacia el verde. Limitación declarada en la ficha: el punto 2025 (778,1) tiene una caída interanual que no se pudo confirmar contra un informe metodológico del SNIC (ADR-0327, corrección post-merge) |

**Escala**: sin bandas — ver «Cómo puntúa este cinturón» arriba.

**Lo gobiernan**: [ADR-0327](../adr/0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) Homicidios y robos del SNIC entran a puntuar en la dimensión de seguridad

## Se releva y no puntúa

Estos indicadores se siguen scrapeando y cacheando, pero están fuera
del índice y fuera del tablero. Sus bandas quedan como referencia
histórica.

- `despacho_cemento` — Construcción
- `empleo_registrado` — Empleo registrado privado
- `endeudamiento_familiar` — Endeudamiento de consumo
- `icc_utdt` — Confianza del consumidor
- `indice_lider` — Índice líder (anticipa el ciclo)
- `mortalidad_pymes` — Empleadores activos de pequeñas y medianas empresas
- `sentimiento_digital` — Sentimiento digital (Trends)
- `subocupacion_demandante` — Subocupación demandante
- `trabajo_independiente` — Peso del trabajo independiente

## Decisiones abiertas

6 ADR vigentes de este cinturón declaran algo pendiente de decisión editorial. No son trabajo técnico: son llamadas que sólo puede hacer el editor.

> La detección lee la prosa, así que **sobre-reporta a propósito**: si un ADR anota un pendiente y lo resuelve unos párrafos más abajo, sigue apareciendo acá. Se prefiere ese error al contrario —perder una decisión realmente abierta—. La marca ⚠️ sí es firme: sale de las relaciones declaradas entre ADR, no de adivinar sobre el texto.

- **[ADR-0110](../adr/0110-percepcion-seguridad-y-consumo.md)** — La dimensión se llama por lo que tiene adentro
  <br>**Queda abierta como decisión editorial**, con el costo ya medido para que se
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0115. Verificar antes de tratarlo como abierto.
- **[ADR-0111](../adr/0111-alquiler-real-entra-al-itvc.md)** — El costo del alquiler entra al cinturón; pobreza y expectativas no
  <br>**Queda como candidata a card de contexto**, donde su carga simbólica se publica
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0112, ADR-0113. Verificar antes de tratarlo como abierto.
- **[ADR-0154](../adr/0154-endeudamiento-e-indice-lider-salen-del-itvc.md)** — Endeudamiento e Índice Líder salen del ITVC; el líder pasa a validar el ITCM
  <br>Queda anotado como pendiente editorial: si el criterio del proyecto para elegir
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0167. Verificar antes de tratarlo como abierto.
- **[ADR-0155](../adr/0155-el-ancla-del-itvc-pasa-a-ser-el-consumo-medido.md)** — El ancla de validación del ITVC pasa a ser el consumo medido
  <br>lo que prohíbe ADR-0045. Lo que sí falta —y se anota como pendiente editorial— es
  <br>⚠️ Puede estar resuelto: lo tocó ADR-0160, ADR-0225. Verificar antes de tratarlo como abierto.
- **[ADR-0160](../adr/0160-la-dispersion-del-itvc-se-publica-junto-al-neto.md)** — La dispersión del ITVC se publica junto al neto
  <br>- Queda como pendiente editorial si la dispersión merece su propio gráfico: hoy
- **[ADR-0206](../adr/0206-los-dos-artefactos-publicados-dicen-lo-mismo.md)** — Los dos artefactos publicados dicen lo mismo
  <br>fondo y queda pendiente: `_scoring_vida_itvc` arrastra `_itvc_indices`, el

## Todos los ADR vigentes de este cinturón

72 en total. El índice completo, con los superados y rechazados, está en [docs/adr/README.md](../adr/README.md).

- [0018](../adr/0018-itvc-parametrica-vida-cotidiana.md) — ITVC-B100: paramétrica base 100 del cinturón de Vida Cotidiana
- [0024](../adr/0024-motos-movil-12m-estacionalidad.md) — Motos por acumulado móvil de 12 meses (auditoría de estacionalidad)
- [0032](../adr/0032-inseguridad-ivi-mensual.md) — Inseguridad: del SNIC anual al IVI mensual (LICIP-UTDT)
- [0033](../adr/0033-itvc-doble-conteo-y-winsorizacion.md) — ITVC: doble conteo salario/comida eliminado y winsorización asimétrica
- [0034](../adr/0034-sentimiento-digital-puntuable.md) — Sentimiento digital: de contexto a componente del ITVC
- [0067](../adr/0067-mora-familias-indicador-propio.md) — la mora de las familias sale del compuesto de endeudamiento y puntúa como indicador propio del ITVC
- [0107](../adr/0107-vintages-del-itvc.md) — El cinturón de vida cotidiana declara de cuándo es cada dato
- [0108](../adr/0108-redundancia-interna-del-itvc.md) — La redundancia interna se mide también en el ITVC
- [0109](../adr/0109-saturacion-de-la-escala-de-tension.md) — Saturación de la escala de tensión: verificada, no requiere cambio
- [0110](../adr/0110-percepcion-seguridad-y-consumo.md) — La dimensión se llama por lo que tiene adentro
- [0111](../adr/0111-alquiler-real-entra-al-itvc.md) — El costo del alquiler entra al cinturón; pobreza y expectativas no
- [0113](../adr/0113-nowcast-de-pobreza.md) — La pobreza se publica, con la única fuente mensual que existe
- [0114](../adr/0114-pobreza-oficial-acompana-al-nowcast.md) — La pobreza oficial acompaña al nowcast en el mismo gráfico
- [0115](../adr/0115-reorganizacion-de-la-dimension-de-percepcion.md) — La dimensión de percepción se parte en tres
- [0116](../adr/0116-la-robustez-del-itvc-estaba-vieja.md) — La sección de robustez del ITVC estaba vieja, y ahora avisa
- [0118](../adr/0118-el-indice-y-la-tension-son-dos-escalas.md) — El índice y la tensión son dos escalas, y ahora se dice dónde
- [0119](../adr/0119-pendientes-de-baja-prioridad-vida.md) — Los tres pendientes de baja prioridad del cinturón de vida
- [0123](../adr/0123-el-itvc-entra-al-registro-de-circularidad.md) — El ITVC entra al registro de circularidad (0%, y por qué)
- [0130](../adr/0130-la-dimension-empleo-pasa-a-medir-empleo.md) — La dimensión de empleo pasa a medir empleo
- [0153](../adr/0153-pobreza-entra-al-itvc-y-no-hay-cards-de-contexto.md) — La pobreza entra al ITVC, y la categoría «card de contexto» queda cerrada
- [0154](../adr/0154-endeudamiento-e-indice-lider-salen-del-itvc.md) — Endeudamiento e Índice Líder salen del ITVC; el líder pasa a validar el ITCM
- [0155](../adr/0155-el-ancla-del-itvc-pasa-a-ser-el-consumo-medido.md) — El ancla de validación del ITVC pasa a ser el consumo medido
- [0160](../adr/0160-la-dispersion-del-itvc-se-publica-junto-al-neto.md) — La dispersión del ITVC se publica junto al neto
- [0163](../adr/0163-el-itvc-se-contrasta-contra-volumenes-fisicos-del-hogar.md) — El ITVC se contrasta contra volúmenes físicos consumidos por los hogares
- [0206](../adr/0206-los-dos-artefactos-publicados-dicen-lo-mismo.md) — Los dos artefactos publicados dicen lo mismo
- [0208](../adr/0208-el-itvc-vive-en-su-modulo-y-el-intermedio-nace-bien.md) — El ITVC vive en su módulo, y el intermedio nace bien
- [0214](../adr/0214-la-informalidad-es-una-condicion-del-empleo.md) — La informalidad es una condición del empleo, no del ingreso
- [0216](../adr/0216-o-integra-el-indice-o-no-es-card.md) — O integra el índice, o no es card
- [0217](../adr/0217-puntua-el-acceso-total-a-proteina-no-la-vacuna.md) — Puntúa el acceso total a proteína, no la carne vacuna
- [0218](../adr/0218-el-cierre-de-pymes-se-mide-con-la-srt.md) — El cierre de PyMEs se mide con la SRT, no con la producción industrial
- [0219](../adr/0219-la-contracara-del-cierre-el-trabajo-independiente.md) — La contracara del cierre: el trabajo independiente
- [0222](../adr/0222-la-canasta-de-busquedas-pesa-por-termino-no-por-volumen.md) — La canasta de búsquedas pesa por término, no por volumen
- [0223](../adr/0223-el-espejo-de-las-motos-el-patentamiento-de-autos.md) — El espejo de las motos: el patentamiento de autos
- [0224](../adr/0224-puntua-la-motorizacion-total-no-cada-vehiculo.md) — Puntúa la motorización total, no cada vehículo por su lado
- [0225](../adr/0225-el-supermercado-deja-de-validar-el-indice-y-pasa-a-integrarlo.md) — El supermercado deja de validar el índice y pasa a integrarlo
- [0231](../adr/0231-la-carga-de-deuda-anticipa-la-mora.md) — La carga de deuda anticipa la mora
- [0235](../adr/0235-regulados-frente-al-salario-no-es-peso-de-tarifas.md) — La canasta de servicios puntúa contra asequibilidad, no contra 2023
- [0242](../adr/0242-el-icc-que-se-publica-es-el-nacional.md) — El ICC que se publica es el nacional
- [0243](../adr/0243-la-base-del-indice-la-declara-la-fuente.md) — La base del índice la declara la fuente
- [0248](../adr/0248-el-volumen-de-busquedas-no-tiene-valencia.md) — El volumen de búsquedas no tiene valencia
- [0249](../adr/0249-la-subocupacion-demandante-se-llama-por-su-nombre.md) — La subocupación demandante se llama por su nombre
- [0250](../adr/0250-el-universo-restringido-se-enumera.md) — El universo restringido se enumera
- [0256](../adr/0256-la-serie-sale-del-indec-no-de-su-espejo.md) — La serie sale del INDEC, no de su espejo
- [0267](../adr/0267-una-fuente-caida-degrada-no-desaparece.md) — Una fuente caída degrada el indicador, no lo hace desaparecer
- [0271](../adr/0271-patentamientos-no-identifican-trayectorias-de-hogares.md) — Los patentamientos no identifican trayectorias de hogares
- [0272](../adr/0272-el-anexo-bancario-con-http-200-puede-estar-viejo.md) — Un anexo bancario con HTTP 200 puede estar viejo
- [0273](../adr/0273-victimizacion-descubre-el-portal-vigente-y-enlaces-relativos.md) — Victimización descubre el portal vigente y enlaces relativos
- [0279](../adr/0279-las-series-laborales-no-identifican-transiciones.md) — Las series laborales no identifican transiciones
- [0291](../adr/0291-alquiler-usa-la-planilla-original.md) — Alquiler usa la planilla original
- [0314](../adr/0314-el-icc-sale-del-itcis-y-pasa-a-ancla-externa.md) — El ICC sale del ITCIS y pasa a ancla de validación externa
- [0327](../adr/0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) — Homicidios y robos del SNIC entran a puntuar en la dimensión de seguridad
- [0328](../adr/0328-ratio-motos-autos-puntua-como-indicador-propio.md) — El ratio motos/autos entra a puntuar como indicador propio
- [0339](../adr/0339-puntua-el-total-de-carnes-y-la-vacuna-aparte.md) — Puntúan el total de las tres carnes y, aparte, la vacuna
- [0345](../adr/0345-la-confianza-en-el-gobierno-entra-al-indice-de-impacto-social.md) — La confianza en el Gobierno entra al índice de impacto social
- [0373](../adr/0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) — Ingresos y consumo se parten en dos dimensiones
- [0383](../adr/0383-la-prospectiva-de-empleo-pasa-a-empleo.md) — La prospectiva de empleo pasa a «Empleo»
- [0386](../adr/0386-el-alquiler-real-entra-a-precios.md) — El alquiler de UdeSA – Mercado Libre entra a precios
- [0389](../adr/0389-el-padron-de-empleadores-de-arca-acompana-a-la-ocupacion.md) — El padrón de empleadores de ARCA acompaña a la ocupación
- [0392](../adr/0392-la-carne-puntua-el-consumo-no-la-faena.md) — La carne puntúa el consumo, no la faena
- [0393](../adr/0393-la-victimizacion-se-rebasea-al-4t-2023.md) — La victimización se rebasea al 4T-2023
- [0394](../adr/0394-la-pobreza-del-indec-se-fecha-al-inicio-de-su-semestre.md) — La pobreza del INDEC se fecha al inicio de su semestre
- [0411](../adr/0411-los-dos-alquileres-se-leen-como-nivel-real-contra-el-4t-2023.md) — Los dos alquileres se leen como nivel real contra el 4T-2023
- [0412](../adr/0412-el-padron-de-arca-se-guarda-y-no-se-publica.md) — El padrón de ARCA se guarda y no se publica
- [0413](../adr/0413-informalidad-mide-asalariados-sin-aportes-propios.md) — La informalidad cuenta sólo al asalariado sin aportes propios
- [0424](../adr/0424-el-grafico-de-pobreza-arranca-en-la-base.md) — El gráfico de pobreza arranca en la base
- [0425](../adr/0425-pobreza-mora-y-carga-de-deuda-con-cortes-fijos.md) — Pobreza, mora y carga de la deuda con cortes fijos
- [0430](../adr/0430-la-card-de-alimentos-muestra-cuanto-subio-sobre-el-ipc.md) — La card de alimentos muestra cuánto subió la comida por encima del IPC
- [0447](../adr/0447-las-series-de-consumo-de-los-hogares-se-guardan-y-no-se-publican.md) — Las series de consumo de los hogares se guardan y no se publican
- [0450](../adr/0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) — Nafta y luz vuelven a guardarse sin publicarse
- [0455](../adr/0455-la-confianza-de-di-tella-se-completa-con-lo-que-publica.md) — La confianza de Di Tella se completa con lo que la universidad difunde
- [0457](../adr/0457-supermercados-desde-la-api-del-indec.md) — Supermercados sale de la API del INDEC, con la planilla de respaldo
- [0459](../adr/0459-nafta-y-luz-entran-a-consumo-desde-diciembre.md) — Nafta y luz entran a «Consumo» desde diciembre
