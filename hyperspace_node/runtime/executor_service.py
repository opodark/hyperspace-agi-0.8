from __future__ import annotations
import asyncio
from datetime import datetime, UTC
class ExecutorService:
    def __init__(self, settings, runtime, task_queue, worker_dispatcher, node_registry, dream_processor) -> None:
        self.settings = settings; self.runtime = runtime; self.task_queue = task_queue; self.worker_dispatcher = worker_dispatcher; self.node_registry = node_registry; self.dream_processor = dream_processor; self._task = None; self._cleanup_task = None; self._reconcile_task = None; self._dream_task = None; self._running = False
    async def start(self) -> None:
        self._running = True; self._task = asyncio.create_task(self._loop()); self._cleanup_task = asyncio.create_task(self._cleanup_loop()); self._reconcile_task = asyncio.create_task(self._reconcile_loop()); self._dream_task = asyncio.create_task(self._dream_loop())
    async def stop(self) -> None:
        self._running = False
        for t in (self._task, self._cleanup_task, self._reconcile_task, self._dream_task):
            if t: t.cancel()
    async def _loop(self) -> None:
        while self._running:
            await self.node_registry.heartbeat(self.settings.node_id); node = await self.node_registry.get(self.settings.node_id)
            if node and node.status != node.status.ACTIVE: await asyncio.sleep(1); continue
            queued = await self.task_queue.claim_next(self.settings.node_id)
            if not queued: await asyncio.sleep(0.5); continue
            lease_until = await self.task_queue.renew_lease(queued.task_id, self.settings.node_id); await self.runtime.process_queued_task(queued, self.settings.node_id, lease_until)
    async def _cleanup_loop(self) -> None:
        while self._running: await asyncio.sleep(15); await self.worker_dispatcher.cleanup_idle_workers()
    async def _reconcile_loop(self) -> None:
        while self._running: await asyncio.sleep(10); await self.task_queue.reclaim_expired()
    async def _dream_loop(self) -> None:
        while self._running:
            await asyncio.sleep(20); node = await self.node_registry.get(self.settings.node_id)
            if not node: continue
            if node.last_task_at: last_task = datetime.fromisoformat(node.last_task_at); idle_for = (datetime.now(UTC) - last_task).total_seconds()
            else: idle_for = self.settings.dream_idle_seconds + 1
            if idle_for >= self.settings.dream_idle_seconds or node.completed_tasks >= self.settings.dream_min_completed_tasks: await self.dream_processor.maybe_run()
