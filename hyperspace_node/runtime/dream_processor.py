from __future__ import annotations
from hyperspace_node.domain.models import DreamState, DreamStatus, MemoryRecord, MemoryTier, NodeStatus
class DreamProcessor:
    def __init__(self, settings, node_registry, memory_store, dream_store, validator) -> None:
        self.settings = settings; self.node_registry = node_registry; self.memory_store = memory_store; self.dream_store = dream_store; self.validator = validator
    async def maybe_run(self) -> DreamState | None:
        node = await self.node_registry.get(self.settings.node_id)
        if not node or node.status not in {NodeStatus.ACTIVE, NodeStatus.DRAINING, NodeStatus.DREAMING} or node.completed_tasks < self.settings.dream_min_completed_tasks: return None
        dream = DreamState(node_id=node.node_id, status=DreamStatus.RUNNING); await self.dream_store.upsert(dream); await self.node_registry.set_status(node.node_id, NodeStatus.DREAMING)
        try:
            episodic = await self.memory_store.list_recent_by_tier(MemoryTier.EPISODIC, limit=25)
            semantic_updates = 0; speculative_count = 0; promoted = 0; quarantined = 0; rejected = 0
            for item in episodic[:10]:
                neighborhood = await self.memory_store.search(item.session_id, item.content, k=5, tiers=(MemoryTier.SEMANTIC, MemoryTier.EPISODIC))
                decision, scores = await self.validator.evaluate(item, neighborhood)
                if decision == 'promote':
                    item.tier = MemoryTier.SEMANTIC; item.validation_status = 'promoted'; item.validation_notes = f"final={scores['final_score']}"; await self.memory_store.add(item); semantic_updates += 1; promoted += 1
                    if neighborhood: await self.memory_store.add_edge(item.memory_id, neighborhood[0].memory_id, 'derived_from', 0.8)
                elif decision == 'quarantine':
                    item.tier = MemoryTier.QUARANTINED; item.validation_status = 'quarantined'; item.validation_notes = f"final={scores['final_score']}"; await self.memory_store.quarantine(item, item.validation_notes or 'quarantined'); quarantined += 1
                else: rejected += 1
            if len(episodic) >= 2:
                a, b = episodic[0], episodic[1]; speculative = MemoryRecord(session_id=a.session_id, role='system', content=f'Speculative hypothesis: possible latent relation between "{a.content[:60]}" and "{b.content[:60]}"', tier=MemoryTier.SPECULATIVE, score=0.35, source_task_id=a.source_task_id, validation_status='pending'); await self.memory_store.quarantine(speculative, 'speculative pending validation'); speculative_count += 1
            pruned = await self.memory_store.prune_low_score_speculative(0.2)
            dream.status = DreamStatus.COMPLETED; dream.semantic_updates = semantic_updates; dream.speculative_count = speculative_count; dream.coherence_score = 0.82 if semantic_updates else 0.48; dream.novelty_score = 0.66 if speculative_count else 0.22; dream.support_score = 0.71 if promoted else 0.33; dream.contradiction_score = 0.08 if rejected == 0 else 0.41; dream.summary = f'promoted={promoted}, quarantined={quarantined}, rejected={rejected}, speculative={speculative_count}, pruned={pruned}'; await self.dream_store.upsert(dream); await self.node_registry.register_dream(node.node_id); await self.node_registry.set_status(node.node_id, NodeStatus.ACTIVE); return dream
        except Exception as exc:
            dream.status = DreamStatus.FAILED; dream.summary = str(exc); await self.dream_store.upsert(dream); await self.node_registry.set_status(node.node_id, NodeStatus.ACTIVE); return dream
