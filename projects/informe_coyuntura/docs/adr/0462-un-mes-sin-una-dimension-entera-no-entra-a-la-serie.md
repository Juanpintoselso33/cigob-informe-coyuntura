---
madr: 4
id: '0462'
estado: 'aceptado'
fecha: 2027-01-02
cinturon: 'transversal'
archivos: ['scripts/validacion_externa.py', 'scripts/publicar.py', 'tests/test_piso_cobertura.py', 'web/src/lib/fichas.ts']
relacionado: ['0197', '0233', '0461']
ambito: 'Series mensuales reconstruidas de ITCM/ITCG/ITCP: el gráfico de evolución de cada cinturón y las correlaciones de validación externa'
origen: 'Juan, 2-ene-2027: la vista previa de diciembre mostraba un salto de Macro que no existió.'
---

# ADR-0462 — Un mes al que le falta una dimensión entera no entra a la serie

## Contexto y planteo del problema

ADR-0197 descarta de las series reconstruidas los meses con menos del 60 % del peso del índice. Con la
recaudación de noviembre de 2026 (ADR-0461), ese mes pasó el piso en el índice macro sin ningún dato de Actividad,
que pesa 23 % y era una dimensión baja (36,8 en octubre). Su peso se repartió entre las otras cuatro y la serie
saltó de 55,5 a 62,7. La página decía «mejoró +7,2». El índice del mes, con el último dato de Actividad, es 52,9.

## Factores de decisión

- Que una variación mensual no salga de la ausencia de una dimensión.
- No perder meses de historia que hoy están bien.
- Una sola regla para los tres índices.

## Opciones consideradas

1. Descartar el mes si le falta entera una dimensión que ya tenía dato en algún mes anterior.
2. Subir el piso de cobertura.
3. Arrastrar el último dato de la dimensión que falta.
4. Dejarlo, con la nota al pie que ya advierte sobre la cobertura.

## Decisión

**Opción 1**, además del piso de 60 %. Una dimensión que todavía no empezó no cuenta como faltante, para no
recortar la historia anterior a su primer dato. El mes vuelve a entrar solo cuando llega el dato que falta.

### Consecuencias

| Serie | Antes | Ahora | Falta |
|---|---|---|---|
| Macro | noviembre, 62,7 | octubre, 55,5 | Actividad |
| Política (diario) | diciembre, 77,6 | noviembre, 79,7 | Conflicto social |
| Gestión | noviembre, 81,9 | igual | — |

Ningún otro mes cambia. El impacto social no usa esta regla: toma el último dato disponible de cada componente.
No cambian el índice del mes ni la tensión de ningún cinturón.

### Confirmación

`tests/test_piso_cobertura.py`: el mes sin una dimensión no entra, la dimensión que todavía no empezó no recorta,
y el último mes de cada serie real tiene todas las dimensiones.

## Pros y contras de las opciones

- **Opción 1.** A favor: ataca la causa y saca sólo los meses afectados. En contra: la serie puede terminar un mes
  antes.
- **Opción 2.** En contra: sacaría meses con todas las dimensiones presentes y no garantiza que no falte una chica.
- **Opción 3.** En contra: presenta como dato del mes uno anterior, que ADR-0197 ya descartó.
- **Opción 4.** En contra: la nota no corrige un «mejoró» que no ocurrió.
