CREATE OR REPLACE MACRO v_dq_findings() AS TABLE (
    SELECT 'dq_subject' AS tbl, usubjid AS row_key, 'impossible_age' AS issue_type
    FROM dq_subject WHERE age < 0 OR age > 120
    UNION ALL
    SELECT 'dq_exposure', usubjid, 'missing_exposure_date'
    FROM dq_exposure WHERE exstdtc IS NULL
    UNION ALL
    SELECT 'dq_exposure', usubjid, 'unit_mixup'
    FROM dq_exposure WHERE exdoseu IS NOT NULL AND exdoseu <> 'mg'
    UNION ALL
    SELECT 'dq_adverse_event', usubjid || ':' || CAST(aeseq AS VARCHAR), 'duplicate_event'
    FROM dq_adverse_event GROUP BY usubjid, aeseq HAVING COUNT(*) > 1
);

CREATE OR REPLACE MACRO v_dq_scoreboard() AS TABLE (
    WITH findings AS (SELECT * FROM v_dq_findings()),
    scored AS (
        SELECT t.issue_id, t.tbl, t.row_key, t.issue_type,
               f.issue_type IS NOT NULL AS caught
        FROM dq_issue_truth t
        LEFT JOIN findings f USING (tbl, row_key, issue_type)
    ),
    counts AS (
        SELECT COUNT(*) AS injected,
            COUNT(*) FILTER (WHERE caught) AS caught,
            COUNT(*) FILTER (WHERE NOT caught) AS missed
        FROM scored
    ),
    false_alarms AS (
        SELECT COUNT(*) AS n FROM findings f
        WHERE NOT EXISTS (SELECT 1 FROM dq_issue_truth t
            WHERE t.tbl=f.tbl AND t.row_key=f.row_key AND t.issue_type=f.issue_type)
    )
    SELECT injected, caught, missed, false_alarms.n AS false_alarms,
        CASE WHEN injected=0 THEN 0.0 ELSE caught/CAST(injected AS DOUBLE) END AS catch_rate
    FROM counts CROSS JOIN false_alarms
);

