from datetime import date
from pathlib import Path

import duckdb

from scripts.setup_db import main as setup_database


def test_scoreboard_scores_known_signal(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "arena.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(database)])
    setup_database()
    with duckdb.connect(str(database)) as connection:
        connection.execute("INSERT INTO dm SELECT 'D'||i,'STUDY','DRUG_A',40,'F','US','S1',DATE '2026-01-01' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO dm SELECT 'P'||i,'STUDY','PLACEBO',40,'F','US','S2',DATE '2026-01-01' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO ex SELECT 'D'||i,10,'mg',DATE '2026-01-01',DATE '2026-12-31' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO ex SELECT 'P'||i,0,'mg',DATE '2026-01-01',DATE '2026-12-31' FROM range(1,21) t(i)")
        connection.execute("INSERT INTO ae SELECT 'D'||i,i,'EVENT_X','Other',DATE '2026-02-01','SEVERE',TRUE,'POSSIBLE','RECOVERED' FROM range(1,11) t(i)")
        connection.execute("INSERT INTO ae VALUES ('P1',1,'EVENT_X','Other',DATE '2026-02-01','MILD',FALSE,'UNRELATED','RECOVERED')")
        connection.execute("INSERT INTO truth_signal VALUES ('S1','STUDY','DRUG_A','EVENT_X',3.0,'early',7)")
        rows = connection.execute("SELECT method,true_positive,false_positive,false_negative,sensitivity,precision FROM v_scoreboard(DATE '2026-12-31')").fetchall()
    assert len(rows) == 4
    assert all(row[1:4] == (1, 0, 0) for row in rows)
    assert all(row[4:] == (1.0, 1.0) for row in rows)

