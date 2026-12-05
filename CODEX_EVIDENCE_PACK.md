# Codex Evidence Pack — Aarogya Darpan

**Release:** 0.3.0  
**Prepared:** 2026-12-05  
**Live product:** [aarogya-darpan-seven.vercel.app](https://aarogya-darpan-seven.vercel.app/)  
**Source repository:** [AkshatJain0707/Aarogya-Darpan](https://github.com/AkshatJain0707/Aarogya-Darpan)  
**Release commit:** [04ab4d44afc0ae43b1383f5b3e8098095b1fbaf7](https://github.com/AkshatJain0707/Aarogya-Darpan/commit/04ab4d44afc0ae43b1383f5b3e8098095b1fbaf7)  
**Vercel deployment:** `2PM9ABXGSUzuAyEQJCNBZnPNAQJB` — Ready; production alias assigned.

## What this pack documents

This pack records the implemented product stages, model methods, release evidence, and known limitations. It is a software evidence summary, not a clinical validation report, regulatory submission, or quality-system record. The synthetic sandbox and public FAERS analysis are separate data paths.

## Build stages

1. **Specification and architecture review** — Kept synthetic teaching data separate from public spontaneous-report analysis; documented source boundaries, denominator meaning, provenance, and non-causality language.
2. **Public-data analysis path** — Added live medicine search over openFDA/FAERS, response caching, report-volume timelines, and a bounded profile sample capped at 250 reports.
3. **Transparent signal calculations** — Added observed 2×2 counts, PRR, ROR, lower 95% ROR bound, chi-square, and the displayed Evans screen (`PRR ≥ 2`, `chi-square ≥ 4`, `co-reports ≥ 3`).
4. **Reviewer prioritization** — Added a decomposed score for association strength, confidence, report volume, and sampled seriousness. When a matching sampled event is unavailable, the seriousness component is omitted and the active weights are renormalized.
5. **Forecast work** — Added an eight-candidate report-volume model comparison, rolling-origin evaluation, a seasonal-naive benchmark, MASE/MAE, empirical interval coverage, and three-month forecast ranges. Kept this separate from the seeded synthetic accrual exercise.
6. **Evidence workspace and UX** — Built 17 core chart views, a clickable signal sphere, an eight-axis signal signature, an optional second-medicine comparison, chart tables/method notes, and a responsive multiverse visual treatment.
7. **Review workflow and exports** — Added browser-local reviewer states/notes, CSV recommendation export, and aggregate JSON evidence-pack export. Notes remain in the current browser and are not a shared case-management system.
8. **Release** — Built the Vite frontend, deployed the FastAPI/React app to Vercel, visually inspected the live responsive header and signal sphere, and pushed the source release to GitHub `main`.

## Models and statistical methods

### Live report-volume forecast council

The API compares these eight deterministic candidates on the latest available monthly series (up to 36 months), predicting three months ahead:

| Candidate | Method |
| --- | --- |
| Seasonal naive | Repeats the count from the corresponding month one year earlier. |
| Recent 3-month level | Flat forecast at the mean of the last three months. |
| Recent 6-month level | Flat forecast at the mean of the last six months. |
| Trailing 12-month level | Flat forecast at the mean of the last twelve months. |
| Weighted recent level | Three-month weighted mean with weights 0.2, 0.3, and 0.5 from oldest to newest. |
| Damped trend | Recent three-month level plus a short trend damped by factor 0.72 per step. |
| Linear trend (12-month) | Least-squares linear trend fitted to the latest year. |
| Exponential smoothing | Simple exponential smoothing with fixed alpha 0.3. |

Each rolling origin uses only preceding months to generate its forecast. The reported candidate is selected by the lowest pooled rolling-origin MAE. The seasonal-naive model is the reference baseline. Interval radius uses prior-fold absolute errors and a count-based floor; coverage is empirical backtest coverage, not a guaranteed probability.

### Live review prioritization

- **Association:** PRR and ROR calculated from the displayed 2×2 table.
- **Uncertainty:** lower 95% confidence bound for ROR and Pearson chi-square.
- **Screen:** Evans thresholds shown to organize human review; they do not establish a validated signal.
- **Score:** 40% strength, 30% confidence, 20% volume, and up to 10% sampled-event seriousness. The active terms are renormalized if sample seriousness is unavailable.
- **Eight-axis signature:** log-scaled PRR, ROR lower bound, co-report count, and chi-square; binary event-in-sample and forecast-ready fields; recent product-level report momentum; and mean populated-field coverage. These mixed-level descriptors are not a risk score.

### Seeded synthetic sandbox

- **Synthetic accrual:** historical-mean forecast with a last-value baseline and Poisson-style forecast intervals. This is separate from the live eight-candidate forecast council.
- **Synthetic triage:** transparent weighted ranker using lower ROR confidence bound, serious-event share, and log case count; compared with seeded-random and PRR-only rankings.
- **Build seed:** 42. The Vercel build log reports 2,000 synthetic subjects, 1,139 adverse events, 3 planted signals, and 4 injected data-quality issues.

### Generative AI analyzer

The code defaults to model `gpt-6-luna` through the OpenAI Responses API and sends aggregate facts only. `OPENAI_API_KEY` was not configured in the production deployment at verification time, so no model-generated analysis was run. The statistical dashboard remains available without it.

## Verification evidence

| Check | Result |
| --- | --- |
| Local Vite production build | Passed. 861 modules transformed. ECharts core output: 610.36 kB raw / 204.71 kB gzip; Vite emitted its >500 kB chunk warning. |
| Python syntax compilation | Passed for `api/live_intelligence.py`. |
| Forecast smoke check | Passed on a deterministic 36-month synthetic series: eight candidates returned, three forecast points, 19 rolling origins; selected Seasonal naive and interval coverage 1.0 for this smoke series. This is a smoke check, not a general accuracy claim. |
| Live dashboard inspection | Confirmed 17 core chart views, clickable high-priority sphere nodes, an 8D signature, eight forecast candidates, and the corrected responsive header. |
| Production deployment | Vercel build and deployment completed; alias `https://aarogya-darpan-seven.vercel.app/` assigned. |
| GitHub sync | Verified release commit `04ab4d44afc0ae43b1383f5b3e8098095b1fbaf7` at the repository's `main` head. |

### Live example snapshot

At verification, the live query for **remibrutinib** returned 103 medicine-matched reports and a bounded sample of 103, with source data through 2026-10-28. The live forecast selected **Recent 6-month level** with MAE 3, MASE 0.84, and empirical 80% interval coverage 77%. This is one low-volume public-report query, not an externally validated forecast study.

### Synthetic model output from deployment build

- Synthetic accrual model: MASE 4.538 versus seasonal-naive MASE 1.005, 80% interval coverage 9.1%, 22 rolling origins; it **did not beat** its baseline.
- Synthetic triage ranker at k=5: precision 0.60 and NDCG 1.00; seeded-random baseline was 0.00/0.00, while PRR-only was 0.60/1.00. These metrics are from generated planted-truth data and do not demonstrate performance on real safety cases.

## Data, scope, and limitations

- openFDA/FAERS is a spontaneous-report system. A co-report is not proof of causality and has no treated-population denominator; report counts cannot be interpreted as incidence or patient-level risk.
- The profile sample is capped at 250 and is not a population-representative sample. Missing fields and reporting behavior can bias descriptive views.
- The live forecast predicts report volume only. Candidate selection and reported MAE use the same rolling-origin folds, so model-selection performance may be optimistic. A nested or held-out evaluation is needed before operational reliance.
- The review queue and radar signature are decision-support/triage aids for human review, not validated regulatory signal decisions.
- Analyst notes are browser-local. There is no organization-level access control, central audit trail, or server-side case management in this release.
- The AI Analyzer is unavailable until the Vercel project has an OpenAI API key configured.
- `npm audit` reported 3 findings (2 moderate, 1 high) in the dependency tree at verification. The direct ECharts package was below the advisory's fixed version; the high-severity finding was in the Vite development toolchain. Resolve and re-verify dependencies before a regulated or broader production rollout.
- The Vite bundle warning for the 610.36 kB ECharts core chunk remains open.
- Clinical validation, regulatory quality-system validation, performance profiling at large scale, and a formal security review were not completed for this release.

## Source map

- `api/live_intelligence.py` — public-data analytics, recommendation calculations, eight-model forecast, and optional AI endpoint.
- `models/forecast/accrual.py` — separate synthetic accrual model.
- `models/recommenders/triage.py` — separate synthetic triage ranker and baselines.
- `web/src/main.jsx` and `web/src/styles.css` — live dashboard, interactive charts, evidence sphere, and review workflow.
- `README.md`, `ARCHITECTURE_REVIEW.md`, `CHANGELOG.md` — operating notes, architectural decisions, and release history.

