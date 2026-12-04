"""Bounded, resumable loader for public openFDA drug-event report fields."""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "https://api.fda.gov/drug/event.json"
DEFAULT_DRUGS = ("atorvastatin", "metformin", "lisinopril", "omeprazole", "amoxicillin")


def _date(value: Any):
    if not value:
        return None
    try:
        return datetime.strptime(str(value), "%Y%m%d").date()
    except ValueError:
        return None


def _age_years(patient: dict[str, Any]):
    try:
        age = float(patient.get("patientonsetage"))
        unit = str(patient.get("patientonsetageunit", ""))
        if unit == "800":  # years
            return age
        if unit == "801":  # months
            return age / 12
        if unit == "802":  # weeks
            return age / 52.1429
        if unit == "803":  # days
            return age / 365.25
    except (TypeError, ValueError):
        pass
    return None


def _fetch(drug: str, skip: int, limit: int, api_key: str | None) -> list[dict[str, Any]]:
    term = drug.replace('"', "")
    query = f'patient.drug.medicinalproduct:"{term}"'
    params = {"search": query, "limit": str(limit), "skip": str(skip)}
    if api_key:
        params["api_key"] = api_key
    request = urllib.request.Request(
        f"{ENDPOINT}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": "SignalForge/0.1 (educational pharmacovigilance research)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("results", [])


def _normalize(report: dict[str, Any]):
    report_id = str(report.get("safetyreportid", "")).strip()
    if not report_id:
        return None
    patient = report.get("patient") or {}
    sex_code = str(patient.get("patientsex", ""))
    sex = {"1": "M", "2": "F"}.get(sex_code)
    case_row = (report_id, _date(report.get("receivedate")), _age_years(patient), sex,
                str(report.get("serious", "")) == "1")
    drugs = []
    for item in patient.get("drug", []) or []:
        name = str(item.get("medicinalproduct", "")).strip()
        if not name:
            continue
        role = {"1": "PS", "2": "SS", "3": "C"}.get(str(item.get("drugcharacterization", "")), "UNK")
        drugs.append((report_id, name, role))
    reactions = []
    for item in patient.get("reaction", []) or []:
        term = str(item.get("reactionmeddrapt", "")).strip()
        if term:
            reactions.append((report_id, term))
    return case_row, sorted(set(drugs)), sorted(set(reactions))


def load_drug(database: Path, drug: str, *, limit: int = 100, max_pages: int = 5,
              delay_seconds: float = 0.3, api_key: str | None = None) -> dict[str, Any]:
    if not 1 <= limit <= 1000:
        raise ValueError("openFDA page limit must be between 1 and 1000")
    if max_pages < 1 or delay_seconds < 0:
        raise ValueError("max_pages must be positive and delay_seconds nonnegative")
    query_key = drug.strip().upper()
    import_id = str(uuid.uuid4())
    pages = records = 0
    connection = duckdb.connect(str(database))
    try:
        connection.execute("""INSERT INTO loader_state(query_key) VALUES (?) ON CONFLICT(query_key) DO NOTHING""", [query_key])
        state = connection.execute("SELECT next_skip, is_complete FROM loader_state WHERE query_key = ?", [query_key]).fetchone()
        if state[1]:
            return {"drug": drug, "status": "complete", "pages": 0, "records": 0}
        skip = int(state[0])
        connection.execute("INSERT INTO rw_import_run(import_id, source, query_key, status) VALUES (?, 'openFDA', ?, 'running')", [import_id, query_key])
        for _ in range(max_pages):
            try:
                batch = _fetch(drug, skip, limit, api_key)
            except urllib.error.HTTPError as error:
                if error.code == 404:  # openFDA returns 404 when a valid query has no matches
                    batch = []
                elif error.code == 429 or error.code >= 500:
                    connection.execute("UPDATE rw_import_run SET status='paused', details=? WHERE import_id=?", [f"HTTP {error.code}; resume with the same drug", import_id])
                    connection.execute("UPDATE loader_state SET next_skip=?, updated_at=CURRENT_TIMESTAMP WHERE query_key=?", [skip, query_key])
                    return {"drug": drug, "status": "paused", "pages": pages, "records": records, "next_skip": skip}
                else:
                    raise
            if not batch:
                connection.execute("UPDATE loader_state SET is_complete=TRUE, updated_at=CURRENT_TIMESTAMP WHERE query_key=?", [query_key])
                break
            connection.execute("BEGIN TRANSACTION")
            try:
                for report in batch:
                    normalized = _normalize(report)
                    if normalized is None:
                        continue
                    case_row, drug_rows, reaction_rows = normalized
                    connection.execute("INSERT INTO rw_case VALUES (?, ?, ?, ?, ?) ON CONFLICT(report_id) DO NOTHING", case_row)
                    connection.executemany("INSERT INTO rw_drug VALUES (?, ?, ?) ON CONFLICT DO NOTHING", drug_rows)
                    connection.executemany("INSERT INTO rw_reaction VALUES (?, ?) ON CONFLICT DO NOTHING", reaction_rows)
                skip += len(batch)
                pages += 1
                records += len(batch)
                connection.execute("""UPDATE loader_state SET next_skip=?, page_count=page_count+1,
                    record_count=record_count+?, updated_at=CURRENT_TIMESTAMP WHERE query_key=?""", [skip, len(batch), query_key])
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
            if len(batch) < limit:
                connection.execute("UPDATE loader_state SET is_complete=TRUE WHERE query_key=?", [query_key])
                break
            if pages < max_pages:
                time.sleep(delay_seconds)
        status = connection.execute("SELECT is_complete FROM loader_state WHERE query_key=?", [query_key]).fetchone()[0]
        final_status = "complete" if status else "paused"
        connection.execute("UPDATE rw_import_run SET finished_at=CURRENT_TIMESTAMP, page_count=?, record_count=?, status=? WHERE import_id=?",
                           [pages, records, final_status, import_id])
        return {"drug": drug, "status": final_status, "pages": pages, "records": records, "next_skip": skip}
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "signalforge.duckdb")
    parser.add_argument("--drugs", nargs="+", default=list(DEFAULT_DRUGS))
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=5, help="Bound work per drug per run; resume by rerunning")
    parser.add_argument("--delay", type=float, default=0.3)
    args = parser.parse_args()
    if not args.database.exists():
        raise SystemExit("Database is missing. Run scripts/setup_db.py first.")
    key = os.getenv("OPENFDA_API_KEY")
    for drug in args.drugs:
        print(json.dumps(load_drug(args.database, drug, limit=args.limit, max_pages=args.max_pages,
                                   delay_seconds=args.delay, api_key=key)))


if __name__ == "__main__":
    main()

