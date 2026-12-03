# Claude Code Context For This Repo

Canonical operating guide for Claude Code in this repo. Codex reads
`AGENTS.md` (same directory) — keep both in sync; this file is
the source of truth, `AGENTS.md` points back here.

## Do not bulk-load `.claude/skills/`

`.claude/skills/` has ~40 SKILL.md files, almost all BMAD (`bmad-*`):
product-planning workflows (PRD, architecture, brainstorming, epics/stories,
UX). **They are not relevant to the day-to-day work in this repo**, which is
data engineering on `projects/informe_coyuntura/` (Python collectors,
scoring, tests) — not product/PRD building. Do not scan or consider them per
turn. Only read a specific `SKILL.md` if the user explicitly invokes BMAD or
a named workflow by name.

`.claude/skills/informe-coyuntura.md` is a quick reference, not the source of
truth; when in doubt prefer `projects/informe_coyuntura/README.md`,
`docs/adr/`, and the tests over anything hand-summarized in a skill file.

## Repo overview

Monorepo for CIGOB/UBA political analysis tools.

- `projects/informe_coyuntura/`: data collectors, scoring (paramétricas
  ITCM/ITCG/ITVC/ITCP), report generation, versioned outputs, Astro web app.
  This is where nearly all active work happens.
- `web/`: legacy static site. **Not the deploy target.**
- `.github/workflows/`: daily data pipeline (`data-pipeline.yml`, 00:00 ART,
  commits as `github-actions[bot]`). GitHub Pages was retired in July 2026 and
  there is no `pages.yml` anymore. **The site deploys through Vercel, which
  builds every push to `main`** (production: `https://informe.cigob.org/`;
  since 7-oct-2026 `cigob-informe-coyuntura.vercel.app` redirects there, ADR-0342; the Astro app under
  `projects/informe_coyuntura/web/` is what it builds). Per-deploy
  `…-<hash>.vercel.app` URLs sit behind a login wall, so they are useless for
  showing anything to the user — always check the production alias.

Read the nearest `README.md` before changing a project; project docs have
the operational detail, the root README is just an entry point.

## Local environment: Mac and tower

The command blocks in this file are written for the **Mac** (zsh, project venv)
— that is the machine this checkout lives on. On the tower they are the same
commands under PowerShell with a plain `python`. Four things to know about the
Mac — set up and verified 2026-08-13:

- **Python.** There is no `python` on the PATH (Homebrew ships `python3`, with
  nothing installed in it), so every block below calls `.venv/bin/python`
  explicitly. The project venv is `projects/informe_coyuntura/.venv`, built with
  uv on **Python 3.12** to match the CI; `source .venv/bin/activate` also works
  if you prefer a bare `python`. To rebuild it:

  ```bash
  cd projects/informe_coyuntura
  uv venv --python 3.12 .venv
  uv pip install --python .venv/bin/python -r requirements.txt
  ```

- **Web.** `node_modules` is installed under `projects/informe_coyuntura/web/`.
  `npm run build` · `npm run preview -- --port 4321`.
- **BigQuery.** `bigquery_export.py` (last step of every data run, ADR-0180)
  authenticates with `GOOGLE_APPLICATION_CREDENTIALS` in CI and with gcloud ADC
  locally. The gcloud SDK is installed (Homebrew cask, on the PATH) and the
  **ADC is set up** (verified 2026-08-14: a manual run exported all tables to
  `cigob-analytics.informe_coyuntura` without warnings). The `gcloud` CLI
  itself has no logged-in account and does not need one — the scripts go
  through the Python SDK. If the export ever starts failing with credential
  errors, re-run `gcloud auth application-default login` against project
  `cigob-analytics`.
- **Permissions.** A tree copied from the tower can arrive with directories at
  `555` — no write bit even for the owner. Editing existing files works, but
  creating them does not, which breaks `uv venv`, `npm install`,
  `git worktree add` and, worst of all, **`git add`** (`insufficient permission
  for adding an object to repository database .git/objects`, which only shows
  up once the work is already done). If a directory ever loses its write bit:

  ```bash
  find . -type d ! -perm -u+w -exec chmod u+w {} +
  ```

### `.env`: eight credentials, and one trap that fails silently

`projects/informe_coyuntura/.env` holds eight credentials (BA Transporte ×2,
Presupuesto Abierto, ACLED ×2, ACLED-UBA ×2, `INDEC_API_TOKEN`).
**`INDEC_API_TOKEN` expires every 6 months** (next: 2027-05-01) — regenerate it at
api.indec.gob.ar → «Gestionar la cuenta», then update both `.env` and the repo
secret (ADR-0417). A rejected token fails loudly on purpose; the EMAE cards go stale. It is gitignored, copied to each
machine by hand, never versioned. Nothing loads it for you — there is no
python-dotenv in `requirements.txt`, the scripts read `os.environ` directly, and
the CI injects the same names from GitHub secrets. Locally you export it
yourself:

```bash
set -a; source ./.env; set +a
```

**The trap** (hit 2026-08-14, cost one aborted pipeline run): the file arrived
from the tower with **CRLF** line endings, so `source` leaves a trailing `\r` on
*every* value. The tokens go out malformed, the source rejects the auth, and the
collector **falls back to cache without saying anything** — the run completes,
the gate passes, and you publish yesterday's data believing it is fresh. The
only hint is `command not found: ^M` scrolling past at the top.

Converted to LF and locked down to `600` on the Mac. Before trusting any file
that a shell has to `source`, check it:

```bash
file .env                    # must NOT say "with CRLF line terminators"
```

And when running the pipeline by hand, verify the credentials landed before
burning 20 minutes on a run that will quietly use cache:

