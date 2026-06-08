from __future__ import annotations
import sqlite3
from pathlib import Path
from hyperspace_node.domain.models import DreamState, DreamStatus
class DreamStateStore:
    def __init__(self, state_dir: str) -> None:
        self.path = Path(state_dir) / 'dreams.db'; self.path.parent.mkdir(parents=True, exist_ok=True); self.conn = sqlite3.connect(self.path)
        self.conn.execute('CREATE TABLE IF NOT EXISTS dream_states (dream_id TEXT PRIMARY KEY, node_id TEXT, status TEXT, summary TEXT, speculative_count INTEGER, semantic_updates INTEGER, coherence_score REAL, novelty_score REAL, support_score REAL, contradiction_score REAL)'); self.conn.commit()
    async def upsert(self, dream: DreamState) -> None:
        self.conn.execute('INSERT OR REPLACE INTO dream_states VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (dream.dream_id, dream.node_id, dream.status.value, dream.summary, dream.speculative_count, dream.semantic_updates, dream.coherence_score, dream.novelty_score, dream.support_score, dream.contradiction_score)); self.conn.commit()
    async def latest_for_node(self, node_id: str) -> DreamState | None:
        row = self.conn.execute('SELECT dream_id, node_id, status, summary, speculative_count, semantic_updates, coherence_score, novelty_score, support_score, contradiction_score FROM dream_states WHERE node_id = ? ORDER BY rowid DESC LIMIT 1', (node_id,)).fetchone()
        if not row: return None
        return DreamState(dream_id=row[0], node_id=row[1], status=DreamStatus(row[2]), summary=row[3], speculative_count=row[4], semantic_updates=row[5], coherence_score=row[6], novelty_score=row[7], support_score=row[8], contradiction_score=row[9])
