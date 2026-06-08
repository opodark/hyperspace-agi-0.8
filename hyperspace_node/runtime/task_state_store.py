from __future__ import annotations
import sqlite3, json
from pathlib import Path
from hyperspace_node.domain.models import TaskState, TaskStatus
class TaskStateStore:
    def __init__(self, state_dir: str) -> None:
        self.path = Path(state_dir) / 'tasks.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS task_states (task_id TEXT PRIMARY KEY, session_id TEXT, worker_id TEXT, model_id TEXT, status TEXT, output TEXT, tool_result TEXT, retry_count INTEGER, cancel_requested INTEGER, claimed_by TEXT, lease_until TEXT)'); self.conn.commit()
    async def upsert(self, state: TaskState) -> None:
        self.conn.execute('INSERT OR REPLACE INTO task_states VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (state.task_id, state.session_id, state.worker_id, state.model_id, state.status.value, state.output, json.dumps(state.tool_result) if state.tool_result is not None else None, state.retry_count, 1 if state.cancel_requested else 0, state.claimed_by, state.lease_until)); self.conn.commit()
    async def get(self, task_id: str) -> TaskState | None:
        row = self.conn.execute('SELECT task_id, session_id, worker_id, model_id, status, output, tool_result, retry_count, cancel_requested, claimed_by, lease_until FROM task_states WHERE task_id = ?', (task_id,)).fetchone()
        if not row: return None
        t, s, w, m, st, o, tr, rc, cancel_requested, claimed_by, lease_until = row; return TaskState(task_id=t, session_id=s, worker_id=w, model_id=m, status=TaskStatus(st), output=o, tool_result=json.loads(tr) if tr else None, retry_count=rc, cancel_requested=bool(cancel_requested), claimed_by=claimed_by, lease_until=lease_until)
    async def list_all(self) -> list[TaskState]:
        rows = self.conn.execute('SELECT task_id, session_id, worker_id, model_id, status, output, tool_result, retry_count, cancel_requested, claimed_by, lease_until FROM task_states').fetchall(); return [TaskState(task_id=t, session_id=s, worker_id=w, model_id=m, status=TaskStatus(st), output=o, tool_result=json.loads(tr) if tr else None, retry_count=rc, cancel_requested=bool(cancel_requested), claimed_by=claimed_by, lease_until=lease_until) for t, s, w, m, st, o, tr, rc, cancel_requested, claimed_by, lease_until in rows]