```zsh
# zsh (the Mac's shell): ${(P)v} is its indirect expansion; in bash it is ${!v}
set -a; source ./.env; set +a
for v in BA_TRANSPORTE_CLIENT_ID PRESUPUESTO_ABIERTO_TOKEN ACLED_USERNAME INDEC_API_TOKEN; do
  [ -n "${(P)v}" ] || echo "FALTA $v"
done
```

The same warning applies to anything else copied over from the tower — check
first, don't assume.

## Reglas del tablero que se rompen solas

Dos reglas de metodología que ya están decididas en ADRs y que **igual se
violan** cada vez que alguien agrega o toca un indicador. Van acá porque el
lugar donde estaban —los ADR— se lee *después* de escribir el código, y para
entonces ya está roto.

- **O integra el índice, o no es card.** ADR-0153 dio de baja la categoría
  "indicador de contexto" y ADR-0216 tuvo que volver a aplicarla: un indicador
  que se publica como card y no puntúa vuelve a existir por omisión, cayendo en
  el `else` de `publicar.py` que le pone la nota de contexto. Si el dato hace
  falta pero no debe puntuar, va **dentro** de la explicación de otra card —como
  el total de carnes en la matriz A×B— o a `VIDA_OCULTOS`, nunca como card
  propia. `tests/test_cierre_pymes.py` lo verifica para todo el cinturón.
- **Un indicador tiene que medir lo que su nombre dice.** Dos casos reales:
  `mortalidad_pymes` midió producción industrial durante trece meses
  (ADR-0218), y la ficha de proteína animal definía un compuesto de tres carnes
  mientras el índice puntuaba la vacuna sola (ADR-0217). En los dos, el rótulo
  público era correcto y el contenido no — y nadie lo detectó porque ningún gate
  compara un nombre con su fuente. Antes de dar por bueno un indicador que ya
  existe, verificá de qué serie sale.

- **Si cambia el indicador, cambia la ficha — y hay tres guardas que lo
  exigen** (ADR-0220). Un cambio de datos que deja atrás el texto que lo
  describe ya no se puede mergear: `tests/test_la_ficha_no_se_queda_atras.py`
  falla si un indicador publicado no tiene ficha, si la ficha declara un
  organismo distinto del que el colector realmente usó, o si un ADR aceptado
  nombra un indicador y su ficha no registra el cambio. La tercera es la que
  hace el trabajo: escribir el ADR *es* el disparador, no hay nada que
  recordar. Y una guarda que no se probó rompiéndola no se sabe si guarda: un
  extractor con un `\s*` greedy hizo pasar varias sin mirar nada.

  Y al romperla, **borrá el bytecode antes de correr**: un `__pycache__` viejo
  hace que pytest ejecute la versión anterior del módulo y el resultado no dice
  nada sobre la mutación — pasa igual, y parece que la guarda no la agarra.

  ```bash
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests -q -k <guarda>
  ```

Y una que aplica a cualquier fuente nueva: **el rezago se mide, no se copia del
documento**. El informe de fuentes de PyMEs afirmaba 45-60 días de demora y son
~3 meses; el de la carne daba por descontada una serie histórica que no existe.
Antes de fijar un tope en `MAX_DIAS`, mirá hasta qué mes llega la fuente de
verdad — si no, el gate empieza a marcar demoras falsas o, peor, deja pasar un
indicador congelado.

## Working rules

- Spanish for user-facing prose/docs unless the surrounding file is English.
- Never version secrets.
- `.claude/`, `AGENTS.md`, `_bmad/`, `.superpowers/sdd/`, `docs/superpowers/`
  are assistant context, not product source — but they **are versioned**
  since 2026-08-05, so a fresh clone arrives with the working setup instead
  of an empty `.claude/`. Treat them as setup, not as deliverables: they
  don't need ADRs, tests, or pipeline runs. What stays ignored is anything
  per-machine (`.claude/settings.local.json`) or regenerable
  (`.superpowers/sdd/*.diff` — reproducible with `git diff <sha1>..<sha2>`).
  Secrets never go in any of them; `projects/informe_coyuntura/.env` stays
  ignored and must be copied to each machine by hand.
- Versioned outputs (`output/`, `scripts/vida_cotidiana/data/`) are
  intentional (audit trail) — don't delete tracked ones as "generated
  noise." Reverting *uncommitted, stale/inconsistent* local regenerations
  (e.g. a snapshot that mixes new code with an unrefreshed cache) is fine —
  the nightly pipeline regenerates them correctly. See git history around
  2026-07-09 for a worked example of the difference.
