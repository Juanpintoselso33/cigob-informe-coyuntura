---
madr: 4
id: '0457'
estado: 'aceptado'
fecha: 2026-12-28
cinturon: 'vida'
indice: 'ITCIS'
archivos: ['scripts/vida_cotidiana/collectors/indec_supermercados.py', 'scripts/indec_api.py', 'scripts/aviso_slack.py', 'tests/test_consumo_supermercados.py']
relacionado: ['0243', '0256', '0417', '0451', '0458']
ambito: 'ITCIS · `consumo_supermercados` · de dónde se lee la serie'
origen: 'Juan, 28-dic-2026: «pasá supermercados a la api y revisá las otras series».'
---

# ADR-0457 — Supermercados sale de la API del INDEC, con la planilla de respaldo

## Contexto y planteo del problema

El 28-dic-2026 el Catálogo API-INDEC ya tiene supermercados, autoservicios mayoristas y centros de
compras, que el 23-dic no figuraban. La serie de supermercados es igual a la de la planilla en los 118
meses. La API trae cada campo rotulado; en la planilla la columna se busca por su encabezado.

## Opciones consideradas

1. API primero; planilla de respaldo y control.
2. Sólo la API.
3. Seguir con la planilla.

## Decisión

Opción 1. Si las dos llegan al mismo mes y no coinciden, se publica la API y sale un aviso en la segunda
corrida. Si la planilla llega más lejos, manda la planilla. Un token vencido acá no frena la serie, porque
el respaldo está al día; las demás series de la API siguen fallando y avisando (ADR-0417).

**Pendiente con la edición de diciembre.** Toca `consumo_supermercados`, pero `indicadores` va vacío y la ficha no lo cuenta
todavía: las fichas se ven también en la edición mensual publicada (noviembre), como en ADR-0451. Al publicar
diciembre hay que completar `indicadores` y anotar el cambio en la ficha de `consumo_supermercados` y corregir ahí «acceso», que todavía dice que la fuente es la planilla.

### Consecuencias

- Buena: ni un cambio de formato de la planilla ni una caída de la API dejan la serie vieja.
- Mala: son dos lecturas por corrida. La API está en beta y su token vence el 1-may-2027.

## Más información

Revisión del 28-dic-2026 de las otras series del INDEC que no salen de la API, sin cambiarlas acá:

- IPI manufacturero (130 meses) y bienes de capital importados (33 meses): iguales.
- Alquiler y nivel general del IPC del GBA: iguales en los dos últimos meses, los que se compararon.
- Mayoristas y centros de compras, sólo de contraste: la API llega a octubre y datos.gob.ar, a agosto.
- Pobreza: el mismo semestre y el mismo valor.
- Exportaciones: la API oculta valores por secreto estadístico; la suma no da el total exacto.
- ISAC, informalidad, dotación de personal, cuentas nacionales y balance de pagos: no están en la API.
