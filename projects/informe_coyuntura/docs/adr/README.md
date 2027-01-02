# Architecture Decision Records (ADRs) — Informe de Coyuntura

Registro de las **decisiones de diseño y metodología** del proyecto. Cada ADR
documenta una decisión, su contexto, las opciones que se consideraron (incluidas
las descartadas, para no volver a investigarlas) y sus consecuencias.

## ¿Buscás qué rige hoy?

Este registro responde **por qué** se decidió cada cosa y **cuándo**: son más
de 230 documentos y no se leen de corrido. Para saber qué mide cada cinturón hoy —con
qué pesos, con qué anclas y qué decisiones siguen abiertas— están los
**[manuales metodológicos](../manuales/README.md)**, que se generan de este
registro y del código que corre.

## Formato

Los ADR siguen **MADR v4** en castellano. Cada archivo abre con frontmatter YAML
legible por máquina y sigue con este esqueleto de secciones:

    ## Contexto y planteo del problema
    ## Factores de decisión          (opcional)
    ## Opciones consideradas
    ## Decisión
    ### Consecuencias
    ### Confirmación                 (el test o gate que la comprueba)
    ## Pros y contras de las opciones (opcional)
    ## Más información               (precedentes, limitaciones, lo demás)

En el frontmatter, `estado` usa un vocabulario cerrado —`aceptado`,
`rechazado`, `superado`, `parcial`, `propuesto`— y el matiz va en
`nota_estado`. **Los identificadores de ADR van siempre entre comillas**
(`id: '0012'`, `relacionado: ['0036']`): sin comillas, YAML 1.1 los lee como
octal y la referencia cambia de destino en silencio.

Los números de ADR son identificadores estables: se citan más de 1.300 veces
desde `scripts/`, `tests/`, la web y artefactos generados. **No se renumeran.**

## Herramientas

    python scripts/adr_coherencia.py    # cierra relaciones y regenera este índice
    python -m pytest tests/test_adr_format.py

`adr_coherencia.py` escribe el reverso de cada relación —si 0061 supersede a
0050, 0050 declara `superado_por: ['0061']`— y regenera el índice de abajo.
El índice **no se edita a mano**; el test comprueba que coincida con los
archivos.

Los ADR son inmutables en su decisión: si se revierte, se crea un ADR nuevo que
*supersede* al anterior, no se reescribe el viejo.

## Índice

> Generado por `scripts/adr_coherencia.py` a partir del frontmatter de
> cada ADR. No editar a mano: `tests/test_adr_format.py` comprueba que
> esta tabla coincida con los archivos.

### Macro (ITCM)

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0002](0002-rem-equivalente-mensual.md) | El REM se puntúa por su equivalente mensual (raíz-12), no por nivel absoluto | `rem_ipc_12m` | vigente |
| [0003](0003-recaudacion-interanual-real.md) | La recaudación se mide en variación interanual REAL (deflactada) | `recaudacion` | vigente |
| [0004](0004-financiamiento-indice-capacidad-prestable.md) | La dimensión de financiamiento usa el Índice de Capacidad Prestable (IdC) | `idc` | superado por [0028](0028-idc-z-scores.md) |
| [0005](0005-reservas-netas-a-secas.md) | Reservas: netas "a secas" calculadas de la planilla SDDS + Tesoro + Bopreal | `reservas_bcra` | vigente |
| [0008](0008-tcrm-itcrm-bcra.md) | El TCRM usa el ITCRM oficial del BCRA, no la serie discontinuada de INDEC |  | vigente |
| [0009](0009-idm-y-tcrm-en-el-itcm.md) | Índice de Desequilibrio Monetario (real-real i.a.) y el TCRM como 5ª dimensión del ITCM |  | vigente |
| [0010](0010-capitulo-inversion-iai-icip.md) | Capítulo Inversión: IAI (físico) e ICIP (digital) como 6ª dimensión del ITCM | `iai`, `icip` | vigente |
| [0022](0022-credito-real-y-contexto-oculto.md) | Crédito privado real al ITCM; los monetarios nominales quedan ocultos |  | vigente |
| [0027](0027-auditoria-idc-rediseno.md) | Auditoría adversarial del IdC: hallazgos y opciones de rediseño | `idc` | vigente |
| [0028](0028-idc-z-scores.md) | IdC rediseñado: z-scores de nivel contra la propia historia | `idc` | vigente |
| [0029](0029-recaudacion-promedio-movil-3m.md) | Recaudación real: promedio móvil de 3 meses sobre IPC cerrado | `recaudacion` | vigente |
| [0053](0053-transparencia-y-agregados-monetarios-idm.md) | Transparencia y agregados monetarios del IDM | `idm` | vigente |
| [0054](0054-dolarizacion-depositos-itcm.md) | Dolarización de depósitos como indicador del ITCM |  | superado por [0055](0055-presion-dolarizacion-carteras-itcm.md) |
| [0055](0055-presion-dolarizacion-carteras-itcm.md) | Presión de dolarización de carteras sensible al régimen cambiario |  | superado por [0192](0192-desequilibrio-monetario-stock-por-flujo.md) |
| [0056](0056-suavizado-ajuste-automatico-saldo-comercial.md) | Suavizado del ajuste automático de saldo comercial por composición expo/impo | `saldo_comercial_12m` | vigente |
| [0057](0057-canal-informal-cripto-presion-dolarizacion.md) | Canal informal (dólar cripto) en la presión de dolarización | `presion_dolarizacion` | vigente |
| [0071](0071-costo-financiamiento-tesoro.md) | costo_financiamiento_tesoro: el precio del financiamiento soberano entra al ITCM | `costo_financiamiento_tesoro` | vigente |
| [0072](0072-resultado-primario-dimension-fiscal.md) | resultado_primario: la dimensión fiscal pasa a medir resultado, no ingresos | `resultado_primario`, `recaudacion` | vigente |
| [0073](0073-tcrm-regla-anti-salto.md) | Regla anti-salto para el TCRM: **RECHAZADA** | `tcrm` | rechazado |
| [0074](0074-rebalanceo-idc-credito.md) | El crédito otorgado deja de pesar un tercio de la capacidad de prestar | `idc`, `credito_privado` | vigente |
| [0075](0075-redundancia-interna-itcm.md) | Se publica cuánta información distinta aporta cada componente del ITCM |  | vigente |
| [0076](0076-ipi-segunda-senal-actividad.md) | La dimensión de actividad deja de colgar de un único dato | `ipi_manufacturero`, `emae_ia` | vigente |
| [0077](0077-ipc-nucleo-serie-acompanante.md) | El IPC general se lee junto al núcleo | `ipc_total`, `ipc_nucleo` | vigente |
| [0078](0078-error-compartido-del-deflactor.md) | El error del deflactor deja de tratarse como independiente |  | vigente |
| [0079](0079-peso-del-ipi-en-actividad.md) | El IPI baja de 35% a 20%: es respaldo, no medida principal | `ipi_manufacturero`, `emae_ia` | vigente |
| [0080](0080-cuenta-corriente-contexto-saldo-comercial.md) | La cuenta corriente acompaña al saldo comercial, y el texto público se corrige | `saldo_comercial_12m`, `cuenta_corriente` | vigente |
| [0083](0083-presion-dolarizacion-maximo.md) | La presión de dolarización pasa a ser el máximo de sus dos canales | `presion_dolarizacion` | vigente |
| [0084](0084-reservas-en-meses-de-importaciones.md) | Reservas en meses de importaciones: **RECHAZADO**, con la condición para revisarlo | `reservas_bcra` | rechazado |
| [0106](0106-linea-de-base-diciembre-2023.md) | El ITCM publica su punto de partida |  | vigente |
| [0120](0120-el-itcm-declara-el-origen-de-sus-bandas.md) | El ITCM declara el origen de sus bandas, y baja del 83% al 38% de circularidad |  | vigente |
| [0122](0122-riesgo-sistemico-del-deflactor-ipc.md) | El riesgo sistémico del deflactor IPC, declarado en la metodología | `ipc_total` | vigente |
| [0124](0124-la-actividad-se-mide-tambien-en-amplitud.md) | La actividad se mide también en amplitud: entra la difusión sectorial del EMAE | `emae_difusion`, `actividad` | vigente |
| [0127](0127-la-recaudacion-mide-la-base-imponible-no-la-caja.md) | La recaudación mide la base imponible, no la caja: pasa a DGI | `recaudacion`, `resultado_primario` | vigente |
| [0152](0152-la-recaudacion-mide-nivel-no-variacion.md) | La recaudación pasa a medir NIVEL, y suma los impuestos provinciales |  | vigente |
| [0158](0158-validacion-del-itcm-por-puntos-de-giro.md) | El ITCM se valida por puntos de giro, no sólo por correlación |  | vigente |
| [0192](0192-desequilibrio-monetario-stock-por-flujo.md) | Desequilibrio monetario: cruzar el stock que se ve con el flujo que se va | `desequilibrio_monetario`, `presion_dolarizacion` | vigente |
| [0193](0193-peso-del-desequilibrio-monetario.md) | El desequilibrio monetario pesa como las reservas, no como el indicador que reemplazó | `desequilibrio_monetario`, `rem_ipc_12m`, `idm` | vigente |
| [0238](0238-la-tirea-no-se-estima-se-lee.md) | La TIREA no se estima, se lee |  | vigente |
| [0251](0251-el-credito-en-pesos-no-se-mezcla-con-el-tipo-de-cambio.md) | El crédito en pesos no se mezcla con el tipo de cambio | `credito_privado` | vigente |
| [0252](0252-la-compra-de-divisas-no-dice-adonde-fue-el-dinero.md) | La compra de divisas no dice adónde fue el dinero | `desequilibrio_monetario` | vigente |
| [0253](0253-pagar-la-nube-no-es-capitalizar.md) | Pagar la nube no es capitalizar | `icip` | vigente |
| [0254](0254-la-brecha-m3-m2-no-es-oferta-menos-demanda.md) | La brecha M3–M2 no es oferta menos demanda | `idm` | vigente |
| [0257](0257-los-dos-componentes-el-mismo-regimen-y-el-mismo-peso.md) | Los dos componentes, el mismo régimen y el mismo peso | `desequilibrio_monetario` | vigente |
| [0258](0258-la-reapertura-rinde-su-precio-no-su-cupon.md) | Una reapertura rinde lo que dice su precio, no lo que dice su cupón | `costo_financiamiento_tesoro` | vigente |
| [0261](0261-la-brecha-m3-m2-no-tiene-signo.md) | La brecha M3–M2 no tiene signo, así que no puntúa | `idm` | vigente |
| [0262](0262-dos-insumos-que-necesitan-signos-opuestos.md) | Dos insumos que necesitan signos opuestos | `icip` | vigente |
| [0264](0264-renombrar-no-borra-la-lectura-refutada.md) | Renombrar no borra la lectura refutada | `idm`, `icip`, `desequilibrio_monetario` | vigente |
| [0275](0275-ica-vigente-completa-la-api-historica.md) | El cuadro ICA vigente completa la API histórica | `saldo_comercial_12m` | vigente |
| [0283](0283-recaudacion-actualiza-gacetillas-comarb.md) | Recaudación actualiza las gacetillas COMARB | `recaudacion` | vigente |
| [0286](0286-reservas-explicita-la-estimacion-y-sus-exclusiones.md) | Reservas explicita la estimación y sus exclusiones | `reservas_bcra` | vigente |
| [0287](0287-reservas-no-sustituye-insumos-faltantes.md) | Reservas no sustituye insumos faltantes | `reservas_bcra` | vigente |
| [0288](0288-financiamiento-completa-meses-con-gacetillas.md) | Financiamiento completa meses con gacetillas | `costo_financiamiento_tesoro` | vigente |
| [0289](0289-sensibilidad-conserva-transformaciones-y-deflactor.md) | Sensibilidad conserva transformaciones y deflactor | `rem_ipc_12m` | vigente |
| [0293](0293-iai-comparte-la-composicion-mensual.md) | IAI comparte la composición mensual | `iai` | vigente |
| [0299](0299-actividad-usa-planillas-originales-vigentes.md) | Actividad usa las planillas originales vigentes | `ipi_manufacturero`, `iai`, `despacho_cemento` | vigente |
| [0300](0300-iai-completa-bienes-de-capital-originales.md) | IAI completa los bienes de capital originales | `iai` | vigente |
| [0301](0301-historia-macro-deriva-componentes-del-motor.md) | La historia macro deriva sus componentes del motor | `iai` | vigente |
| [0318](0318-iva-cheque-entran-como-control-no-como-card.md) | IVA-DGI y cheque entran como control de `recaudacion`, no como card | `recaudacion` | vigente |
| [0319](0319-control-tributario-mismo-deflactor-mismo-sentido.md) | El control tributario usa el mismo deflactor y compara el mismo sentido | `recaudacion` | vigente |
| [0321](0321-descomposicion-no-control-independiente.md) | Es una descomposición del agregado, no un control independiente | `recaudacion` | vigente |
| [0329](0329-actividad-tributaria-proxy-de-actividad-no-control-fiscal.md) | IVA-DGI + cheque puntúan como actividad, no sólo como control fiscal | `actividad_tributaria` | vigente |
| [0331](0331-la-inversion-tecnologica-no-tiene-serie-que-la-sostenga.md) | La inversión tecnológica no tiene serie que la sostenga | `icip`, `iai` | rechazado |
| [0341](0341-la-inversion-fisica-se-mide-contra-el-crecimiento-de-la-poblacion.md) | La inversión física se mide contra el crecimiento de la población | `iai` | vigente |
| [0360](0360-competitividad-externa-tipo-de-cambio-real-por-terminos-del-intercambio.md) | La competitividad externa cruza el tipo de cambio real con los términos del intercambio | `tcrm`, `tcr_terminos_intercambio` | vigente |
| [0367](0367-la-inflacion-se-pinta-con-los-cortes-de-luis.md) | La inflación se pinta con los cortes de Luis | `ipc_total`, `rem_ipc_12m` | vigente |
| [0368](0368-la-recaudacion-de-iva-y-cheque-sale-del-indice.md) | La recaudación de IVA y cheque sale del índice | `actividad_tributaria` | superado por [0421](0421-iva-y-cheque-vuelven-en-cuentas-fiscales.md) |
| [0375](0375-competitividad-el-cruce-pasa-a-la-dimension.md) | Competitividad: el cruce pasa a la dimensión | `tcrm`, `terminos_intercambio`, `tcr_terminos_intercambio` | vigente |
| [0387](0387-cuentas-fiscales-y-sector-externo-se-separan.md) | Las cuentas fiscales y el sector externo se separan | `resultado_primario`, `recaudacion`, `saldo_comercial_12m` | vigente |
| [0403](0403-el-resultado-primario-se-puntua-por-desvios-de-su-historia.md) | El resultado primario se puntúa por desvíos de su historia | `resultado_primario` | vigente |
| [0404](0404-inversion-credito-y-saldo-comercial-con-cortes-de-la-historia-previa.md) | Inversión, crédito y saldo comercial con cortes de la historia previa | `iai`, `credito_privado`, `saldo_comercial_12m` | vigente |
| [0409](0409-las-reservas-netas-pasan-a-estabilidad-monetaria.md) | Las reservas netas pasan a «Estabilidad monetaria-inflacionaria» | `reservas_bcra`, `rem_ipc_12m`, `saldo_comercial_12m` | vigente |
| [0421](0421-iva-y-cheque-vuelven-en-cuentas-fiscales.md) | La recaudación de IVA y cheque vuelve, en cuentas fiscales | `actividad_tributaria` | vigente |
| [0428](0428-las-reservas-se-miden-con-tres-indicadores.md) | Las reservas se miden con tres indicadores | `reservas_bcra`, `reservas_brutas`, `meta_reservas_fmi` | vigente |
| [0445](0445-terminos-del-intercambio-desde-la-planilla-del-indec.md) | Términos del intercambio: el último trimestre sale de la planilla del INDEC | `terminos_intercambio` | vigente |