- Before editing, run `git status --short`; don't clobber unrelated local
  changes — this repo regularly has more than one thing in flight
  (`git add -p` / precise hunk-splitting when a file has your change mixed
  with someone else's WIP).
- `git pull --rebase` before pushing — the nightly bot commits to main and a
  plain push will be rejected as non-fast-forward.
- **Never `git add -A` / `git add .` in this repo — stage files explicitly.**
  **On the tower** the checkout lives inside OneDrive, and OneDrive restores
  stale copies of the generated snapshots (`web/src/data/informe.json`,
  `data/historico/indicadores.json`) over the good ones: they show up as
  modified with a *today* mtime but *yesterday's* `generated_at` inside, and
  no script wrote them. A blanket `add` then commits that stale snapshot over
  the cron's fresh one and it deploys. Verified twice on 2026-07-27, once by
  falling into it (fixed in `c6c0b6c`). The Mac checkout
  (`~/dev/trabajo/CIGOB/`) is **not** under OneDrive, so that specific hazard
  doesn't apply there — the rule still does, because the repo regularly has
  more than one thing in flight.
  - Tell-tale: `git status` dirty on generated files nobody regenerated.
  - If it happens, the cron's version is the good one — recover it with
    `git checkout <commit-with-bot-snapshot> -- <file>` and check that
    `generated_at` matches the nightly run, not your manual one.
- **`overrides.css` no puede dar por sentado el `display` de `dashboard.css`.**
  Una regla `grid-template-columns` sobre un contenedor que `dashboard.css` deja
  en `display: flex` es **inerte**: no falla, no avisa, y el reparto lo sigue
  decidiendo el `flex-basis`. Así estuvo meses la grilla de los cuatro cinturones
  saliendo 3+1 en desktop, con una regla puesta justamente para arreglarla
  (verificado 2026-08-21). Antes de escribir grilla en `overrides.css`, mirá qué
  `display` le pone `dashboard.css` a ese selector.
- **Toda funcionalidad nueva del sitio lleva su huella en GA4** (pedido de Juan,
  7-oct-2026). Antes de dar por terminado algo que la gente usa —un botón, un
  popup, un filtro, una descarga—, revisá si manda su evento con `track()` de
  `web/src/lib/analytics.ts`, como ya hacen `ver_ficha`, `ver_cinturon` y los
  `muro_*` del muro de acceso (ADR-0342). Nombres en snake_case, y **nunca datos
  personales** (mail, nombre, teléfono): GA los prohíbe; a lo sumo, si se dejaron.
  Un parámetro nuevo sólo sirve en los informes si además se da de alta como
  dimensión personalizada en GA (Administrar → Definiciones personalizadas).
- Validate with the narrowest useful command: `.venv/bin/python -m pytest
  tests/ -k ...`, `npx tsc --noEmit`, `npm run build` — not a full pipeline re-run
  unless the task actually needs fresh live data.
- Design/methodology decisions go in `docs/adr/` (ADRs) — they're
  maintained, unlike `docs/archivo/cinturon_*.md`/`.docx`, which are
  read-only design specs from before implementation (moved into
  `docs/archivo/` 2026-07-12; see AGENTS.md history if that distinction
  matters for the task).

## ADRs: formato MADR v4, e ids que NO se renumeran

`docs/adr/` sigue **MADR v4** en castellano desde 2026-07-31.
Frontmatter YAML + esqueleto `Contexto y planteo · Factores de decisión ·
Opciones consideradas · Decisión (+ Consecuencias, Confirmación) · Pros y
contras · Más información`. `docs/adr/README.md` documenta el formato.

- **Los números de ADR son identificadores estables**: se citan cientos de veces
  desde `scripts/`, `tests/`, `web/` y artefactos generados como
  `output/procedencia_anclas.json`. No se renumeran ni se fusionan archivos.
- **Los ids van entre comillas** (`id: '0012'`, `relacionado: ['0036']`). Sin
  comillas YAML 1.1 los lee como octal: `0012`→10, `0036`→30, y la referencia
  apunta a otro ADR sin que falle nada. Costó 38 filas del índice en silencio.
- El índice del README y las relaciones inversas **se generan**:
  `.venv/bin/python scripts/adr_coherencia.py`. No editar la tabla a mano.
- `tests/test_adr_format.py` es el gate: frontmatter, vocabulario cerrado de
  `estado`, bidireccionalidad, índice sincronizado y que todo ADR citado desde
  código exista.
- Si se reescribe el CUERPO de ADR existentes, verificar que no se perdió
  ninguna cifra ni identificador — ningún otro test mira el contenido:

  ```bash
  .venv/bin/python scripts/adr_migracion.py huella --git 5390885 > base.json
  .venv/bin/python scripts/adr_migracion.py verificar base.json
  ```

  `5390885` es el último commit anterior a la migración.

## Publishing data "now" instead of waiting for the nightly cron

**First question, every time: does this change touch one cinturón or more
than one?** Answer that before running anything — it decides which of the
two paths below to use. Getting this wrong in either direction costs real
time: guessing "full pipeline" for a one-cinturón change burns ~20 min doing nothing
useful; guessing "just this collector" when multiple cinturones are
genuinely stale produces false G3 gate failures that look like real bugs.

**Before any of the sequences below**: the collectors need the eight
credentials exported (`set -a; source ./.env; set +a` — see the `.env` section
above). Without them the fetches fail auth and every collector falls back to
cache *silently*: the run finishes, the gate passes, and you publish stale data.

**One cinturón touched (the common case — a single collector/indicator
fix)**: scope it, don't touch the others at all.

```bash
cd projects/informe_coyuntura
.venv/bin/python scripts/<colector_del_cinturon>.py       # macro.py | politica.py | gestion.py | vida_cotidiana/main.py
.venv/bin/python scripts/descargar_series.py --indicador <nombre>   # only if series/backfill also changed
.venv/bin/python scripts/validacion_externa.py            # only if the change touched BANDAS_* or added/changed an indicator SERIES of a parametric index
.venv/bin/python scripts/generar_informe.py
.venv/bin/python scripts/publicar.py
.venv/bin/python scripts/sensibilidad.py
.venv/bin/python scripts/fichas/generar.py --todos        # pytest cruza las fichas contra el snapshot
.venv/bin/python scripts/gate_calidad.py
.venv/bin/python -m pytest tests -q
.venv/bin/python scripts/bigquery_export.py               # espeja la corrida en BigQuery (ADR-0180)
```

`validacion_externa.py` reconstructs each index's historical series from the
indicator series + current bands to correlate against external benchmarks
(EPU, Merval, riesgo país, ICC) — publicar.py embeds those r values in the
public snapshot. Band recalibrations and new monthly series change that
reconstruction, and no gate checks validation freshness: skip the script and
the published r values stay stale without anything failing.

`descargar_series.py --cinturon <nombre>` / `--indicador <nombre>` (added
2026-07-09) touch only that scope — the other cinturones'/indicators'
series are left completely untouched, not just unchanged-by-coincidence, so
they can't drift out of sync with their own already-fresh cards.
`--indicador` merges into the existing CSV (preserves every other
indicator's rows). Skip `descargar_series.py` entirely if the change didn't
touch series/backfill data at all (e.g., just unblocking a collector's live
fetch). The individual collector scripts are already naturally scoped by
cinturón (separate scripts); none takes a per-indicator flag yet.

**More than one cinturón genuinely stale, or unsure**: run the **full
pipeline in one continuous sequence**, same order as
`.github/workflows/data-pipeline.yml`:

```bash
cd projects/informe_coyuntura
.venv/bin/python scripts/macro.py
.venv/bin/python scripts/politica.py
.venv/bin/python scripts/gestion.py
.venv/bin/python scripts/vida_cotidiana/main.py
.venv/bin/python scripts/vida_cotidiana.py
.venv/bin/python scripts/descargar_series.py
.venv/bin/python scripts/validacion_externa.py
.venv/bin/python scripts/generar_informe.py
.venv/bin/python scripts/publicar.py
.venv/bin/python scripts/sensibilidad.py
.venv/bin/python scripts/fichas/generar.py --todos
.venv/bin/python scripts/gate_calidad.py
.venv/bin/python -m pytest tests -q
.venv/bin/python scripts/bigquery_export.py               # espeja la corrida en BigQuery (ADR-0180)
```

Do not run collectors piecemeal in a way that leaves *some* cinturones
freshly re-fetched and others not — cards and series get fetched at
different moments from live sources that can shift in between, which fails
`gate_calidad.py`'s G3 check (card ≠ last series point) on indicators that
have nothing to do with the actual change. This looks like a real bug and
isn't — verified 2026-07-09 (rem_ipc_12m/iai/desregulacion_normativa all
"failed" from staleness alone, passed clean once run atomically). Don't
rabbit-hole into "why don't these match" for indicators outside the task's
scope; run the full sequence again instead. Set the expectation up front
(~15-20 min).

**Never run pytest in the same checkout while a manual pipeline is running.**
The test guardian (`tests/conftest.py`, ADR-0179) snapshots every versioned
output at session start and, if a file changes mid-session, blames the test
that was running and **restores the snapshot** — so a collector's fresh output
gets silently overwritten with the old one. Hit 2026-10-10: `politica.py` wrote
the new `iaf_transferencias`, a parallel pytest put the nightly's value back,
and the gate caught card ≠ series. The nightly is immune (steps are
sequential); a manual run is not. Run manual pipelines and anything else
(web edits, pytest) in **separate worktrees**, or strictly one after the other.

**After ANY manual pipeline run (full or scoped), before pushing**: run
`.venv/bin/python -m pytest tests -q` in addition to `gate_calidad.py` — the real CI
runs both as separate sequential gates (G1-G3/G6 via gate_calidad.py, G4-G5
via pytest). `gate_calidad.py` passing does NOT mean the pytest
reconciliation tests pass: the gate checks structure, freshness and
card-vs-series, while invariants like the indicator count or every indicator
having a label in `web/src/lib/datos.ts` live only in pytest.

Commit + push the resulting `output/`/`web/src/data/` changes **to `main`**,
staging files explicitly (see the working rules above). Pushing to `main` is
what makes Vercel rebuild; it is not a duplicate of the nightly cron.

Then finish the job per **Definition of done** below. A pipeline run that ends
in a commit has changed nothing the user can see.

## Dos caras: el informe mensual y el seguimiento diario (ADR-0347)

Desde el 7-oct-2026 el Monitor se publica en **dos proyectos de Vercel**:

| URL | Qué muestra | Desde dónde |
|---|---|---|
| `https://informe.cigob.org/` | **El informe del mes**: el código y la **metodología** de `main`, con los datos cortados al fin del mes publicado (`archivo.py datos`, ADR-0359; antes, el snapshot de la última corrida del mes tal cual). Con muro. | Rama `mensual`, que arma `.github/workflows/mensual.yml` |
| `https://cigob-seguimiento-a941210feb.vercel.app/` | **El seguimiento diario** (interno, no se difunde, `noindex`): `main` tal cual, con los datos de cada noche. Sin muro. | `main` (proyecto `cigob-seguimiento-a941210feb`) |

- **Un dato nuevo se verifica en el diario, no en `informe.cigob.org`**: ahí recién
  aparece cuando se publica el mes siguiente.
- **Un cambio de diseño, de texto o de MÉTODO se ve en los dos**: cada push humano a
  `main` (y cada cambio pedido desde claude.ai) rearma la rama `mensual` rehaciendo el mes
  publicado con el código y la metodología nuevos, igual que su foto en `/archivo/`
  (ADR-0359). Un cambio de pesos o de bandas llega a informe.cigob.org en ese mismo
  rearmado; un dato nuevo, no (los datos están cortados al mes). Las corridas del bot no
  la rearman, y no hace falta.
- **Publicar el mes**: Actions → «Informe mensual» → Run workflow con `publicar=true`
  (mes vacío = el anterior). Elige la última corrida cuyo `period` es ese mes, la etiqueta
  `mensual-AAAA-MM` y rearma la rama. Un mes ya etiquetado no se pisa. El día fijo de
  publicación está pendiente; cuando se decida, va un `schedule` en ese workflow.
- **Ojo**: el mes publicado y los del archivo se leen con el método **vigente**, así que
  un cambio de método mueve también los números de meses ya publicados (decisión de Juan,
  16-oct-2026: «son cambios metodológicos»).

## Definition of done: the live site, not the commit

**This project exists to show data on a web page. A number that is in a commit
and not on the page is not delivered.** Before telling the user something is
ready, the whole chain has to hold:

    code → snapshot (`web/src/data/informe.json`) → `npm run build`
         → **merged/pushed to `main`** → Vercel deploy → **the number actually
           read on the DAILY site** (`cigob-seguimiento-a941210feb.vercel.app`; `informe.cigob.org`
           is the frozen monthly photo, see "Dos caras" above)
         → `bigquery_export.py` → la corrida queda en el archivo histórico

Verifying a link in the middle does not authorise saying "done".

**Toda corrida de datos termina en BigQuery, no en el commit.** El nocturno lo
hace solo (último paso de `data-pipeline.yml`); **una corrida manual no**. Las
tablas de snapshot se acumulan por `generated_at`, así que lo que no se sube ese
día queda afuera del archivo. Si publicaste a mano, corré `bigquery_export.py`.
Es idempotente: re-correr la misma corrida no duplica. Ver ADR-0180.

Se recupera **sólo si el snapshot quedó commiteado**:
`scripts/bigquery_backfill.py` reconstruye corridas viejas desde git y las
escribe con el código de hoy (ADR-0209; así se rellenaron las 206 corridas
anteriores al 6-ago-2026). Lo que no tiene commit no se puede recuperar.

Dos cosas al consultar el archivo:

- **Filtrá por `corridas.origen = 'cron'`** si querés la evolución del dato. La
  mayoría de las corridas archivadas no son del nocturno: son republicaciones
  y regeneraciones de desarrollo, y sin filtrar un mes con mucho trabajo manual
  parece un sismo.
- **`corridas.score_global` no se lee de corrido** a través de un cambio de
  perímetro. Para eso está la vista `corridas_comparables`. Y ojo: corrige el
  perímetro, **no la metodología** — recalibraciones de bandas y cambios de
  indicador siguen adentro, así que comparar cinturones entre meses lejanos
  mide tanto el método como la coyuntura.

- **A feature branch is invisible.** Work on a PR branch never reaches the site.
  If the user is waiting to see a change, the branch has to be merged to `main`.
  If there is a real reason to hold it, say so **up front and explicitly**
  ("this stays in the PR and will NOT show on the web until we merge") — never
  report "pushed" and let them find out by looking at an unchanged page.
- **Check production, not the intermediate artefact.** Fetch
  `https://informe.cigob.org/` (add `?cb=<n>` to dodge cache; the old
  `vercel.app` alias now answers with a 308 redirect)
  and grep for the new value. The Vercel MCP (`list_deployments`) confirms
  READY/ERROR and the commit SHA of the deploy that is actually live.
- Verifying that a value landed in `output/validacion_externa.json`, or in the
  snapshot, or that the build passed, are all *necessary and insufficient*. The
  same mistake in miniature: a value can be computed and published to the
  intermediate JSON while `publicar.py` never surfaces it to the page.
- **Long PRs get expensive**: the cron commits generated snapshots to `main`
  nightly, so an unmerged branch accumulates conflicts in
  `output/cache/*.json`, `output/series/*.csv`, `web/src/data/*.json`. Resolve
  them by taking the cron's fresh data and **re-running the pipeline** (see the
  section above), not by hand-picking a side.

