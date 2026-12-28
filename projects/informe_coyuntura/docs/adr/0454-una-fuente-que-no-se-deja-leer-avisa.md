---
madr: 4
id: '0454'
estado: 'aceptado'
fecha: 2026-12-28
archivos: ['scripts/aviso_slack.py', 'tests/test_aviso_fuentes.py']
relacionado: ['0309', '0350', '0453', '0455', '0456']
ambito: 'Avisos a #monitor-alertas · fuentes que rechazan al colector'
origen: 'Juan, 28-dic-2026: «1 y revisá más posibilidades», al ver que la Rural nos rechazaba desde hacía una semana sin un aviso.'
---

# ADR-0454 — Una fuente que no se deja leer avisa en la tercera corrida

## Contexto y planteo del problema

Un error de red en una fuente no llegaba nunca a Slack: se daba por pasajero, y sólo avisaba
un colector entero caído. La Rural rechazó al colector al menos desde el 22-dic-2026 y Di Tella
desde el 23, todas las noches. Se perdió un comunicado y la confianza del consumidor y la del
Gobierno quedaron en noviembre. Además, una corrida caída no contaba las degradaciones, y del
24 al 28-dic cayeron todas.

## Opciones consideradas

1. Avisar por sitio, en la tercera corrida seguida, contando también las corridas caídas.
2. Avisar sólo por las cámaras empresarias.
3. Avisar cada error de red en la primera corrida.

## Decisión

Opción 1. Clave `fuente:<sitio>`: Di Tella es un aviso y no cuatro. Cuentan las fallas que dejan
el dato guardado; no las que tienen un reemplazo que trae el dato fresco (el buscador de
proyectos por la base de Diputados) ni las ya decididas (`DEGRADACION_ESPERADA`). Una cámara
cuenta por cualquier error, porque si cambió la página tampoco se ven sus comunicados. Una
corrida que se cortó antes de terminar los colectores no da una fuente por recuperada.

### Consecuencias

- Buena: un bloqueo sostenido se sabe a la tercera noche.
- Buena: con las diez corridas del 22 al 28-dic habrían salido cinco avisos, todos de fuentes
  caídas tres noches o más.
- Mala: depende de cómo escribe cada colector su falla; una forma nueva no se reconoce sola.
