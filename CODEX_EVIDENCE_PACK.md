# Aarogya Darpan Codex Evidence Pack

**Build:** Aarogya Darpan 0.1.0 prototype  
**Evidence date:** 2026-12-04  
**Purpose:** Summarize implemented stages, analytical methods, model behavior, and verification evidence in this workspace.

## Product scope

Aarogya Darpan is a local-first pharmacovigilance analytics and learning prototype. It combines a deterministic synthetic clinical-trial dataset with an optional bounded import of public, de-identified openFDA FAERS report fields. Its UI supports signal exploration, data-quality exercises, model scorecards, a review queue, a synthetic-count forecast, an educational Naranjo questionnaire, and a Dojo learning flow.

The implementation is an educational prototype, not a validated clinical system, medical device, causality engine, or production pharmacovigilance platform. A signal means an association worth review. A FAERS co-report does not establish that a product caused an event, and the FAERS denominator is reports rather than treated patients.

## Stages implemented

| Stage | Implementation in this build | Evidence locations |
| --- | --- | --- |
| M0–M1: foundation and synthetic study | DuckDB schema, two-arm deterministic study generator, configurable planted events, CSV exports, reproducible seed | `sql/01_schema.sql`, `generator/cli.py`, `config/planted_signals.yaml` |
| M2: real-world report ingestion | Bounded, resumable openFDA drug-event loader. Normalizes report, drug role, reaction term, age, sex, seriousness; avoids narrative text; records import and pagination state | `loaders/openfda.py`, `sql/01_schema.sql` |
| M3: analytical methods | Source-aware 2×2 tables, PRR, continuity-corrected ROR and interval, chi-square, simplified IC, instability flag, configurable signal flag; time cutoff and median synthetic onset | `sql/02_views.sql`, `sql/03_scoreboard.sql` |
| M4–M7: review and learning slice | Method comparison scoreboard, seeded DQ fault injection with issue truth, learning queue and attempts, ten-question educational Naranjo scoring | `sql/04_dq.sql`, `generator/chaos.py`, `api/main.py`, `web/src/main.jsx` |
| M9–M11: initial models | Leakage-aware synthetic AE count forecast and transparent human-review triage ranking, with stored seed, cutoff, model version, explanations, and metrics | `models/forecast/accrual.py`, `models/recommenders/triage.py`, `sql/01_schema.sql` |
| Frontend and local release | React/Vite analytical UI; ECharts charts and optional 3D rendering; search, date filters, theme, URL state, API proxy; one-command local launcher | `web/src/main.jsx`, `web/src/styles.css`, `web/vite.config.js`, `start_aarogya_darpan.ps1`, `run_local.py` |

Stage numbering follows the supplied architecture plan; M8 and later planned capabilities are not claimed as complete here.

## Methods and models used

### Signal statistics

- The SQL macro constructs a separate 2×2 table for synthetic trial subjects and FAERS reports, at an explicit `as_of` date.
- It calculates PRR, a 0.5 continuity-corrected ROR when any cell is zero, a 95% ROR interval, Pearson chi-square, and a simplified information component.
- The current teaching signal flag uses `PRR ≥ 2`, `chi-square ≥ 4`, and `a ≥ 3`; low counts or expected cells are marked unstable. This is a configurable prototype rule, not a regulatory threshold.
- Synthetic trial arm risk is interpretable with randomized-arm denominators; FAERS disproportionality uses reports and cannot be presented as incidence or patient risk.
- Median onset is calculated only for the synthetic exposed arm where dates permit it. It is not currently a causal estimate.

### Accrual forecast

- **Model ID/version:** `fc-accrual-*` / `poisson-rate-1`.
- Aggregates synthetic AE counts by month through the requested training cutoff. The point forecast is the mean of up to the last six observed monthly counts, repeated over the forecast horizon.
- Produces nominal 50%, 80%, and 95% bands using a square-root count scale.
- Computes rolling one-step-origin MASE, a last-observation naive comparator, and nominal 80% interval coverage. Training cutoff, seed, metrics, and forecast periods are stored.
- The endpoint explicitly labels this as a forecast of synthetic AE counts, not risk. The simple interval and model need broader backtesting and calibration before operational use.

### Triage recommender

- **Model ID/version:** `rec-triage-*` / `transparent-1`.
- Ranking score: `max(lower ROR 95% CI, 0) + 2 × serious-case share + 0.25 × ln(1 + case count)`.
- Each recommendation stores component values, weights, instability, and a human-review label.
- In synthetic mode, reports precision@k and NDCG@k alongside seeded-random and PRR-only baselines. These metrics use planted synthetic truth; they do not establish performance on real-world data.

### Supporting educational workflow

The Naranjo questionnaire calculates the standard weighted total from ten explicit yes/no/unknown answers and saves its rationale. It is separate from the disproportionality score and carries an educational-only notice. The Dojo can expose planted synthetic truth after an attempt; it is a training interaction, not an adjudication workflow.

## Verification evidence

- Workspace run history records the latest Python suite as **12 passed**.
- Workspace run history records a successful production Vite build with code-split React, ECharts core, ECharts GL, and claygl chunks and no chunk-size warning.
- The repository includes a GitHub Actions workflow that initializes a fresh DuckDB database and runs pytest on pushes and pull requests: `.github/workflows/ci.yml`.
- The local package starts the API at `http://127.0.0.1:8000` and the frontend at `http://127.0.0.1:5173` using `start_aarogya_darpan.ps1` on Windows or `python run_local.py` after dependency setup.

These are build/test artifacts and implementation checks. No claim is made here of independent GxP validation, clinical validation, security penetration testing, or a public deployment.

## Data governance and limits

- Synthetic study data is deterministic for a given seed and configuration.
- The optional real-world path reads public openFDA drug-event fields; this implementation does not retain free-text narratives or direct patient identifiers.
- Import work is bounded per run and resumes by query state. `OPENFDA_API_KEY` is optional and must be supplied by the operator through the environment.
- `FEATURE_AI` defaults to false. No generative report-drafting or natural-language query model is represented as implemented in this build.
- Terminology grouping currently uses available reported reaction terms; it does not claim a licensed MedDRA hierarchy or SOC mapping.
- Before production use, prioritize multi-seed synthetic evaluation, independent statistical validation, primary-suspect sensitivity analysis, forecast calibration/backtesting, access control, deployment hardening, audit/retention policy, and applicable quality-system/regulatory assessment.

## Hosting profile

- `app.py` is the Vercel FastAPI entrypoint. It serves the API and mounts the Vite build so the browser UI and `/api/*` routes share one origin.
- The Vercel build creates the synthetic demo database and model outputs from seed 42; it does not import FAERS automatically.
- Each serverless instance copies the bundled DuckDB file into temporary storage. Dojo attempts and Naranjo assessments are therefore demo-only and are not guaranteed to persist across instances or cold starts.
- The source supports a temporary, public Vercel deployment. Such a deployment expires unless the owner claims it in a Vercel account.

## Reproduce locally

From the extracted release root in PowerShell:

```powershell
.\start_aarogya_darpan.ps1
```

Open `http://127.0.0.1:5173`. The first run requires local Python 3.11+, Node.js 20+, npm, and network access to install dependencies. The script starts with deterministic synthetic data; openFDA import is optional and is not performed automatically.