## Avisos del pipeline: el issue registra, Slack notifica

Son dos capas y hacen cosas distintas. **No sacar ninguna pensando que la otra
alcanza.**

- **Issue de GitHub** con etiqueta `pipeline-caido`: se abre en la primera
  falla, acumula un comentario por corrida y **se cierra solo** cuando una
  vuelve a publicar. Es el registro.
- **`#monitor-alertas` en el Slack de CiGob** (ex `#alertas`, `scripts/aviso_slack.py`): es la
  notificación. Del 22 al 24-ago-2026 el pipeline falló tres noches seguidas,
  la web sirvió datos del 21, y el issue se abrió y se cerró a las 3 de la
  mañana sin que nadie lo viera.

**Un hilo por problema (ADR-0309).** Cada problema tiene clave estable y un
mensaje raíz: aparece → mensaje nuevo; sigue → se edita la raíz («lleva N
corridas»), sin mensaje nuevo en el canal —salvo un 🔴, que cada tres corridas
responde en el hilo también al canal, porque una edición no notifica (ADR-0357); se resuelve → la raíz pasa a ✅ y
se responde en el hilo («✅ se resolvió…»). Esa respuesta sale **también al
canal sólo si el problema era 🔴** (incluye «la corrida nocturna vuelve a
publicar»); la de un 🟡 queda en el hilo (ADR-0350). Del 12 al
14-sep-2026 el mismo 🟡 salió tres noches como tres mensajes y, al arreglarse,
no dijo nada. El estado vive en la **cache de Actions**, no en git: una corrida
caída no commitea y es la que abre el hilo. Una corrida caída sólo cierra el
hilo `corrida`, nunca las degradaciones (esa noche no se midieron).

