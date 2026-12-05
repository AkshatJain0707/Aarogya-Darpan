# Changelog

## 0.3.0 - 2026-12-05

- Reframed the live workspace as an animated pharmacovigilance multiverse, with a spherical evidence scene and clickable high-priority signal nodes.
- Added an eight-axis, inspectable signal signature that distinguishes event-level association metrics from product-level reporting context.
- Expanded the report-volume forecast council to eight transparent candidate models and added a separate rolling-origin interval-calibration view.
- Raised the workspace to seventeen core views plus a conditional medicine comparison.

## 0.2.0 - 2026-12-05

- Expanded the live workspace from nine to fifteen interactive views, adding report seasonality and age-by-sex heatmaps, sample-field completeness, sampled event severity mix, rolling-origin forecast model comparison, and review-score driver decomposition.
- Added expandable per-chart data tables, method notes, and concise auto-generated summaries.
- Added backend-generated report-profile completeness and subgroup aggregates, an observed 2×2 table, chi-square, Evans screening criteria, score component contributions, and a suggested human-review action for each candidate.
- Improved the exploratory report-volume forecast with recent-level, damped-trend, and seasonal-naive rolling-origin comparisons, MASE, baseline comparison, and prior-fold-calibrated 80% interval coverage.
- Added a browser-local analyst workspace for review state and notes, plus an aggregate JSON evidence-pack export alongside CSV review export.
- Kept all sample-derived charts labeled as bounded-sample descriptions and retained the FAERS non-causality and non-risk limitations.
- Verified Python syntax compilation and a Vite production build. Vite reports the ECharts core chunk remains above 500 kB; no clinical, regulatory, multi-user, or server-side audit validation was performed.

## 0.1.0 - 2026-12-04

- Established the Aarogya Darpan product foundation, database schema, API shell, and React/Vite interface.
- Added seeded synthetic trial generation with planted truth, transactional DuckDB loading, and deterministic CSV exports.
- Added a bounded openFDA loader with rate limiting, page-level transactions, resumable cursors, and import provenance.
- Added a source-aware, `as_of` SQL table macro for study and FAERS 2×2 cells and disproportionality statistics.
- Added thin summary, signal-list, and Inspector API endpoints plus a React table and linked 2×2 Inspector.
- Added a planted-truth method scoreboard, deterministic DQ chaos lab, Naranjo assessment persistence, and Signal Dojo scoring endpoints.
- Added an accrual forecast with rolling-origin MASE/coverage metrics and a transparent triage ranker with random/PRR baselines and stored explanations.
- Expanded the UI with method arena, 3D/2D signal chart and table, Inspector, DQ board, forecast cards, triage suggestions, Dojo, Naranjo form, stories, and presentation mode.
- Improved the Observatory shell with persistent dark/light themes, signal search, `as_of` filtering, shareable URL state, a Ctrl/Cmd+K command palette, and onset-aware 3D scatter with an explicit 2D fallback.
- Split the production bundle into React, ECharts core, WebGL, and rendering dependencies; the build now completes without Vite's oversized-chunk warning.
- Verified database initialization, API handlers, generator repeatability, loader resume, DQ catch rate, model provenance, and hand-computed 2×2/scoreboard tables: 12 pytest checks pass. Vite production build passes.
- Still not complete: FA/FB forecast families, R2/R4 recommenders, learner leaderboard/adaptation, command palette/shareable URL state/light theme, full 8-channel remapping/linked brushing, 50k-point performance profiling, and a visual browser/accessibility review. The current ECharts bundle exceeds Vite's 500 kB warning threshold.
