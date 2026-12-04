from pathlib import Path

import duckdb

import loaders.openfda as openfda
from scripts.setup_db import main as setup_database


def _database(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "rw.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(path)])
    setup_database()
    return path


def test_openfda_loader_resumes_and_normalizes_reports(tmp_path: Path, monkeypatch) -> None:
    database = _database(tmp_path, monkeypatch)
    calls = []
    report = {
        "safetyreportid": "10000001", "receivedate": "20260115", "serious": "1",
        "patient": {
            "patientonsetage": "48", "patientonsetageunit": "800", "patientsex": "2",
            "drug": [{"medicinalproduct": "METFORMIN", "drugcharacterization": "1"}],
            "reaction": [{"reactionmeddrapt": "NAUSEA"}],
        },
    }
    def fake_fetch(drug, skip, limit, api_key):
        calls.append(skip)
        return [report] if skip == 0 else []
    monkeypatch.setattr(openfda, "_fetch", fake_fetch)

    first = openfda.load_drug(database, "metformin", limit=1, max_pages=1, delay_seconds=0)
    second = openfda.load_drug(database, "metformin", limit=1, max_pages=1, delay_seconds=0)
    assert first["status"] == "paused"
    assert second["status"] == "complete"
    assert calls == [0, 1]
    with duckdb.connect(str(database), read_only=True) as connection:
        case = connection.execute("SELECT age, sex, serious FROM rw_case").fetchone()
        drugs = connection.execute("SELECT drug_name, role FROM rw_drug").fetchall()
        reactions = connection.execute("SELECT pt FROM rw_reaction").fetchall()
    assert case == (48.0, "F", True)
    assert drugs == [("METFORMIN", "PS")]
    assert reactions == [("NAUSEA",)]

