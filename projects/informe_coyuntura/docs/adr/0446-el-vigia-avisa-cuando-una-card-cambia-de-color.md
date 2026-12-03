---
madr: 4
id: '0446'
estado: 'aceptado'
fecha: 2026-12-03
cinturon: 'transversal'
archivos: ['scripts/aviso_informe.py', 'tests/test_aviso_informe.py']
relacionado: ['0350']
ambito: 'Operación · el vigía del Monitor: avisos por card y por dimensión en #monitor-de-proyecto-de-gobierno'
origen: 'Juan, 25-nov-2026: «agentes autónomos, cron jobs que revisen permanentemente cambios significativos en el monitor». Canal elegido por Juan el 3-dic-2026.'
---

# ADR-0446 — El vigía: avisar cuando una card o una dimensión cambia de color

## Contexto y planteo del problema

`aviso_informe.py` mira sólo los cuatro cinturones, el riesgo dominante, la alerta multicinturón y el score
global. Una card que pasa de amarillo a rojo, o una dimensión que cambia de color, no avisa en ningún lado: hay
que entrar al seguimiento diario y comparar a ojo. Juan pidió un vigía que revise el Monitor todo el tiempo y
avise los cambios significativos.

## Factores de decisión

- Que un cambio que se ve en la página llegue al equipo la misma noche.
- Que el canal no se vuelva un resumen diario: las noches sin cambios no se dice nada.
- Que el aviso use el nombre de la card que ve la gente, no la clave interna.

## Opciones consideradas

1. Sumar cards y dimensiones a `cambios()` de `aviso_informe.py`, en el mismo mensaje de la corrida nocturna.
2. Un proceso aparte, con su propio horario y estado.
3. Un agente con un modelo de lenguaje que lea el snapshot y decida qué contar.

## Decisión

**Opción 1.** Cada noche, después de publicar, se compara cada card que entra al índice y cada dimensión con la
noche anterior. Se avisa si:

- cambió de color (el `semaforo.color` del snapshot, el mismo que pinta la página), o
- la tensión (`semaforo.tension`, 0 a 10) se movió 1,5 o más sin cambiar de color (`UMBRAL_TENSION`, el
  equivalente a 15 puntos en la escala 0-100).

Todo va en el mismo mensaje «El Monitor se movió», en **#monitor-de-proyecto-de-gobierno** (decisión de Juan,
3-dic-2026: un solo canal). Primero los cambios de color, después los movimientos grandes. Hay un tope de 12
cards (`TOPE_CARDS`): las demás se cuentan en una línea. El estado de cada card queda en
`output/estado_slack.json`, junto al de los cinturones.

### Consecuencias

- La primera noche con el vigía no avisa nada: el estado guardado todavía no tiene cards.
- Una card nueva o una que deja de puntuar no avisa: no hay color anterior con qué compararla.
- Puede haber varios avisos por semana en lugar de 2 a 5 por mes. Si el canal se llena, se sube el umbral o se
  pasa el vigía a un canal propio.

### Confirmación

`tests/test_aviso_informe.py`: avisa el cambio de color con el nombre público y el mes del dato, avisa el
movimiento de 1,5 sin cambio de color, no avisa uno de 0,75, no avisa la primera noche ni una card nueva, y corta
en el tope.

## Pros y contras de las opciones

- **Opción 1.** A favor: usa el color que ya calcula el pipeline y el estado que ya se guarda; sin horario nuevo.
  En contra: avisa una vez por noche, no en el momento.
- **Opción 2.** En contra: los datos cambian sólo con la corrida nocturna; otro horario mira lo mismo dos veces.
- **Opción 3.** En contra: un modelo puede inventar o exagerar un cambio. El vigía tiene que decir sólo lo que
  pasó; la interpretación queda para el consejero de redes y la lectura del mes.

## Más información

Los avisos de fallas del pipeline siguen en #monitor-alertas (ADR-0350).
