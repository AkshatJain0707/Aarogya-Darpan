# Aarogya Darpan

Aarogya Darpan is an exploratory pharmacovigilance intelligence workspace. Its live analysis uses public FDA FAERS/openFDA reports; a separate synthetic sandbox supports method education. Spontaneous reports do not establish causality, incidence, or patient-level risk.

## Quick start

Requirements: Python 3.11+, Node.js 20+, npm. From the repository root:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install duckdb fastapi uvicorn PyYAML pytest httpx
python scripts/setup_db.py
python -m generator.cli --seed 42
python -m generator.chaos --seed 42
python -m models.forecast.accrual --as-of 2025-12-31 --seed 42
python -m models.recommenders.triage --as-of 2025-12-31 --seed 42
python -m uvicorn api.main:app --reload
```

In a second terminal run `cd web; npm.cmd ci; npm.cmd run dev`. Open the Vite URL printed by npm. The production frontend build is `npm.cmd run build` from `web/`.

The live product supports medicine search (including selected aliases), seventeen core visual views plus a conditional medicine-comparison view, an animated signal multiverse sphere, an eight-axis evidence signature, interactive evidence tables, a 2D/3D signal landscape, sample-quality and subgroup summaries, transparent 2×2 signal screening, and an eight-model rolling-origin forecast comparison with interval calibration. It also supports local reviewer states and notes, JSON evidence-pack and CSV export, and an optional evidence-bounded AI brief. The synthetic sandbox remains separate. Sample-derived profile charts summarize at most 250 matched reports and must not be interpreted as population estimates. Reviewer notes are stored in the current browser only; they are not shared, centrally audited, or persisted to a server. Do not enter patient identifiers or case narratives. The openFDA source is updated quarterly and may lag; set `OPENFDA_API_KEY` server-side for higher public API limits.

### One-command local run (Windows)

From a PowerShell window in the repository root, run `.\start_aarogya_darpan.ps1`. The launcher creates a local virtual environment, installs Python and frontend dependencies, initializes deterministic demo data and model outputs, and starts the API and frontend. Open `http://127.0.0.1:5173`; press Ctrl+C in the same window to stop both services. The initial dependency installation requires internet access. Python 3.11+ and Node.js 20+ must already be installed.

For macOS/Linux or a preconfigured environment, install the requirements above, then run `python run_local.py` from the repository root.

## Live deployment

Vercel serves the React frontend and FastAPI endpoints from one deployment. The live analysis queries the public openFDA API on demand and uses a short in-process cache. Configure `OPENAI_API_KEY` as a Vercel server-side environment secret to enable generated evidence briefs; the browser never receives the key. The synthetic demo database is still built for the educational sandbox and its write interactions are ephemeral on serverless instances.

Forecasts describe report counts, not risk. FAERS co-reporting does not establish that a drug caused an event. All screens are exploratory and not medical advice.

The live workspace is an analytical prototype. Organization-level access controls, server-side case management, validated signal-management procedures, regulatory quality systems, and clinical/regulatory validation are outside this release.

## Trust boundaries

- Synthetic data views and screens must carry a **SYNTHETIC** badge.
- FAERS reports do not prove a drug caused an event.
- Disproportionality is an association measure, not a causal assessment.
- This software does not provide medical advice.
