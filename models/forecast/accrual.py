"""Leakage-safe monthly synthetic AE accrual forecast with rolling-origin checks."""
from __future__ import annotations

import argparse
import json
import math
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]


def train(database: Path, as_of: date, seed: int, horizon: int = 3) -> dict:
    with duckdb.connect(str(database)) as db:
        rows = db.execute("""SELECT DATE_TRUNC('month', aestdtc)::DATE AS month, COUNT(*) AS n
            FROM ae WHERE aestdtc <= ? GROUP BY 1 ORDER BY 1""", [as_of]).fetchall()
        months = {row[0]: int(row[1]) for row in rows}
        if not months:
            raise ValueError("No synthetic adverse events are available through as_of.")
        start = min(months)
        series = []
        current = start
        while current <= as_of.replace(day=1):
            series.append(months.get(current, 0))
            current = date(current.year + (current.month == 12), 1 if current.month == 12 else current.month + 1, 1)
        # Rolling one-step origins; each forecast uses only observations preceding its target.
        errors, baseline_errors, coverage = [], [], []
        for origin in range(2, len(series)):
            history = series[:origin]
            actual = series[origin]
            prediction = sum(history) / len(history)
            baseline = history[-1]
            errors.append(abs(actual - prediction))
            baseline_errors.append(abs(actual - baseline))
            radius = 1.28 * math.sqrt(max(prediction, 1.0))
            coverage.append(float(prediction-radius <= actual <= prediction+radius))
        scale = sum(abs(series[i]-series[i-1]) for i in range(1,len(series))) / max(len(series)-1,1)
        mase = (sum(errors)/len(errors)/scale) if errors and scale else 0.0
        baseline_mase = (sum(baseline_errors)/len(baseline_errors)/scale) if baseline_errors and scale else 0.0
        metrics = {"mase": mase, "seasonal_naive_mase": baseline_mase,
                   "coverage_80": sum(coverage)/len(coverage) if coverage else None,
                   "rolling_origins": len(errors), "beats_baseline": mase < baseline_mase}
        model_id = f"fc-accrual-{seed}-{as_of.isoformat()}"
        mean = sum(series[-6:]) / len(series[-6:])
        rows_out = []
        year, month = as_of.year, as_of.month
        for _ in range(horizon):
            month += 1
            if month == 13:
                month, year = 1, year+1
            variance = max(mean, 1.0)
            rows_out.append((model_id, "poisson-rate-1", as_of, seed, json.dumps(metrics,sort_keys=True),
                date(year,month,1), mean, max(0,mean-0.674*math.sqrt(variance)),mean+0.674*math.sqrt(variance),
                max(0,mean-1.282*math.sqrt(variance)),mean+1.282*math.sqrt(variance),
                max(0,mean-1.96*math.sqrt(variance)),mean+1.96*math.sqrt(variance)))
        db.execute("DELETE FROM fc_accrual WHERE model_id=?", [model_id])
        db.executemany("""INSERT INTO fc_accrual(model_id,model_version,trained_through,seed,metrics_json,
            period_start,forecast_mean,lower_50,upper_50,lower_80,upper_80,lower_95,upper_95)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", rows_out)
    return {"model_id": model_id, "trained_through": as_of.isoformat(), "metrics": metrics,
            "periods": len(rows_out), "label": "Synthetic AE count forecast"}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",type=Path,default=ROOT/"data"/"signalforge.duckdb")
    parser.add_argument("--as-of",type=date.fromisoformat,default=date.today())
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--horizon",type=int,default=3)
    args=parser.parse_args()
    print(json.dumps(train(args.database,args.as_of,args.seed,args.horizon)))


if __name__ == "__main__":
    main()

