"""Generate a deterministic synthetic trial and canonical CSV exports."""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]
START_DATE = date(2025, 1, 1)
COUNTRIES = ("US", "GB", "IN", "DE", "CA")
SEXES = ("F", "M", "X")
SEVERITIES = ("MILD", "MODERATE", "SEVERE")


def _write_csv(path: Path, header: list[str], rows: list[tuple[Any, ...]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def generate(seed: int, config_path: Path, database_path: Path, export_dir: Path) -> dict[str, int]:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    study_id = str(config["study"])
    arms = list(config["arms"])
    subjects_n = int(config["n_subjects"])
    signals = list(config["signals"])
    if subjects_n < 2 or len(arms) != 2:
        raise ValueError("The study requires at least two subjects and exactly two arms.")
    if len({item["id"] for item in signals}) != len(signals):
        raise ValueError("Signal IDs must be unique within the study.")
    if any(signal["arm"] not in arms for signal in signals):
        raise ValueError("Every planted signal arm must be listed in arms.")

    rng = random.Random(seed)
    shuffled_arms = [arms[index % len(arms)] for index in range(subjects_n)]
    rng.shuffle(shuffled_arms)
    dm_rows: list[tuple[Any, ...]] = []
    ex_rows: list[tuple[Any, ...]] = []
    ae_rows: list[tuple[Any, ...]] = []
    for index, arm in enumerate(shuffled_arms, start=1):
        subject = f"{study_id}-{index:06d}"
        start = START_DATE + timedelta(days=rng.randrange(0, 31))
        dm_rows.append((subject, study_id, arm, rng.randint(18, 85), rng.choice(SEXES),
                        rng.choice(COUNTRIES), f"SITE-{rng.randint(1, 20):02d}", start.isoformat()))
        ex_rows.append((subject, 0.0 if arm == "PLACEBO" else 10.0, "mg", start.isoformat(),
                        (start + timedelta(days=180)).isoformat()))
        seq = 0
        for signal in signals:
            baseline = float(signal.get("baseline_probability", 0.02))
            probability = baseline * float(signal["true_rr"]) if arm == signal["arm"] else baseline
            if rng.random() < min(probability, 1.0):
                seq += 1
                onset = signal["onset"]
                day, shape = int(onset["day"]), onset["shape"]
                if shape == "early":
                    offset = rng.randint(0, max(day, 1))
                elif shape == "delayed":
                    offset = day + rng.randint(0, 45)
                else:
                    offset = rng.randint(0, 180)
                severity = rng.choices(SEVERITIES, weights=(0.60, 0.30, 0.10), k=1)[0]
                ae_rows.append((subject, seq, signal["event"], signal.get("body_system", "Other"),
                                (start + timedelta(days=offset)).isoformat(), severity, severity == "SEVERE",
                                "POSSIBLE" if arm != "PLACEBO" else "UNRELATED", "RECOVERED"))
        for event_no in range(int(config.get("background_events", 0))):
            if rng.random() >= float(config.get("background_event_probability", 0.01)):
                continue
            seq += 1
            severity = rng.choice(SEVERITIES)
            ae_rows.append((subject, seq, f"Background event {event_no + 1:03d}", "Other",
                            (start + timedelta(days=rng.randint(0, 180))).isoformat(), severity, False,
                            "UNRELATED", "RECOVERED"))

    truth_rows = [(str(s["id"]), study_id, str(s["arm"]), str(s["event"]), float(s["true_rr"]),
                   str(s["onset"]["shape"]), int(s["onset"]["day"])) for s in signals]
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database_path)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            connection.execute("DELETE FROM ae WHERE usubjid IN (SELECT usubjid FROM dm WHERE study_id = ?)", [study_id])
            connection.execute("DELETE FROM ex WHERE usubjid IN (SELECT usubjid FROM dm WHERE study_id = ?)", [study_id])
            connection.execute("DELETE FROM dm WHERE study_id = ?", [study_id])
            connection.execute("DELETE FROM truth_signal WHERE study_id = ?", [study_id])
            connection.executemany("INSERT INTO dm VALUES (?, ?, ?, ?, ?, ?, ?, ?)", dm_rows)
            connection.executemany("INSERT INTO ex VALUES (?, ?, ?, ?, ?)", ex_rows)
            connection.executemany("INSERT INTO ae VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", ae_rows)
            connection.executemany(
                "INSERT INTO truth_signal (signal_id, study_id, arm, aedecod, true_rr, onset_shape, onset_day) VALUES (?, ?, ?, ?, ?, ?, ?)",
                truth_rows,
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise

    export_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(export_dir / "dm.csv", ["usubjid", "study_id", "arm", "age", "sex", "country", "site_id", "rfstdtc"], dm_rows)
    _write_csv(export_dir / "ex.csv", ["usubjid", "exdose", "exdoseu", "exstdtc", "exendtc"], ex_rows)
    _write_csv(export_dir / "ae.csv", ["usubjid", "aeseq", "aedecod", "aebodsys", "aestdtc", "aesev", "aeser", "aerel", "aeout"], ae_rows)
    _write_csv(export_dir / "truth_signal.csv", ["signal_id", "study_id", "arm", "aedecod", "true_rr", "onset_shape", "onset_day"], truth_rows)
    return {"subjects": len(dm_rows), "exposures": len(ex_rows), "adverse_events": len(ae_rows), "planted_signals": len(truth_rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "planted_signals.yaml")
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "signalforge.duckdb")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "generated")
    args = parser.parse_args()
    if not args.database.exists():
        raise SystemExit("Database is missing. Run scripts/setup_db.py first.")
    counts = generate(args.seed, args.config, args.database, args.output_dir)
    print(f"Generated {counts['subjects']} subjects, {counts['adverse_events']} AEs, and {counts['planted_signals']} planted signals using seed {args.seed}.")


if __name__ == "__main__":
    main()