**Todo aviso nombra el producto** («🟡 *Monitor del Plan de Gobierno — …*») y
dice **qué ve la gente** en la web y **qué hacer**, con el rótulo de la card de
`datos.ts`, no la clave interna (pedido de Juan, 14-sep-2026).

Los avisos, y ninguno se manda porque sí:

| Cuándo | Qué dice |
|---|---|
| La corrida falló **o la cancelaron** | 🔴 el paso, **la prueba que falló con su assertion**, cuántas corridas caídas seguidas lleva, qué colectores sí anduvieron y qué snapshot está sirviendo producción |
| Publicó pero degradada de forma inesperada | 🟡 con el indicador y el motivo. Si 3 o más indicadores fallan con el mismo error de código, **un solo** 🟡 con la lista de cards. Una fuente caída entera o un presupuesto agotado, recién en la **tercera** corrida seguida |
| Un colector registró una incidencia `[COTEJO_MANUAL]` (publique o no) | 🟡 o, dentro del 🔴, una sección aparte de las causas con tope propio, salvo las de `COTEJO_SE_RESUELVE_SOLO`. Qué incidencias existen y cómo se corrige cada una: sección "Avisos de datos que requieren cotejo manual" de `projects/informe_coyuntura/README.md` |
| Publicó pero **no quedó en BigQuery** (o falta `GCP_SA_KEY`) | 🟡 con el error del export, la pista (facturación suspendida, clave vencida) y cómo se recupera con `bigquery_backfill.py`. El paso corre con `continue-on-error`, así que sin este aviso el workflow sale en verde: pasó el 9 y 10-sep-2026 |
| Cualquiera de los anteriores deja de pasar | La raíz editada a ✅ y una respuesta en el hilo; la respuesta sale al canal sólo si era 🔴 |

