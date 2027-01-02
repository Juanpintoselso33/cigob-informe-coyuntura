---
madr: 4
id: '0461'
estado: 'aceptado'
fecha: 2027-01-02
cinturon: 'transversal'
indicadores: [recaudacion, resultado_primario, actividad_tributaria, apertura_comercial]
archivos: ['scripts/recaudacion_economia.py', 'scripts/imig_hacienda.py', 'scripts/macro.py', 'scripts/gestion.py', 'scripts/descargar_series.py', 'tests/test_recaudacion_economia.py', 'web/src/lib/fichas.ts']
relacionado: ['0021', '0127', '0421', '0443', '0462']
ambito: 'Fuentes · el último mes de la recaudación sale de la planilla de prensa de Economía'
origen: 'Juan, 2-ene-2027: completar noviembre antes de pasar la vista previa de la edición de diciembre.'
---

# ADR-0461 — La recaudación del último mes sale de la planilla de Economía

## Contexto y planteo del problema

La recaudación de un mes se publica el primer día hábil del siguiente. El Monitor la leía de datos.gob.ar, que
copia el cuadro semanas después: noviembre de 2026 salió el 1-dic y al 2-ene la API seguía en octubre. Con eso la
edición de diciembre iba a salir con tres tarjetas macro en octubre. Una de ellas, el resultado primario, ya
tenía noviembre por ADR-0443 y sólo le faltaba el denominador.

## Factores de decisión

- Que el dato entre el día del comunicado.
- Que sea el mismo número que después trae la API.
- Que una falla de la planilla no deje al indicador sin dato.

## Opciones consideradas

1. El cuadro mensual de prensa de la Dirección Nacional de Investigaciones y Análisis Fiscal (Economía).
2. La planilla anual de ARCA (`serie2026.xls`).
3. Seguir con la API.

## Decisión

**Opción 1.** `scripts/recaudacion_economia.py` completa siete series: subtotal de la DGI, subtotal de la Aduana,
total, IVA de la DGI, créditos y débitos, derechos de exportación, y derechos de importación con tasa de
estadística. Rige la regla de ADR-0443: la historia sigue en la API, y la planilla suma sólo los meses posteriores
si los que tienen en común coinciden (0,1 %). Se agrega que no puede quedar un mes vacío entre las dos.

La planilla se descarta si falta una fila o si DGI, Aduana y seguridad social no suman el total.

### Consecuencias

| Indicador | Antes (octubre) | Con noviembre |
|---|---|---|
| Recaudación (base real, 100 = 4T-2023) | 95,1 | 90,2 |
| Resultado primario | 6,53 % | 6,34 % |
| IVA y cheque | −4,67 % | −2,69 % |

La alícuota efectiva del comercio exterior (gestión) usa dos de esas series y también pasa a noviembre: 6,72 %.

### Confirmación

`tests/test_recaudacion_economia.py`. El 2-ene-2027 se leyeron las once planillas de 2026 y se compararon con la
API en todos los meses comunes: 217 valores, ninguno difiere en más de 0,1 %.

## Pros y contras de las opciones

- **Opción 1.** A favor: trae las siete series con la misma apertura que la API, incluido el subtotal de la DGI. En
  contra: un lector más que mantener.
- **Opción 2.** En contra: no trae el subtotal de la DGI ni cuánto de combustibles e internos cobra la Aduana, así
  que no se puede reconstruir exacto.
- **Opción 3.** En contra: el atraso es de más de un mes.
