"""Build static frontend and reproducible demo analytics for Vercel."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def npm_run(*args: str) -> None:
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        raise SystemExit("npm is required to build the Aarogya Darpan frontend.")
    if os.name == "nt":
        command = " ".join([f'"{npm}"', *args])
        subprocess.run(command, cwd=ROOT, shell=True, check=True)
    else:
        run([npm, *args])


def main() -> None:
    frontend_dist = ROOT / "web" / "dist" / "index.html"
    if os.getenv("AAROGYA_PREBUILT_FRONTEND") == "1":
        if not frontend_dist.is_file():
            raise SystemExit("Prebuilt frontend requested, but web/dist/index.html is missing.")
    else:
        if not (ROOT / "web" / "node_modules" / ".bin" / "vite").exists():
            npm_run("ci", "--prefix", "web")
        npm_run("run", "build", "--prefix", "web")
    run([sys.executable, "scripts/setup_db.py"])
    run([sys.executable, "-m", "generator.cli", "--seed", "42"])
    run([sys.executable, "-m", "generator.chaos", "--seed", "42"])
    as_of = date.today().isoformat()
    run([sys.executable, "-m", "models.forecast.accrual", "--as-of", as_of, "--seed", "42"])
    run([sys.executable, "-m", "models.recommenders.triage", "--as-of", as_of, "--seed", "42"])


if __name__ == "__main__":
    main()