### Política (ITCP)

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0012](0012-reconstruccion-series-historicas.md) | Reconstrucción de series históricas para indicadores sin histórico (backfill) |  | vigente |
| [0036](0036-itcp-parametrica-politica.md) | ITCP: el cinturón de política se puntúa con la paramétrica de 5 dimensiones (decisión editorial, sin doc CIGOB) |  | vigente |
| [0037](0037-cohesion-bloque-scraping-bloqueado-antibot.md) | cohesion_bloque: scraping directo implementado y correcto, pero bloqueado en producción por detección de bots de HCDN | `indice_rice`, `es_bloque_lla`, `fetch_cohesion_bloque` | superado por [0040](0040-cohesion-bloque-diputados-desbloqueo-pdf.md) |
| [0038](0038-alineamiento-senadores-recalibracion-bandas.md) | alineamiento_senadores_prov: recalibración de anclas ITCP con backfill mensual real | `fetch_alineamiento_senadores_actas_anio`, `fetch_alineamiento_senadores_prov_mensual` | vigente |
| [0039](0039-cohesion-bloque-senado-recalibracion-bandas.md) | cohesion_bloque_senado: recalibración de anclas ITCP con backfill mensual real | `fetch_cohesion_bloque_senado_actas_anio`, `fetch_cohesion_bloque_senado_mensual` | vigente |
| [0040](0040-cohesion-bloque-diputados-desbloqueo-pdf.md) | cohesion_bloque (Diputados): desbloqueado vía endpoint PDF directo, sin evadir el anti-bot de la SPA | `fetch_cohesion_bloque_diputados_actas_anio`, `fetch_cohesion_bloque` | vigente |
| [0041](0041-cohesion-bloque-diputados-cache-permanente-y-serie-mensual.md) | cohesion_bloque (Diputados): caché permanente por acta y serie mensual real | `fetch_cohesion_bloque_diputados_actas_anio`, `fetch_cohesion_bloque`, `fetch_cohesion_bloque_diputados_mensual` | vigente |
| [0042](0042-cohesion-bloque-diputados-recalibracion-bandas.md) | cohesion_bloque (Diputados): recalibración de bandas ITCP con backfill mensual real |  | vigente |
| [0043](0043-protestas-caba-recalibracion-bandas.md) | protestas_caba: recalibración de bandas ITCP con la serie ACLED ya existente |  | vigente |
| [0044](0044-adhesion-reformas-provincial-serie-mensual.md) | adhesion_reformas_provincial: serie mensual real vía investigación manual de fechas provinciales | `fetch_adhesion_reformas_provincial_serie`, `adhesion_reformas_provincial` | vigente |
| [0045](0045-comisiones-caidas-recalibracion-bandas.md) | comisiones_caidas: recalibración de bandas ITCP (saturación en espejo) |  | vigente |
| [0046](0046-derrotas-legislativas-itcp.md) | `derrotas_legislativas`: nuevo indicador del ITCP (vetos insistidos + decretos rechazados, fusionados) | `fetch_derrotas_legislativas`, `fetch_derrotas_legislativas_mensual` | vigente |
| [0047](0047-rotacion-gabinete-itcp.md) | rotacion_gabinete: la rotación ministerial entra al ITCP (pata ejecutiva de cohesión interna) | `fetch_rotacion_gabinete`, `cohesion_interna`, `fetch_rotacion_gabinete_serie` | vigente |
| [0048](0048-revision-editorial-cinturon-politica.md) | Revisión editorial del cinturón política: rotación y protestas a contexto, cohesión fusionada en un compuesto bicameral |  | vigente |
| [0050](0050-eficacia-legislativa-recalibracion-bandas.md) | `eficacia_legislativa`: recalibración de bandas contra la serie real (truncamiento estructural de la ventana única) |  | superado por [0061](0061-eficacia-legislativa-cohorte-madura.md) |
| [0052](0052-conflictividad-nacional-acled.md) | Conflicto social del ITCP: `conflictividad_nacional` (ACLED país entero) reemplaza a `movilizacion_cepa` |  | vigente |
| [0058](0058-ratio-dnu-ventana-movil-12m.md) | ratio_dnu: ventana móvil de 365 días (reemplaza al acumulado del año calendario) | `ratio_dnu`, `poder_legislativo` | vigente |
| [0059](0059-ratio-dnu-no-recalibrar-anclas.md) | ratio_dnu: se revierte la recalibración de anclas de ADR-0058 | `ratio_dnu` | vigente |
| [0060](0060-generar-informe-recalcula-indices-desde-crudo.md) | generar_informe.py recalcula ITCM/ITCG/ITCP desde los valores crudos, no confía en el caché del colector |  | vigente |
| [0061](0061-eficacia-legislativa-cohorte-madura.md) | eficacia_legislativa: cohorte madura en vez de ventana compartida, anclas contra benchmark histórico externo | `eficacia_legislativa`, `poder_legislativo` | vigente |
| [0062](0062-eficacia-legislativa-fuente-leyes-sancionadas.md) | eficacia_legislativa: numerador desde leyes-sancionadas (la sanción del Senado era invisible) y denominador sin comunicaciones administrativas | `eficacia_legislativa` | superado por [0061](0061-eficacia-legislativa-cohorte-madura.md) |
| [0063](0063-eficacia-legislativa-expedientes-jgm.md) | eficacia_legislativa: los expedientes JGM (Jefatura de Gabinete) son del Ejecutivo — el Presupuesto era invisible | `eficacia_legislativa` | vigente |
| [0064](0064-comisiones-caidas-contexto-oculto.md) | comisiones_caidas sale del ITCP a seguimiento interno (fuente ciega a las sanciones del Senado) | `poder_legislativo` | vigente |
| [0065](0065-iaf-transferencias-deflactor-promedio.md) | iaf_transferencias: deflactor promedio anual (el dic-dic subdeflactaba sumas anuales) | `iaf_transferencias` | superado por [0239](0239-el-deflactor-lo-pondera-el-flujo-no-el-calendario.md) |
| [0066](0066-iaf-transferencias-solo-provincias.md) | iaf_transferencias: el CSV RON incluye la porción del Tesoro Nacional y la ANSES — se filtra a provincias | `iaf_transferencias` | vigente |
| [0069](0069-bloqueo-sostenido-indicador.md) | bloqueo_sostenido: la cara ganada del pulso legislativo entra al ITCP | `bloqueo_sostenido` | vigente |
| [0070](0070-eficacia-mascara-era-validacion.md) | máscara de era para eficacia_legislativa en la reconstrucción del ITCP | `eficacia_legislativa` | vigente |
| [0082](0082-un-solo-camino-al-puntaje.md) | Un solo camino del valor crudo al puntaje |  | vigente |
| [0085](0085-redundancia-en-los-tres-indices.md) | La redundancia interna se mide en los tres índices, y en cambios además de niveles |  | vigente |
| [0088](0088-dimension-sector-privado.md) | El ITCP incorpora una dimensión de sector privado | `sector_privado`, `brecha_obra_publica` | vigente |
| [0089](0089-desafios-en-lugar-de-derrotas.md) | Desafíos legislativos en lugar de derrotas legislativas | `poder_legislativo`, `desafios_legislativos`, `derrotas_legislativas` | vigente |
| [0090](0090-que-pregunta-responde-el-ratio-dnu.md) | Qué pregunta responde el ratio DNU (y por qué no se agrega "éxito por decreto") | `ratio_dnu` | vigente |
| [0091](0091-veto-quorum-contaba-mal-el-fracaso.md) | El indicador de quórum contaba mal el fracaso | `veto_quorum` | vigente |
| [0092](0092-el-informe-declara-su-propio-rezago.md) | El informe declara de cuándo es la foto que muestra |  | vigente |
| [0093](0093-la-dimension-federal-dice-que-no-mide.md) | La dimensión federal declara lo que no mide | `alianzas_territoriales`, `alineamiento_senadores_prov`, `iaf_transferencias` | vigente |
| [0094](0094-lectura-por-partes-del-itcp.md) | El ITCP se puede leer por partes: tensión, capacidad y recursos |  | vigente |
| [0095](0095-la-brecha-cambia-de-signo-segun-el-gobierno.md) | La brecha de obra pública cambia de signo según el gobierno | `brecha_obra_publica` | vigente |
| [0099](0099-el-indice-declara-de-que-fecha-es-cada-dato.md) | El índice declara de qué fecha es cada dato |  | vigente |
| [0117](0117-deriva-en-los-otros-indices.md) | Los otros tres índices: sólo el ITCG tenía deriva |  | vigente |
| [0121](0121-itcg-e-itcp-declaran-el-origen-de-sus-bandas.md) | El ITCG y el ITCP declaran el origen de sus bandas; los tres convergen en ~40% |  | vigente |
| [0126](0126-el-itcp-abre-la-dimension-poder-judicial.md) | El ITCP abre la dimensión del Poder Judicial | `poder_judicial`, `cobertura_judicial` | vigente |
| [0131](0131-protocolo-de-codificacion-para-el-bloque-judicial.md) | SAIJ es automatizable, contar no: el protocolo de codificación |  | vigente |
| [0132](0132-conflictividad-nacional-de-donde-viene-y-sobre-que-actua.md) | Conflictividad nacional: de dónde viene y sobre qué actúa | `conflictividad_nacional`, `conflicto_social` | vigente |
| [0134](0134-paralisis-de-denuncias-la-fuente-sirve-y-el-dato-contradice-la-hipotesis.md) | Parálisis de denuncias: la fuente sirve, y el dato contradice la hipótesis |  | vigente |
| [0135](0135-cautelares-judicializacion-si-bloqueo-no.md) | Cautelares: judicialización sí, bloqueo cautelar no |  | vigente |
| [0136](0136-apoyo-publico-de-camaras-el-problema-es-a-quien-le-hablan.md) | Apoyo público de las cámaras: el problema es a quién le hablan | `sector_privado` | vigente |
| [0137](0137-agenda-comun-el-cociente-se-mueve-por-el-denominador.md) | Agenda común: el cociente se mueve por el denominador | `poder_legislativo` | vigente |
| [0138](0138-exito-corporativo-y-velocidad-el-sumario-no-tiene-los-campos.md) | Éxito corporativo y velocidad: el sumario no tiene los campos |  | vigente |
| [0139](0139-correccion-tres-imposibles-que-no-lo-eran.md) | Corrección: tres "imposibles" que no lo eran | `sector_privado` | vigente |
| [0140](0140-el-dato-existe-y-esta-mejor-modelado-de-lo-que-suponiamos.md) | El dato existe y está mejor modelado de lo que suponíamos |  | vigente |
| [0141](0141-detector-de-novedades-judiciales-de-la-csjn.md) | Detector de novedades judiciales de la CSJN |  | vigente |
| [0144](0144-el-piloto-de-concursos-corrobora-cobertura-judicial.md) | El piloto de concursos corrobora la cobertura judicial | `cobertura_judicial` | vigente |
| [0145](0145-apoyo-empresario-la-fuente-sirve-la-metrica-no.md) | Apoyo empresario: la fuente sirve, la métrica no | `sector_privado`, `apoyo_empresario` | vigente |
| [0146](0146-reglamentacion-irrazonable-si-cuenta.md) | «Reglamentación irrazonable» sí cuenta como veto de constitucionalidad |  | vigente |
| [0147](0147-el-universo-de-un-caso-era-un-artefacto.md) | El universo de un caso era un artefacto de la consulta |  | vigente |
| [0148](0148-apoyo-empresario-con-uia-la-metrica-funciona.md) | Apoyo empresario: con UIA, la métrica funciona | `sector_privado`, `apoyo_empresario` | vigente |
| [0149](0149-detector-de-postura-empresaria.md) | Detector de postura empresaria | `sector_privado`, `apoyo_empresario` | vigente |
| [0150](0150-apoyo-empresario-entra-al-itcp.md) | Apoyo empresario entra al ITCP, y el bug que lo encontró | `sector_privado`, `apoyo_empresario` | vigente |
| [0151](0151-el-corpus-estaba-truncado-y-la-codificacion-se-rehace.md) | El corpus estaba truncado: `apoyo_empresario` se recodifica entero | `sector_privado`, `apoyo_empresario` | vigente |
| [0161](0161-el-contraste-externo-es-un-factor-comun-no-una-variable.md) | El contraste externo es un factor común, no una variable suelta |  | vigente |
| [0166](0166-regla-de-orientacion-para-indicadores-de-control.md) | La orientación de un indicador sale de la pregunta que responde |  | vigente |
| [0168](0168-los-cuatro-indicadores-desbloqueados-entran-al-itcp.md) | Los cuatro indicadores desbloqueados entran al ITCP | `produccion_legislativa`, `judicializacion`, `velocidad_resolucion` | vigente |
| [0170](0170-judicializacion-y-paralisis-pasan-a-fuente-viva.md) | Judicialización y parálisis de denuncias pasan a fuente viva | `judicializacion`, `paralisis_denuncias` | vigente |
| [0171](0171-la-lectura-por-partes-no-ordena-empates.md) | La lectura por partes no ordena empates |  | vigente |
| [0172](0172-la-serie-termina-donde-esta-la-card.md) | La serie termina donde está la card |  | vigente |
| [0183](0183-rediseno-del-cinturon-politico.md) | Rediseño del cinturón político según el documento de agosto: registrado, no aplicado |  | propuesto |
| [0230](0230-nadie-publica-si-un-decreto-sigue-rigiendo.md) | Nadie publica si un decreto sigue rigiendo |  | rechazado |
| [0232](0232-la-intensidad-laboral-complementa-la-calle.md) | La intensidad laboral complementa la calle | `conflictividad_nacional`, `jornadas_individuales_no_trabajadas_12m` | vigente |
| [0239](0239-el-deflactor-lo-pondera-el-flujo-no-el-calendario.md) | El deflactor lo pondera el flujo, no el calendario | `iaf_transferencias` | vigente |
| [0240](0240-el-numerador-viaja-con-su-fecha.md) | El numerador viaja con su fecha | `cobertura_judicial` | vigente |
| [0241](0241-un-dnu-es-un-tipo-juridico-no-una-frase.md) | Un DNU es un tipo jurídico, no una frase | `ratio_dnu` | vigente |
| [0246](0246-el-saldo-empresario-se-calculaba-sobre-un-corpus-abierto.md) | El saldo empresario se calculaba sobre un corpus abierto | `apoyo_empresario` | superado por [0310](0310-apoyo-empresario-vuelve-con-el-corpus-cerrado.md) |
| [0255](0255-el-corpus-de-saij-no-identifica-al-ejecutivo.md) | El corpus de SAIJ no identifica al Ejecutivo | `judicializacion` | vigente |
| [0263](0263-la-ficha-describe-el-metodo-que-corre.md) | La ficha describe el método que corre | `ratio_dnu`, `iaf_transferencias`, `subocupacion_demandante` | vigente |
| [0265](0265-una-dimension-no-promete-vias-que-ya-no-puntuan.md) | Una dimensión no promete vías que ya no puntúan | `apoyo_empresario`, `judicializacion`, `sentimiento_digital` | vigente |
| [0268](0268-el-slug-no-define-una-sesion.md) | El slug no define una sesión | `paralisis_denuncias` | vigente |
| [0276](0276-sin-desafios-no-hay-tasa-de-bloqueo.md) | Sin desafíos no hay tasa de bloqueo | `bloqueo_sostenido`, `desafios_legislativos` | vigente |
| [0281](0281-tasa-de-resolucion-no-es-duracion-judicial.md) | Tasa de resolución no es duración judicial | `velocidad_resolucion` | vigente |
| [0284](0284-cohesion-publica-fechas-y-cache-por-camara.md) | Cohesión publica fechas y caché por cámara | `cohesion_bloque`, `alineamiento_senadores_prov` | vigente |
| [0295](0295-jornadas-exige-doce-meses-calendario.md) | Jornadas exige doce meses calendario | `jornadas_individuales_no_trabajadas_12m` | vigente |
| [0297](0297-cobertura-excluye-corte-y-renovaciones.md) | Cobertura excluye Corte Suprema y renovaciones | `cobertura_judicial` | vigente |
| [0298](0298-cobertura-concilia-movimientos-netos-y-bajas.md) | Cobertura concilia movimientos netos y bajas | `cobertura_judicial` | vigente |
| [0302](0302-expectativas-construccion-fecha-y-calendario.md) | Expectativas de construcción: horizonte y calendario | `brecha_obra_publica` | vigente |
| [0303](0303-acled-semana-inicia-el-sabado.md) | La semana ACLED empieza el sábado | `conflictividad_nacional`, `protestas_caba` | vigente |
| [0304](0304-adhesion-rigi-completa-catalogo-con-leyes.md) | La ley publicada completa el catálogo de adhesiones | `adhesion_reformas_provincial` | vigente |
| [0306](0306-produccion-legislativa-meses-completos.md) | Producción legislativa: doce meses completos y leyes distintas | `produccion_legislativa` | vigente |
| [0307](0307-ratio-dnu-ventana-inclusiva.md) | Ratio DNU: 365 fechas incluidas | `ratio_dnu` | vigente |
| [0308](0308-sesiones-y-sanciones-fuera-del-catalogo.md) | Sesiones y sanciones fuera del catálogo | `veto_quorum`, `produccion_legislativa` | vigente |
| [0310](0310-apoyo-empresario-vuelve-con-el-corpus-cerrado.md) | El saldo empresario vuelve al ITCP con el corpus cerrado | `apoyo_empresario` | vigente |
| [0312](0312-votometro-traduce-el-semaforo-de-luis.md) | El votómetro traduce el semáforo que pidió Luis, no ya los márgenes simétricos | `votometro_ventaja_lla` | vigente |
| [0313](0313-quorum-sin-convocante-en-la-fuente.md) | El quórum caído no se puede filtrar por quién convocó: la fuente no lo dice | `veto_quorum` | rechazado |
| [0330](0330-bloqueo-sostenido-sale-del-indice-y-del-tablero.md) | bloqueo_sostenido sale del índice y del tablero: enmudecer en el extremo no es una card | `bloqueo_sostenido`, `desafios_legislativos` | vigente |
| [0332](0332-una-camara-que-calla-no-dispara-nada.md) | Una cámara que calla no dispara nada, y el saldo sigue saliendo | `apoyo_empresario` | vigente |
| [0334](0334-aea-sale-del-perimetro-y-el-rotulo-dice-uia.md) | AEA sale del perímetro y el rótulo dice lo que mide | `apoyo_empresario` | vigente |
| [0335](0335-el-saldo-empresario-necesita-tres-comunicados.md) | El saldo empresario necesita al menos tres comunicados | `apoyo_empresario` | vigente |
| [0344](0344-el-votometro-sale-del-monitor.md) | El Votómetro sale del Monitor | `votometro_ventaja_lla` | vigente |
| [0353](0353-armonia-federal-a-doce-meses-moviles.md) | La armonía federal se mide a doce meses móviles | `iaf_transferencias` | vigente |
| [0358](0358-quorum-caido-de-la-oposicion-no-cuenta.md) | Una sesión caída que pidió la oposición no cuenta como Congreso trabado | `veto_quorum` | vigente |
| [0372](0372-la-brecha-de-obra-publica-sale-del-indice-politico.md) | La brecha de obra pública sale del índice político | `brecha_obra_publica`, `apoyo_empresario` | vigente |
| [0374](0374-la-tasa-de-la-corte-y-las-comisiones-del-consejo-salen-del-indice-politico.md) | La tasa de la Corte y las comisiones del Consejo salen del índice político | `velocidad_resolucion`, `paralisis_denuncias`, `cobertura_judicial` | vigente |
| [0376](0376-votos-sobre-bancas-entra-a-cohesion.md) | Los votos ajenos al aprobar leyes entran a la cohesión interna | `votos_sobre_bancas`, `cohesion_bloque` | vigente |
| [0377](0377-vetos-insistidos-y-decretos-derogados-reemplazan-quorum-y-desafios.md) | Vetos insistidos y decretos derogados reemplazan a quórum y desafíos | `insistencias_vetos`, `rechazos_decretos`, `veto_quorum` | vigente |
| [0378](0378-transferencias-no-automaticas-reemplazan-a-las-automaticas.md) | Las transferencias no automáticas reemplazan a las automáticas | `transferencias_no_automaticas`, `iaf_transferencias` | vigente |
| [0380](0380-mas-camaras-en-la-postura-empresaria.md) | Más cámaras en la postura empresaria: entra el comercio | `apoyo_comercio`, `apoyo_empresario` | vigente |
| [0384](0384-el-campo-entra-a-la-postura-empresaria.md) | El campo entra a la postura empresaria | `apoyo_campo` | vigente |
| [0388](0388-jornadas-no-trabajadas-con-escala-que-se-mueve.md) | Jornadas no trabajadas con una escala que se mueve | `jornadas_individuales_no_trabajadas_12m` | vigente |
| [0390](0390-conflictividad-con-cortes-de-la-historia-previa.md) | Conflictividad con cortes de la historia previa | `conflictividad_nacional` | vigente |
| [0391](0391-la-construccion-y-las-autopartistas-entran-a-la-postura-empresaria.md) | La construcción y las autopartistas entran a la postura empresaria | `apoyo_empresario`, `apoyo_construccion`, `apoyo_comercio` | vigente |
| [0397](0397-las-transferencias-no-automaticas-se-miden-contra-2023.md) | Las transferencias no automáticas se miden contra 2023 | `transferencias_no_automaticas` | vigente |
| [0398](0398-la-produccion-legislativa-no-cuenta-leyes-vetadas.md) | La producción legislativa no cuenta las leyes vetadas | `produccion_legislativa` | vigente |
| [0399](0399-el-rezago-suma-la-demora-de-publicacion.md) | El rezago suma la demora de publicación | `jornadas_individuales_no_trabajadas_12m`, `produccion_legislativa`, `conflictividad_nacional` | vigente |
| [0400](0400-el-bloque-del-senador-es-el-del-dia-de-la-votacion.md) | El bloque del senador es el del día de la votación | `cohesion_bloque`, `alineamiento_senadores_prov`, `votos_sobre_bancas` | vigente |
| [0401](0401-la-cohesion-mide-las-votaciones-divididas-contra-la-historia.md) | La cohesión mide las votaciones divididas, contra la historia | `cohesion_bloque` | vigente |
| [0402](0402-el-alineamiento-de-senadores-se-compara-con-la-historia.md) | El alineamiento de senadores se compara con la historia | `alineamiento_senadores_prov` | vigente |
| [0410](0410-el-tipo-del-decreto-sale-del-original-y-la-insistencia-de-la-segunda-camara.md) | El tipo del decreto sale del original, y la insistencia se fecha en la segunda cámara | `ratio_dnu`, `insistencias_vetos`, `rechazos_decretos` | vigente |
| [0415](0415-ratio-dnu-sin-tratados-y-con-todos-los-dnu.md) | Decretos de necesidad y urgencia por ley: sin tratados, con todos los decretos y bandas recalibradas | `ratio_dnu` | vigente |
| [0420](0420-sector-privado-pasa-a-llamarse-sector-empresarial.md) | La dimensión «Sector privado» pasa a llamarse «Sector empresarial» |  | vigente |
| [0422](0422-el-poder-judicial-se-disuelve-en-poder-legislativo.md) | El Poder judicial se disuelve en poder legislativo | `cobertura_judicial`, `produccion_legislativa`, `ratio_dnu` | vigente |
| [0423](0423-votos-ajenos-pasa-a-diputados-a-favor-por-mes.md) | Votos ajenos pasa a diputados a favor, por mes | `votos_sobre_bancas` | vigente |
| [0426](0426-decretos-por-ley-y-transferencias-no-automaticas-salen-del-indice.md) | Decretos por ley y transferencias no automáticas salen del índice | `ratio_dnu`, `transferencias_no_automaticas` | vigente |
| [0429](0429-el-peso-de-decretos-por-ley-pasa-a-eficacia-legislativa.md) | El peso de decretos por ley pasa entero a eficacia legislativa | `ratio_dnu`, `eficacia_legislativa` | vigente |
| [0431](0431-diputados-sin-portal-de-datos-ventana-de-45-dias.md) | Sin el portal de datos de Diputados, eficacia y votos sobre bancas toleran 45 días | `eficacia_legislativa`, `votos_sobre_bancas` | vigente |
| [0432](0432-eficacia-y-votos-sobre-bancas-se-leen-del-buscador-de-diputados.md) | Si el portal de datos de Diputados no responde, eficacia y votos sobre bancas se leen del buscador de proyectos | `eficacia_legislativa`, `votos_sobre_bancas` | vigente |
| [0433](0433-movilizacion-cepa-pasa-a-promedio-mensual-de-casos.md) | Movilización (CEPA) pasa a medir el promedio mensual de casos | `movilizacion_cepa` | vigente |
| [0434](0434-actas-de-diputados-desde-argentinadatos-si-la-camara-no-las-da.md) | Si la Cámara no da un acta de Diputados, se lee de ArgentinaDatos | `desafios_legislativos`, `bloqueo_sostenido`, `votos_sobre_bancas` | vigente |
| [0435](0435-produccion-legislativa-desde-la-base-abierta-de-infoleg.md) | Si el catálogo de Diputados no responde, la producción legislativa sale de la base abierta de InfoLeg | `produccion_legislativa` | vigente |
| [0436](0436-comisiones-caidas-desde-el-buscador-con-cache-incremental.md) | Comisiones caídas sale del buscador de Diputados, con una caché incremental | `comisiones_caidas` | vigente |
| [0452](0452-las-fechas-de-la-cac-son-las-de-cada-nota.md) | Las fechas de los comunicados de la CAC son las de cada nota | `apoyo_comercio` | vigente |
| [0453](0453-la-sra-se-lee-con-un-lector-externo-si-el-sitio-rechaza.md) | La SRA se lee con un lector externo si su sitio rechaza al colector | `apoyo_campo` | vigente |

