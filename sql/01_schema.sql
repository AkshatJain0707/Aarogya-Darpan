-- SignalForge persistence foundation. Analytics belong in SQL views.
CREATE TABLE IF NOT EXISTS dm (
    usubjid VARCHAR PRIMARY KEY, study_id VARCHAR NOT NULL, arm VARCHAR NOT NULL,
    age INTEGER, sex VARCHAR, country VARCHAR, site_id VARCHAR, rfstdtc DATE
);
CREATE TABLE IF NOT EXISTS ex (
    usubjid VARCHAR NOT NULL, exdose DOUBLE, exdoseu VARCHAR, exstdtc DATE, exendtc DATE
);
CREATE TABLE IF NOT EXISTS ae (
    usubjid VARCHAR NOT NULL, aeseq INTEGER NOT NULL, aedecod VARCHAR NOT NULL,
    aebodsys VARCHAR, aestdtc DATE, aesev VARCHAR, aeser BOOLEAN, aerel VARCHAR, aeout VARCHAR
);
CREATE TABLE IF NOT EXISTS truth_signal (
    signal_id VARCHAR PRIMARY KEY, study_id VARCHAR NOT NULL, arm VARCHAR NOT NULL, aedecod VARCHAR NOT NULL,
    true_rr DOUBLE NOT NULL, onset_shape VARCHAR NOT NULL, onset_day INTEGER NOT NULL
);
-- Forward-compatible upgrade for databases initialized from the M0 schema.
ALTER TABLE truth_signal ADD COLUMN IF NOT EXISTS study_id VARCHAR;
CREATE TABLE IF NOT EXISTS dq_issue_truth (
    issue_id VARCHAR PRIMARY KEY, tbl VARCHAR NOT NULL, row_key VARCHAR NOT NULL, issue_type VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS dq_subject (usubjid VARCHAR PRIMARY KEY, age INTEGER, rfstdtc DATE);
CREATE TABLE IF NOT EXISTS dq_exposure (usubjid VARCHAR NOT NULL, exdose DOUBLE, exdoseu VARCHAR, exstdtc DATE, exendtc DATE);
CREATE TABLE IF NOT EXISTS dq_adverse_event (usubjid VARCHAR NOT NULL, aeseq INTEGER, aedecod VARCHAR, aestdtc DATE);
CREATE TABLE IF NOT EXISTS rw_case (
    report_id VARCHAR PRIMARY KEY, receive_date DATE, age DOUBLE, sex VARCHAR, serious BOOLEAN
);
CREATE TABLE IF NOT EXISTS rw_drug (report_id VARCHAR NOT NULL, drug_name VARCHAR NOT NULL, role VARCHAR);
CREATE TABLE IF NOT EXISTS rw_reaction (report_id VARCHAR NOT NULL, pt VARCHAR NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS uq_rw_drug ON rw_drug(report_id, drug_name, role);
CREATE UNIQUE INDEX IF NOT EXISTS uq_rw_reaction ON rw_reaction(report_id, pt);
CREATE TABLE IF NOT EXISTS loader_state (
    query_key VARCHAR PRIMARY KEY, next_skip INTEGER NOT NULL DEFAULT 0,
    is_complete BOOLEAN NOT NULL DEFAULT FALSE, page_count INTEGER NOT NULL DEFAULT 0,
    record_count INTEGER NOT NULL DEFAULT 0, updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS rw_import_run (
    import_id VARCHAR PRIMARY KEY, source VARCHAR NOT NULL, query_key VARCHAR NOT NULL,
    started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, finished_at TIMESTAMP,
    page_count INTEGER NOT NULL DEFAULT 0, record_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR NOT NULL, details VARCHAR
);
CREATE TABLE IF NOT EXISTS dojo_attempt (
    attempt_id VARCHAR PRIMARY KEY, session_id VARCHAR NOT NULL, drug VARCHAR NOT NULL,
    event VARCHAR NOT NULL, answer VARCHAR NOT NULL, correct BOOLEAN NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS causality_assessment (
    assessment_id VARCHAR PRIMARY KEY, source VARCHAR NOT NULL, drug VARCHAR NOT NULL,
    event VARCHAR NOT NULL, answers_json VARCHAR NOT NULL, total_score INTEGER NOT NULL,
    category VARCHAR NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS fc_accrual (
    model_id VARCHAR NOT NULL, model_version VARCHAR NOT NULL, trained_through DATE NOT NULL,
    seed BIGINT NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metrics_json VARCHAR NOT NULL, period_start DATE NOT NULL, forecast_mean DOUBLE NOT NULL,
    lower_50 DOUBLE NOT NULL, upper_50 DOUBLE NOT NULL, lower_80 DOUBLE NOT NULL,
    upper_80 DOUBLE NOT NULL, lower_95 DOUBLE NOT NULL, upper_95 DOUBLE NOT NULL
);
CREATE TABLE IF NOT EXISTS rec_triage (
    model_id VARCHAR NOT NULL, model_version VARCHAR NOT NULL, trained_through DATE NOT NULL,
    seed BIGINT NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metrics_json VARCHAR NOT NULL, drug VARCHAR NOT NULL, event VARCHAR NOT NULL,
    rank INTEGER NOT NULL, priority_score DOUBLE NOT NULL, explanation_json VARCHAR NOT NULL
);

