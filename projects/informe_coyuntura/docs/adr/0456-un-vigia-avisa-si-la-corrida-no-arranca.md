---
madr: 4
id: '0456'
estado: 'aceptado'
fecha: 2026-12-28
archivos: ['scripts/vigia_corrida.py', '.github/workflows/piquetes-poll.yml', 'tests/test_vigia_corrida.py']
relacionado: ['0309', '0454']
ambito: 'Avisos a #monitor-alertas · la corrida nocturna que no arranca'
origen: 'Juan, 28-dic-2026: «1» (control cruzado para cuando el Monitor no corre).'
---

# ADR-0456 — Otro proceso avisa si la corrida nocturna no arranca

## Contexto y planteo del problema

Todos los avisos los manda la propia corrida nocturna. Si GitHub no la lanza, o la desactiva, no
sale ninguno y el seguimiento diario queda viejo en silencio.

## Opciones consideradas

1. Un trabajo aparte en `piquetes-poll.yml`, que ya corre a las 12 y a las 18.
2. Un servicio externo que espere una señal de la corrida.

## Decisión

Opción 1. Avisa si pasaron más de 30 horas desde que empezó la última corrida o si GitHub la tiene
desactivada. Una corrida que arrancó y falló no entra: ésa ya avisa sola. No guarda estado: mientras
siga parada, avisa en cada pasada.

### Consecuencias

- Buena: una noche sin corrida se sabe al mediodía.
- Mala: si se cae GitHub Actions entero, tampoco corre el vigía.
