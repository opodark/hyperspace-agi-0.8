from __future__ import annotations

from hyperspace_node.domain.models import (
    ChatCompletionsRequest,
    NodeStatus,
    OpenAIModelCard,
    OpenAIModelsResponse,
    RequestFeatures,
    ServiceTier,
    UserRequest,
)


class SubmitChatUseCase:
    ALIAS_MAP = {
        "hyperspace/chat-fast": "phi3:mini",
        "hyperspace/agent-standard": "phi3:mini",
        "hyperspace/coder-pro": "phi3:mini",
        "hyperspace/reasoner-max": "phi3:mini",
    }

    def __init__(
        self,
        policy_engine,
        model_catalog,
        node_capability_service,
        runtime,
        worker_registry,
        node_registry,
        task_state_store,
        task_event_store,
        memory_store,
        dream_store,
        ollama_client,
    ) -> None:
        self.policy_engine = policy_engine
        self.model_catalog = model_catalog
        self.node_capability_service = node_capability_service
        self.runtime = runtime
        self.worker_registry = worker_registry
        self.node_registry = node_registry
        self.task_state_store = task_state_store
        self.task_event_store = task_event_store
        self.memory_store = memory_store
        self.dream_store = dream_store
        self.ollama_client = ollama_client

    async def list_models(self) -> OpenAIModelsResponse:
        return OpenAIModelsResponse(
            data=[OpenAIModelCard(id=model_id) for model_id in self.ALIAS_MAP]
        )

    async def submit(self, payload: ChatCompletionsRequest) -> dict:
        features = self._infer_features(payload)
        request = UserRequest(
            model_alias=payload.model,
            messages=payload.messages,
            features=features,
        )

        local_node = await self.node_capability_service.get_local_node()
        plan = self.policy_engine.build_execution_plan(
            request,
            self.model_catalog,
            [local_node],
        )

        real_model = self.ALIAS_MAP.get(payload.model)
        if not real_model:
            raise RuntimeError(f"Unknown model alias: {payload.model}")

        if payload.async_mode:
            selected_model_id = plan.selected_model_id or real_model
            task_state = await self.runtime.enqueue(request, selected_model_id)
            return {
                "object": "task.accepted",
                "task_id": task_state.task_id,
                "status": task_state.status.value,
                "hyperspace_plan": plan.model_dump(),
            }

        upstream = await self.ollama_client.chat(
            model=real_model,
            messages=[m.model_dump() for m in payload.messages],
            stream=False,
        )

        upstream["model"] = payload.model
        upstream["hyperspace_plan"] = plan.model_dump()
        upstream["resolved_model"] = real_model
        return upstream

    async def list_workers(self) -> list[dict]:
        return [w.model_dump() for w in await self.worker_registry.list_workers()]

    async def list_nodes(self) -> list[dict]:
        return [n.model_dump() for n in await self.node_registry.list_all()]

    async def get_local_node(self) -> dict | None:
        node = await self.node_registry.get(self.node_capability_service.settings.node_id)
        return node.model_dump() if node else None

    async def set_local_node_state(self, status: NodeStatus) -> dict | None:
        node = await self.node_registry.set_status(
            self.node_capability_service.settings.node_id,
            status,
        )
        return node.model_dump() if node else None

    async def list_tasks(self) -> list[dict]:
        return [t.model_dump() for t in await self.task_state_store.list_all()]

    async def get_task(self, task_id: str) -> dict | None:
        task = await self.task_state_store.get(task_id)
        return task.model_dump() if task else None

    async def list_task_events(self, task_id: str) -> list[dict]:
        return [e.model_dump() for e in await self.task_event_store.list_for_task(task_id)]

    async def cancel_task(self, task_id: str) -> dict | None:
        task = await self.runtime.request_cancel(task_id)
        return task.model_dump() if task else None

    async def list_memory(self, session_id: str) -> list[dict]:
        return [m.model_dump() for m in await self.memory_store.list_session(session_id)]

    async def list_quarantine(self, session_id: str) -> list[dict]:
        return [m.model_dump() for m in await self.memory_store.list_quarantine(session_id)]

    async def memory_graph(self, session_id: str) -> dict:
        return {
            "session_id": session_id,
            "nodes": [m.model_dump() for m in await self.memory_store.list_session(session_id)],
            "edges": await self.memory_store.list_edges(session_id),
        }

    async def promote_memory(self, memory_id: str) -> dict | None:
        promoted = await self.memory_store.promote(memory_id)
        return promoted.model_dump() if promoted else None

    async def latest_dream(self) -> dict | None:
        dream = await self.dream_store.latest_for_node(
            self.node_capability_service.settings.node_id
        )
        return dream.model_dump() if dream else None

    async def dream_report(self) -> dict:
        dream = await self.latest_dream()
        return {
            "node_id": self.node_capability_service.settings.node_id,
            "latest_dream": dream,
        }

    def _infer_features(self, payload: ChatCompletionsRequest) -> RequestFeatures:
        text = " ".join(m.content.lower() for m in payload.messages)
        return RequestFeatures(
            requires_json_schema=("json" in text or "schema" in text),
            requires_tools=("tool" in text or "time" in text or "tooling" in text),
            requires_code_quality=any(
                k in text for k in ("python", "refactor", "asyncio", "docker", "ollama", "test")
            ),
            requires_long_context=len(text.split()) > 1500,
            estimated_context_tokens=max(4096, min(len(text.split()) * 2, 32768)),
            user_priority=(
                ServiceTier.QUALITY
                if payload.model in {"hyperspace/coder-pro", "hyperspace/reasoner-max"}
                else ServiceTier.BALANCED
            ),
        )