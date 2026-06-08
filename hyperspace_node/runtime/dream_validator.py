from __future__ import annotations
from hyperspace_node.domain.models import MemoryRecord
class DreamValidator:
    def __init__(self, memory_store, settings) -> None: self.memory_store = memory_store; self.settings = settings
    async def score_memory(self, memory: MemoryRecord, neighborhood: list[MemoryRecord]) -> dict:
        support = sum(1 for x in neighborhood if any(w in x.content.lower() for w in memory.content.lower().split()[:6])) / max(len(neighborhood), 1)
        contradiction = sum(1 for x in neighborhood if ('not ' in x.content.lower() and x.session_id == memory.session_id)) / max(len(neighborhood), 1)
        novelty = min(1.0, max(0.1, 1.0 - support * 0.5)); coherence = max(0.0, 1.0 - contradiction * 0.6); final = 0.45 * coherence + 0.30 * support + 0.25 * novelty - 0.35 * contradiction
        return {'support_score': round(support, 3), 'contradiction_score': round(contradiction, 3), 'novelty_score': round(novelty, 3), 'coherence_score': round(coherence, 3), 'final_score': round(final, 3)}
    async def evaluate(self, memory: MemoryRecord, neighborhood: list[MemoryRecord]) -> tuple[str, dict]:
        scores = await self.score_memory(memory, neighborhood)
        if scores['contradiction_score'] >= 0.45: return 'reject', scores
        if scores['final_score'] >= self.settings.validation_threshold: return 'promote', scores
        if scores['final_score'] <= self.settings.quarantine_threshold: return 'quarantine', scores
        return 'quarantine', scores
