from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta, UTC
from hyperspace_node.domain.models import QueuedTask
class DurableTaskQueue:
    def __init__(self, state_dir: str, lease_seconds: int) -> None:
        self.lease_seconds = lease_seconds; self.path = Path(state_dir) / 'queue.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS queued_tasks (task_id TEXT PRIMARY KEY, payload TEXT, status TEXT, claimed_by TEXT, lease_until TEXT)'); self.conn.commit()
    async def put(self, task: QueuedTask) -> None:
        self.conn.execute('INSERT OR REPLACE INTO queued_tasks VALUES (?, ?, ?, ?, ?)', (task.task_id, task.model_dump_json(), 'queued', None, None)); self.conn.commit()
    async def reclaim_expired(self) -> None:
        now = datetime.now(UTC).isoformat(); self.conn.execute('UPDATE queued_tasks SET status = ?, claimed_by = NULL, lease_until = NULL WHERE status = ? AND lease_until IS NOT NULL AND lease_until < ?', ('queued', 'claimed', now)); self.conn.commit()
    async def claim_next(self, claimer: str) -> QueuedTask | None:
        await self.reclaim_expired(); row = self.conn.execute('SELECT task_id, payload FROM queued_tasks WHERE status = ? ORDER BY rowid ASC LIMIT 1', ('queued',)).fetchone()
        if not row: return None
        task_id, payload = row; lease_until = (datetime.now(UTC) + timedelta(seconds=self.lease_seconds)).isoformat(); self.conn.execute('UPDATE queued_tasks SET status = ?, claimed_by = ?, lease_until = ? WHERE task_id = ?', ('claimed', claimer, lease_until, task_id)); self.conn.commit(); return QueuedTask.model_validate_json(payload)
    async def renew_lease(self, task_id: str, claimer: str) -> str:
        lease_until = (datetime.now(UTC) + timedelta(seconds=self.lease_seconds)).isoformat(); self.conn.execute('UPDATE queued_tasks SET lease_until = ? WHERE task_id = ? AND claimed_by = ?', (lease_until, task_id, claimer)); self.conn.commit(); return lease_until
    async def complete(self, task_id: str) -> None:
        self.conn.execute('DELETE FROM queued_tasks WHERE task_id = ?', (task_id,)); self.conn.commit()
