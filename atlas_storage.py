"""Shared durable storage configuration for ATLAS."""
import os
from pathlib import Path

if os.getenv("RAILWAY_ENVIRONMENT") and not os.getenv("ATLAS_CONTROL_DB"):
    raise RuntimeError("ATLAS_CONTROL_DB must point to the persistent /data volume in production")

DB_PATH = os.getenv("ATLAS_CONTROL_DB", "./data/atlas-control.db")
SCM_DB_PATH = os.getenv("UNG_SCM_DB", "./data/ung_scm.sqlite3")


def ensure_parent(path: str) -> None:
    parent = Path(path).expanduser().resolve().parent
    parent.mkdir(parents=True, exist_ok=True)
