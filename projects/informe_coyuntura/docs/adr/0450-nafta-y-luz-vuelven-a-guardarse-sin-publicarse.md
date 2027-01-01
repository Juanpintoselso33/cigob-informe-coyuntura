---
madr: 4
id: '0450'
estado: 'aceptado'
fecha: 2026-12-18
cinturon: 'vida'
indice: 'ITCIS'
indicadores: [consumo_naftas, consumo_electricidad, consumo_supermercados, motorizacion_total, ratio_motos_autos, consumo_carnes_total, consumo_carne_vacuna]
archivos: ['config.py', 'scripts/itvc.py', 'scripts/publicar.py', 'scripts/generar_informe.py', 'scripts/descargar_series.py', 'scripts/vida_cotidiana/main.py', 'scripts/validacion_externa.py', 'scripts/panel_validacion.py', 'scripts/gate_calidad.py', 'scripts/procedencia_anclas.py', 'web/src/lib/fichas.ts', 'web/src/lib/descripciones.ts', 'web/src/lib/datos.ts', 'web/src/lib/formulas.ts', 'web/src/lib/seo.ts']
relacionado: ['0163', '0373', '0447', '0448', '0459']
ambito: 'Cinturón de impacto social · ITCIS · dimensión Consumo'
origen: 'Juan, 18-dic-2026: «no había que subirlo»; elige volver al estado del ADR-0447 y llevarles una propuesta a Luis y Diego.'
---

# ADR-0450 — Nafta y luz vuelven a guardarse sin publicarse

## Contexto y planteo del problema

El ADR-0448 (12-dic-2026) sumó el consumo de nafta y de electricidad por habitante a la
dimensión «Consumo» del ITCIS, con 10 % de la dimensión cada una, y se publicó en el
seguimiento diario desde esa noche. No tenía que publicarse todavía: el pedido de Luis era
para conversarlo, y la incorporación tenía que llegar antes como propuesta a Luis y Diego.
Además Luis pidió sumarlas «sin cambiar los ponderadores», y el 10 % de cada una les restaba
peso a supermercados, carne y vehículos.

## Decisión

Se revierte el ADR-0448 entero (commits 56938308, cd0fbe0d, 0406b455, 908d0fff y c60aa4af):
la dimensión «Consumo» y el ITCIS vuelven a sus componentes y pesos anteriores, y nafta y
luz vuelven a ser series que se bajan y se guardan cada noche sin publicarse (ADR-0447),
listas para cuando se acuerde cómo entran.

### Consecuencias

- El seguimiento diario deja de mostrar las dos cards y el ITCIS vuelve a calcularse sin
  ellas desde la primera corrida con este cambio. Entre el 12 y el 18-dic-2026 el valor
  publicado del ITCIS las incluyó.
- El informe del mes no cambia: el de noviembre nunca las tuvo (el ADR-0448 las contaba
  desde diciembre).
- La forma de incorporarlas (con qué peso y si cambian o no los ponderadores) va como
  propuesta a la reunión con Luis y Diego.
