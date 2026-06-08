from __future__ import annotations
from uuid import uuid4
from datetime import datetime, UTC
from hyperspace_node.domain.models import MemoryRecord, MemoryTier, QueuedTask, TaskEvent, TaskState, TaskStatus, UserRequest, WorkerTask, NodeStatus
from hyperspace_node.runtime.planner import PLANNER_SYSTEM_PROMPT
class AgentRuntime:
    def __init__(self, settings, node_registry, session_manager, memory_store, vector_adapter, worker_dispatcher, task_state_store, task_event_store, task_queue) -> None:
        self.settings = settings; self.node_registry = node_registry; self.session_manager = session_manager; self.memory_store = memory_store; self.vector_adapter = vector_adapter; self.worker_dispatcher = worker_dispatcher; self.task_state_store = task_state_store; self.task_event_store = task_event_store; self.task_queue = task_queue
    async def enqueue(self, request: UserRequest, selected_model: str) -> TaskState:
        node = await self.node_registry.get(self.settings.node_id)
        if node and node.status != NodeStatus.ACTIVE: raise RuntimeError(f'node not accepting tasks in state {node.status.value}')
        task_id = uuid4().hex; state = TaskState(task_id=task_id, session_id=request.request_id, model_id=selected_model, status=TaskStatus.PENDING); await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=task_id, type='task_queued', payload={'model_id': selected_model})); await self.task_queue.put(QueuedTask(task_id=task_id, session_id=request.request_id, request=request, selected_model_id=selected_model)); return state
    async def request_cancel(self, task_id: str) -> TaskState | None:
        state = await self.task_state_store.get(task_id)
        if not state: return None
        state.cancel_requested = True
        if state.status == TaskStatus.PENDING: state.status = TaskStatus.CANCELED
        await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=task_id, type='task_cancel_requested', payload={})); return state
    async def mark_claimed(self, task_id: str, claimed_by: str, lease_until: str) -> TaskState | None:
        state = await self.task_state_store.get(task_id)
        if not state: return None
        state.status = TaskStatus.CLAIMED; state.claimed_by = claimed_by; state.lease_until = lease_until; await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=task_id, type='task_claimed', payload={'claimed_by': claimed_by, 'lease_until': lease_until})); return state
    async def process_queued_task(self, queued: QueuedTask, claimed_by: str, lease_until: str) -> TaskState:
        state = await self.mark_claimed(queued.task_id, claimed_by, lease_until)
        if state and state.cancel_requested:
            state.status = TaskStatus.CANCELED; await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=queued.task_id, type='task_canceled', payload={'reason': 'cancel requested before start'})); await self.task_queue.complete(queued.task_id); return state
        await self.session_manager.append_messages(queued.session_id, queued.request.messages)
        for msg in queued.request.messages:
            if msg.role in {'user', 'assistant'} and len(msg.content.split()) >= 4:
                await self.vector_adapter.embed(msg.content); await self.memory_store.add(MemoryRecord(session_id=queued.session_id, role=msg.role, content=msg.content, tier=MemoryTier.EPISODIC, score=0.55, source_task_id=queued.task_id))
        latest_user = next((m.content for m in reversed(queued.request.messages) if m.role == 'user'), '')
        memory_hits = await self.memory_store.search(queued.session_id, latest_user, k=4, tiers=(MemoryTier.SEMANTIC, MemoryTier.EPISODIC))
        worker = await self.worker_dispatcher.acquire_or_start_worker(queued.selected_model_id); await self.worker_dispatcher.heartbeat(worker)
        state = TaskState(task_id=queued.task_id, session_id=queued.session_id, worker_id=worker.worker_id, model_id=queued.selected_model_id, status=TaskStatus.RUNNING, claimed_by=claimed_by, lease_until=lease_until); await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=queued.task_id, type='task_started', payload={'worker_id': worker.worker_id, 'claimed_by': claimed_by}))
        task = WorkerTask(task_id=queued.task_id, session_id=queued.session_id, model=queued.selected_model_id, messages=queued.request.messages, memory_context=[m.content for m in memory_hits], planner_system_prompt=PLANNER_SYSTEM_PROMPT)
        try:
            result = await self.worker_dispatcher.retryable_execute(worker, task, self.settings.task_retry_limit, self.settings.task_timeout_seconds)
            refreshed = await self.task_state_store.get(queued.task_id)
            if refreshed and refreshed.cancel_requested:
                refreshed.status = TaskStatus.CANCELED; await self.task_state_store.upsert(refreshed); await self.task_event_store.append(TaskEvent(task_id=queued.task_id, type='task_canceled', payload={'reason': 'cancel requested during execution'})); await self.task_queue.complete(queued.task_id); return refreshed
            state.status = TaskStatus.COMPLETED; state.output = result.get('output', ''); state.tool_result = result.get('tool_result'); state.retry_count = task.retry_count; state.lease_until = datetime.now(UTC).isoformat(); await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=queued.task_id, type='task_completed', payload={'retry_count': state.retry_count})); await self.node_registry.register_completed_task(self.settings.node_id)
            if state.output: await self.memory_store.add(MemoryRecord(session_id=queued.session_id, role='assistant', content=state.output[:500], tier=MemoryTier.EPISODIC, score=0.6, source_task_id=queued.task_id))
            await self.task_queue.complete(queued.task_id); return state
        except TimeoutError:
            state.status = TaskStatus.TIMEOUT; state.output = 'task timed out'; state.retry_count = task.retry_count; await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=queued.task_id, type='task_timeout', payload={'retry_count': state.retry_count})); await self.task_queue.complete(queued.task_id); return state
        except Exception as exc:
            state.status = TaskStatus.FAILED; state.output = str(exc); state.retry_count = task.retry_count; await self.task_state_store.upsert(state); await self.task_event_store.append(TaskEvent(task_id=queued.task_id, type='task_failed', payload={'error': str(exc), 'retry_count': state.retry_count})); await self.task_queue.complete(queued.task_id); return state
        finally: await self.worker_dispatcher.release_worker(worker)
