from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime, UTC
from hyperspace_node.domain.models import WorkerInfo
class WorkerRegistry:
    def __init__(self, state_dir: str) -> None:
        self.path = Path(state_dir) / 'workers.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS workers (worker_id TEXT PRIMARY KEY, container_id TEXT, container_name TEXT, worker_url TEXT, model_id TEXT, owner_node_id TEXT, last_heartbeat TEXT, busy INTEGER)'); self.conn.commit()
    async def register(self, worker: WorkerInfo) -> None:
        self.conn.execute('INSERT OR REPLACE INTO workers VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (worker.worker_id, worker.container_id, worker.container_name, worker.worker_url, worker.model_id, worker.owner_node_id, worker.last_heartbeat, 1 if worker.busy else 0)); self.conn.commit()
    async def update_heartbeat(self, worker_id: str, heartbeat: str | None = None) -> None:
        hb = heartbeat or datetime.now(UTC).isoformat(); self.conn.execute('UPDATE workers SET last_heartbeat = ? WHERE worker_id = ?', (hb, worker_id)); self.conn.commit()
    async def acquire_idle_worker(self, model_id: str, owner_node_id: str) -> WorkerInfo | None:
        row = self.conn.execute('SELECT worker_id, container_id, container_name, worker_url, model_id, owner_node_id, last_heartbeat, busy FROM workers WHERE model_id = ? AND owner_node_id = ? AND busy = 0 LIMIT 1', (model_id, owner_node_id)).fetchone()
        if not row: return None
        worker = WorkerInfo(worker_id=row[0], container_id=row[1], container_name=row[2], worker_url=row[3], model_id=row[4], owner_node_id=row[5], last_heartbeat=row[6], busy=True); self.conn.execute('UPDATE workers SET busy = 1 WHERE worker_id = ?', (worker.worker_id,)); self.conn.commit(); return worker
    async def mark_idle(self, worker_id: str) -> None:
        self.conn.execute('UPDATE workers SET busy = 0 WHERE worker_id = ?', (worker_id,)); self.conn.commit()
    async def remove(self, worker_id: str) -> WorkerInfo | None:
        row = self.conn.execute('SELECT worker_id, container_id, container_name, worker_url, model_id, owner_node_id, last_heartbeat, busy FROM workers WHERE worker_id = ?', (worker_id,)).fetchone()
        if not row: return None
        self.conn.execute('DELETE FROM workers WHERE worker_id = ?', (worker_id,)); self.conn.commit(); return WorkerInfo(worker_id=row[0], container_id=row[1], container_name=row[2], worker_url=row[3], model_id=row[4], owner_node_id=row[5], last_heartbeat=row[6], busy=bool(row[7]))
    async def list_workers(self) -> list[WorkerInfo]:
        rows = self.conn.execute('SELECT worker_id, container_id, container_name, worker_url, model_id, owner_node_id, last_heartbeat, busy FROM workers').fetchall(); return [WorkerInfo(worker_id=r[0], container_id=r[1], container_name=r[2], worker_url=r[3], model_id=r[4], owner_node_id=r[5], last_heartbeat=r[6], busy=bool(r[7])) for r in rows]
