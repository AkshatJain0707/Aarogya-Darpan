from datetime import date
from pathlib import Path

import duckdb

from scripts.setup_db import main as setup_database


def test_faers_metrics_match_hand_computed_2x2(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "stats.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(database)])
    setup_database()
    with duckdb.connect(str(database)) as connection:
        connection.execute("INSERT INTO rw_case SELECT 'R' || i, DATE '2026-01-01', NULL, NULL, FALSE FROM range(1,76) t(i)")
        connection.execute("INSERT INTO rw_drug SELECT 'R' || i, 'DRUG_A', 'PS' FROM range(1,31) t(i)")
        connection.execute("INSERT INTO rw_reaction SELECT 'R' || i, 'EVENT_X' FROM range(1,11) t(i)")
        connection.execute("INSERT INTO rw_reaction SELECT 'R' || i, 'EVENT_X' FROM range(31,36) t(i)")
        row = connection.execute("""SELECT a,b,c,d,prr,ror,chi_square,signal_flag
            FROM v_disproportionality(DATE '2026-12-31') WHERE source='faers' AND drug='DRUG_A' AND event='EVENT_X'""").fetchone()
    a, b, c, d, prr, ror, chi_square, flagged = row
    assert (a, b, c, d) == (10, 20, 5, 40)
    assert abs(prr - 3.0) < 1e-10
    assert abs(ror - 4.0) < 1e-10
    assert abs(chi_square - (75 * (10 * 40 - 20 * 5) ** 2 / (30 * 45 * 15 * 60))) < 1e-10
    assert flagged is True


def test_synthetic_cells_respect_as_of_date(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "trial.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(database)])
    setup_database()
    with duckdb.connect(str(database)) as connection:
        connection.execute("INSERT INTO dm SELECT 'D' || i, 'STUDY', 'DRUG_A', 40, 'F', 'US', 'S1', DATE '2026-01-01' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO dm SELECT 'P' || i, 'STUDY', 'PLACEBO', 40, 'F', 'US', 'S2', DATE '2026-01-01' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO ex SELECT 'D' || i, 10, 'mg', DATE '2026-01-01', DATE '2026-12-31' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO ex SELECT 'P' || i, 0, 'mg', DATE '2026-01-01', DATE '2026-12-31' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO ae SELECT 'D' || i, i, 'EVENT_X', 'Other', DATE '2026-02-01', 'MODERATE', FALSE, 'POSSIBLE', 'RECOVERED' FROM range(1,11) t(i)")
        connection.execute("INSERT INTO ae SELECT 'P' || i, i, 'EVENT_X', 'Other', DATE '2026-02-01', 'MODERATE', FALSE, 'UNRELATED', 'RECOVERED' FROM range(1,3) t(i)")
        connection.execute("INSERT INTO ae VALUES ('D20', 2, 'EVENT_X', 'Other', DATE '2026-11-01', 'MODERATE', FALSE, 'POSSIBLE', 'RECOVERED')")
        row = connection.execute("""SELECT a,b,c,d,prr,median_onset_days FROM v_disproportionality(DATE '2026-06-01')
            WHERE source='synthetic' AND drug='DRUG_A' AND event='EVENT_X'""").fetchone()
    assert row[:4] == (10, 10, 2, 18)
    assert abs(row[4] - 5.0) < 1e-10
    assert row[5] == 31

