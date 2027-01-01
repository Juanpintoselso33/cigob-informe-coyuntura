---
madr: 4
id: '0459'
estado: 'aceptado'
fecha: 2026-12-28
cinturon: 'vida'
indice: 'ITCIS'
indicadores: [consumo_naftas, consumo_electricidad]
archivos: ['scripts/vida_cotidiana/collectors/consumo_indices.py', 'scripts/generar_informe.py', 'scripts/vida_cotidiana/main.py', 'scripts/descargar_series.py', 'scripts/itvc.py', 'scripts/publicar.py', 'scripts/validacion_externa.py', 'scripts/panel_validacion.py', 'scripts/gate_calidad.py', 'scripts/procedencia_anclas.py', 'config.py', 'web/src/lib/fichas.ts', 'web/src/lib/descripciones.ts', 'web/src/lib/datos.ts', 'web/src/lib/formulas.ts', 'web/src/lib/seo.ts', 'tests/test_consumo_indices.py']
relacionado: ['0163', '0224', '0373', '0447', '0448', '0450']
ambito: 'Cinturón de impacto social · ITCIS · dimensión Consumo'
origen: 'Propuesta escrita de Luis del 26-dic-2026, con los pesos, y reunión del 28-dic-2026: sumarlas «sin cambiar la participación dentro de la paramétrica». Juan, 1-ene-2027: entran en la edición de diciembre.'
---

# ADR-0459 — Nafta y luz entran a «Consumo» desde diciembre

## Contexto y planteo del problema

ADR-0448 sumó nafta y luz a «Consumo» el 12-dic-2026 y ADR-0450 las sacó el 18 porque faltaba conversarlo. El
26-dic-2026 Luis mandó la propuesta con los pesos. «Consumo» registra cuántos vehículos se compran y no cuánto se
usan, y no tiene el volumen de ningún servicio básico.

## Factores de decisión

- El peso de «Consumo» en el índice (7,9%) y el de las demás dimensiones no cambian.
- Se conserva el orden entre los cinco componentes que ya estaban.
- Los meses ya publicados no cambian.

## Opciones consideradas

1. 10% de la dimensión cada una, con cesión proporcional de los cinco.
2. 5% cada una, con la misma cesión.
3. Que cedan sólo los dos componentes de vehículos.
4. Los siete con el mismo peso.

## Decisión

**Opción 1**, que es la que propone Luis.

- Pesos internos: supermercados 0,5542, motorización 0,0878, motos por auto 0,0710, carne total 0,0435, carne vacuna
  0,0435, nafta 0,10 y luz 0,10. Los cinco de antes van ×0,80.
- El cálculo es el de ADR-0448: acumulado de 12 meses por habitante, base 100 = 4T-2023, sobre lo que guarda
  ADR-0447.
- Rigen desde 2026-12 (`itvc.VIGENTES_DESDE`), sin recalcular hacia atrás: un mes anterior usa los cinco componentes
  con sus pesos de entonces (`itvc.INDICADORES_ANTES`).
- `cargar_series` no toma del snapshot los puntos de nafta y luz: el de diciembre había quedado en litros y kWh desde
  la primera incorporación, y la primera corrida lo leía como un índice de 140.
- En el panel de validación externa las reemplazan el GNC y la yerba, también desde 2026-12: un mes anterior que se
  rearma con este código conserva la luz y la nafta como contraste (`panel_validacion._panel_anterior`).
- Las dos fichas nuevas llevan `desde: "2026-12"` y una edición anterior no las muestra.
- La luz admite 150 días de antigüedad: al 28-dic-2026 el último dato es septiembre. El 10-dic la fuente mostró
  octubre y al día siguiente lo retiró.

**Pendiente con la edición de diciembre.** Las fichas de los cinco componentes que ceden no cuentan todavía el cambio
de peso, y la del índice sigue nombrando la electricidad y el combustible en el panel: son código compartido con la
edición publicada de noviembre. Al publicar diciembre hay que completarlas y sumar los cinco a `indicadores`.

### Consecuencias

- Con los datos del 28-dic-2026, «Consumo» pasa de 94,2 a 94,6 y el índice sube 0,03 puntos.
- Supermercados baja de 69,3% a 55,4% de la dimensión.
- Cambian las correlaciones del panel del ITCIS desde diciembre.
- La nafta incluye flotas de empresas y la luz depende del clima. Lo dicen sus fichas.
- Superposición medida entre los índices mensuales: nafta con luz −0,18; nafta con salario contra canasta −0,74 en
  niveles, es decir, en sentido contrario. La propuesta cita 0,70 y no se pudo reproducir.

### Confirmación

`tests/test_consumo_indices.py`: cálculo, pesos, vigencia en el índice, en el panel y en las fichas.

## Pros y contras de las opciones

- **Opción 1.** Pro: suma cero y mismo orden. Contra: el 10% es una elección, no una estimación.
- **Opción 2.** Pro: supermercados cede menos. Contra: cada una pesaría 0,4% del índice.
- **Opción 3.** Contra: «Consumo» baja a 91,8 sólo por el reparto.
- **Opción 4.** Contra: supermercados deja de ser el componente principal (ADR-0225) y «Consumo» sube a 99,2.

## Más información

ADR-0448 (la primera incorporación), ADR-0450 (la reversión), ADR-0447 (las series guardadas).
