---
madr: 4
id: '0458'
estado: 'aceptado'
fecha: 2026-12-28
archivos: ['scripts/indec_api.py', 'scripts/indec_actividad.py', 'scripts/vida_cotidiana/collectors/ipc_alquiler.py', 'scripts/vida_cotidiana/collectors/consumo_api.py', 'scripts/validacion_externa.py', 'tests/test_indec_con_respaldo.py']
relacionado: ['0159', '0291', '0417', '0447', '0457']
ambito: 'Series del INDEC · industria, alquiler, mayoristas y centros de compras · de dónde se leen'
origen: 'Juan, 28-dic-2026: «1» (pasar mayoristas, shoppings, industria y alquiler, con respaldo y control).'
---

# ADR-0458 — Industria, alquiler, mayoristas y shoppings salen de la API del INDEC

## Contexto y planteo del problema

ADR-0457 pasó supermercados. Las otras series que están en la API se compararon mes a mes el 28-dic-2026 y no
hay ninguna diferencia: IPI original y desestacionalizado (130 meses), alquiler y nivel general del IPC del
Gran Buenos Aires (120), ventas de mayoristas y de centros de compras (116). En estas dos, la copia de
datos.gob.ar llega a agosto y la API, a octubre.

## Opciones consideradas

1. API primero, con la fuente anterior de respaldo y control.
2. Pasar sólo las dos que ganan meses.

## Decisión

Opción 1, con un solo mecanismo: `indec_api.con_respaldo`. Gana la fuente que llega al mes más nuevo; a igual
mes, la API. Si no coinciden, sale un aviso en la segunda corrida. A la API se le exige lo mismo que a las
planillas: meses seguidos y cerrados, y niveles positivos.

Las series desestacionalizadas de mayoristas y shoppings no se controlan contra la copia: el INDEC las revisa
enteras cada mes y la copia está atrasada. Las controla la serie original de la misma encuesta.

**Pendiente con la edición de diciembre.** `indicadores` va vacío y las fichas de `ipi_manufacturero` y
`alquiler_real` no lo cuentan todavía, por lo mismo que ADR-0451 y ADR-0457.

### Consecuencias

- Buena: mayoristas y shoppings ganan dos meses en el contraste externo. Ningún valor publicado cambia.
- Buena: se corrige la unidad de shoppings, que no se publica: son millones de pesos, no miles.
- Mala: una lectura más por serie en cada corrida.
