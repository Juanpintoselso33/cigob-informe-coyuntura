---
madr: 4
id: '0447'
estado: 'aceptado'
fecha: 2026-12-04
cinturon: 'vida'
archivos: ['scripts/vida_cotidiana/collectors/consumo_registro.py', 'scripts/vida_cotidiana/collectors/consumo_api.py', 'scripts/vida_cotidiana/collectors/consumo_archivos.py', 'scripts/vida_cotidiana/collectors/consumo_informes.py', 'scripts/vida_cotidiana/main.py', 'tests/test_consumo_registro.py', 'tests/test_consumo_api.py', 'tests/test_consumo_archivos.py', 'tests/test_consumo_informes.py']
relacionado: ['0163', '0412', '0448', '0450', '0458', '0459']
ambito: 'Cinturón de impacto social · series de consumo de los hogares que se recolectan sin publicarse'
origen: 'Juan, 4-dic-2026: indicadores de consumo de energía, gas, agua, combustible y servicios públicos, y de consumo en general; «hacé todo menos mostrarlos, los dejamos prontos».'
---

# ADR-0447 — Las series de consumo de los hogares se guardan y no se publican

## Contexto y planteo del problema

El Monitor mide el consumo con supermercados, carne, patentamientos y el peso de las tarifas, pero no con
cuánta luz, gas o combustible usan los hogares, cuánto viajan o cuánto compran en otros canales. Juan pidió
relevar esos indicadores y dejarlos recolectándose, listos para sumarlos cuando se decida cómo, sin mostrarlos
todavía.

## Factores de decisión

- Que la historia empiece a acumularse ya: varias fuentes reemplazan o corrigen sus archivos.
- Que nada cambie en la página ni en el índice hasta que haya una decisión de método (tarjeta de contexto o
  componente).
- Que una fuente caída nunca tumbe la corrida: estos datos no puntúan.

## Opciones consideradas

1. Recolectar cada noche y guardar cada serie en su archivo, sin publicarla (como el padrón de ARCA, ADR-0412).
2. Sumarlas ya como tarjetas de contexto.
3. Sólo dejar escrito el relevamiento.

## Decisión

**Opción 1.** `main.py` de vida cotidiana corre tres colectores, cada uno protegido, y cada serie queda en
`data/vida/consumo/<clave>.json` con fuente, url del dato crudo, unidad, frecuencia, si separa a los hogares y
una nota de cuidados (formato en `consumo_registro.py`). Al JSON de la corrida sólo va el último período de
cada una. `publicar.py` no los lee.

- **`consumo_api.py`** (datos.gob.ar y ENACOM): demanda eléctrica residencial, comercial e industrial y de
  grandes usuarios (CAMMESA); gas residencial y GNC (ENARGAS); ventas al mercado interno de naftas y gasoil
  (Secretaría de Energía, del CSV porque llega un mes antes que la API); autoservicios mayoristas y centros de
  compras (INDEC); consumo privado trimestral a precios de 2004 (INDEC); accesos a internet fija y líneas
  móviles (ENACOM, trimestral).
- **`consumo_archivos.py`** (archivos grandes, sólo se guardan agregados): garrafa (GLP envasado, Secretaría de
  Energía, toneladas) y viajes SUBE total, colectivo, tren y subte, sólo meses completos y con menos de 2 % de
  transacciones preliminares.
- **`consumo_informes.py`**: automáticos el ISSP del INDEC (general, electricidad-gas-agua, transporte de
  pasajeros, telefonía; desestacionalizado), yerba (INYM), vino (INV), medicamentos (CILFA/IQVIA), el índice de
  consumo privado de la Universidad de Palermo y los pagos con débito y crédito (BCRA). De **carga manual**,
  porque sólo salen en notas o en imágenes: CAME, Scentia, NielsenIQ (bimestral), el Indicador de Consumo de la
  CAC y las ventas de lácteos de OCLA. Cada carga manual guarda la url de cada mes.

Afuera: consumo de agua (no hay serie mensual; la tarifa ya está en `peso_tarifas`), cerveza (sin serie
pública) y los volúmenes en estaciones de servicio de la Res. 1104 (la fuente mezcla escalas fila por fila; el
código queda en `consumo_archivos.combustibles`, fuera de la corrida).

### Consecuencias

- La corrida de vida cotidiana tarda alrededor de un minuto más; su tope pasa de 8 a 10 minutos.
- Electricidad, gas, naftas y transporte son también la familia que valida el ITVC (ADR-0163). Si alguna entra
  al índice, hay que reemplazarla en el panel de validación.
- Los pagos con tarjeta tienen un quiebre de fuente en agosto de 2026 (Com. A 8310) y Scentia y NielsenIQ dan
  señales opuestas para los mismos meses: cualquier uso público tiene que decirlo.
- Las cargas manuales se actualizan a mano cada mes; si nadie las carga, se quedan en el último mes.
- La garrafa no se baja en la corrida nocturna: datos.energia.gob.ar no acepta conexiones desde GitHub
  (7-dic-2026). Se actualiza cada mes desde la Mac, con el comando de `docs/pendientes-monitor.md`.

### Actualización (1-ene-2027)

CAME, el indicador de la CAC y OCLA pasan de carga manual a automática (Juan, 1-ene-2027). Lo que es imagen es
la tabla histórica; el dato del mes sale como texto en el resumen del PDF de CAME y en una frase fija de las notas
de la CAC y de OCLA. Probado contra lo cargado a mano: 11 notas de la CAC, 13 de OCLA y 5 informes de CAME, sin
diferencias salvo las revisiones de la propia CAC. Si el texto cambia de forma, el lector falla y queda lo guardado.
La CAC cita en cada nota el valor revisado de un mes anterior, y ése pisa al original. Siguen a mano **Scentia y
NielsenIQ**, que sólo salen en notas de prensa.

### Confirmación

Los cuatro `tests/test_consumo_*.py`: formato del registro, que una fuente caída deja lo guardado y no tumba a
las demás, parsers con muestras de la forma real, exclusión de meses parciales y la nota del quiebre del BCRA.

## Pros y contras de las opciones

- **Opción 1.** A favor: la historia se acumula y mostrarlas después es sólo decidir cómo. En contra: un minuto
  más por noche y cinco cargas manuales.
- **Opción 2.** En contra: decide el método sin Luis y mezcla señales que se contradicen.
- **Opción 3.** En contra: las fuentes que no conservan historia se pierden.

## Más información

El relevamiento completo (31 indicadores, con fuente, frecuencia y último dato) se hizo el 4-dic-2026.
