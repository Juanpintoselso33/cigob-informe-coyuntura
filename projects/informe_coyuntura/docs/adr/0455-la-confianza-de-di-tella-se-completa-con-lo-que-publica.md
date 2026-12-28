---
madr: 4
id: '0455'
estado: 'aceptado'
fecha: 2026-12-28
cinturon: 'vida'
indice: 'ITCIS'
archivos: ['scripts/descargar_series.py', 'scripts/vida_cotidiana/collectors/utdt_icc.py', 'data/vida/utdt_publicado.json', 'tests/test_utdt_publicado.py']
relacionado: ['0242', '0345', '0454']
ambito: 'ITCIS · `icg_utdt` e `icc_utdt` · qué se usa cuando la planilla de la UTDT no se puede leer'
origen: 'Di Tella rechaza al colector desde el 23-dic-2026 y diciembre ya estaba publicado. Juan, 28-dic-2026: «2» (buscar los valores en sus informes y gacetillas públicas).'
---

# ADR-0455 — La confianza de Di Tella se completa con lo que la universidad difunde

## Contexto y planteo del problema

El sitio de la UTDT pide una verificación de navegador y responde 403 al colector. Su `robots.txt`
no permite a los programas bajar `/download.php`, donde están las planillas, pero sí leer las
páginas de resultados. El Monitor quedó en noviembre con diciembre ya difundido.

## Opciones consideradas

1. Cargar a mano, con cita y enlace, el valor que la universidad difunde.
2. Bajar las planillas con un lector externo.
3. Quedarse con el último mes leído.

## Decisión

Opción 1. `data/vida/utdt_publicado.json` guarda cada valor con su fuente. Se usa sólo si la planilla
falla por la red y sólo agrega meses posteriores; cuando la planilla vuelve a leerse, manda ella. La 2
va contra lo que pide el sitio.

**Pendiente con la edición de diciembre.** Toca `icg_utdt`, pero `indicadores` va vacío y la ficha no lo cuenta
todavía: las fichas se ven también en la edición mensual publicada (noviembre), como en ADR-0451. Al publicar
diciembre hay que completar `indicadores` y anotar en la ficha de `icg_utdt` que diciembre (1,94) se tomó de lo que difunde la universidad, con dos decimales.

### Consecuencias

- Buena: la edición de diciembre lleva la confianza de diciembre.
- Mala: es manual, un valor por mes, hasta que el sitio se deje leer. El aviso de ADR-0454 lo recuerda.
- El índice líder no se carga: la universidad revisó octubre hacia abajo (noviembre, 117,68, «cae
  2,66%», contra 123,10 difundido antes) y sumar un mes a la serie vieja mostraría una caída falsa.
