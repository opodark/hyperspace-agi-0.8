from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime, UTC
from hyperspace_node.domain.models import NodeRecord, NodeStatus
class NodeRegistry:
    def __init__(self, state_dir: str) -> None:
        self.path = Path(state_dir) / 'nodes.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS nodes (node_id TEXT PRIMARY KEY, node_name TEXT, base_url TEXT, status TEXT, last_heartbeat TEXT, completed_tasks INTEGER, last_task_at TEXT, last_dream_at TEXT)'); self.conn.commit()
    async def upsert(self, record: NodeRecord) -> None:
        self.conn.execute('INSERT OR REPLACE INTO nodes VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (record.node_id, record.node_name, record.base_url, record.status.value, record.last_heartbeat, record.completed_tasks, record.last_task_at, record.last_dream_at)); self.conn.commit()
    async def get(self, node_id: str) -> NodeRecord | None:
        row = self.conn.execute('SELECT node_id, node_name, base_url, status, last_heartbeat, completed_tasks, last_task_at, last_dream_at FROM nodes WHERE node_id = ?', (node_id,)).fetchone()
        if not row: return None
        return NodeRecord(node_id=row[0], node_name=row[1], base_url=row[2], status=NodeStatus(row[3]), last_heartbeat=row[4], completed_tasks=row[5], last_task_at=row[6], last_dream_at=row[7])
    async def heartbeat(self, node_id: str) -> None:
        record = await self.get(node_id)
        if not record: return
        record.last_heartbeat = datetime.now(UTC).isoformat(); await self.upsert(record)
    async def set_status(self, node_id: str, status: NodeStatus) -> NodeRecord | None:
        record = await self.get(node_id)
        if not record: return None
        record.status = status; await self.upsert(record); return record
    async def register_completed_task(self, node_id: str) -> None:
        record = await self.get(node_id)
        if not record: return
        record.completed_tasks += 1; record.last_task_at = datetime.now(UTC).isoformat(); await self.upsert(record)
    async def register_dream(self, node_id: str) -> None:
        record = await self.get(node_id)
        if not record: return
        record.last_dream_at = datetime.now(UTC).isoformat(); record.completed_tasks = 0; await self.upsert(record)
    async def list_all(self) -> list[NodeRecord]:
        rows = self.conn.execute('SELECT node_id, node_name, base_url, status, last_heartbeat, completed_tasks, last_task_at, last_dream_at FROM nodes').fetchall(); return [NodeRecord(node_id=r[0], node_name=r[1], base_url=r[2], status=NodeStatus(r[3]), last_heartbeat=r[4], completed_tasks=r[5], last_task_at=r[6], last_dream_at=r[7]) for r in rows]
