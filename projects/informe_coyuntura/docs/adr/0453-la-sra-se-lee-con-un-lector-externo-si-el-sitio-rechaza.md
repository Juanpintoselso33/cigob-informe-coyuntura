---
madr: 4
id: '0453'
estado: 'aceptado'
fecha: 2026-12-28
cinturon: 'politica'
indice: 'ITCP'
indicadores: [apoyo_campo]
archivos: ['scripts/politica.py', 'tests/test_politica_apoyo_campo.py']
relacionado: ['0310', '0384', '0454']
ambito: 'ITCP · card `apoyo_campo` · lectura del sitio de la Sociedad Rural Argentina'
origen: 'El sitio de la SRA empezó a rechazar al colector y quedó sin ver un comunicado del 23-dic. Juan, 28-dic-2026: «1» (codificar la nota y sumar el lector al colector).'
---

# ADR-0453 — La SRA se lee con un lector externo si su sitio rechaza al colector

## Contexto y planteo del problema

El sitio de la SRA pide una verificación de navegador y responde 403 al colector, desde GitHub y desde la
Mac. Su `robots.txt` permite la lectura. El inventario quedó comprobado al 18-dic y la nota del 23-dic sobre
la venta del predio no se detectó. Sin comprobación, la serie del campo se detiene en ese mes (ADR-0310).

## Opciones consideradas

1. Leer con Keenable sólo cuando el sitio responde 403.
2. Revisar el sitio a mano antes de cada edición.

## Decisión

Opción 1. Se usa el acceso sin clave de Keenable, que lee el listado y las notas en el momento. Si el sitio
vuelve a responder, se lee directo como siempre. Una página con error, cortada o servida de una copia vieja
cuenta como que la cámara no respondió: no da el inventario por comprobado.

### Consecuencias

- Buena: el inventario vuelve a comprobarse todos los días y no se pierden comunicados.
- El valor no cambia: la nota del 23-dic le habla a la Justicia y no cuenta.
- Mala: depende de un tercero, con un límite de uso por IP que puede cambiar.