El 🔴 y el cuerpo del issue salen del **mismo parser** (`aviso_slack.py`, modos
`fallo` y `reporte`): un solo lugar que sabe leer un log de corrida, dos
formatos. Si hace falta que el aviso diga algo nuevo, se toca ahí — duplicarlo
en bash dentro del YAML es la forma segura de que Slack y el issue terminen
contando cosas distintas (ADR-0270).

**La regla que mantiene vivo el canal: sólo lo accionable.** Un "todo bien"
diario entrena a la gente a ignorar al bot, y el día que diga 🔴 tampoco lo van
a leer. Por eso una corrida limpia **no manda nada**, y los deploys y el CI en
verde no entran a propósito: ya están en GitHub y en Vercel.

Y por eso `DEGRADACION_ESPERADA` en `aviso_slack.py` calla a SAIJ: bloquea a
los runners por IP casi todas las noches, ya está investigado y la política es
refrescar a mano. Alertarlo haría ruido en una semana. **Antes de sumar una
fuente a esa lista, verificá que su degradación sea realmente conocida y
decidida** — la lista existe para lo que ya se resolvió no mirar, no para
silenciar lo que molesta.

Lo mismo para los cotejos: `COTEJO_SE_RESUELVE_SOLO` calla en Slack (no en el
log ni en el issue) las incidencias cuyo propio texto dice que se resuelven
solas y que ya están fuera del cálculo. Hoy tiene una sola: «AEA muda»
(ADR-0334). Cada entrada lleva el ADR que la decidió, y el motivo tiene que
seguir diciendo «fuera del cálculo» y «se resuelve solo»: si AEA vuelve al
perímetro, el texto cambia y el aviso vuelve a sonar. Misma regla: nada entra
a esa lista sin estar decidido.

**Menos ruido (ADR-0350).** Medido el 8-oct-2026, 52 de las 91 notificaciones
del canal no pedían nada. Además del ✅ sin broadcast para los 🟡 y de la lista
de cotejos callados:

- **Una causa, un aviso.** Si 3 indicadores o más (`UMBRAL_CAUSA_COMUN`) fallan
  en la misma corrida con el mismo error de código —mismo error sin rutas,
  números ni el nombre concreto que falta—, sale un solo 🟡 «N indicadores no
  se actualizan por el mismo error de código», con los nombres de las cards.
  El 22-sep un `config` roto había mandado 21 🟡 y 21 ✅.
- **Lo que suele arreglarse solo espera.** Una fuente caída entera (exit=2) o
  un colector sin tiempo llegan al canal recién en la tercera corrida seguida
  (`UMBRAL_CORRIDAS_FUENTE`); antes quedan en el log. Si vuelven antes, no se
  dice nada.

Lo que sí grita en la primera corrida: **un error que NO es de red**. Esa última clase es la que se
disfraza de "fuente caída" y congela una serie sin que nada falle: pasó con
`icg_utdt`, cuatro días (ADR-0175). `tests/test_aviso_slack.py` prueba el
clasificador, y sobre todo prueba lo que NO tiene que avisar.

Dos reglas para tocar el parser o el workflow (ADR-0270):

- **Una guarda alimentada con un formato que producción no produce no prueba
  nada, y no hace ruido al no probarlo.** El log que lee el parser lo escribe un
  `tee` dentro del runner, con los comandos en crudo (`::notice::`), no como
  GitHub los renderiza (`##[notice]`): el fixture del test tiene que salir de ese
  archivo.
- **`if: failure()` no cubre un job cancelado**, y GitHub cancela el job cuando
  toca `timeout-minutes`. Va `failure() || cancelled()`.

Los secretos (`SLACK_BOT_TOKEN`, `SLACK_CANAL_ALERTAS`, `SLACK_CANAL_INFORME`)
están en el repo del informe. Los canales requieren invitar al bot a mano.

### El Monitor en `#monitor-de-proyecto-de-gobierno` (ex `#informe-de-coyuntura`, `scripts/aviso_informe.py`)

Ese canal es de **discusión**, no de avisos: tuvo **8 mensajes humanos en 60
días**. Un resumen diario serían ~30 por mes contra ~4: el bot hablando el 88%
del tiempo. Por eso hace dos cosas y ninguna es un resumen diario:

1. **Un mensaje fijo que se actualiza en su lugar.** `chat.update` no notifica,
   así que la foto de hoy está siempre arriba y no genera un mensaje nuevo.
   **Hay que fijarlo a mano una vez** — la app no pide `pins:write` a propósito,
   porque agregarlo obliga a reinstalarla y rotar el token para un solo clic.
2. **Un mensaje nuevo sólo si algo se movió**: cambió el riesgo dominante o su
   cinturón, un cinturón cambió de estado, se prendió la alerta multicinturón,
   o el score global se movió ≥ `UMBRAL_SCORE`. Un score que se mueve unas
   décimas porque se actualizó un indicador **no avisa**: eso es el resumen
   diario entrando por la ventana.
