"""Initialize the demo and run the Aarogya Darpan API and Vite UI together."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_step(command: list[str]) -> None:
    subprocess.run(command, cwd=ROOT, check=True)


def npm_command() -> list[str]:
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        raise SystemExit("Node.js 20+ and npm are required. Install them, then rerun this launcher.")
    if os.name == "nt":
        return ["cmd.exe", "/d", "/s", "/c", f'"{npm}" run dev -- --host 127.0.0.1']
    return [npm, "run", "dev", "--", "--host", "127.0.0.1"]


def main() -> int:
    try:
        import duckdb  # noqa: F401
    except ImportError:
        raise SystemExit("Python dependencies are missing. Run .\\start_aarogya_darpan.ps1 or pip install -e '.[dev]'.")
    if not (ROOT / "web" / "node_modules").exists():
        npm = shutil.which("npm") or shutil.which("npm.cmd")
        if not npm:
            raise SystemExit("Node.js 20+ and npm are required. Install them, then rerun this launcher.")
        command = ["cmd.exe", "/d", "/s", "/c", f'"{npm}" ci'] if os.name == "nt" else [npm, "ci"]
        subprocess.run(command, cwd=ROOT / "web", check=True)

    as_of = date.today().isoformat()
    steps = [
        [sys.executable, "scripts/setup_db.py"],
        [sys.executable, "-m", "generator.cli", "--seed", "42"],
        [sys.executable, "-m", "generator.chaos", "--seed", "42"],
        [sys.executable, "-m", "models.forecast.accrual", "--as-of", as_of, "--seed", "42"],
        [sys.executable, "-m", "models.recommenders.triage", "--as-of", as_of, "--seed", "42"],
    ]
    for step in steps:
        run_step(step)

    env = os.environ.copy()
    env.setdefault("FEATURE_AI", "false")
    processes: list[subprocess.Popen] = []
    try:
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=ROOT, env=env,
        ))
        processes.append(subprocess.Popen(npm_command(), cwd=ROOT / "web", env=env))
        print("\nAarogya Darpan is running at http://127.0.0.1:5173")
        print("API health: http://127.0.0.1:8000/health | Ctrl+C stops both services.\n")
        while True:
            for process in processes:
                code = process.poll()
                if code is not None:
                    raise subprocess.CalledProcessError(code, process.args)
            import time
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping Aarogya Darpan...")
        return 0
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())

