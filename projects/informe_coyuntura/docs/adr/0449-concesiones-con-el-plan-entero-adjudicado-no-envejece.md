---
madr: 4
id: '0449'
estado: 'aceptado'
fecha: 2026-12-18
cinturon: 'gestion'
indice: 'ITCG'
indicadores: [concesiones_infraestructura]
archivos: ['scripts/gestion.py', 'tests/test_gestion_concesiones.py']
relacionado: ['0244', '0407']
ambito: 'ITCG · card `concesiones_infraestructura` · frescura cuando CONTRAT.AR no responde'
origen: 'La corrida nocturna cayó seis noches seguidas (13 al 18-dic-2026) en `test_contratar_caido_el_indicador_sale_fresco`. Juan, 18-dic-2026: «1» (la opción recomendada).'
---

# ADR-0449 — Concesiones: con el plan entero adjudicado, la card no envejece

## Contexto y planteo del problema

Cuando CONTRAT.AR no responde desde los runners, `fetch_concesiones_infraestructura`
toma como `fecha_dato` la fecha de la última resolución del store fechado y marca la
card `desactualizado` si pasa el tope de frescura (110 días, `MAX_DIAS_DEFAULT`).

La última resolución es la Res. 1379/2026 de la Etapa III, del 24-ago-2026. El 12-dic
pasó los 110 días: desde el 13-dic la card sale desactualizada cada noche que
CONTRAT.AR falla, la prueba que lo controla cae y la corrida nocturna no publica.

Las cuatro etapas de la Red Federal de Concesiones están adjudicadas (100 % de los km).
No queda ninguna adjudicación por venir: la fecha de la última resolución sólo puede
envejecer y no dice nada sobre si el dato está viejo.

## Opciones consideradas

1. Con el plan entero adjudicado, la card no se marca desactualizada.
2. Subir el tope de la card a 365 días.

## Decisión

Opción 1. `desactualizado` vale `False` si el avance es 100 %; con alguna etapa sin
adjudicar sigue mandando el tope de frescura sobre la fecha de la última resolución.
Cuando CONTRAT.AR responde no cambia nada (la fecha es la del chequeo).

### Consecuencias

- Buena: la corrida nocturna vuelve a publicar y no se rompe sola con el paso del tiempo.
- Buena: las pruebas usan un «hoy» fijo (1-ene-2030) y dejan de depender del día en que corren.
- Mala: si se rescindiera una concesión, la card no lo vería por la fecha; lo vería sólo si
  el store o la página de la RFC cambian sus km. Es el mismo límite que ya tenía el store.
- La opción 2 se descartó porque vuelve a romperse en agosto de 2027.
