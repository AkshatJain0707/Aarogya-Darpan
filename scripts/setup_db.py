"""Create the local DuckDB database and initialize its schema."""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", type=Path, default=ROOT / "data" / "signalforge.duckdb")
    args = parser.parse_args()
    args.path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(args.path))
    try:
        for sql_file in sorted((ROOT / "sql").glob("*.sql")):
            connection.execute(sql_file.read_text(encoding="utf-8"))
    finally:
        connection.close()
    print(f"Initialized SignalForge database at {args.path}")


if __name__ == "__main__":
    main()

