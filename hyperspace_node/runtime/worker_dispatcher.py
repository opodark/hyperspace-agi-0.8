from __future__ import annotations
from uuid import uuid4
import asyncio
import httpx
from datetime import datetime, UTC
from hyperspace_node.domain.models import WorkerInfo
class WorkerDispatcher:
    def __init__(self, settings, docker_client, worker_registry) -> None: self.settings = settings; self.docker = docker_client; self.worker_registry = worker_registry
    async def acquire_or_start_worker(self, model_id: str) -> WorkerInfo:
        existing = await self.worker_registry.acquire_idle_worker(model_id, self.settings.node_id)
        if existing: return existing
        worker_id = uuid4().hex; name = f'agent-runtime-{worker_id[:8]}'; payload = {'Image': self.settings.default_worker_image, 'Env': [f'AGENT_MODEL={model_id}', f'OLLAMA_BASE_URL={self.settings.ollama_base_url}'], 'HostConfig': {'NetworkMode': self.settings.agent_network}, 'ExposedPorts': {'8090/tcp': {}}}
        container_id = await self.docker.create_container(payload, name=name); await self.docker.start_container(container_id)
        worker = WorkerInfo(worker_id=worker_id, container_id=container_id, container_name=name, worker_url=f'http://{name}:8090', model_id=model_id, owner_node_id=self.settings.node_id, last_heartbeat=datetime.now(UTC).isoformat(), busy=True); await self.worker_registry.register(worker); return worker
    async def heartbeat(self, worker: WorkerInfo) -> None:
        async with httpx.AsyncClient(base_url=worker.worker_url, timeout=10.0) as client:
            resp = await client.get('/healthz'); resp.raise_for_status(); await self.worker_registry.update_heartbeat(worker.worker_id, resp.json().get('last_heartbeat'))
    async def execute_task(self, worker: WorkerInfo, task) -> dict:
        async with httpx.AsyncClient(base_url=worker.worker_url, timeout=300.0) as client:
            resp = await client.post('/v1/execute', json=task.model_dump()); resp.raise_for_status(); return resp.json()
    async def release_worker(self, worker: WorkerInfo) -> None: await self.worker_registry.mark_idle(worker.worker_id)
    async def cleanup_idle_workers(self) -> None:
        now = datetime.now(UTC)
        for worker in list(await self.worker_registry.list_workers()):
            if worker.owner_node_id != self.settings.node_id or worker.busy or not worker.last_heartbeat: continue
            age = (now - datetime.fromisoformat(worker.last_heartbeat)).total_seconds()
            if age > self.settings.worker_idle_ttl_seconds: await self.docker.delete_container(worker.container_id, force=True); await self.worker_registry.remove(worker.worker_id)
    async def retryable_execute(self, worker: WorkerInfo, task, retry_limit: int, timeout_seconds: int) -> dict:
        last_error = None
        for attempt in range(retry_limit + 1):
            try: task.retry_count = attempt; return await asyncio.wait_for(self.execute_task(worker, task), timeout=timeout_seconds)
            except Exception as exc: last_error = exc; await asyncio.sleep(min(2 ** attempt, 5))
        raise last_error
