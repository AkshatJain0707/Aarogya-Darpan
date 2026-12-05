"""Thin API boundary; business metrics must come from SQL views."""
import os
from datetime import date
from pathlib import Path
from typing import Any, Literal
import json
import uuid
from api.live_intelligence import router as live_intelligence_router

import duckdb
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="Aarogya Darpan API",
    version="0.1.0",
    telemetry={"tracing": False, "metrics": False, "logs": False},
)
app.include_router(live_intelligence_router)
ROOT = Path(__file__).resolve().parents[1]
DATABASE = Path(os.getenv("SIGNALFORGE_DB", ROOT / "data" / "signalforge.duckdb"))


class DojoAnswer(BaseModel):
    session_id: str = Field(min_length=1, max_length=80)
    drug: str
    event: str
    answer: Literal["true", "false", "follow_up"]


class CausalityAnswers(BaseModel):
    source: Literal["synthetic", "faers"] = "synthetic"
    drug: str
    event: str
    answers: dict[str, Literal["yes", "no", "unknown"]]


def _view(as_of: date) -> str:
    # `as_of` is parsed as a date by FastAPI, so this literal is constrained to ISO digits.
    return f"v_disproportionality(DATE '{as_of.isoformat()}')"


def _rows(sql: str, params: list[Any]) -> list[dict[str, Any]]:
    if not DATABASE.exists():
        raise HTTPException(status_code=503, detail="Database is not initialized. Run scripts/setup_db.py.")
    try:
        with duckdb.connect(str(DATABASE), read_only=True) as connection:
            cursor = connection.execute(sql, params)
            names = [column[0] for column in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]
    except duckdb.Error as error:
        raise HTTPException(status_code=503, detail=f"Analytics query failed: {error}") from error


@app.get("/health")
def health() -> dict[str, str | bool]:
    feature_ai = os.getenv("FEATURE_AI", "false").strip().lower() == "true"
    return {"status": "ok", "feature_ai": feature_ai}


@app.get("/api/meta")
def metadata() -> dict[str, str]:
    return {"name": "Aarogya Darpan", "notice": "This software is not medical advice."}


@app.get("/api/summary")
def summary(as_of: date | None = None) -> dict[str, Any]:
    as_of = as_of or date.today()
    rows = _rows(f"""SELECT source, COUNT(*) AS pairs,
        COUNT(*) FILTER (WHERE signal_flag) AS flagged_pairs,
        COALESCE(SUM(a), 0) AS reports_or_subjects
        FROM {_view(as_of)} GROUP BY source ORDER BY source""", [])
    return {"as_of": as_of, "sources": rows}


@app.get("/api/signals")
def signals(as_of: date | None = None, source: str | None = None,
            limit: int = 250) -> list[dict[str, Any]]:
    as_of = as_of or date.today()
    if not 1 <= limit <= 2000:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 2000")
    sql = f"SELECT * FROM {_view(as_of)}"
    params: list[Any] = []
    if source:
        sql += " WHERE source = ?"
        params.append(source)
    sql += " ORDER BY signal_flag DESC, prr DESC NULLS LAST, a DESC LIMIT ?"
    params.append(limit)
    return _rows(sql, params)


@app.get("/api/inspector")
def inspector(drug: str, event: str, source: str = "synthetic",
              as_of: date | None = None) -> dict[str, Any]:
    as_of = as_of or date.today()
    rows = _rows(f"""SELECT * FROM {_view(as_of)}
        WHERE source=? AND drug=? AND event=? LIMIT 1""", [source, drug, event])
    if not rows:
        raise HTTPException(status_code=404, detail="No matching drug-event pair for this source and date.")
    return rows[0]


@app.get("/api/scoreboard")
def scoreboard(as_of: date | None = None) -> list[dict[str, Any]]:
    as_of = as_of or date.today()
    return _rows(f"SELECT * FROM v_scoreboard(DATE '{as_of.isoformat()}') ORDER BY method", [])


@app.get("/api/dq-scoreboard")
def dq_scoreboard() -> list[dict[str, Any]]:
    return _rows("SELECT * FROM v_dq_scoreboard()", [])


@app.get("/api/triage")
def triage(limit: int = 20) -> list[dict[str, Any]]:
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    return _rows("""SELECT drug,event,rank,priority_score,explanation_json,trained_through,metrics_json
        FROM rec_triage ORDER BY created_at DESC,rank LIMIT ?""",[limit])


@app.get("/api/forecast/accrual")
def accrual_forecast() -> dict[str, Any]:
    rows=_rows("""SELECT model_id,model_version,trained_through,seed,metrics_json,period_start,
        forecast_mean,lower_50,upper_50,lower_80,upper_80,lower_95,upper_95
        FROM fc_accrual ORDER BY created_at DESC,period_start LIMIT 36""",[])
    return {"label":"Forecast of synthetic AE counts, not risk","periods":rows}


@app.get("/api/dojo/queue")
def dojo_queue(as_of: date | None = None, limit: int = 20) -> list[dict[str, Any]]:
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    as_of = as_of or date.today()
    return _rows(f"""SELECT drug,event,a,prr,unstable FROM {_view(as_of)}
        WHERE source='synthetic' ORDER BY a DESC LIMIT ?""", [limit])


@app.post("/api/dojo/attempt")
def dojo_attempt(payload: DojoAnswer) -> dict[str, Any]:
    if not DATABASE.exists():
        raise HTTPException(status_code=503, detail="Database is not initialized.")
    with duckdb.connect(str(DATABASE)) as connection:
        is_truth = connection.execute("SELECT COUNT(*)>0 FROM truth_signal WHERE arm=? AND aedecod=?", [payload.drug,payload.event]).fetchone()[0]
        correct = payload.answer == ("true" if is_truth else "false")
        attempt_id = str(uuid.uuid4())
        connection.execute("INSERT INTO dojo_attempt(attempt_id,session_id,drug,event,answer,correct) VALUES (?,?,?,?,?,?)",
                           [attempt_id,payload.session_id,payload.drug,payload.event,payload.answer,correct])
    return {"attempt_id": attempt_id, "correct": correct, "answer_key_revealed": True, "is_planted_truth": bool(is_truth)}


@app.post("/api/causality")
def save_causality(payload: CausalityAnswers) -> dict[str, Any]:
    if set(payload.answers) != {str(i) for i in range(1,11)}:
        raise HTTPException(status_code=422, detail="Answer all ten Naranjo questions.")
    yes = {1:1,2:2,3:1,4:2,5:-1,6:-1,7:1,8:1,9:1,10:1}
    no = {1:0,2:-1,3:0,4:-1,5:2,6:1,7:0,8:0,9:0,10:0}
    score = sum((yes if answer == "yes" else no if answer == "no" else {}).get(int(question),0)
                for question,answer in payload.answers.items())
    category = "definite" if score >= 9 else "probable" if score >= 5 else "possible" if score >= 1 else "doubtful"
    assessment_id = str(uuid.uuid4())
    with duckdb.connect(str(DATABASE)) as connection:
        connection.execute("INSERT INTO causality_assessment VALUES (?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
                           [assessment_id,payload.source,payload.drug,payload.event,json.dumps(payload.answers,sort_keys=True),score,category])
    return {"assessment_id": assessment_id, "total_score": score, "category": category,
            "notice": "Educational assessment only; it does not establish causation."}
