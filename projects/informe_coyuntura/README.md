# Monitor del Plan de Gobierno

Colectores de datos para los cuatro cinturones publicados del marco CIGOB-Matus (Macro, Política, Impacto Social y Gestión) y generador del informe periódico. Espíritu de Época salió del tablero el 14 de agosto de 2026.

## Estado verificado al 14 de septiembre de 2026

| Cinturón | Dimensiones | Componentes nominales | Indicadores publicados (no suspendidos) |
|---|---:|---:|---:|
| Impacto Social | 6 | 19 | 18 |
| Macro | 6 | 15 | 15 |
| Política | 7 | 19 | 18 |
| Gestión | 5 | 14 | 13 |

El snapshot publica 64 indicadores. En el corte vigente, 63 tienen observación para puntuar; bloqueo sostenido se publica sin universo y no aporta al índice. Las definiciones nominales conservan tres
componentes suspendidos: sentimiento digital, judicialización y reestructuración
de organismos (apoyo empresario volvió al índice el 14-sep-2026, ADR-0310). No participan del cálculo; sus pesos internos
se redistribuyen entre los componentes activos de la dimensión. Los manuales
describen la estructura y el snapshot muestra la composición efectivamente usada.
La fecha de consulta no equivale a la fecha del dato ni garantiza que no exista
una publicación más reciente en otro canal del organismo.

Los cuatro cinturones se puntúan con índices paramétricos de dimensiones ponderadas
(**ITCM**, diseño original en `docs/archivo/cinturon_macro.md` — superado por los
ADRs 0009/0010/0021/0022/0053/0055, versión vigente en `scripts/itcm.py`, y **ITCG**, 5
dimensiones 35/25/15/15/10 del
doc 260702 — ver `docs/adr/0013-itcg-parametrica-gestion.md`; motor común en
`scripts/parametrica.py`). ITCM, ITCP e ITCG usan una escala 0–100; el ITCIS es
referencia compuesta: principalmente 4T-2023, con servicios públicos evaluados contra umbrales de carga sobre el salario (ADR-0235). El score global pondera los cuatro cinturones por fase del
mandato (`config.py`: fase temprana 25% parejo; consolidación 29/29/24/18).

Detalle por indicador —qué mide, fuente, transformaciones, límites—: las fichas
metodológicas de [`output/fichas/`](output/fichas), que `scripts/fichas/generar.py`
regenera desde `web/src/lib/fichas.ts` y el snapshot. El relevamiento fundacional de
fuentes, [`docs/260523_proyecto_pais_estado_extraccion.md`](docs/260523_proyecto_pais_estado_extraccion.md),
describe el estado a mayo de 2026 y se conserva como histórico.

**Documentación de arquitectura** (cómo funciona el sistema de punta a punta —
pipeline, motor paramétrico, web, operaciones): [`docs/arquitectura/`](docs/arquitectura/README.md).

**Auditoría integral y contraste externo (8-sep-2026):**
[`docs/auditorias/2026-09-08/`](docs/auditorias/2026-09-08/README.md).
Incluye censo de componentes y dimensiones, reparaciones de actualización,
comparación mensual con Di Tella y pendientes explícitos de fuente y método.
Las decisiones de diseño y metodología están en [`docs/adr/`](docs/adr/README.md).

## Instalación

```bash
git clone https://github.com/Juanpintoselso33/cigob-informe-coyuntura.git
cd cigob-informe-coyuntura/projects/informe_coyuntura
uv venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
```

Para el orquestador completo de vida cotidiana:

```bash
uv pip install --python .venv/bin/python -r scripts/vida_cotidiana/requirements.txt
```

## Ejecución de los colectores

Desde la carpeta `projects/informe_coyuntura/`:

```bash
.venv/bin/python scripts/macro.py
.venv/bin/python scripts/politica.py
.venv/bin/python scripts/gestion.py
.venv/bin/python scripts/vida_cotidiana/main.py
.venv/bin/python scripts/vida_cotidiana.py   # puente legacy, después de main.py
```

Cada colector corre de forma independiente. No es necesario correrlos todos.

## Generación del informe

```bash
.venv/bin/python scripts/generar_informe.py
```

## Web pública

La página pública del informe vive en `web/` (app Astro) y se publica en
`https://cigob-informe-coyuntura.vercel.app/`. Replica el
observatorio de klipea (CSS propio de CIGOB) y se alimenta del snapshot de datos.

Ciclo de actualización:

```bash
# 1. correr los colectores y regenerar el informe
.venv/bin/python scripts/generar_informe.py
# 2. armar el snapshot que consume la web (web/src/data/{informe,series}.json)
.venv/bin/python scripts/publicar.py
# 3. (opcional) previsualizar local
cd web && npm install && npm run build && npm run preview
# 4. commit del snapshot + push a main → Vercel buildea y deploya
# 5. espejar la corrida en el archivo histórico de BigQuery (ADR-0180)
.venv/bin/python scripts/bigquery_export.py
```

El paso 5 lo hace solo el pipeline nocturno, pero **una corrida manual no**: las
tablas de snapshot se acumulan por `generated_at`, así que lo que no se sube ese
día se pierde del archivo y no se puede reconstruir. Es idempotente — re-correr
la misma corrida no duplica.

`scripts/publicar.py` enriquece el cinturón de impacto social desde los artefactos
de `scripts/vida_cotidiana/data/`, agrupa las series en `series.json` y
sanitiza rutas locales en los campos `fuente`. Vercel construye la app Astro
desde `web/` con cada push a `main`. Detalle de diseño en
`docs/specs/2026-05-29-informe-coyuntura-web-design.md`.

## Outputs

| Archivo | Descripción |
|---|---|
| `output/cache/macro.json` | Último fetch válido del cinturón macro |
| `output/cache/politica.json` | Último fetch válido del cinturón político |
| `output/cache/gestion.json` | Último fetch válido del cinturón gestión |
| `scripts/vida_cotidiana/data/vida_cotidiana_*.json` | Output del orquestador de vida cotidiana |
| `output/informe.json` | Informe completo, schema v1.2.0 |
| `output/informe.md` | Informe markdown para Drive y reunión |

## Exit codes de los colectores

| Código | Significado |
|---|---|
| 0 | Todos los indicadores son datos frescos |
| 1 | Mezcla: algunos frescos, algunos del cache |
| 2 | Todos los indicadores vienen del cache (fallo total de fuentes) |

## Estructura del proyecto

```
projects/informe_coyuntura/
├── README.md                              # este archivo
├── requirements.txt                       # dependencias generales
├── data/
│   ├── gestion/manuales.json              # fallback Gestión (insumos del ITCG)
│   ├── gestion/privatizaciones.json       # etapas 0-4 por empresa (Ley Bases, BO)
│   ├── gestion/ajustes_itcg.json          # overrides del analista sobre el ITCG
│   ├── macro/ajustes_itcm.json            # overrides del analista sobre el ITCM
│   └── politica/manuales.json             # fallback Político
├── docs/
│   ├── 260520 Proyecto País...docx        # documento base de los 4 cinturones
│   ├── 260523_proyecto_pais_estado_extraccion.md  # relevamiento de fuentes, mayo 2026
│   ├── arquitectura/                      # arquitectura del sistema (flujo, contratos, operación)
│   ├── adr/                               # decisiones metodológicas
│   └── archivo/cinturon_*.md              # diseño original, sólo histórico
├── output/                               # outputs VERSIONADOS (ver nota abajo)
│   ├── cache/                            # último fetch válido por cinturón (fallback CI)
│   ├── informe.json / informe.md        # reporte generado
│   └── series/                           # CSVs de series por cinturón
└── scripts/
    ├── generar_informe.py
    ├── gestion.py                         # colector del cinturón de gestión
    ├── itcg.py                            # bandas y fórmula del ITCG gestión
    ├── itcm.py                            # bandas y fórmula del ITCM macro
    ├── parametrica.py                     # motor común de los índices paramétricos
    ├── macro.py                           # colector del cinturón macro
    ├── politica.py                        # colector del cinturón político
    ├── vida_cotidiana.py                  # puente legacy al orquestador global
    └── vida_cotidiana/
        ├── main.py                        # orquestador completo de impacto social
        ├── collectors/                    # bcra, indec_series, utdt_icc, cafam, ciccra, snic, salud, trends
        ├── config.py
        ├── data/                          # outputs crudos del orquestador (versionados)
        └── requirements.txt
```

> **Outputs versionados:** `output/` y `scripts/vida_cotidiana/data/` se versionan
> (no están en `.gitignore`) para que un colaborador tenga el reporte y los datos ya
> generados sin correr los colectores. Se regeneran corriendo los scripts; el pipeline
> diario (CI) los actualiza. Lo único que NO se versiona son deps/caches
> (`node_modules/`, `__pycache__/`) y el build web (`web/dist/`, que Astro
> regenera en cada build).

## Onboarding rápido

