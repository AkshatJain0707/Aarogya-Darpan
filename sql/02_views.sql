-- Source-aware, time-aware 2x2 cells and disproportionality measures.
-- This is a DuckDB table macro so callers must pass an explicit as_of date.
CREATE OR REPLACE MACRO v_disproportionality(as_of_date) AS TABLE (
    WITH
    study_people AS (
        SELECT usubjid, study_id, arm
        FROM dm
        WHERE rfstdtc <= as_of_date
    ),
    study_arm_sizes AS (
        SELECT study_id, arm, COUNT(*) AS n
        FROM study_people GROUP BY study_id, arm
    ),
    study_events AS (
        SELECT DISTINCT p.study_id, p.usubjid, p.arm, e.aedecod AS event
        FROM study_people p JOIN ae e USING (usubjid)
        WHERE e.aestdtc <= as_of_date
    ),
    study_event_terms AS (
        SELECT DISTINCT study_id, event FROM study_events
    ),
    study_drugs AS (
        SELECT DISTINCT p.study_id, p.arm AS drug
        FROM study_people p JOIN ex x USING (usubjid)
        WHERE x.exdose > 0
    ),
    study_n AS (
        SELECT study_id, SUM(n) AS n FROM study_arm_sizes GROUP BY study_id
    ),
    study_onset AS (
        SELECT p.study_id, p.arm AS drug, e.aedecod AS event,
            MEDIAN(DATE_DIFF('day', x.exstdtc, e.aestdtc)) AS median_onset_days
        FROM study_people p JOIN ex x USING (usubjid) JOIN ae e USING (usubjid)
        WHERE e.aestdtc <= as_of_date AND x.exdose > 0
        GROUP BY p.study_id, p.arm, e.aedecod
    ),
    study_cells AS (
        SELECT 'synthetic' AS source, d.drug, et.event, CAST(as_of_date AS DATE) AS as_of,
            so.median_onset_days,
            COUNT(DISTINCT CASE WHEN se.arm = d.drug THEN se.usubjid END) AS a,
            MAX(CASE WHEN ds.arm = d.drug THEN ds.n END)
              - COUNT(DISTINCT CASE WHEN se.arm = d.drug THEN se.usubjid END) AS b,
            COUNT(DISTINCT CASE WHEN se.arm <> d.drug THEN se.usubjid END) AS c,
            (sn.n - MAX(CASE WHEN ds.arm = d.drug THEN ds.n END))
              - COUNT(DISTINCT CASE WHEN se.arm <> d.drug THEN se.usubjid END) AS d
        FROM study_drugs d
        JOIN study_event_terms et USING (study_id)
        JOIN study_arm_sizes ds USING (study_id)
        JOIN study_n sn USING (study_id)
        LEFT JOIN study_events se ON se.study_id = d.study_id AND se.event = et.event
        LEFT JOIN study_onset so ON so.study_id=d.study_id AND so.drug=d.drug AND so.event=et.event
        GROUP BY d.drug, et.event, sn.n, as_of_date, so.median_onset_days
    ),
    rw_cases AS (
        SELECT report_id FROM rw_case WHERE receive_date <= as_of_date
    ),
    rw_drug_case AS (
        SELECT DISTINCT d.report_id, d.drug_name AS drug
        FROM rw_drug d JOIN rw_cases c USING (report_id)
    ),
    rw_reaction_case AS (
        SELECT DISTINCT r.report_id, r.pt AS event
        FROM rw_reaction r JOIN rw_cases c USING (report_id)
    ),
    rw_drugs AS (SELECT DISTINCT drug FROM rw_drug_case),
    rw_events AS (SELECT DISTINCT event FROM rw_reaction_case),
    rw_n AS (SELECT COUNT(*) AS n FROM rw_cases),
    rw_drug_totals AS (SELECT drug, COUNT(DISTINCT report_id) AS drug_n FROM rw_drug_case GROUP BY drug),
    rw_event_totals AS (SELECT event, COUNT(DISTINCT report_id) AS event_n FROM rw_reaction_case GROUP BY event),
    rw_joint AS (
        SELECT dc.drug, rc.event, COUNT(DISTINCT dc.report_id) AS joint_n
        FROM rw_drug_case dc JOIN rw_reaction_case rc USING (report_id)
        GROUP BY dc.drug, rc.event
    ),
    rw_cells AS (
        SELECT 'faers' AS source, d.drug, e.event, CAST(as_of_date AS DATE) AS as_of,
            CAST(NULL AS DOUBLE) AS median_onset_days,
            COALESCE(j.joint_n, 0) AS a,
            dt.drug_n - COALESCE(j.joint_n, 0) AS b,
            et.event_n - COALESCE(j.joint_n, 0) AS c,
            rw_n.n - dt.drug_n - et.event_n + COALESCE(j.joint_n, 0) AS d
        FROM rw_drugs d CROSS JOIN rw_events e CROSS JOIN rw_n
        JOIN rw_drug_totals dt ON dt.drug = d.drug
        JOIN rw_event_totals et ON et.event = e.event
        LEFT JOIN rw_joint j ON j.drug = d.drug AND j.event = e.event
    ),
    cells AS (
        SELECT * FROM study_cells
        UNION ALL
        SELECT * FROM rw_cells
    ),
    measures AS (
        SELECT *, a + b + c + d AS n,
            CASE WHEN a = 0 OR b = 0 OR c = 0 OR d = 0
                 THEN (a + 0.5) * (d + 0.5) / ((b + 0.5) * (c + 0.5))
                 ELSE a * d / CAST(b * c AS DOUBLE) END AS ror_corrected,
            CASE WHEN a + b > 0 AND c + d > 0 AND c > 0 AND c + d > 0
                 THEN (CAST(a AS DOUBLE) / NULLIF(a+b,0)) / NULLIF(CAST(c AS DOUBLE) / NULLIF(c+d,0),0)
                 ELSE NULL END AS prr,
            CASE WHEN (a+b)*(c+d)*(a+c)*(b+d) > 0 THEN
                CAST(n AS DOUBLE) * POWER(CAST(a*d-b*c AS DOUBLE), 2)
                / ((a+b)*(c+d)*(a+c)*(b+d)) ELSE 0 END AS chi_square,
            CASE WHEN n > 0 THEN (a+b)*(a+c)/CAST(n AS DOUBLE) ELSE 0 END AS expected
        FROM cells
    )
    SELECT source, drug, event, as_of, median_onset_days, a, b, c, d, n,
        prr,
        ror_corrected AS ror,
        EXP(LN(ror_corrected) - 1.96 * SQRT(
            CASE WHEN a=0 OR b=0 OR c=0 OR d=0 THEN 1.0/(a+0.5)+1.0/(b+0.5)+1.0/(c+0.5)+1.0/(d+0.5)
                 ELSE 1.0/a+1.0/b+1.0/c+1.0/d END)) AS ror_ci_lower,
        EXP(LN(ror_corrected) + 1.96 * SQRT(
            CASE WHEN a=0 OR b=0 OR c=0 OR d=0 THEN 1.0/(a+0.5)+1.0/(b+0.5)+1.0/(c+0.5)+1.0/(d+0.5)
                 ELSE 1.0/a+1.0/b+1.0/c+1.0/d END)) AS ror_ci_upper,
        chi_square,
        LOG2((a+0.5)/(expected+0.5)) AS simplified_ic,
        (a < 3 OR expected < 1) AS unstable,
        COALESCE(prr >= 2 AND chi_square >= 4 AND a >= 3, FALSE) AS signal_flag
    FROM measures
);

