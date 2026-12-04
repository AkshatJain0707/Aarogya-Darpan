from datetime import date
from pathlib import Path

import duckdb

from models.recommenders.triage import train
from scripts.setup_db import main as setup_database


def test_triage_persists_explanations_and_baselines(tmp_path: Path, monkeypatch) -> None:
    database=tmp_path/"triage.duckdb"
    monkeypatch.setattr("sys.argv",["setup_db.py","--path",str(database)])
    setup_database()
    with duckdb.connect(str(database)) as db:
        db.execute("INSERT INTO dm SELECT 'D'||i,'STUDY','DRUG_A',40,'F','US','S1',DATE '2026-01-01' FROM range(1,21) t(i)")
        db.execute("INSERT INTO dm SELECT 'P'||i,'STUDY','PLACEBO',40,'F','US','S2',DATE '2026-01-01' FROM range(1,21) t(i)")
        db.execute("INSERT INTO ex SELECT 'D'||i,10,'mg',DATE '2026-01-01',DATE '2026-12-31' FROM range(1,21) t(i)")
        db.execute("INSERT INTO ex SELECT 'P'||i,0,'mg',DATE '2026-01-01',DATE '2026-12-31' FROM range(1,21) t(i)")
        db.execute("INSERT INTO ae SELECT 'D'||i,i,'EVENT_X','Other',DATE '2026-02-01','SEVERE',TRUE,'POSSIBLE','RECOVERED' FROM range(1,11) t(i)")
        db.execute("INSERT INTO ae VALUES ('P1',1,'EVENT_X','Other',DATE '2026-02-01','MILD',FALSE,'UNRELATED','RECOVERED')")
        db.execute("INSERT INTO truth_signal VALUES ('S1','STUDY','DRUG_A','EVENT_X',3.0,'early',7)")
    result=train(database,date(2026,12,31),42,1)
    assert result["suggestions"]==1
    assert result["metrics"]["precision_at_k"]==1.0
    with duckdb.connect(str(database),read_only=True) as db:
        row=db.execute("SELECT seed,trained_through,explanation_json FROM rec_triage").fetchone()
    assert row[0]==42 and row[1]==date(2026,12,31)
    assert 'human review' in row[2]