1. Leer `docs/260523_proyecto_pais_estado_extraccion.md` para el panorama completo de indicadores, fuentes y estado.
2. Leer los ADRs del cinturón en el que se vaya a trabajar (`docs/adr/README.md`)
   y el motor paramétrico correspondiente (`scripts/itcm.py`, `itcg.py`, `itcp.py`,
   `parametrica.py`). `docs/archivo/cinturon_*.md` es el diseño original
   pre-implementación — superado por los ADRs, no refleja el estado actual.
3. Correr los cuatro colectores y el orquestador de impacto social para verificar que las fuentes respondan.
4. Inspeccionar los outputs en `output/cache/*.json` (cada uno tiene indicadores, score y metadatos de extracción).

## Documentación vigente y exportaciones Word

La referencia actual está en los [manuales metodológicos](docs/manuales/README.md),
las fichas de la web y `output/fichas/fichas-*.md`. Los manuales describen el
método; las fichas Markdown incorporan el snapshot publicado y se regeneran
con el pipeline.

Los `.docx` de `output/fichas/` conservan la última versión enviada al equipo;
no se actualizan cada noche ni deben confundirse con el corte de la web.
Para preparar una nueva entrega, seguir el [procedimiento de fichas Word](scripts/fichas/README.md)
y verificarla contra su snapshot antes de enviarla.

Los documentos fechados en `docs/` y los diseños de `docs/archivo/` conservan
antecedentes del proyecto. El script `docs/template/build_all_docx.ps1` enumera
exportaciones históricas; no genera los cuatro manuales ni las fichas actuales.
La [plantilla institucional](docs/template/README.md) aporta formato, no datos.

## Patrones técnicos consolidados

- **Sesión POST en InfoLeg** (usado en `politica.py:fetch_ratio_dnu` y tres colectores de `gestion.py`): GET a la home para obtener `jsessionid`, extraer URL de acción del formulario con regex, POST con parámetros. La búsqueda es OR sobre tokens (no exacta); para aislar normas específicas usar vocabulario técnico exclusivo (ejemplo: "VPU" para RIGI).
- **CKAN HCDN** (3 indicadores en `politica.py`): `q=` realiza búsqueda full-text por tokens, no substring. Filtros con caracteres acentuados fallan por encoding; filtrar siempre del lado Python con `.lower()`.
- **datos.gob.ar series**: `https://apis.datos.gob.ar/series/api/series/?ids=<id>&format=json&limit=N&sort=desc`.
- **BCRA API v4.0**: requiere `verify=False` y `urllib3.disable_warnings()`. Los datos vienen en orden descendente; `detalle[0]` es el dato más reciente.

## Dependencias clave

```
requests>=2.31.0
xlrd==1.2.0          # Versión fijada por el proyecto; validar antes de migrar
beautifulsoup4>=4.12
pdfplumber>=0.10.0
pytrends>=4.9.2
```

## Avisos de datos que requieren cotejo manual

El pipeline envía al canal `SLACK_CANAL_ALERTAS` las incidencias `[COTEJO_MANUAL]` emitidas por los colectores, tanto si la corrida termina bien como si falla. Cada aviso identifica indicador, registro, problema y fuente; el mensaje incluye el enlace a la corrida. Repeticiones idénticas se agrupan dentro de esa corrida. Mientras no se corrija el dato, puede volver a avisar en la corrida siguiente. En el 🔴 de una corrida caída los cotejos van en una sección aparte de las causas de la falla, con presupuesto propio (5 causas y 3 cotejos, el resto en el run): muchos de una clase nunca esconden a la otra.

Una excepción, y sólo en Slack: las incidencias de `COTEJO_SE_RESUELVE_SOLO` (en `scripts/aviso_slack.py`) no se mandan al canal, porque su propio texto dice que se resuelven solas y el dato ya está fuera del cálculo. Hoy es una sola, «AEA muda» de `apoyo_empresario` (ADR-0334). Siguen en el log de la corrida y en el issue. Para sumar otra hace falta un ADR que lo decida (ADR-0350).

Qué más llega al canal y qué no, en corto (ADR-0309 y ADR-0350; detalle en la sección «Avisos del pipeline» del `CLAUDE.md` de la raíz):