### Gestión (ITCG)

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0006](0006-brecha-cambiaria-ccl-mayorista.md) | La brecha cambiaria (cepo_mulc) se mide CCL/mayorista, no CCL/oficial-minorista | `cepo_mulc` | vigente |
| [0011](0011-rigi-plataforma-oficial.md) | El RIGI se mide desde la plataforma oficial (inversión aprobada/pipeline), no por conteo de normas |  | vigente |
| [0013](0013-itcg-parametrica-gestion.md) | ITCG: el cinturón de gestión se puntúa con la paramétrica de 5 dimensiones (doc 260702) |  | superado por [0021](0021-interpolacion-y-apertura-sin-brecha.md) |
| [0014](0014-piquetes-poller-gtfs-rt.md) | Piquetes: poller GTFS-RT acumulativo (el registro de cortes del GCBA está muerto) |  | vigente |
| [0015](0015-tdps-presupuesto-abierto.md) | TDPS: la asistencia directa se verifica contra la ejecución presupuestaria (API Presupuesto Abierto) |  | vigente |
| [0016](0016-concesiones-contratar-salud-sss.md) | Concesiones vía CONTRAT.AR + opción en salud vía padrones SSS (últimos manuales automatizados) |  | vigente |
| [0017](0017-protestas-acled.md) | Protestas en CABA vía ACLED (contexto): la protesta no bajó, los cortes sí |  | superado por [0051](0051-gestion-contexto-oculto.md) |
| [0019](0019-revision-metodologica-parametricas.md) | Revisión metodológica de las tres paramétricas (ITCM · ITCG · ITVC) |  | parcial |
| [0021](0021-interpolacion-y-apertura-sin-brecha.md) | Puntaje interpolado en ITCM/ITCG y apertura comercial sin brecha | `apertura_comercial` | vigente |
| [0023](0023-litigiosidad-al-itcg.md) | Litigiosidad SRT al ITCG; protestas y alertas siguen de contexto |  | vigente |
| [0025](0025-protocolo-diagnostico-politico.md) | Protocolo antipiquetes automatizado con Diagnóstico Político (y corrección 55 → 74,2) | `protocolo_antipiquetes` | vigente |
| [0026](0026-irpc-mensual-gdelt.md) | Mensualización del IRPC: forma GDELT calibrada a anclajes DP |  | rechazado |
| [0031](0031-validacion-cruzada-tercer-pilar.md) | Tercer pilar de robustez: validación cruzada (matriz discriminante) |  | vigente |
| [0051](0051-gestion-contexto-oculto.md) | Gestión: las cards de contexto salen del tablero (regla pareja en los 5 cinturones) |  | vigente |
| [0068](0068-fal-regimen-ley-27802.md) | fal_modernizacion_laboral: la consulta al BO contaba el régimen de la construcción — se re-apunta al FAL de la Ley 27.802 | `fal_modernizacion_laboral` | vigente |
| [0086](0086-serie-y-banda-tienen-que-medir-lo-mismo.md) | La serie de un indicador tiene que medir lo mismo que puntúa su banda | `rigi_inversiones`, `validacion_externa` | vigente |
| [0087](0087-preadjudicado-no-es-adjudicado.md) | "Preadjudicado" contiene "Adjudicado" | `concesiones_infraestructura` | vigente |
| [0096](0096-desregulacion-cuenta-normas-no-menciones.md) | Desregulación: contar normas derogadas, no menciones de una palabra | `desregulacion_normativa` | vigente |
| [0097](0097-que-universo-mide-la-dotacion-del-estado.md) | Qué universo mide la dotación del Estado | `reduccion_estado` | vigente |
| [0098](0098-fal-en-tres-etapas.md) | El FAL se mide en tres etapas: construcción, vigencia y adopción | `fal_modernizacion_laboral` | vigente |
| [0100](0100-promesa-cumplida-no-es-contexto.md) | Una promesa cumplida no es un indicador de contexto | `asistencia_directa`, `social_orden`, `cumplido` | vigente |
| [0101](0101-privatizaciones-publica-la-norma-de-cada-etapa.md) | Privatizaciones publica la norma que respalda cada etapa | `privatizaciones` | vigente |
| [0102](0102-rigi-denominador-movil.md) | El RIGI avisa cuando su porcentaje baja por el denominador | `rigi_inversiones` | superado por [0419](0419-el-rigi-se-mide-contra-la-promesa-de-100000-millones.md) |
| [0125](0125-la-desregulacion-pasa-a-la-fuente-oficial.md) | La desregulación pasa a medirse con la fuente oficial | `desregulacion_normativa` | vigente |
| [0128](0128-fuerzas-en-la-dotacion-y-peso-del-fal.md) | Las fuerzas están en la dotación, y el FAL baja a la mitad de su dimensión | `reduccion_estado`, `reforma_laboral` | vigente |
| [0129](0129-detector-de-novedades-de-privatizaciones.md) | Privatizaciones: se automatiza la detección, no la clasificación | `privatizaciones` | vigente |
| [0142](0142-el-fal-mide-sus-dos-actos-fundamentales.md) | El FAL mide sus dos actos fundamentales | `fal_modernizacion_laboral` | superado por [0228](0228-el-fal-puntua-lo-que-rige-no-lo-que-se-dicto.md) |
| [0143](0143-la-desregulacion-se-mide-en-articulos.md) | La desregulación se mide en artículos, no en normas | `desregulacion_normativa` | vigente |
| [0164](0164-familia-del-itcg-la-respuesta-del-capital-privado.md) | Familia del ITCG: la respuesta del capital privado |  | vigente |
| [0185](0185-reestructuracion-organismos-habla-solo-de-disolucion-o-cierre.md) | `reestructuracion_organismos` habla solo de disolución o cierre | `reestructuracion_organismos` | vigente |
| [0186](0186-masa-salarial-sale-del-itcg.md) | `masa_salarial` sale del cálculo del ITCG | `masa_salarial`, `reforma_estado` | vigente |
| [0187](0187-gasto-funcionamiento-no-migra-a-sidif.md) | `gasto_funcionamiento` no migra a SIDIF: el universo no reconcilia con el IMIG | `gasto_funcionamiento` | rechazado |
| [0188](0188-reestructuracion-organismos-numerador-caso-por-caso.md) | `reestructuracion_organismos`: el numerador cuenta solo cierres vigentes de organismos públicos, caso por caso | `reestructuracion_organismos` | vigente |
| [0189](0189-si-no-puntua-no-se-muestra.md) | Si no puntúa no se muestra, y una promesa cumplida sí puntúa | `asistencia_directa`, `masa_salarial`, `social_orden` | vigente |
| [0221](0221-un-cable-trampa-mira-la-banda-no-el-puntaje.md) | Un cable trampa mira la banda, no el puntaje | `litigiosidad_laboral` | vigente |
| [0226](0226-el-itcg-se-queda-sin-validacion-externa-y-lo-declara.md) | El ITCG se queda sin validación externa única, y lo declara |  | superado por [0336](0336-el-itcg-no-tiene-validacion-externa-por-definicion.md) |
| [0228](0228-el-fal-puntua-lo-que-rige-no-lo-que-se-dicto.md) | El FAL puntúa lo que rige, no lo que se dictó | `fal_modernizacion_laboral` | vigente |
| [0229](0229-la-desregulacion-cuenta-actos-no-efectos.md) | La desregulación cuenta actos, no efectos, y la ficha lo dice | `desregulacion_normativa` | vigente |
| [0244](0244-el-acto-juridico-manda-sobre-el-estado-del-portal.md) | El acto jurídico manda sobre el estado del portal | `concesiones_infraestructura` | vigente |
| [0247](0247-un-porcentaje-entre-normas-y-una-meta-documental.md) | Un porcentaje entre normas y una meta documental | `reestructuracion_organismos` | vigente |
| [0269](0269-la-semilla-a-mano-no-le-gana-al-ultimo-valor-bueno.md) | La semilla escrita a mano no le gana al último valor bueno | `concesiones_infraestructura`, `desregulacion_normativa`, `fal_modernizacion_laboral` | vigente |
| [0277](0277-novedades-verifican-empresa-y-reintentan-textos-vacios.md) | El detector verifica la empresa y reintenta lecturas vacías | `privatizaciones` | vigente |
| [0278](0278-salud-descubre-los-padrones-referenciados.md) | Salud descubre los padrones referenciados por el portal | `libertad_opcion_salud` | vigente |
| [0280](0280-la-brecha-conserva-la-fecha-de-cotizacion.md) | La brecha conserva la fecha de cotización | `cepo_mulc` | vigente |
| [0282](0282-apertura-usa-el-ica-original-y-explicita-estadistica.md) | Apertura usa el ICA original y explicita estadística | `apertura_comercial` | vigente |
| [0285](0285-litigiosidad-exige-ventanas-de-calendario.md) | Litigiosidad exige ventanas de calendario | `litigiosidad_laboral` | vigente |
| [0292](0292-desregulacion-incorpora-revisiones-mensuales.md) | Desregulación incorpora las revisiones mensuales | `desregulacion_normativa` | vigente |
| [0294](0294-cortes-explicita-base-estimada-y-fuente-no-verificable.md) | Cortes explicita base estimada y fuente no verificable | `protocolo_antipiquetes` | vigente |
| [0296](0296-tdps-distingue-devengado-de-pago.md) | TDPS distingue devengado de pago | `asistencia_directa` | vigente |
| [0305](0305-fal-separa-consulta-y-revision-curada.md) | Consultar CNV no actualiza la revisión judicial | `fal_modernizacion_laboral` | vigente |
| [0336](0336-el-itcg-no-tiene-validacion-externa-por-definicion.md) | El ITCG no tiene validación externa, por definición |  | vigente |
| [0361](0361-respuesta-a-la-auditoria-del-cinturon-de-gestion.md) | Respuesta a la auditoría del cinturón de Gestión (septiembre de 2026) | `cepo_mulc`, `desregulacion_normativa`, `reduccion_estado` | vigente |
| [0362](0362-planes-sin-intermediarios-mide-el-cese-de-las-unidades-de-gestion.md) | «Planes sin intermediarios» mide el cese de las unidades de gestión | `asistencia_directa` | vigente |
| [0363](0363-desregulacion-suma-la-clasificacion-por-sector-del-ministerio.md) | Desregulación suma la clasificación por sector del Ministerio | `desregulacion_normativa` | vigente |
| [0364](0364-la-dotacion-del-estado-se-mide-contra-la-meta-de-2026.md) | La dotación del Estado se mide contra la meta de 2026 | `reduccion_estado` | vigente |
| [0365](0365-los-juicios-de-la-justicia-del-trabajo-entran-a-la-reforma-laboral.md) | Los juicios de la Justicia del Trabajo entran a la reforma laboral | `juicios_trabajo_capital`, `litigiosidad_laboral` | vigente |
| [0369](0369-los-juicios-por-riesgos-del-trabajo-salen-de-la-reforma-laboral.md) | Los juicios por riesgos del trabajo salen de la reforma laboral | `litigiosidad_laboral`, `juicios_trabajo_capital` | superado por [0379](0379-vuelven-los-juicios-por-riesgos-del-trabajo.md) |
| [0370](0370-el-fal-cuenta-cinco-hitos-de-construccion.md) | El FAL cuenta cinco hitos de construcción | `fal_modernizacion_laboral` | vigente |
| [0371](0371-la-libre-eleccion-en-salud-se-mide-por-hitos.md) | La libre elección en salud se mide por hitos | `libertad_opcion_salud` | vigente |
| [0379](0379-vuelven-los-juicios-por-riesgos-del-trabajo.md) | Vuelven los juicios por riesgos del trabajo | `litigiosidad_laboral`, `juicios_trabajo_capital` | vigente |
| [0385](0385-la-siniestralidad-reemplaza-a-los-juicios-del-sistema-de-riesgos.md) | La siniestralidad reemplaza a los juicios del sistema de riesgos | `siniestralidad_laboral`, `litigiosidad_laboral` | vigente |
| [0395](0395-los-piquetes-usan-el-ultimo-ano-cerrado.md) | Los piquetes usan el último año cerrado | `protocolo_antipiquetes` | vigente |
| [0405](0405-los-piquetes-se-miden-en-todo-el-pais.md) | Los piquetes se miden en todo el país | `protocolo_antipiquetes` | superado por [0408](0408-los-piquetes-vuelven-a-la-ciudad.md) |
| [0406](0406-el-rigi-usa-la-escala-de-las-concesiones.md) | El RIGI usa la escala de las concesiones | `rigi_inversiones` | vigente |
| [0407](0407-corredores-viales-sale-de-la-cartera-de-privatizaciones.md) | Corredores Viales sale de la cartera de privatizaciones | `privatizaciones`, `concesiones_infraestructura` | vigente |
| [0408](0408-los-piquetes-vuelven-a-la-ciudad.md) | Los piquetes vuelven a la Ciudad de Buenos Aires | `protocolo_antipiquetes` | vigente |
| [0414](0414-el-gasto-de-funcionamiento-se-compara-con-todo-2023.md) | El gasto de funcionamiento se compara con todo 2023 | `gasto_funcionamiento` | vigente |
| [0419](0419-el-rigi-se-mide-contra-la-promesa-de-100000-millones.md) | El RIGI se mide contra la promesa de US$ 100.000 millones | `rigi_inversiones` | vigente |
| [0449](0449-concesiones-con-el-plan-entero-adjudicado-no-envejece.md) | Concesiones: con el plan entero adjudicado, la card no envejece | `concesiones_infraestructura` | vigente |

