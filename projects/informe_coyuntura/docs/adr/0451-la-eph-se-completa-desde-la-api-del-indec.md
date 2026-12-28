---
madr: 4
id: '0451'
estado: 'aceptado'
fecha: 2026-12-23
cinturon: 'transversal'
indice: 'ITCIS'
archivos: ['scripts/indec_api.py', 'scripts/datos_gob.py', 'scripts/vida_cotidiana.py', 'tests/test_indec_api.py']
relacionado: ['0383', '0417', '0418', '0445', '0457']
ambito: 'Fuentes · el último trimestre de la EPH sale de la API del INDEC, y una demora aislada de esa API se reintenta'
origen: 'Revisión de la API del INDEC pedida por Juan el 23-dic-2026: «fijate lo del indec más en detalle […] hacele análisis, mantenimiento».'
---

# ADR-0451 — La EPH se completa desde la API del INDEC

## Contexto y planteo del problema

ADR-0418 dejó la EPH en la copia de datos.gob.ar porque el 2-nov-2026 las dos fuentes llegaban al mismo trimestre.
El 23-dic-2026 ya no: la API del INDEC tiene el tercer trimestre de 2026 y la copia sigue en el segundo. En los 41
trimestres comunes, empleo, desocupación y subocupación demandante son iguales al decimal que publica el INDEC.

Además, el 17-dic-2026 un único timeout de la API en el IPC mandó el resto de ese proceso a la copia, dos meses
atrás en el EMAE: la serie terminó en −1,74 y la card en −1,2, y el gate G3 la marcó.

## Factores de decisión

- Que el trimestre entre cuando lo publica el INDEC.
- No perder historia: la API arranca en 2016 y la copia en 2003.
- Que una demora corta no cambie de fuente la mitad de la corrida.

## Opciones consideradas

1. Completar la copia con los trimestres que sólo tiene la API, y reintentar una vez.
2. Pasar la EPH entera a la API.
3. Esperar a la copia.

## Decisión

**Opción 1.** `datos_gob.get` lee la copia y le suma los trimestres posteriores de `mercado_trabajo_eph` (total de 31
aglomerados). Si alguno de los últimos ocho trimestres comunes difiere más que el redondeo, no se cose. Si la API no
responde, queda la copia; un token rechazado falla, como en ADR-0417. Toda lectura de la API se reintenta una sola
vez ante un timeout, un corte de conexión o un 5xx.

De paso, la desocupación del artefacto intermedio se guarda en % (decía 0,1 por 7,9).

**Pendiente con la edición de diciembre.** Toca `ocupacion_eph` y `subocupacion_demandante`, pero `indicadores` va
vacío y sus fichas no lo cuentan todavía: las fichas son código compartido con la edición mensual publicada
(noviembre), y Juan pidió el 23-dic-2026 que este cambio no la toque. Al publicar diciembre hay que completar
`indicadores`, anotar el cambio en las dos fichas y corregir el rótulo de fuente del IPC, que todavía dice «vía
datos.gob.ar».

### Consecuencias

- `ocupacion_eph` pasa de +0,4 a −0,9 puntos contra 2023 (44,6% contra 45,5%) y su componente de 104 a 91. Con el
  resto igual al 23-dic-2026, el ITCIS pasa de 102,8 a 100,9, en la misma banda. La cuenta y los pesos no cambian.
- El reintento no evita el bloqueo si falla otra fuente: el 17-dic también faltaron anclas del panel (G7).

### Confirmación

`tests/test_indec_api.py`: suma el trimestre sin pisar ni perder historia, respeta el límite, no cose si no coincide,
vuelve a la copia si la API cae, falla con token rechazado y reintenta una demora aislada.

## Pros y contras de las opciones

- **Opción 1.** A favor: dato vigente e historia completa. En contra: el trimestre nuevo viene con un decimal.
- **Opción 2.** En contra: se pierden los trimestres anteriores a 2016.
- **Opción 3.** En contra: la card queda un trimestre atrás del organismo.

## Más información

El 23-dic-2026 la API tiene dos servicios más que el 2-nov: electrodomésticos y tendencia de negocios del comercio.
No se incorporan acá.
