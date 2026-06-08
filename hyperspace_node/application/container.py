from datetime import UTC, datetime

from hyperspace_node.application.services.session_manager import SessionManager
from hyperspace_node.application.use_cases.submit_chat import SubmitChatUseCase
from hyperspace_node.domain.models import NodeRecord
from hyperspace_node.infrastructure.docker_proxy import DockerProxyClient
from hyperspace_node.infrastructure.ollama_client import OllamaClient
from hyperspace_node.infrastructure.settings import Settings
from hyperspace_node.memory.tiered_store import TieredMemoryStore
from hyperspace_node.memory.vector_stub import VectorMemoryAdapter
from hyperspace_node.orchestration.catalog import MODEL_CATALOG
from hyperspace_node.orchestration.node_capability_service import NodeCapabilityService
from hyperspace_node.orchestration.policy_engine import PolicyEngine
from hyperspace_node.runtime.agent_runtime import AgentRuntime
from hyperspace_node.runtime.dream_processor import DreamProcessor
from hyperspace_node.runtime.dream_store import DreamStateStore
from hyperspace_node.runtime.dream_validator import DreamValidator
from hyperspace_node.runtime.executor_service import ExecutorService
from hyperspace_node.runtime.node_registry import NodeRegistry
from hyperspace_node.runtime.task_event_store import TaskEventStore
from hyperspace_node.runtime.task_queue import DurableTaskQueue
from hyperspace_node.runtime.task_state_store import TaskStateStore
from hyperspace_node.runtime.worker_dispatcher import WorkerDispatcher
from hyperspace_node.runtime.worker_registry import WorkerRegistry


class AppContainer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

        self.docker = DockerProxyClient(settings.docker_base_url)
        self.ollama = OllamaClient(settings.ollama_base_url)

        self.memory_store = TieredMemoryStore(settings.state_dir)
        self.vector_adapter = VectorMemoryAdapter()
        self.session_manager = SessionManager()

        self.policy_engine = PolicyEngine()
        self.node_capability_service = NodeCapabilityService(settings, self.ollama)

        self.node_registry = NodeRegistry(settings.state_dir)
        self.worker_registry = WorkerRegistry(settings.state_dir)
        self.task_state_store = TaskStateStore(settings.state_dir)
        self.task_event_store = TaskEventStore(settings.state_dir)
        self.task_queue = DurableTaskQueue(settings.state_dir, settings.task_lease_seconds)
        self.dream_store = DreamStateStore(settings.state_dir)

        self.validator = DreamValidator(self.memory_store, settings)
        self.worker_dispatcher = WorkerDispatcher(settings, self.docker, self.worker_registry)
        self.dream_processor = DreamProcessor(
            settings,
            self.node_registry,
            self.memory_store,
            self.dream_store,
            self.validator,
        )

        self.runtime = AgentRuntime(
            settings,
            self.node_registry,
            self.session_manager,
            self.memory_store,
            self.vector_adapter,
            self.worker_dispatcher,
            self.task_state_store,
            self.task_event_store,
            self.task_queue,
        )

        self.executor = ExecutorService(
            settings,
            self.runtime,
            self.task_queue,
            self.worker_dispatcher,
            self.node_registry,
            self.dream_processor,
        )

        self.submit_chat = SubmitChatUseCase(
            self.policy_engine,
            MODEL_CATALOG,
            self.node_capability_service,
            self.runtime,
            self.worker_registry,
            self.node_registry,
            self.task_state_store,
            self.task_event_store,
            self.memory_store,
            self.dream_store,
            self.ollama,
        )

    async def start(self):
        await self.node_registry.upsert(
            NodeRecord(
                node_id=self.settings.node_id,
                node_name=self.settings.node_name,
                base_url=self.settings.public_base_url,
                last_heartbeat=datetime.now(UTC).isoformat(),
            )
        )
        await self.executor.start()

    async def aclose(self):
        await self.executor.stop()
        await self.docker.aclose()
        await self.ollama.aclose()