### Vida cotidiana (ITVC)

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0018](0018-itvc-parametrica-vida-cotidiana.md) | ITVC-B100: paramétrica base 100 del cinturón de Vida Cotidiana |  | vigente |
| [0024](0024-motos-movil-12m-estacionalidad.md) | Motos por acumulado móvil de 12 meses (auditoría de estacionalidad) |  | vigente |
| [0032](0032-inseguridad-ivi-mensual.md) | Inseguridad: del SNIC anual al IVI mensual (LICIP-UTDT) | `inseguridad` | vigente |
| [0033](0033-itvc-doble-conteo-y-winsorizacion.md) | ITVC: doble conteo salario/comida eliminado y winsorización asimétrica | `ipc_alimentos` | vigente |
| [0034](0034-sentimiento-digital-puntuable.md) | Sentimiento digital: de contexto a componente del ITVC | `sentimiento_digital` | vigente |
| [0067](0067-mora-familias-indicador-propio.md) | la mora de las familias sale del compuesto de endeudamiento y puntúa como indicador propio del ITVC | `endeudamiento_familiar`, `mora_familias` | vigente |
| [0107](0107-vintages-del-itvc.md) | El cinturón de vida cotidiana declara de cuándo es cada dato |  | vigente |
| [0108](0108-redundancia-interna-del-itvc.md) | La redundancia interna se mide también en el ITVC |  | vigente |
| [0109](0109-saturacion-de-la-escala-de-tension.md) | Saturación de la escala de tensión: verificada, no requiere cambio |  | vigente |
| [0110](0110-percepcion-seguridad-y-consumo.md) | La dimensión se llama por lo que tiene adentro | `confianza` | vigente |
| [0111](0111-alquiler-real-entra-al-itvc.md) | El costo del alquiler entra al cinturón; pobreza y expectativas no | `precios`, `alquiler_real`, `itvc_alquiler` | vigente |
| [0112](0112-el-cinturon-mira-hacia-adelante.md) | El cinturón incorpora su primera medida prospectiva | `empleo`, `indice_lider`, `itvc_lider` | superado por [0154](0154-endeudamiento-e-indice-lider-salen-del-itvc.md) |
| [0113](0113-nowcast-de-pobreza.md) | La pobreza se publica, con la única fuente mensual que existe | `pobreza_nowcast`, `utdt_nowcast_pobreza` | vigente |
| [0114](0114-pobreza-oficial-acompana-al-nowcast.md) | La pobreza oficial acompaña al nowcast en el mismo gráfico | `pobreza_nowcast`, `pobreza_indec` | vigente |
| [0115](0115-reorganizacion-de-la-dimension-de-percepcion.md) | La dimensión de percepción se parte en tres | `ingresos`, `percepcion`, `seguridad` | vigente |
| [0116](0116-la-robustez-del-itvc-estaba-vieja.md) | La sección de robustez del ITVC estaba vieja, y ahora avisa |  | vigente |
| [0118](0118-el-indice-y-la-tension-son-dos-escalas.md) | El índice y la tensión son dos escalas, y ahora se dice dónde |  | vigente |
| [0119](0119-pendientes-de-baja-prioridad-vida.md) | Los tres pendientes de baja prioridad del cinturón de vida | `consumo_carne` | vigente |
| [0123](0123-el-itvc-entra-al-registro-de-circularidad.md) | El ITVC entra al registro de circularidad (0%, y por qué) |  | vigente |
| [0130](0130-la-dimension-empleo-pasa-a-medir-empleo.md) | La dimensión de empleo pasa a medir empleo | `empleo_registrado`, `empleo` | vigente |
| [0153](0153-pobreza-entra-al-itvc-y-no-hay-cards-de-contexto.md) | La pobreza entra al ITVC, y la categoría «card de contexto» queda cerrada |  | vigente |
| [0154](0154-endeudamiento-e-indice-lider-salen-del-itvc.md) | Endeudamiento e Índice Líder salen del ITVC; el líder pasa a validar el ITCM |  | vigente |
| [0155](0155-el-ancla-del-itvc-pasa-a-ser-el-consumo-medido.md) | El ancla de validación del ITVC pasa a ser el consumo medido |  | vigente |
| [0160](0160-la-dispersion-del-itvc-se-publica-junto-al-neto.md) | La dispersión del ITVC se publica junto al neto |  | vigente |
| [0163](0163-el-itvc-se-contrasta-contra-volumenes-fisicos-del-hogar.md) | El ITVC se contrasta contra volúmenes físicos consumidos por los hogares |  | vigente |
| [0206](0206-los-dos-artefactos-publicados-dicen-lo-mismo.md) | Los dos artefactos publicados dicen lo mismo |  | vigente |
| [0208](0208-el-itvc-vive-en-su-modulo-y-el-intermedio-nace-bien.md) | El ITVC vive en su módulo, y el intermedio nace bien |  | vigente |
| [0214](0214-la-informalidad-es-una-condicion-del-empleo.md) | La informalidad es una condición del empleo, no del ingreso | `informalidad` | vigente |
| [0215](0215-la-carne-se-mide-con-dos-fuentes-y-se-declara.md) | La carne se mide con dos fuentes, y eso se declara | `consumo_carne`, `consumo_carnes_total` | superado por [0217](0217-puntua-el-acceso-total-a-proteina-no-la-vacuna.md) |
| [0216](0216-o-integra-el-indice-o-no-es-card.md) | O integra el índice, o no es card | `consumo_carnes_total`, `consumo_carne` | vigente |
| [0217](0217-puntua-el-acceso-total-a-proteina-no-la-vacuna.md) | Puntúa el acceso total a proteína, no la carne vacuna | `consumo_carnes_total`, `consumo_carne` | vigente |
| [0218](0218-el-cierre-de-pymes-se-mide-con-la-srt.md) | El cierre de PyMEs se mide con la SRT, no con la producción industrial | `mortalidad_pymes` | vigente |
| [0219](0219-la-contracara-del-cierre-el-trabajo-independiente.md) | La contracara del cierre: el trabajo independiente | `trabajo_independiente` | vigente |
| [0222](0222-la-canasta-de-busquedas-pesa-por-termino-no-por-volumen.md) | La canasta de búsquedas pesa por término, no por volumen | `sentimiento_digital` | vigente |
| [0223](0223-el-espejo-de-las-motos-el-patentamiento-de-autos.md) | El espejo de las motos: el patentamiento de autos | `patentamiento_autos`, `patentamiento_motos` | vigente |
| [0224](0224-puntua-la-motorizacion-total-no-cada-vehiculo.md) | Puntúa la motorización total, no cada vehículo por su lado | `motorizacion_total`, `patentamiento_autos`, `patentamiento_motos` | vigente |
| [0225](0225-el-supermercado-deja-de-validar-el-indice-y-pasa-a-integrarlo.md) | El supermercado deja de validar el índice y pasa a integrarlo | `consumo_supermercados` | vigente |
| [0231](0231-la-carga-de-deuda-anticipa-la-mora.md) | La carga de deuda anticipa la mora | `mora_familias`, `carga_servicio_deuda_hogares` | vigente |
| [0235](0235-regulados-frente-al-salario-no-es-peso-de-tarifas.md) | La canasta de servicios puntúa contra asequibilidad, no contra 2023 | `peso_tarifas` | vigente |
| [0242](0242-el-icc-que-se-publica-es-el-nacional.md) | El ICC que se publica es el nacional | `icc_utdt` | vigente |
| [0243](0243-la-base-del-indice-la-declara-la-fuente.md) | La base del índice la declara la fuente | `consumo_supermercados` | vigente |
| [0248](0248-el-volumen-de-busquedas-no-tiene-valencia.md) | El volumen de búsquedas no tiene valencia | `sentimiento_digital` | vigente |
| [0249](0249-la-subocupacion-demandante-se-llama-por-su-nombre.md) | La subocupación demandante se llama por su nombre | `subocupacion_demandante` | vigente |
| [0250](0250-el-universo-restringido-se-enumera.md) | El universo restringido se enumera | `trabajo_independiente` | vigente |
| [0256](0256-la-serie-sale-del-indec-no-de-su-espejo.md) | La serie sale del INDEC, no de su espejo | `consumo_supermercados` | vigente |
| [0267](0267-una-fuente-caida-degrada-no-desaparece.md) | Una fuente caída degrada el indicador, no lo hace desaparecer | `consumo_carnes_total` | vigente |
| [0271](0271-patentamientos-no-identifican-trayectorias-de-hogares.md) | Los patentamientos no identifican trayectorias de hogares | `motorizacion_total` | vigente |
| [0272](0272-el-anexo-bancario-con-http-200-puede-estar-viejo.md) | Un anexo bancario con HTTP 200 puede estar viejo | `mora_familias` | vigente |
| [0273](0273-victimizacion-descubre-el-portal-vigente-y-enlaces-relativos.md) | Victimización descubre el portal vigente y enlaces relativos | `inseguridad` | vigente |
| [0279](0279-las-series-laborales-no-identifican-transiciones.md) | Las series laborales no identifican transiciones | `trabajo_independiente`, `mortalidad_pymes` | vigente |
| [0291](0291-alquiler-usa-la-planilla-original.md) | Alquiler usa la planilla original | `alquiler_real` | vigente |
| [0314](0314-el-icc-sale-del-itcis-y-pasa-a-ancla-externa.md) | El ICC sale del ITCIS y pasa a ancla de validación externa | `icc_utdt`, `sentimiento_digital` | vigente |
| [0322](0322-la-vacuna-vuelve-a-puntuar-junto-al-resto-de-las-carnes.md) | La vacuna vuelve a puntuar, junto al resto de las carnes | `consumo_carne_vacuna`, `consumo_carnes_otras`, `consumo_carnes_total` | superado por [0339](0339-puntua-el-total-de-carnes-y-la-vacuna-aparte.md) |
| [0323](0323-ratio-motos-autos-como-control-de-la-motorizacion.md) | El ratio motos/autos entra como control dentro de la card, no como indicador | `motorizacion_total` | superado por [0328](0328-ratio-motos-autos-puntua-como-indicador-propio.md) |
| [0324](0324-el-snic-conserva-homicidios-por-nombre-no-por-ranking.md) | El SNIC conserva homicidios por nombre, no por ranking de volumen | `inseguridad_snic` | superado por [0327](0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) |
| [0325](0325-correcciones-a-la-tanda-carne-motos-snic.md) | Correcciones a la tanda carne/motos/SNIC (ADR-0322/0323/0324) | `consumo_carne_vacuna`, `consumo_carnes_otras`, `inseguridad` | superado por [0327](0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) |
| [0327](0327-homicidios-y-robos-del-snic-puntuan-en-seguridad.md) | Homicidios y robos del SNIC entran a puntuar en la dimensión de seguridad | `inseguridad`, `tasa_homicidios`, `tasa_robos` | vigente |
| [0328](0328-ratio-motos-autos-puntua-como-indicador-propio.md) | El ratio motos/autos entra a puntuar como indicador propio | `ratio_motos_autos` | vigente |
| [0339](0339-puntua-el-total-de-carnes-y-la-vacuna-aparte.md) | Puntúan el total de las tres carnes y, aparte, la vacuna | `consumo_carnes_total`, `consumo_carne_vacuna`, `consumo_carnes_otras` | vigente |
| [0345](0345-la-confianza-en-el-gobierno-entra-al-indice-de-impacto-social.md) | La confianza en el Gobierno entra al índice de impacto social | `icg_utdt` | vigente |
| [0373](0373-ingresos-y-consumo-se-parten-en-dos-dimensiones.md) | Ingresos y consumo se parten en dos dimensiones | `brecha_salario_cbt`, `pobreza_nowcast`, `consumo_supermercados` | vigente |
| [0383](0383-la-prospectiva-de-empleo-pasa-a-empleo.md) | La prospectiva de empleo pasa a «Empleo» | `ocupacion_eph`, `informalidad`, `empleo_registrado` | vigente |
| [0386](0386-el-alquiler-real-entra-a-precios.md) | El alquiler de UdeSA – Mercado Libre entra a precios | `alquiler_udesa_real`, `alquiler_real` | vigente |
| [0389](0389-el-padron-de-empleadores-de-arca-acompana-a-la-ocupacion.md) | El padrón de empleadores de ARCA acompaña a la ocupación | `ocupacion_eph` | vigente |
| [0392](0392-la-carne-puntua-el-consumo-no-la-faena.md) | La carne puntúa el consumo, no la faena | `consumo_carne_vacuna`, `consumo_carnes_total`, `consumo_carnes_otras` | vigente |
| [0393](0393-la-victimizacion-se-rebasea-al-4t-2023.md) | La victimización se rebasea al 4T-2023 | `inseguridad` | vigente |
| [0394](0394-la-pobreza-del-indec-se-fecha-al-inicio-de-su-semestre.md) | La pobreza del INDEC se fecha al inicio de su semestre | `pobreza_nowcast`, `pobreza_indec` | vigente |
| [0411](0411-los-dos-alquileres-se-leen-como-nivel-real-contra-el-4t-2023.md) | Los dos alquileres se leen como nivel real contra el 4T-2023 | `alquiler_real`, `alquiler_udesa_real` | vigente |
| [0412](0412-el-padron-de-arca-se-guarda-y-no-se-publica.md) | El padrón de ARCA se guarda y no se publica | `ocupacion_eph` | vigente |
| [0413](0413-informalidad-mide-asalariados-sin-aportes-propios.md) | La informalidad cuenta sólo al asalariado sin aportes propios | `informalidad` | vigente |
| [0424](0424-el-grafico-de-pobreza-arranca-en-la-base.md) | El gráfico de pobreza arranca en la base | `pobreza_nowcast` | vigente |
| [0425](0425-pobreza-mora-y-carga-de-deuda-con-cortes-fijos.md) | Pobreza, mora y carga de la deuda con cortes fijos | `pobreza_nowcast`, `mora_familias`, `carga_servicio_deuda_hogares` | vigente |
| [0430](0430-la-card-de-alimentos-muestra-cuanto-subio-sobre-el-ipc.md) | La card de alimentos muestra cuánto subió la comida por encima del IPC | `ipc_alimentos` | vigente |
| [0447](0447-las-series-de-consumo-de-los-hogares-se-guardan-y-no-se-publican.md) | Las series de consumo de los hogares se guardan y no se publican |  | vigente |
| [0448](0448-nafta-y-luz-entran-a-consumo.md) | Nafta y luz entran a «Consumo» | `consumo_naftas`, `consumo_electricidad`, `consumo_supermercados` | superado por [0450](0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) |
| [0450](0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) | Nafta y luz vuelven a guardarse sin publicarse | `consumo_naftas`, `consumo_electricidad`, `consumo_supermercados` | vigente |
| [0455](0455-la-confianza-de-di-tella-se-completa-con-lo-que-publica.md) | La confianza de Di Tella se completa con lo que la universidad difunde |  | vigente |
| [0457](0457-supermercados-desde-la-api-del-indec.md) | Supermercados sale de la API del INDEC, con la planilla de respaldo |  | vigente |
| [0459](0459-nafta-y-luz-entran-a-consumo-desde-diciembre.md) | Nafta y luz entran a «Consumo» desde diciembre | `consumo_naftas`, `consumo_electricidad` | vigente |

