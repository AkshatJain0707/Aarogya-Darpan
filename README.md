# Aarogya Darpan

Aarogya Darpan is a pharmacovigilance intelligence lab for synthetic clinical-trial data and public FAERS reports. It is an educational and analytical tool, not medical advice.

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

The app includes synthetic signal analytics, Method Arena, DQ checks, Dojo, an educational Naranjo form, triage suggestions, and accrual forecasts. To import public openFDA reports, run `python -m loaders.openfda --drugs atorvastatin metformin lisinopril omeprazole amoxicillin`. Each invocation is bounded to five pages per drug and resumes from the last committed page. Set `OPENFDA_API_KEY` in the environment for authenticated rate limits. The loader stores structured report fields, not narrative text.

### One-command local run (Windows)

From a PowerShell window in the repository root, run `.\start_aarogya_darpan.ps1`. The launcher creates a local virtual environment, installs Python and frontend dependencies, initializes deterministic demo data and model outputs, and starts the API and frontend. Open `http://127.0.0.1:5173`; press Ctrl+C in the same window to stop both services. The initial dependency installation requires internet access. Python 3.11+ and Node.js 20+ must already be installed.

For macOS/Linux or a preconfigured environment, install the requirements above, then run `python run_local.py` from the repository root.

## Live deployment

Vercel builds and serves the React frontend and FastAPI backend from one deployment. The build creates the deterministic synthetic demo database; public FAERS ingestion is not run automatically. To deploy with a Vercel account, run `vercel deploy --prod`. To make a temporary public deployment without signing in, run `npx --yes vercel@latest deploy --temporary`; use the claim URL printed by the CLI to keep it live under an account. The hosted DuckDB copy is ephemeral, so Dojo attempts and Naranjo assessments are demo-only and may reset between serverless instances.

`FEATURE_AI` defaults to false. Forecasts describe report counts, not risk. FAERS co-reporting does not establish that a drug caused an event. All screens are educational and not medical advice.

## Trust boundaries

- Synthetic data views and screens must carry a **SYNTHETIC** badge.
- FAERS reports do not prove a drug caused an event.
- Disproportionality is an association measure, not a causal assessment.
- This software does not provide medical advice.

