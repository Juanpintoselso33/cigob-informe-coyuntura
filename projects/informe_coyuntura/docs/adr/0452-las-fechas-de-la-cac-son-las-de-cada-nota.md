---
madr: 4
id: '0452'
estado: 'aceptado'
fecha: 2026-12-28
cinturon: 'politica'
indice: 'ITCP'
indicadores: [apoyo_comercio]
archivos: ['scripts/politica.py', 'data/politica/apoyo_camaras_codificacion.json', 'tests/test_politica_apoyo_comercio.py']
relacionado: ['0380']
ambito: 'ITCP · card `apoyo_comercio` · fecha de los comunicados de la CAC'
origen: 'Al codificar los pendientes de diciembre, un comunicado sobre un proyecto enviado al Congreso el 4-dic figuraba con fecha 3-dic. Juan, 28-dic-2026: «1» (corregir también las fechas ya cargadas).'
---

# ADR-0452 — Las fechas de los comunicados de la CAC son las de cada nota

## Contexto y planteo del problema

En el listado de la CAC la fecha de cada tarjeta va antes del enlace. El lector tomaba
la primera fecha que venía después, que es la de la tarjeta siguiente. Así quedaron
corridas las fechas desde la carga inicial (ADR-0380): 70 de los 77 comunicados, 10 de
ellos en otro mes y 3 en otro año. La fecha decide en qué ventana de 12 meses cuenta
cada uno.

## Opciones consideradas

1. Corregir el lector y también las fechas ya cargadas.
2. Corregir sólo el lector y dejar la serie publicada como está.

## Decisión

Opción 1. El lector toma la fecha que precede al enlace, y los comunicados ya cargados llevan la
fecha de su propia página. Hay dos excepciones, en las que la página se equivoca y manda
el texto: «Medir con distintas varas a los gobiernos no es correcto» es del 22-ene-2024
(la página dice 2023; habla del paro del 24 de enero contra Milei) y el repudio al
atentado a la Sociedad Rural es del 2-sep-2024 (la página dice 5 de agosto).

Las posturas y los destinatarios no cambian.

### Consecuencias

- Buena: cada comunicado cuenta en el mes en que se publicó.
- El valor vigente no cambia (+1), con 5 comunicados en la ventana en vez de 4.
- La serie arranca en ago-2024: de feb a jul de 2024 no se llegaba al mínimo de tres.
- Mayo y junio de 2026, que no tenían dato, ahora lo tienen (+1).
- Mala: cambia una serie ya publicada; la ficha lo registra.
