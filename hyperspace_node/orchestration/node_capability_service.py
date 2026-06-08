from __future__ import annotations
import os
from pathlib import Path
from hyperspace_node.domain.models import InstalledModelState, ModelResidency, NodeCapability
class NodeCapabilityService:
    def __init__(self, settings, ollama) -> None: self.settings = settings; self.ollama = ollama
    async def get_local_node(self) -> NodeCapability:
        names = []
        try: names = await self.ollama.list_models()
        except Exception: names = []
        installed = [InstalledModelState(model_id=name, residency=ModelResidency.WARM) for name in names]
        state_dir = Path(self.settings.state_dir); state_dir.mkdir(parents=True, exist_ok=True); stat = os.statvfs(state_dir); disk_free_gb = (stat.f_bavail * stat.f_frsize) / (1024 ** 3); cpu_count = os.cpu_count() or 4
        return NodeCapability(node_id=self.settings.node_id, ram_total_gb=32, ram_free_gb=20, cpu_count=cpu_count, disk_free_gb=round(disk_free_gb, 2), current_load=0.2, installed_models=installed, max_parallel_generations=max(1, min(cpu_count // 2, 4)), active_generations=0)
