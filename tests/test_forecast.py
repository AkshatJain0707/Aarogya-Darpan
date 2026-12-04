from datetime import date
from pathlib import Path

import duckdb

from models.forecast.accrual import train
from scripts.setup_db import main as setup_database


def test_accrual_forecast_provenance_and_as_of(tmp_path: Path, monkeypatch) -> None:
    database=tmp_path/"forecast.duckdb"
    monkeypatch.setattr("sys.argv",["setup_db.py","--path",str(database)])
    setup_database()
    with duckdb.connect(str(database)) as db:
        db.execute("INSERT INTO ae VALUES ('S1',1,'E','Other',DATE '2026-01-03','MILD',FALSE,'POSSIBLE','RECOVERED')")
        db.execute("INSERT INTO ae VALUES ('S2',1,'E','Other',DATE '2026-02-03','MILD',FALSE,'POSSIBLE','RECOVERED')")
        db.execute("INSERT INTO ae VALUES ('S3',1,'E','Other',DATE '2026-06-03','MILD',FALSE,'POSSIBLE','RECOVERED')")
    result=train(database,date(2026,3,15),42,2)
    assert result["trained_through"]=="2026-03-15"
    assert result["periods"]==2
    with duckdb.connect(str(database),read_only=True) as db:
        rows=db.execute("SELECT trained_through,seed,forecast_mean,period_start FROM fc_accrual ORDER BY period_start").fetchall()
    assert all(row[0]==date(2026,3,15) and row[1]==42 for row in rows)
    assert abs(rows[0][2]-(2/3))<1e-10

