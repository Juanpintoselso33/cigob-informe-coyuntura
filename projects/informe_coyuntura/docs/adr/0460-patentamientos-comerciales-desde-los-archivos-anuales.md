---
madr: 4
id: '0460'
estado: 'aceptado'
fecha: 2027-01-01
archivos: ['scripts/macro.py', 'data/macro/patentamientos_comerciales.json', 'tests/test_patentamientos_comerciales.py']
relacionado: ['0010', '0293']
ambito: 'Índice macroeconómico · inversión física · patentamientos comerciales'
origen: 'Juan, 1-ene-2027: que los patentamientos comerciales entren ya y salgan en la edición de diciembre.'
---

# ADR-0460 — Los patentamientos comerciales salen de los archivos anuales de la DNRPA

## Contexto y planteo del problema

ADR-0010 le dio a los patentamientos comerciales el 15 % de la inversión física, pero sostuvo que la DNRPA sólo
publica el mes corriente y los dejó acumulando desde mayo de 2026. Recién iban a entrar en mayo de 2027. Es un
error: el mismo dataset trae un archivo por año desde 2018, con un CSV por mes y el tipo de vehículo de cada
inscripción.

## Opciones consideradas

1. Leer los archivos anuales y completar la historia.
2. Seguir acumulando hasta mayo de 2027.

## Decisión

Opción 1. Se baja sólo el año que la fuente volvió a publicar. Cada CSV tiene que traer el mes que declara su
nombre, los meses tienen que ir seguidos desde enero y el más nuevo tiene que llegar al menos al día 24. Si un
año falla, conserva lo que tenía.

La fórmula no cambia: construcción 55 %, bienes de capital 30 % y patentamientos 15 %, en el mes común a los
tres. La historia se recalcula con la misma regla.

**Pendiente con la edición de diciembre.** `indicadores` va vacío y la ficha de `iai` todavía dice que esa serie
se está acumulando: cambiarla antes la mostraría en la edición de noviembre, que no los incluye.

### Consecuencias

- Buena: la inversión física usa sus tres componentes en todo el mandato, cinco meses antes de lo previsto.
- Con octubre de 2026 pasa de -1,05 % a -1,85 %, y su puntaje de 58,9 a 58,2.
- Los meses que ya estaban guardados suben hasta 14 inscripciones, por las que la fuente cargó después.
- Mala: son inscripciones, no compras de empresas: una pick-up de uso particular también cuenta.

### Confirmación

`tests/test_patentamientos_comerciales.py` prueba un archivo sano, un mes a medio cargar, un mes faltante y que
no se vuelva a bajar lo que no cambió.
