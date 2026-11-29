from datetime import datetime, timezone
import json
import sqlite3
from contextlib import contextmanager
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from atlas_storage import DB_PATH, ensure_parent
from atlas_security import permission_dependency

router = APIRouter(prefix='/v1/edge', tags=['edge'])


def now():
    return datetime.now(timezone.utc).isoformat()


def connect():
    ensure_parent(DB_PATH)
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=15000")
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("""
        CREATE TABLE IF NOT EXISTS atlas_edge_nodes(
            node_id TEXT PRIMARY KEY,
            record_json TEXT NOT NULL,
            last_seen TEXT NOT NULL
        )
    """)
    return c


@contextmanager
def session():
    c=connect()
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


class NodeHeartbeat(BaseModel):
    node_id: str = Field(min_length=3, max_length=80)
    version: str = ''
    role: str = 'field-gateway'
    status: str = 'online'
    uptime_seconds: int = 0
    temperature_c: float | None = None
    events: int = 0
    queued: int = 0
    delivered: int = 0
    retrying: int = 0
    disk_free_bytes: int = 0
    janus: bool = False
    nexus: bool = False
    pulsar: bool = False


@router.post('/heartbeat', dependencies=[Depends(permission_dependency('edge.telemetry.write'))])
def heartbeat(p: NodeHeartbeat):
    record = p.model_dump()
    seen = now()
    record['last_seen'] = seen
    with session() as c:
        c.execute(
            "INSERT INTO atlas_edge_nodes(node_id,record_json,last_seen) VALUES(?,?,?) "
            "ON CONFLICT(node_id) DO UPDATE SET record_json=excluded.record_json,last_seen=excluded.last_seen",
            (p.node_id, json.dumps(record, separators=(',', ':')), seen),
        )
    return {'accepted': True, 'node': record}


@router.get('/nodes', dependencies=[Depends(permission_dependency('edge.nodes.read'))])
def nodes():
    with connect() as c:
        items = [json.loads(row['record_json']) for row in c.execute(
            "SELECT record_json FROM atlas_edge_nodes ORDER BY node_id"
        )]
    return {'nodes': items, 'total': len(items), 'timestamp': now()}


@router.get('/nodes/{node_id}', dependencies=[Depends(permission_dependency('edge.nodes.read'))])
def node(node_id: str):
    with connect() as c:
        row = c.execute(
            "SELECT record_json FROM atlas_edge_nodes WHERE node_id=?", (node_id,)
        ).fetchone()
    if not row:
        raise HTTPException(404, 'edge_node_not_found')
    return json.loads(row['record_json'])
