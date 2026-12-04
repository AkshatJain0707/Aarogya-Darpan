# Aarogya Darpan architecture review

## Current build

The workspace now contains the M0/M1 foundation, M2 resumable openFDA loader, M3 SQL statistics, the M4–M7 first vertical slice (Method Arena, DQ chaos lab, Dojo and Naranjo endpoints), and initial M9–M11 model work (accrual forecast, R1 triage). The React UI includes SQL-backed signals, onset-aware 3D/2D scatter/table, Inspector, scoreboard, DQ results, forecast cards, triage suggestions, Dojo, Naranjo form, guided story buttons, presentation mode, persistent themes, search, URL state, and command palette. Python tests pass; the Vite production build is code-split without chunk warnings. Visual browser/accessibility/performance verification is still required.

## Highest-value design decisions

### Keep source-specific meaning explicit

Trial data and FAERS reports have different denominators. Trial analyses can compare event risks across randomized arms. FAERS disproportionality compares co-reported counts inside a reporting database; it has no treated-population denominator and must never be labeled incidence or patient risk. Keep source, denominator definition, report count `a`, time window, and method visible in every result.

FAERS reports can list multiple drugs and multiple reactions without linking a specific drug to a specific reaction. A drug-event pair is therefore a co-reporting candidate, not attribution. Include a primary-suspect-only sensitivity view, preserve the reported drug role, and show this caveat at the point of interpretation. openFDA also warns that a submitted report does not establish that a product caused the event. [openFDA drug adverse event API](https://open.fda.gov/apis/drug/event/)

### Make the synthetic truth auditable

Store the seed, config version or hash, generator version, and study date range alongside each generated run. Preserve both clean study tables and a raw/chaos layer so injected defects are observable before edit checks repair or reject them. Score methods by signal strength and onset pattern, and report uncertainty across multiple seeds rather than relying on one favorable seed.

### Keep statistical methods honest

Display the full 2×2 table and the exact denominator next to every ratio. Apply and name the continuity correction for zero cells; show small-count instability. In the synthetic trial mode, show the arm-level risk ratio as the trial estimand alongside PRR/ROR teaching comparisons. Keep the configured Evans rule explicit and describe simplified IC as simplified IC.

### Separate review aids from conclusions

The Dojo answer key is a teaching mechanism and must be hidden until the learner commits a response. Recommendation scores should expose their component weights and explanation. Forecasts need rolling-origin backtests, seasonal-naive comparison, and interval coverage. Present FAERS forecasts as report-volume forecasts, never risk forecasts.

### Bound the AI layer

Keep AI off by default. The report drafter should accept a typed facts object assembled from SQL, return a structured draft with claim-to-fact references, and fail closed if a numeric claim has no matching input. For natural-language queries, expose only allowlisted read-only views, parameterize values, enforce row/time limits, and log query text plus result metadata without logging secrets.

## Product questions surfaced by the specs

- The v1 requirement for SOC-based visuals conflicts with the v1 out-of-scope rule for a licensed MedDRA dictionary. Until a permitted terminology source is chosen, group by the available reported reaction term and label it as such.
- The Naranjo form is an educational structured assessment, not a validated conclusion from a spontaneous report. Keep it separate from the signal score and preserve rationale per answer.
- The attached instructions request both an FAERS mode and “synthetic data only.” Resolve this in data governance as: synthetic trial data is generated locally; FAERS ingestion uses only public, de-identified report fields; no direct identifiers or free-text narratives are stored.
- Add a data snapshot timestamp, query parameters, record count, and openFDA response status to each import so users can judge freshness and reproduce the analysis.

## Next build sequence

1. Do browser-based visual, keyboard, reduced-motion, contrast, and performance checks.
2. Complete FA/FB/FD forecasting and R2/R3/R4 recommendations, then run their leakage, baseline, calibration, and ranking evaluations.
3. Add time replay and Dojo learner leaderboard/adaptation.
4. Complete Dimension Dial channel remapping, linked brushing across charts, story captions, and 50,000-point performance profiling.