3. **El vigía (ADR-0446):** en el mismo mensaje, cada card y cada dimensión que
   cambió de color, o cuya tensión se movió ≥ `UMBRAL_TENSION` (1,5 de 10) sin
   cambiar de color, con el rótulo de `datos.ts`, el valor y el mes del dato. Tope
   de `TOPE_CARDS` cards por mensaje. La primera noche sin cards en el estado no
   avisa nada.

`output/estado_slack.json` guarda el ts del mensaje fijo y el estado anterior, y
**está en el `git add` de la corrida**. Si quedara afuera, el runner arrancaría
cada noche sin el ts y publicaría un mensaje nuevo en vez de editar. Por eso el
paso va **antes** de commitear, no después.

## Cambios pedidos desde claude.ai (ramas `claude/…`)

Desde el 1-oct-2026, Luis y el equipo piden cambios al Monitor conversando en
claude.ai, a través del conector de la landing (`cigob-landing`, herramientas
`monitor_*`, código en `src/lib/monitor.ts` y `monitor-reglas.ts`). Cada pedido abre un PR desde
`claude/…` y `.github/workflows/cambios-desde-claude.yml` **lo mergea solo**:
corre pytest, tsc y el build y, al terminar, mergea pase lo que pase (decisión
de Juan del 6-oct-2026: con aprobación previa el conector «no tiene gracia»).
Si algo falló, lo comenta en el PR y avisa **en el momento** en
#monitor-alertas (`scripts/aviso_cambio_claude.py`): pruebas/tipos/build en
rojo, deploy de Vercel caído o página que no carga, corrida de datos fallida,
cálculo/bandas/cards tocados, o un cambio grande (más de 5 archivos o 300
líneas). Cada aviso dice quién lo pidió, qué cambió y el link al PR; lo que
pasa después del merge va en el hilo del primer aviso. Un cambio de texto que
pasa todo no avisa nada. El script es autónomo y se corre desde la versión de
`main` anterior al merge: el job que lo corre tiene el token.

Dos reglas para no culpar a un cambio por lo que no hizo (ADR-0350):

- **El 🔴 de pruebas sólo nombra lo que el cambio rompió.** Cada cambio guarda
  con qué pruebas rojas quedó `main` (artifact `estado-avisos-cambios`; no se
  corre pytest de nuevo) y el siguiente compara contra eso. Si un cambio cae
  encima de pruebas que ya estaban rojas y no rompe nada propio, no hay 🔴:
  hay **un** 🟡 «main tiene N pruebas en rojo de antes» que cada cambio nuevo
  edita («lleva N cambios encima») y que se cierra cuando un cambio pasa todo
  o la corrida nocturna pasa pytest (ésta no corre tipos ni build: esas fallas
  las limpia el próximo cambio en verde). El 8-oct, #61 y #62 habían recibido
  un 🔴 por pruebas que rompieron #59 y #60.
- **El tope de deploys de Vercel no es una falla.** Si el status del commit
  dice que fue el tope diario del plan («rate limited»), sale un 🟡 aparte,
  uno por tope: la gente ve la versión anterior, no hay nada que deshacer y se
  libera solo (con la hora, si el status la da). Si el status no se puede
  leer, el 🔴 de siempre.

- Si el cambio toca algo fuera de `web/src/` (cálculo, config, datos, ADRs),
  lanza además `data-pipeline.yml`.
- Lo único que frena el merge: `.github/`, cualquier `.env` y
  `web/src/data/` (generado). Las etiquetas `texto`/`metodo` quedaron como
  información, no como compuerta.
- Validar corre el código del PR **sin permisos de escritura**; publicar
  arranca en otra máquina y mergea con `--match-head-commit`. No juntarlos en
  un job: hasta `fichas.ts` es código que el build ejecuta.
- Las fichas en markdown se regeneran después del merge, en un commit aparte
  del bot directo a main. Se generan en un job **sin secretos ni escritura**
  (`fichas`) y las commitea otro (`fichas-commit`) que no ejecuta nada del repo
  y aborta si el commit tocaría algo fuera de `output/fichas/*.md`. Regla del
  workflow: el job que ejecuta código del repo no tiene secretos, y el que los
  tiene sólo corre `aviso_cambio_claude.py` tal como estaba en main **antes**
  del merge. `tests/test_aviso_cambio_claude.py` lo verifica.
- La fase de merge/avisos (`publicar`) va en un grupo de concurrencia global
  (`cancel-in-progress: false`): dos pedidos seguidos ya no se pisan el
  artifact `estado-avisos-cambios`. La corrida de datos se lanza con
  `-f pedido=<PR>` y se busca por su nombre («Corrida de datos del pedido N»,
  `run-name` de `data-pipeline.yml`), no por hora.

### Estado del pedido en el PR: el contrato que lee el conector

Cada PR de un pedido tiene **un solo** comentario de estado, escrito por
`github-actions[bot]`, que se crea y se **edita** (no se acumulan). El conector
lo lee para contestar «¿ya se ve?». Un comentario con la marca escrito por otro
usuario no cuenta. Formato exacto:

````
<!-- estado-pedido -->
✅ Mergeado. Ya se ve en el seguimiento diario (…). La corrida de datos está en curso (unos 40 minutos).

```json
{
  "merge": "ok",
  "deploy_diario": "ok",
  "corrida": {"estado": "en_curso", "url": "https://github.com/…/actions/runs/…",
              "snapshot_publicado": null, "generated_at": null},
  "motivo": null,
  "actualizado": "2026-10-16T15:00:00+00:00"
}
```
````