- Tres indicadores o más que fallan con el mismo error de código son **un** aviso, no uno por indicador.
- Una fuente caída entera o un colector que se queda sin tiempo avisan recién en la tercera corrida seguida; un error de código avisa en la primera.
- Cuando un problema se resuelve, el mensaje original pasa a ✅. La respuesta «se resolvió» sale también al canal sólo si el problema era 🔴; si era 🟡, queda en el hilo.
- Los cambios pedidos desde claude.ai sólo se culpan por las pruebas que rompieron ellos; si `main` ya tenía pruebas rojas, hay un único aviso «main tiene pruebas en rojo» que se actualiza. El tope diario de deploys de Vercel avisa en 🟡 y aclara que no hay nada que deshacer.

El primer detector revisa fechas de sanción ausentes, `NA` o inválidas en el catálogo de HCDN. Solicita cotejar expediente o ley y registrar la fecha real con respaldo; no asigna la fecha de consulta ni modifica valores automáticamente. Otros colectores pueden registrar incidencias con `cotejo_manual.registrar`; esta infraestructura no detecta por sí sola todas las posibles inconsistencias. Sin incidencias, no genera avisos adicionales. Las pruebas del transporte usan un emisor simulado.

Incidencias que hoy avisan, y qué hace el colector mientras tanto:

| Incidencia | Qué pasa con el dato | Cómo se corrige |
|---|---|---|
| Sanción sin fecha o con fecha inválida en HCDN | `produccion_legislativa` no se calcula (sigue con caché); `eficacia_legislativa` conserva la fila sin cota temporal | Cotejar el expediente o la ley y cargar la fecha con su fuente en `data/politica/sanciones_fechas_verificadas.json`. Sólo sustituye fechas ausentes o inválidas; una fecha válida del catálogo nunca se reescribe |
| Acta de Diputados sin fecha legible | El acta no acredita cobertura; el walk queda incompleto y `bloqueo_sostenido` y `desafios_legislativos` no se refrescan | Cotejar la fecha en la página de votaciones y documentarla en `data/politica/actas_diputados_fechas_verificadas.json` |
| Conciliación judicial por vencer (5 días antes del tope de G2b, hoy 14) | `cobertura_judicial` se publica desde caché hasta el tope; después G2b corta la publicación | Ver la renovación de abajo |
| Más de 45 días sin cargar el alquiler de UdeSA – Mercado Libre (`alquiler_udesa_real`, ADR-0386) | La tarjeta conserva el último valor como desactualizado; el componente del índice queda con el último punto de la serie | Una vez por mes, leer el PDF de AMBA en udesa.edu.ar/indices-mercado-libre y correr `.venv/bin/python scripts/vida_cotidiana/cargar_alquiler_udesa.py --mes AAAA-MM --valor <interanual departamentos AMBA, %> --url <PDF> --frase "<frase textual>"`. Si el informe no trae la interanual de AMBA, `--mes AAAA-MM --sin-dato "<motivo>"`; no se interpola |
| Más de 10 días sin poder leer las planillas de carne de Agricultura (`consumo_carnes_total`, ADR-0392) | Las dos tarjetas siguen con el último mes leído y su fecha de lectura real; a los 45 días G2b frena la publicación | Ver si magyp.gob.ar volvió (se cayó del 24 al 28-dic-2026 y desde el 31-dic) o si las planillas cambiaron de dirección; en ese caso, corregir las URL de `collectors/consumo_carnes.py` |
| PDF del IVI ilegible tras 3 intentos | Sale de la cola; la serie sigue con los meses que sí se leyeron | Cotejar el informe a mano y cargarlo en `data/vida/ivi_serie.json`, o borrar su entrada de `fallidos` para reintentar |

Los dos registros de fechas verificadas nacen vacíos a propósito: cada entrada
lleva la URL del documento que la respalda, y sin entrada el dato no entra al
cálculo. No hay relleno automático.

### Renovar la conciliación judicial

La serie de `cobertura_judicial` sólo avanza hasta `revisado_hasta`
(`cobertura_judicial_movimientos.json`) y `revisado_el`
(`cobertura_judicial_bajas.json`); correr el colector no extiende esas fechas
(ADR-0298). Cuando faltan 5 días para el tope de G2b el colector avisa por
Slack. Renovar es verificar fuentes, no cambiar una fecha:

1. Bajar los CSV de designaciones y renuncias del Ministerio de Justicia y
   revisar el Boletín Oficial y el Consejo de la Magistratura desde la última
   fecha revisada.
2. Incorporar los movimientos nuevos a `movimientos` (con norma y fuente) y las
   bajas comprobadas a `eventos`.
3. Recién entonces fechar `revisado_hasta` y `revisado_el` con el día de la
   revisión. Si el padrón cambió, volver a conciliar los ajustes: el colector
   rechaza un padrón nuevo sin conciliación.
