from pathlib import Path

from api import main as api
from scripts.setup_db import main as setup_database


def test_dojo_and_causality_persist(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "learning.duckdb"
    monkeypatch.setattr("sys.argv", ["setup_db.py", "--path", str(database)])
    setup_database()
    monkeypatch.setattr(api, "DATABASE", database)
    with __import__("duckdb").connect(str(database)) as connection:
        connection.execute("INSERT INTO truth_signal VALUES ('S1','STUDY','DRUG_A','EVENT_X',3,'early',7)")
    answer = api.dojo_attempt(api.DojoAnswer(session_id="learner-1",drug="DRUG_A",event="EVENT_X",answer="true"))
    assert answer["correct"] is True and answer["is_planted_truth"] is True
    responses = {str(i): "yes" for i in range(1,11)}
    result = api.save_causality(api.CausalityAnswers(drug="DRUG_A",event="EVENT_X",answers=responses))
    assert result["total_score"] == 8
    assert result["category"] == "probable"