| Campo | Valores | Qué significa |
|---|---|---|
| `merge` | `ok` · `fallo` · `pendiente` | `fallo` lleva el porqué en `motivo`: la guarda de archivos lo frenó (`"bloqueado: …"`), GitHub no dejó mergear tras 6 intentos, o la publicación se canceló en la cola |
| `deploy_diario` | `ok` · `fallo` · `rate_limited` · `pendiente` · `desconocido` | El status de Vercel del proyecto **cigob-seguimiento** y un 200 de `https://cigob-seguimiento-a941210feb.vercel.app/`. `pendiente` = no terminó en 10 min; `desconocido` = no hubo status |
| `corrida.estado` | `no_aplica` · `no_despachada` · `en_curso` · `ok` · `fallo` · `cancelada` · `timeout` | Sólo si el pedido tocó algo fuera de `web/src/`. `timeout` = se dejó de seguir a los 80 min (o se cortó el job que la seguía), no que la corrida haya fallado |
| `corrida.url` | URL o `null` | La corrida de `data-pipeline.yml` de este pedido |
| `corrida.snapshot_publicado` | `true` · `false` · `null` | Leído del estado, no del log: `true` si el paso «Commitear snapshot + caches a main» salió bien y el `generated_at` de main es posterior al arranque de la corrida; `false` si ese paso no salió bien; `null` si no se pudo saber |
| `corrida.generated_at` | ISO o `null` | El `generated_at` del snapshot en main al terminar la corrida |
| `motivo` | texto o `null` | Por qué `merge` es `fallo` |
| `actualizado` | ISO UTC | Última edición |

Lo escribe el modo `estado` de `aviso_cambio_claude.py`, que rechaza valores
fuera de esta tabla. Cambiar un campo o un valor rompe al conector: se cambia en
los dos repos a la vez. Slack sigue siendo el canal secundario, como antes.

## When a GitHub Actions run fails

**Don't reflexively call it "transient, just `gh run rerun`."** Check first:

1. `gh run view <run-id>` for the failed job/annotation.
2. If the annotation is generic infra-sounding (e.g. "job was not acquired by
   Runner...", empty step list, failed before checkout even ran) — that's a
   platform issue, not a workflow bug. Confirm, don't assume: fetch
   `https://www.githubstatus.com/api/v2/incidents.json` and check for an
   active Actions/runner incident overlapping the run's timestamps.
3. If the failure has real step output (build error, test failure, missing
   secret) — that's ours to fix, retrying won't help.

Only retry (`gh run rerun <run-id>`) after confirming it's actually
infra-side. Confirming takes two `gh api` calls and one fetch, and it is also
the answer the user needs to "why did it fail".

## Informe de Coyuntura quick reference

Start in `projects/informe_coyuntura/`. The run sequences are in "Publishing data
"now"" above; `publicar.py` writes `web/src/data/{informe,series}.json`.

Collector exit codes: `0` all fresh · `1` mixed fresh/cache · `2` all cache
(source failures).

Useful docs: `projects/informe_coyuntura/README.md`,
`docs/260523_proyecto_pais_estado_extraccion.md`, `docs/archivo/cinturon_*.md`
(diseño original, read-only), `docs/adr/README.md`.

### El informe en un solo archivo (`web/tools/emitir-artifact.mjs`)

Colapsa lo que dejó `npm run build` en un HTML único, interactivo y sin un solo pedido a la
red: las seis secciones, los gráficos de ApexCharts y las fórmulas de KaTeX. Sale a
`web/dist-artifact/` (ignorado) y no entra al build ni a CI.

```bash
cd projects/informe_coyuntura/web && npm run build
node tools/emitir-artifact.mjs            # completo  → 3,7 MB
node tools/emitir-artifact.mjs --lite     # ApexCharts por CDN, sin KaTeX → 2,6 MB
node tools/emitir-artifact.mjs --con-fichas
```

**Sirve para abrir y navegar, no para pegarlo en una conversación con un modelo.** El completo
son **1.511.640 tokens** y el lite 979.444: el completo no entra en la ventana de 1M de los modelos
actuales y el lite la ocupa casi entera. No hay poda que lo
arregle: el 83 % de cada página son las series en `<script>` inline y **una sola sección ya son
183.400 tokens**. Para ingesta están `output/informe.md` (2.627) y `output/fichas/*.md`
(121.507 las cuatro).

Tres cosas del emisor que no son obvias y que conviene no re-descubrir:

- **Acá no hay view transitions**, así que cada script de página se escribió dando por sentado
  que es el único documento y busca `cg-det-modal`, `cg-dim-groups` y compañía por id fijo.
  Apiladas, esas ids se repiten. La salida no es renombrarlas —el JS las tiene literales— sino
  **envolver cada módulo en una función cuyo parámetro se llama `document`** y está acotado a
  su sección: tapa al global dentro de ese scope y el código sigue sin enterarse. Por eso el
  emisor no parchea una sola línea de la lógica del informe.
- **Vite carga ApexCharts y KaTeX con `import()` dinámico**, que dentro de un `<script>` inline
  no resuelve contra nada. Los especificadores son literales, así que se reescriben a promesas
  ya resueltas contra globales. Y el runtime se emite como `type="module"` **y último**: como
  script clásico corría antes que las bibliotecas, y la primera sección que necesitara un
  gráfico al inicializarse se habría roto sin hacer ruido.
- **`hoisted.DJFWlTNo.js` es `@vercel/analytics`** y pide `va.vercel-scripts.com`. Resulta ser
  además la entrada declarada de Frontada y Metodología, que no hacen nada más — así que esas
  dos secciones se quedan sin entrada y no pierden nada. Un archivo que se reparte no puede
  fichar a quien lo abre.

El emisor **aborta** si queda una ruta sin empotrar, un `export` suelto, un `import()` relativo,
una llamada a un tercero o un ancla sin destino: "autocontenido" es su única promesa y no se
nota rota hasta que alguien lo abre sin servidor.
