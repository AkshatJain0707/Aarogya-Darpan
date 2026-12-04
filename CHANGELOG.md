# Changelog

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

