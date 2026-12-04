import csv
from pathlib import Path

import duckdb
import yaml

from generator.cli import ROOT, generate
from scripts.setup_db import main as setup_database


def _fresh_database(path: Path, monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(path)])
    setup_database()


def test_seeded_generation_exports_identical_bytes(tmp_path: Path, monkeypatch) -> None:
    db_a, db_b = tmp_path / "a.duckdb", tmp_path / "b.duckdb"
    _fresh_database(db_a, monkeypatch)
    _fresh_database(db_b, monkeypatch)
    out_a, out_b = tmp_path / "a", tmp_path / "b"
    result_a = generate(42, ROOT / "config" / "planted_signals.yaml", db_a, out_a)
    result_b = generate(42, ROOT / "config" / "planted_signals.yaml", db_b, out_b)
    assert result_a == result_b
    for filename in ("dm.csv", "ex.csv", "ae.csv", "truth_signal.csv"):
        assert (out_a / filename).read_bytes() == (out_b / filename).read_bytes()


def test_truth_table_matches_config(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "study.duckdb"
    _fresh_database(db, monkeypatch)
    generate(7, ROOT / "config" / "planted_signals.yaml", db, tmp_path / "csv")
    config = yaml.safe_load((ROOT / "config" / "planted_signals.yaml").read_text(encoding="utf-8"))
    with duckdb.connect(str(db), read_only=True) as connection:
        truth = connection.execute("SELECT signal_id, arm, aedecod, true_rr FROM truth_signal ORDER BY signal_id").fetchall()
        people = connection.execute("SELECT COUNT(*) FROM dm WHERE study_id = ?", [config["study"]]).fetchone()[0]
    expected = sorted((s["id"], s["arm"], s["event"], float(s["true_rr"])) for s in config["signals"])
    assert truth == expected
    assert people == config["n_subjects"]

