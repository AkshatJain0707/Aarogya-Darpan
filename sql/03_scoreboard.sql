-- Method Arena evaluates transparent teaching rules against synthetic truth.
CREATE OR REPLACE MACRO v_scoreboard(as_of_date) AS TABLE (
    WITH pairs AS (
        SELECT v.*, t.signal_id IS NOT NULL AS is_truth
        FROM v_disproportionality(as_of_date) v
        LEFT JOIN truth_signal t ON t.arm=v.drug AND t.aedecod=v.event
        WHERE v.source='synthetic'
    ),
    method_flags AS (
        SELECT 'PRR / Evans' AS method, *, COALESCE(prr>=2 AND chi_square>=4 AND a>=3,FALSE) AS detected FROM pairs
        UNION ALL
        SELECT 'ROR lower bound', *, COALESCE(ror_ci_lower>1 AND a>=3,FALSE) FROM pairs
        UNION ALL
        SELECT 'Simplified IC', *, COALESCE(simplified_ic>0 AND a>=3,FALSE) FROM pairs
        UNION ALL
        SELECT 'Naive count (a >= 3)', *, a>=3 FROM pairs
    ),
    counts AS (
        SELECT method,
            COUNT(*) FILTER (WHERE detected AND is_truth) AS true_positive,
            COUNT(*) FILTER (WHERE detected AND NOT is_truth) AS false_positive,
            COUNT(*) FILTER (WHERE NOT detected AND is_truth) AS false_negative,
            COUNT(*) AS evaluated_pairs
        FROM method_flags GROUP BY method
    )
    SELECT method, true_positive, false_positive, false_negative, evaluated_pairs,
        CASE WHEN true_positive+false_negative=0 THEN 0.0
             ELSE true_positive/CAST(true_positive+false_negative AS DOUBLE) END AS sensitivity,
        CASE WHEN true_positive+false_positive=0 THEN 0.0
             ELSE true_positive/CAST(true_positive+false_positive AS DOUBLE) END AS precision,
        1000.0*false_positive/NULLIF(evaluated_pairs,0) AS false_alerts_per_1000_pairs,
        CAST(as_of_date AS DATE) AS as_of
    FROM counts
);

