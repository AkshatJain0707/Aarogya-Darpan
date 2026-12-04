"""Vercel entrypoint: serve the FastAPI API and built React app together."""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
database_source = ROOT / "data" / "signalforge.duckdb"
deployment_id = re.sub(r"[^a-zA-Z0-9_-]", "_", os.getenv("VERCEL_URL", "local"))
database_runtime = Path(tempfile.gettempdir()) / f"aarogya_darpan_{deployment_id}.duckdb"

if not database_runtime.exists():
    if not database_source.exists():
        raise RuntimeError("Demo database was not created by the deployment build.")
    shutil.copy2(database_source, database_runtime)
os.environ.setdefault("SIGNALFORGE_DB", str(database_runtime))

from api.main import app  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

frontend_dist = ROOT / "web" / "dist"
if not frontend_dist.is_dir():
    raise RuntimeError("Frontend build is missing. Run the Vercel build command first.")
app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