### Espíritu de época

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0035](0035-indice-expectativa-futuro-emigracion.md) | Índice de intención migratoria: 4º indicador de espíritu_epoca |  | superado por [0205](0205-espiritu-de-epoca-sale-del-tablero.md) |
| [0049](0049-espiritu-epoca-solo-intencion-migratoria.md) | Espíritu de época: la intención migratoria queda como único indicador del cinturón |  | superado por [0205](0205-espiritu-de-epoca-sale-del-tablero.md) |

### Transversal

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0001](0001-datos-calculados-no-hardcodeados.md) | Todos los indicadores se calculan de datos oficiales; nunca valores hardcodeados |  | vigente |
| [0007](0007-fichas-explican-concepto-no-fuente.md) | Las fichas de indicador explican QUÉ MIDE, no de dónde sale el dato |  | vigente |
| [0020](0020-flag-dimension-critica.md) | Flag de dimensión crítica: la compensabilidad se señaliza, no se corrige |  | vigente |
| [0030](0030-borde-irregular-mes-comun.md) | Borde irregular: mes común puntuado + dato fresco provisorio |  | vigente |
| [0081](0081-revision-de-bandas.md) | Las recalibraciones no se calendarizan: se detectan |  | vigente |
| [0103](0103-procedencia-de-las-anclas.md) | Cada ancla declara de dónde sale, y el sesgo se vuelve contable |  | vigente |
| [0104](0104-el-out-of-sample-no-resuelve-la-circularidad.md) | El out-of-sample no puede resolver la circularidad, y por qué |  | vigente |
| [0105](0105-regla-de-anclas-nuevas.md) | Regla para las anclas nuevas, con trinquete |  | vigente |
| [0133](0133-una-fuente-demorada-no-tira-abajo-el-pipeline.md) | Una fuente demorada no puede tirar abajo el pipeline |  | vigente |
| [0156](0156-el-texto-publico-no-afirma-el-estado-de-hoy.md) | El texto público no afirma el estado de hoy |  | vigente |
| [0157](0157-guard-de-anclas-de-banda.md) | Guard de anclas de banda, y un mapeo público que estaba mal |  | vigente |
| [0159](0159-validacion-por-panel-para-los-socioeconomicos.md) | Validación por panel para los compuestos socioeconómicos |  | vigente |
| [0162](0162-aporte-del-indice-por-encima-de-la-tendencia.md) | Aporte del índice por encima de la tendencia (regresión) |  | vigente |
| [0165](0165-una-oracion-por-card-el-desarrollo-aparte.md) | Una oración por card, el desarrollo a un click |  | vigente |
| [0167](0167-el-ancla-de-validacion-se-elige-en-diferencias.md) | El ancla de validación se elige por diferencias, no por niveles |  | vigente |
| [0169](0169-una-serie-anual-no-entra-a-una-reconstruccion-mensual.md) | Una serie anual no entra a una reconstrucción mensual | `judicializacion`, `velocidad_resolucion` | vigente |
| [0173](0173-una-fuente-lenta-no-se-come-la-corrida.md) | Una fuente lenta no se come la corrida |  | vigente |
| [0174](0174-g3-verifica-cards-frescas.md) | G3 verifica cards frescas |  | vigente |
| [0175](0175-el-ancla-icg-vuelve-a-actualizarse.md) | El ancla ICG vuelve a actualizarse |  | vigente |
| [0176](0176-las-anclas-de-validacion-tienen-quien-las-mire.md) | Las anclas de validación tienen quién las mire |  | vigente |
| [0177](0177-lo-que-el-pipeline-regenera-se-commitea.md) | Lo que el pipeline regenera, se commitea |  | vigente |
| [0178](0178-los-tests-no-escriben-en-el-arbol.md) | Los tests no escriben en el árbol |  | vigente |
| [0179](0179-ningun-test-escribe-en-un-archivo-versionado.md) | Ningún test escribe en un archivo versionado |  | vigente |
| [0180](0180-integracion-con-la-plataforma-google.md) | Integración con la plataforma Google: medición, indexación y warehouse |  | vigente |
| [0181](0181-el-color-es-la-tension-que-ya-se-publica.md) | El color es la tensión que ya se publica, no una escala nueva |  | vigente |
| [0182](0182-los-umbrales-del-semaforo-se-calculan.md) | Los umbrales del semáforo se calculan, no se escriben |  | vigente |
| [0184](0184-la-dimension-tambien-dice-de-que-color-es-y-por-que.md) | La dimensión también dice de qué color es y por qué |  | vigente |
| [0190](0190-renombrar-los-indices.md) | Renombrar los índices: las siglas no dicen qué miden y chocan con las de la UTDT |  | vigente |
| [0191](0191-frescura-del-fetch-y-no-solo-del-dato.md) | El gate mide la frescura del dato pero no la del fetch, y por eso una fuente puede caerse en silencio | `judicializacion` | vigente |
| [0194](0194-la-aguja-es-la-lectura-primaria.md) | La aguja es la lectura primaria, y el color deja de tener dos varas |  | vigente |
| [0195](0195-un-solo-criterio-de-tensionado.md) | Un cinturón "tensionado" cuenta para la alerta, siempre |  | vigente |
| [0196](0196-modelos-internos-de-bigquery-ml.md) | Modelos internos de BigQuery ML: dos que quedan, uno que se descarta medido |  | vigente |
| [0197](0197-piso-de-cobertura-de-las-series-reconstruidas.md) | Una serie reconstruida no publica meses armados sobre una fracción del índice |  | vigente |
| [0198](0198-segundo-lector-de-los-pdf-de-origen.md) | Un segundo lector para los PDF de origen, en modo sombra |  | vigente |
| [0199](0199-el-marco-conceptual-vuelve-en-metodologia.md) | El marco conceptual vuelve, y esta vez sí vive en /metodologia |  | vigente |
| [0200](0200-la-portada-tambien-dice-que-es-la-tension.md) | La portada también dice qué es la tensión |  | vigente |
| [0201](0201-el-nav-manda-a-la-pagina-de-metodologia.md) | El Nav manda a la página de metodología, no al ancla de la portada |  | vigente |
| [0202](0202-la-pagina-se-llama-metodologia.md) | La página se llama Metodología, no «Diccionario de indicadores» |  | vigente |
| [0203](0203-el-sello-de-corrida-lleva-zona-horaria.md) | El sello de corrida lleva zona horaria |  | vigente |
| [0204](0204-la-tension-se-lee-en-una-barra-recta.md) | La tensión se lee en una barra recta, no en un velocímetro |  | vigente |
| [0205](0205-espiritu-de-epoca-sale-del-tablero.md) | Espíritu de época sale del tablero: el informe pondera cuatro cinturones |  | vigente |
| [0207](0207-la-serie-comparable-es-una-vista-no-un-backfill.md) | La serie comparable es una vista, no un backfill |  | vigente |
| [0209](0209-el-archivo-se-rellena-desde-git.md) | El archivo se rellena desde git, y cada corrida dice de dónde vino |  | vigente |
| [0210](0210-un-cache-esperable-no-es-carry-forward.md) | Un caché esperable no es carry-forward |  | vigente |
| [0211](0211-la-lectura-del-mes-la-escribe-el-equipo.md) | La lectura del mes la escribe el equipo, y si no la escribió nadie la portada lo dice |  | vigente |
| [0212](0212-el-monitor-del-plan-de-gobierno-y-el-cinturon-de-impacto-social.md) | El producto es el Monitor del Plan de Gobierno y el cuarto cinturón es Impacto social |  | vigente |
| [0213](0213-la-portada-dice-que-mide-cada-cinturon.md) | La portada dice qué mide cada cinturón, y la escala se explica en metodología |  | vigente |
| [0220](0220-la-ficha-se-ata-al-colector-y-al-adr.md) | La ficha se ata al colector y al ADR |  | vigente |
| [0227](0227-demorada-no-es-desactualizada.md) | «Demorada» no es «desactualizada» |  | vigente |
| [0233](0233-la-dimension-tambien-tiene-historia.md) | La dimensión también tiene historia |  | vigente |
| [0234](0234-el-snapshot-declara-como-se-obtuvo-cada-dato.md) | El snapshot declara cómo se obtuvo cada dato |  | vigente |
| [0236](0236-la-marca-se-declara-una-vez-y-el-tablero-la-consume.md) | La marca se declara una vez y el tablero la consume |  | vigente |
| [0237](0237-el-riesgo-dominante-nombra-su-cinturon.md) | El riesgo dominante nombra su cinturón |  | vigente |
| [0245](0245-suspender-libera-el-peso-y-el-indice-renormaliza-solo.md) | Suspender libera el peso, y el índice renormaliza solo |  | vigente |
| [0259](0259-un-suspendido-es-archivo-no-componente.md) | Un indicador suspendido es archivo, no componente |  | vigente |
| [0260](0260-las-fichas-generadas-las-regenera-el-pipeline.md) | Las fichas generadas las regenera el pipeline | `consumo_supermercados`, `desequilibrio_monetario` | vigente |
| [0266](0266-lo-que-el-indice-declara-fuera-no-se-publica.md) | Lo que el índice declara fuera no se publica |  | vigente |
| [0270](0270-el-aviso-dice-que-fallo-no-en-que-paso.md) | El aviso dice qué falló, no en qué paso falló |  | vigente |
| [0274](0274-la-historia-del-indice-no-se-recorta-por-su-contraste.md) | La historia del índice no se recorta por su contraste |  | vigente |
| [0290](0290-recalculo-anota-aportes-de-las-tarjetas.md) | El recálculo anota los aportes de las tarjetas |  | vigente |
| [0309](0309-un-hilo-por-problema-en-los-avisos.md) | Un hilo por problema en los avisos |  | vigente |
| [0311](0311-el-titular-sin-escala-y-los-rotulos-sin-siglas-internas.md) | El titular sin escala y los rótulos sin siglas internas | `idc`, `iai`, `votometro_ventaja_lla` | vigente |
| [0320](0320-la-portada-no-explica-el-metodo-lo-enlaza.md) | La portada no explica el método: lo enlaza |  | vigente |
| [0326](0326-el-marco-dice-como-comunica-no-solo-que-mide.md) | El marco dice cómo comunica, no sólo qué mide |  | superado por [0338](0338-el-marco-abre-con-el-texto-de-luis.md) |
| [0333](0333-el-color-y-el-estado-leen-la-misma-escala.md) | El color y el estado leen la misma escala y tienen que decir lo mismo |  | vigente |
| [0337](0337-la-tension-se-lee-por-color-sin-numero.md) | La tensión se lee por color, sin número |  | vigente |
| [0338](0338-el-marco-abre-con-el-texto-de-luis.md) | El marco abre con el texto de Luis y explica los colores |  | vigente |
| [0340](0340-el-monitor-habla-sin-siglas.md) | El Monitor habla sin siglas |  | vigente |
| [0342](0342-muro-de-acceso-que-pide-el-mail.md) | Un muro de acceso que pide el mail |  | superado por [0441](0441-se-saca-el-muro-de-acceso.md) |
| [0343](0343-la-portada-sin-lectura-cruzada-y-el-marco-como-lectura.md) | La portada sin «Lectura cruzada», y el marco conceptual con formato de lectura |  | vigente |
| [0346](0346-el-hero-ocupa-la-pantalla.md) | El hero ocupa la pantalla |  | vigente |
| [0347](0347-el-monitor-se-publica-como-informe-mensual.md) | El Monitor se publica como informe mensual |  | vigente |
| [0348](0348-archivo-de-informes-mensuales.md) | Archivo de informes mensuales |  | vigente |
| [0349](0349-el-texto-del-marco-conceptual-validado.md) | El texto del marco conceptual: versión validada del 8-oct-2026 |  | vigente |
| [0350](0350-menos-ruido-en-los-avisos-de-monitor-alertas.md) | Menos ruido en los avisos de #monitor-alertas |  | vigente |
| [0351](0351-la-pagina-del-cinturon-sin-secciones-de-validacion.md) | La página del cinturón sin las secciones de validación |  | vigente |
| [0352](0352-como-se-calcula-el-indice-en-llano.md) | Cómo se calcula el índice, en llano y debajo de sus dimensiones |  | vigente |
| [0354](0354-pagina-de-cinturon-segun-la-propuesta-de-macro.md) | La página de cada cinturón, según la propuesta de macro |  | vigente |
| [0355](0355-lectura-del-mes-con-lectura-por-cinturon-desplegable.md) | La lectura del mes con la lectura por cinturón desplegable |  | vigente |
| [0356](0356-lectura-mas-completa-de-datos-gob.md) | De datos.gob.ar vale la lectura más completa de varias |  | vigente |
| [0357](0357-un-rojo-que-sigue-avisa-cada-tres-corridas.md) | Un 🔴 que sigue abierto avisa en el canal cada tres corridas |  | vigente |
| [0359](0359-el-mensual-se-lee-con-el-metodo-vigente.md) | El informe del mes se lee con la metodología vigente |  | vigente |
| [0366](0366-rotulos-y-textos-de-la-revision-de-octubre.md) | Rótulos y textos de la revisión de octubre | `ipc_total`, `emae_ia`, `ipi_manufacturero` | vigente |
| [0396](0396-la-lectura-sale-del-valor-crudo-y-las-tablas-de-color-cierran.md) | La lectura sale del valor crudo y las tablas de color cierran | `ratio_dnu`, `jornadas_individuales_no_trabajadas_12m`, `reservas_bcra` | vigente |
| [0416](0416-correcciones-de-calculo-de-la-revision-de-codex.md) | Correcciones de cálculo de la revisión del 1 de noviembre de 2026 | `idc`, `saldo_comercial_12m`, `recaudacion` | vigente |
| [0417](0417-emae-y-salarios-desde-la-api-del-indec.md) | EMAE y salarios desde la API del INDEC | `emae_ia`, `emae_difusion` | vigente |
| [0418](0418-ipc-y-canastas-desde-la-api-del-indec.md) | IPC y canastas desde la API del INDEC | `ipc_alimentos`, `brecha_salario_cbt` | vigente |
| [0427](0427-escala-de-tension-en-cuatro-tramos-iguales.md) | Escala de tensión en cuatro tramos iguales: 2,5 / 5 / 7,5 |  | vigente |
| [0438](0438-el-muro-deja-pasar-a-los-agentes-de-ia-que-se-identifican.md) | El muro deja pasar a los agentes de IA que se identifican |  | superado por [0441](0441-se-saca-el-muro-de-acceso.md) |
| [0439](0439-monitor-cigob-org-es-la-unica-direccion.md) | monitor.cigob.org es la única dirección del Monitor |  | vigente |
| [0440](0440-medicion-mensual-del-trafico.md) | Medición mensual del tráfico |  | vigente |
| [0441](0441-se-saca-el-muro-de-acceso.md) | Se saca el muro de acceso |  | vigente |
| [0442](0442-titulos-y-descripciones-para-buscadores.md) | Títulos y descripciones para buscadores |  | vigente |
| [0443](0443-el-fiscal-sale-de-la-planilla-de-economia.md) | El último mes fiscal sale de la planilla de Economía | `resultado_primario`, `gasto_funcionamiento`, `ipc_alimentos` | vigente |
| [0444](0444-el-mes-publicado-queda-con-los-datos-del-dia-que-salio.md) | El mes publicado queda con los datos del día en que salió |  | vigente |
| [0446](0446-el-vigia-avisa-cuando-una-card-cambia-de-color.md) | El vigía: avisar cuando una card o una dimensión cambia de color |  | vigente |
| [0451](0451-la-eph-se-completa-desde-la-api-del-indec.md) | La EPH se completa desde la API del INDEC |  | vigente |
| [0461](0461-la-recaudacion-del-mes-sale-de-la-planilla-de-economia.md) | La recaudación del último mes sale de la planilla de Economía | `recaudacion`, `resultado_primario`, `actividad_tributaria` | vigente |
| [0462](0462-un-mes-sin-una-dimension-entera-no-entra-a-la-serie.md) | Un mes al que le falta una dimensión entera no entra a la serie |  | vigente |

### Sin cinturón declarado

| # | Decisión | Indicadores | Estado |
|---|---|---|---|
| [0437](0437-pestana-equipo.md) | Pestaña «Equipo» |  | vigente |
| [0454](0454-una-fuente-que-no-se-deja-leer-avisa.md) | Una fuente que no se deja leer avisa en la tercera corrida |  | vigente |
| [0456](0456-un-vigia-avisa-si-la-corrida-no-arranca.md) | Otro proceso avisa si la corrida nocturna no arranca |  | vigente |
| [0458](0458-industria-alquiler-y-comercio-desde-la-api-del-indec.md) | Industria, alquiler, mayoristas y shoppings salen de la API del INDEC |  | vigente |
| [0460](0460-patentamientos-comerciales-desde-los-archivos-anuales.md) | Los patentamientos comerciales salen de los archivos anuales de la DNRPA |  | vigente |
