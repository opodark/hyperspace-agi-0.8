from __future__ import annotations
import sqlite3, uuid
from pathlib import Path
from hyperspace_node.domain.models import MemoryRecord, MemoryTier
class TieredMemoryStore:
    def __init__(self, state_dir: str) -> None:
        self.path = Path(state_dir) / 'memory.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS memory_records (memory_id TEXT PRIMARY KEY, session_id TEXT, role TEXT, content TEXT, tier TEXT, score REAL, source_task_id TEXT, validation_status TEXT, validation_notes TEXT)')
        self.conn.execute('CREATE TABLE IF NOT EXISTS memory_edges (edge_id TEXT PRIMARY KEY, source_memory_id TEXT, target_memory_id TEXT, relation TEXT, weight REAL, created_by TEXT)')
        self.conn.execute('CREATE TABLE IF NOT EXISTS quarantine (memory_id TEXT PRIMARY KEY, session_id TEXT, role TEXT, content TEXT, tier TEXT, score REAL, source_task_id TEXT, validation_status TEXT, validation_notes TEXT)')
        self.conn.commit()
    async def add(self, record: MemoryRecord) -> None:
        self.conn.execute('INSERT OR REPLACE INTO memory_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (record.memory_id, record.session_id, record.role, record.content, record.tier.value, record.score, record.source_task_id, record.validation_status, record.validation_notes)); self.conn.commit()
    async def add_edge(self, source_memory_id: str, target_memory_id: str, relation: str, weight: float = 0.5, created_by: str = 'dream_validator') -> None:
        self.conn.execute('INSERT OR REPLACE INTO memory_edges VALUES (?, ?, ?, ?, ?, ?)', (str(uuid.uuid4()), source_memory_id, target_memory_id, relation, weight, created_by)); self.conn.commit()
    async def quarantine(self, record: MemoryRecord, notes: str) -> None:
        record.validation_status = 'quarantined'; record.validation_notes = notes; self.conn.execute('INSERT OR REPLACE INTO quarantine VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (record.memory_id, record.session_id, record.role, record.content, record.tier.value, record.score, record.source_task_id, record.validation_status, record.validation_notes)); self.conn.commit()
    async def promote(self, memory_id: str) -> MemoryRecord | None:
        row = self.conn.execute('SELECT memory_id, session_id, role, content, tier, score, source_task_id, validation_status, validation_notes FROM quarantine WHERE memory_id = ?', (memory_id,)).fetchone()
        if not row: return None
        self.conn.execute('DELETE FROM quarantine WHERE memory_id = ?', (memory_id,)); self.conn.commit()
        rec = MemoryRecord(memory_id=row[0], session_id=row[1], role=row[2], content=row[3], tier=MemoryTier.SEMANTIC, score=min(row[5] + 0.25, 1.0), source_task_id=row[6], validation_status='promoted', validation_notes=row[8])
        await self.add(rec); await self.add_edge(row[0], rec.memory_id, 'promotes_to', 0.9); return rec
    async def search(self, session_id: str, query: str, k: int = 3, tiers: tuple[MemoryTier, ...] = (MemoryTier.SEMANTIC, MemoryTier.EPISODIC)) -> list[MemoryRecord]:
        rows = self.conn.execute('SELECT memory_id, session_id, role, content, tier, score, source_task_id, validation_status, validation_notes FROM memory_records WHERE session_id = ?', (session_id,)).fetchall(); query_words = set(query.lower().split()); scored = []
        for row in rows:
            if MemoryTier(row[4]) not in tiers: continue
            overlap = len(query_words.intersection(set(row[3].lower().split())))
            if overlap: scored.append((overlap + float(row[5]), MemoryRecord(memory_id=row[0], session_id=row[1], role=row[2], content=row[3], tier=MemoryTier(row[4]), score=row[5], source_task_id=row[6], validation_status=row[7], validation_notes=row[8])))
        scored.sort(key=lambda x: x[0], reverse=True); return [r for _, r in scored[:k]]
    async def list_session(self, session_id: str) -> list[MemoryRecord]:
        rows = self.conn.execute('SELECT memory_id, session_id, role, content, tier, score, source_task_id, validation_status, validation_notes FROM memory_records WHERE session_id = ? ORDER BY rowid ASC', (session_id,)).fetchall(); return [MemoryRecord(memory_id=m, session_id=s, role=r, content=c, tier=MemoryTier(t), score=sc, source_task_id=st, validation_status=vs, validation_notes=vn) for m, s, r, c, t, sc, st, vs, vn in rows]
    async def list_quarantine(self, session_id: str) -> list[MemoryRecord]:
        rows = self.conn.execute('SELECT memory_id, session_id, role, content, tier, score, source_task_id, validation_status, validation_notes FROM quarantine WHERE session_id = ? ORDER BY rowid ASC', (session_id,)).fetchall(); return [MemoryRecord(memory_id=m, session_id=s, role=r, content=c, tier=MemoryTier(t), score=sc, source_task_id=st, validation_status=vs, validation_notes=vn) for m, s, r, c, t, sc, st, vs, vn in rows]
    async def list_edges(self, session_id: str) -> list[dict]:
        rows = self.conn.execute('SELECT e.edge_id, e.source_memory_id, e.target_memory_id, e.relation, e.weight, e.created_by FROM memory_edges e JOIN memory_records r ON r.memory_id = e.source_memory_id WHERE r.session_id = ?', (session_id,)).fetchall(); return [{'edge_id': e, 'source_memory_id': s, 'target_memory_id': t, 'relation': rel, 'weight': w, 'created_by': cb} for e, s, t, rel, w, cb in rows]
    async def list_recent_by_tier(self, tier: MemoryTier, limit: int = 50) -> list[MemoryRecord]:
        rows = self.conn.execute('SELECT memory_id, session_id, role, content, tier, score, source_task_id, validation_status, validation_notes FROM memory_records WHERE tier = ? ORDER BY rowid DESC LIMIT ?', (tier.value, limit)).fetchall(); return [MemoryRecord(memory_id=m, session_id=s, role=r, content=c, tier=MemoryTier(t), score=sc, source_task_id=st, validation_status=vs, validation_notes=vn) for m, s, r, c, t, sc, st, vs, vn in rows]
    async def prune_low_score_speculative(self, threshold: float = 0.25) -> int:
        cur = self.conn.execute('DELETE FROM memory_records WHERE tier = ? AND score < ?', (MemoryTier.SPECULATIVE.value, threshold)); self.conn.commit(); return cur.rowcount
