"""Create a reproducibly corrupted copy of a synthetic study for DQ exercises."""
from __future__ import annotations

import argparse
import hashlib
import random
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]


def inject(database: Path, seed: int, study_id: str, config_path: Path) -> int:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    rng = random.Random(seed)
    with duckdb.connect(str(database)) as db:
        people = [row[0] for row in db.execute("SELECT usubjid FROM dm WHERE study_id=? ORDER BY usubjid", [study_id]).fetchall()]
        if len(people) < 4:
            raise ValueError("Generate the synthetic study before injecting DQ issues.")
        events = db.execute("""SELECT usubjid,aeseq,aedecod,aestdtc FROM ae
            WHERE usubjid IN (SELECT usubjid FROM dm WHERE study_id=?) ORDER BY usubjid,aeseq""", [study_id]).fetchall()
        if not events:
            raise ValueError("The study has no adverse events to duplicate.")
        rng.shuffle(people)
        rng.shuffle(events)
        db.execute("BEGIN TRANSACTION")
        try:
            for table in ("dq_subject", "dq_exposure", "dq_adverse_event"):
                db.execute(f"DELETE FROM {table}")
            db.execute("DELETE FROM dq_issue_truth")
            db.execute("INSERT INTO dq_subject SELECT usubjid,age,rfstdtc FROM dm WHERE study_id=?", [study_id])
            db.execute("INSERT INTO dq_exposure SELECT e.usubjid,e.exdose,e.exdoseu,e.exstdtc,e.exendtc FROM ex e JOIN dm d USING(usubjid) WHERE d.study_id=?", [study_id])
            db.execute("INSERT INTO dq_adverse_event SELECT a.usubjid,a.aeseq,a.aedecod,a.aestdtc FROM ae a JOIN dm d USING(usubjid) WHERE d.study_id=?", [study_id])
            truth = []
            issue_counts = config["issues"]
            for issue_type, count in issue_counts.items():
                if issue_type == "impossible_age":
                    for subject in people[:count]:
                        db.execute("UPDATE dq_subject SET age=145 WHERE usubjid=?", [subject])
                        truth.append((subject, "dq_subject", subject, issue_type))
                elif issue_type in ("missing_exposure_date", "unit_mixup"):
                    for i, subject in enumerate(people[count:count*2] if issue_type == "missing_exposure_date" else people[count*2:count*3]):
                        if issue_type == "missing_exposure_date":
                            db.execute("UPDATE dq_exposure SET exstdtc=NULL WHERE usubjid=?", [subject])
                        else:
                            db.execute("UPDATE dq_exposure SET exdoseu='g' WHERE usubjid=?", [subject])
                        truth.append((subject, "dq_exposure", subject, issue_type))
                elif issue_type == "duplicate_event":
                    for event in events[:count]:
                        subject, sequence, term, onset = event
                        db.execute("INSERT INTO dq_adverse_event VALUES (?,?,?,?)", event)
                        key = f"{subject}:{sequence}"
                        truth.append((key, "dq_adverse_event", key, issue_type))
                else:
                    raise ValueError(f"Unsupported configured issue type: {issue_type}")
            for key, table, row_key, kind in truth:
                issue_id = hashlib.sha256(f"{seed}:{kind}:{key}".encode()).hexdigest()[:24]
                db.execute("INSERT INTO dq_issue_truth VALUES (?,?,?,?)", [issue_id, table, row_key, kind])
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise
    return len(truth)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--study", default="SF-001")
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "signalforge.duckdb")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "chaos.yaml")
    args = parser.parse_args()
    count = inject(args.database, args.seed, args.study, args.config)
    print(f"Injected {count} known DQ issues using seed {args.seed}.")


if __name__ == "__main__":
    main()

