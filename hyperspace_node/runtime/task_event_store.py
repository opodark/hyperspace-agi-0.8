from __future__ import annotations
import sqlite3, json
from pathlib import Path
from hyperspace_node.domain.models import TaskEvent
class TaskEventStore:
    def __init__(self, state_dir: str) -> None:
        self.path = Path(state_dir) / 'task_events.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS task_events (event_id TEXT PRIMARY KEY, task_id TEXT, type TEXT, payload TEXT)'); self.conn.commit()
    async def append(self, event: TaskEvent) -> None:
        self.conn.execute('INSERT OR REPLACE INTO task_events VALUES (?, ?, ?, ?)', (event.event_id, event.task_id, event.type, json.dumps(event.payload))); self.conn.commit()
    async def list_for_task(self, task_id: str) -> list[TaskEvent]:
        rows = self.conn.execute('SELECT event_id, task_id, type, payload FROM task_events WHERE task_id = ?', (task_id,)).fetchall(); return [TaskEvent(event_id=eid, task_id=tid, type=typ, payload=json.loads(payload)) for eid, tid, typ, payload in rows]
