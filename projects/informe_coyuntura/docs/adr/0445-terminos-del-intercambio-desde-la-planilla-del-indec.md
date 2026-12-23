---
madr: 4
id: '0445'
estado: 'aceptado'
fecha: 2026-12-01
cinturon: 'macro'
indicadores: [terminos_intercambio]
archivos: ['scripts/terminos_intercambio.py', 'tests/test_terminos_intercambio.py', 'web/src/lib/fichas.ts']
relacionado: ['0360', '0443', '0451']
ambito: 'Fuentes · el último trimestre de los términos del intercambio sale de la planilla del INDEC'
origen: 'Revisión del rezago de la edición de noviembre (Luis, 1-dic-2026). Pedido de Juan: «arreglá los conectores».'
---

# ADR-0445 — Términos del intercambio: el último trimestre sale de la planilla del INDEC

## Contexto y planteo del problema

La card lee la serie trimestral `82.2_ITI_2004_T_27` de la API de datos.gob.ar, que copia la planilla del INDEC
con atraso. El INDEC publicó el tercer trimestre de 2026 el 3-nov (`sh_indices_comext_04.xls`), pero al 1-dic la
API seguía en el segundo. La edición de noviembre salió con abril, siete meses de rezago, uno más que octubre.

## Factores de decisión

- Que el trimestre entre cuando lo publica el INDEC.
- No coser dos fuentes que digan cosas distintas.
- Que una falla de la planilla no deje la card sin dato.

## Opciones consideradas

1. Completar la API con los trimestres que la planilla ya trae (como el fiscal, ADR-0443).
2. Pasar todo a la planilla.
3. Usar la variación mensual del cuadro 5 del ICA.

## Decisión

**Opción 1.** `terminos_intercambio.completar_con_indec` lee la planilla y suma a la API sólo los trimestres
posteriores a su último dato. Si en los últimos ocho trimestres que tienen las dos el índice difiere más de 0,1 %,
o si la planilla no se puede leer, queda la API, con un aviso en el log.

El cotejo es de los últimos ocho trimestres porque en 2018 la API trae una versión vieja de la serie (hasta 22
puntos menos que la planilla vigente). Eso no toca la card, calibrada desde el cuarto trimestre de 2023.

### Consecuencias

- El tercer trimestre de 2026 entra con 143,86 (el segundo era 144,09).
- La edición de noviembre ya está congelada (ADR-0444): el trimestre llega a partir de la de diciembre.

### Confirmación

`tests/test_terminos_intercambio.py`: completa el trimestre que falta sin pisar la API, no cose si no coinciden y
vuelve a la API si la planilla no se lee. Rompiendo el cotejo o el completado, las pruebas fallan.

## Pros y contras de las opciones

- **Opción 1.** A favor: el dato llega cuando sale y la historia no cambia. En contra: un lector más.
- **Opción 2.** En contra: con la diferencia de 2018 cambiaría la historia de la serie sin necesidad.
- **Opción 3.** En contra: es una variación interanual, no el índice en nivel que usa la escala; sería un cambio
  de método.

## Más información

Planilla: https://www.indec.gob.ar/ftp/cuadros/economia/sh_indices_comext_04.xls
