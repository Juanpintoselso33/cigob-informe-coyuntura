---
madr: 4
id: '0448'
estado: 'superado'
nota_estado: 'SUPERSEDIDO por el [ADR-0450](0450-nafta-y-luz-vuelven-a-guardarse-sin-publicarse.md) el 2026-12-18 (se publicó antes de llevarle la propuesta a Luis y Diego; nafta y luz vuelven a guardarse sin publicarse)'
fecha: 2026-12-12
cinturon: 'vida'
indice: 'ITCIS'
indicadores: [consumo_naftas, consumo_electricidad, consumo_supermercados, motorizacion_total, ratio_motos_autos, consumo_carnes_total, consumo_carne_vacuna]
archivos: ['scripts/vida_cotidiana/collectors/consumo_indices.py', 'scripts/generar_informe.py', 'scripts/vida_cotidiana/main.py', 'scripts/descargar_series.py', 'scripts/itvc.py', 'scripts/publicar.py', 'scripts/validacion_externa.py', 'scripts/panel_validacion.py', 'scripts/gate_calidad.py', 'scripts/procedencia_anclas.py', 'config.py', 'web/src/lib/fichas.ts', 'web/src/lib/descripciones.ts', 'web/src/lib/datos.ts', 'web/src/lib/formulas.ts', 'web/src/lib/seo.ts', 'tests/test_consumo_indices.py']
relacionado: ['0163', '0224', '0373', '0447', '0450', '0459']
superado_por: ['0450']
ambito: 'Cinturón de impacto social · ITCIS · dimensión Consumo'
origen: 'Luis, audio del 12-dic-2026: «incorporar, sin cambiar los ponderadores ni nada, el tema de combustible […] poner en esa dimensión el consumo de naftas y de electricidad». Juan, el mismo día: «hacé la propuesta e implementamos».'
---

# ADR-0448 — Nafta y luz entran a «Consumo»

## Contexto y planteo del problema

La dimensión «Consumo» del ITCIS (ADR-0373) mide supermercados, carne y la compra
de vehículos (`motorizacion_total`, `ratio_motos_autos`). Mide cuántos autos se
compran pero no cuánto se los usa, y no mide ningún servicio básico en volumen.
Luis pidió sumar el consumo de nafta y de electricidad a esa dimensión sin cambiar
los ponderadores. Las dos series ya se bajan cada noche desde ADR-0447, guardadas
y sin publicar.

Las dos eran, además, anclas del panel de validación externa del ITCIS (ADR-0163).
Una estadística no puede validar un índice del que es componente.

## Factores de decisión

- «Sin cambiar los ponderadores»: el peso de la dimensión (0,0790) y el de las
  demás dimensiones no se tocan.
- Misma forma que el componente vecino: la motorización ya resolvió estación y
  escala con acumulado móvil de 12 meses por habitante y base 4T-2023.
- El panel de validación tiene que seguir con cuatro volúmenes físicos que no
  integren ningún índice.

## Opciones consideradas

1. Entrar con 10% cada una dentro de la dimensión, con cesión proporcional del resto.
2. Entrar con el peso de la motorización (~11%) cada una.
3. Subir el peso de la dimensión para hacerles lugar.

## Decisión

**Opción 1.**

- `consumo_naftas`: ventas al mercado interno de naftas (Secretaría de Energía),
  litros por habitante en 12 meses. `consumo_electricidad`: demanda eléctrica
  residencial (CAMMESA), kWh por habitante en 12 meses. Población: la misma serie
  del INDEC que usa la motorización.
- Card en el nivel, serie en índice base 100 = promedio de las ventanas que
  terminan en el 4T-2023, igual que `motorizacion_total` (ADR-0224). Las arma
  `consumo_indices.py` con lo que guardó el colector de consumo; no hay descarga
  nueva. Más consumo = mejor. Rige el techo de 140.
- Pesos internos: nafta 0,10 y luz 0,10. Los cinco de antes, ×0,80 y redondeados a
  cuatro decimales cerrando en 1,0 con el supermercado: supermercados 0,5542,
  motorización 0,0878, motos por auto 0,0710, carne total 0,0435, carne vacuna
  0,0435. Cada una nueva pesa 0,79% del índice.
- Panel de validación: salen `electricidad_residencial` y `ventas_naftas`; entran
  el GNC (ENARGAS, `364.3_GNCGNC__3`) y la yerba mate al mercado interno (INYM,
  leída de `data/vida/consumo/yerba_mercado_interno.json`). El factor común del
  ITCIS queda con gas residencial, transporte de pasajeros, GNC y yerba.

Medido al 12-dic-2026 con el dato a octubre: nafta 225,0 litros por habitante
(índice 92,9, por debajo de la base desde 2024); luz 1.546 kWh por habitante
(índice 100,1, recuperó lo que bajó en 2024).

### Consecuencias

- El ITCIS cambia poco: 1,58% del índice pasa de los cinco componentes de antes a
  los dos nuevos.
- Cambian las correlaciones publicadas del panel de validación del ITCIS, porque
  cambian dos de las cuatro series del factor común.
- **No va hacia atrás** (decisión de Juan, 12-dic-2026). Nafta y luz integran el
  índice desde 2026-12 (`itvc.VIGENTES_DESDE`). Para un período anterior no son
  card ni componente y la dimensión renormaliza a los pesos de antes, así que el
  mes publicado y el archivo, que se rearman con el método vigente (ADR-0359), no
  cambian. La reconstrucción mensual («Cómo va la película») usa en cada mes los
  componentes que integraban el índice ese mes.
- La luz depende del clima: la ventana de 12 meses saca la estación, no un año
  entero más caluroso. Lo dice su ficha.

### Confirmación

`tests/test_consumo_indices.py`: forma del cálculo, base, falla ruidosa, pesos de
la dimensión y que ninguna estadística del panel sea componente de un índice.

## Pros y contras de las opciones

- **Opción 1.** Pro: cumple «sin cambiar los ponderadores» a nivel de dimensión y
  sigue la regla de cesión proporcional de ADR-0328. Contra: 10% es una elección,
  no una estimación.
- **Opción 2.** Pro: iguala al componente vecino. Contra: el supermercado cae más
  y pierde el lugar central que le dio ADR-0225.
- **Opción 3.** Contra: cambia ponderadores, que es lo que Luis pidió no hacer.

## Más información

ADR-0447 (los colectores), ADR-0224 (la forma de la motorización), ADR-0163 (el
panel de volúmenes físicos), ADR-0373 (la dimensión «Consumo»).
