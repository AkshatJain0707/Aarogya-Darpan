from pathlib import Path

import duckdb

from generator.chaos import ROOT, inject
from generator.cli import generate
from scripts.setup_db import main as setup_database


def test_chaos_issues_are_all_caught(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "dq.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(database)])
    setup_database()
    generate(42, ROOT / "config" / "planted_signals.yaml", database, tmp_path / "csv")
    injected = inject(database, 42, "SF-001", ROOT / "config" / "chaos.yaml")
    with duckdb.connect(str(database), read_only=True) as connection:
        result = connection.execute("SELECT injected,caught,missed,false_alarms,catch_rate FROM v_dq_scoreboard()").fetchone()
    assert injected == 4
    assert result == (4, 4, 0, 0, 1.0)

