from pathlib import Path

import duckdb

from scripts.setup_db import main


def test_database_schema_creates_core_tables(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "signalforge.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(database)])
    main()
    with duckdb.connect(str(database), read_only=True) as connection:
        tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    assert {"dm", "ex", "ae", "truth_signal", "dq_issue_truth", "rw_case", "rw_drug", "rw_reaction"} <= tables

