"""Durable SQLite-backed UNG-ATLAS service and capability registry."""
from dataclasses import dataclass, field
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3
from threading import RLock
from typing import Iterable

from atlas_storage import DB_PATH, ensure_parent


@dataclass
class ServiceRecord:
    system_id: str
    name: str
    base_url: str
    capabilities: set[str] = field(default_factory=set)
    kind: str = "internal"
    active: bool = True
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CapabilityRegistry:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or DB_PATH
        self._lock = RLock()
        ensure_parent(self.db_path)
        with self._session() as c:
            c.execute("""
                CREATE TABLE IF NOT EXISTS atlas_services(
                    system_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    base_url TEXT NOT NULL,
                    capabilities_json TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    active INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

    def _connect(self):
        c = sqlite3.connect(self.db_path, timeout=15)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA busy_timeout=15000")
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @contextmanager
    def _session(self):
        c = self._connect()
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def _normalize_id(system_id: str) -> str:
        sid = system_id.strip().upper()
        return sid if sid.startswith("UNG-") else "UNG-" + sid

    @staticmethod
    def _record(row) -> ServiceRecord:
        return ServiceRecord(
            system_id=row["system_id"],
            name=row["name"],
            base_url=row["base_url"],
            capabilities=set(json.loads(row["capabilities_json"] or "[]")),
            kind=row["kind"],
            active=bool(row["active"]),
            updated_at=row["updated_at"],
        )

    def register(self, system_id: str, name: str, base_url: str, capabilities: Iterable[str], kind: str = "internal", active: bool = True) -> ServiceRecord:
        sid = self._normalize_id(system_id)
        caps = sorted({c.strip().lower() for c in capabilities if c and c.strip()})
        updated = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as c:
            c.execute("""
                INSERT INTO atlas_services(system_id,name,base_url,capabilities_json,kind,active,updated_at)
                VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(system_id) DO UPDATE SET
                    name=excluded.name,base_url=excluded.base_url,
                    capabilities_json=excluded.capabilities_json,kind=excluded.kind,
                    active=excluded.active,updated_at=excluded.updated_at
            """, (sid, name.strip() or sid, base_url.rstrip("/"), json.dumps(caps), kind, int(active), updated))
            row = c.execute("SELECT * FROM atlas_services WHERE system_id=?", (sid,)).fetchone()
            return self._record(row)

    def get(self, system_id: str) -> ServiceRecord | None:
        sid = self._normalize_id(system_id)
        with self._lock, self._connect() as c:
            row = c.execute("SELECT * FROM atlas_services WHERE system_id=?", (sid,)).fetchone()
            return self._record(row) if row else None

    def discover(self, capability: str, active_only: bool = True) -> list[ServiceRecord]:
        cap = capability.strip().lower()
        with self._lock, self._connect() as c:
            rows = c.execute(
                "SELECT * FROM atlas_services WHERE (?=0 OR active=1) ORDER BY system_id",
                (int(active_only),),
            ).fetchall()
            records = [self._record(row) for row in rows]
        return [row for row in records if cap in row.capabilities]

    def list(self, active_only: bool = False) -> list[ServiceRecord]:
        with self._lock, self._connect() as c:
            rows = c.execute(
                "SELECT * FROM atlas_services WHERE (?=0 OR active=1) ORDER BY system_id",
                (int(active_only),),
            ).fetchall()
            return [self._record(row) for row in rows]


registry = CapabilityRegistry()
