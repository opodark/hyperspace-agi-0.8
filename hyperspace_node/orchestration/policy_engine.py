from __future__ import annotations
from hyperspace_node.domain.models import *
class RequestClassifier:
    def classify(self, request: UserRequest) -> WorkloadProfile:
        text = ' '.join(m.content for m in request.messages).lower(); f = request.features
        if f.requires_code_quality or any(k in text for k in ('python', 'refactor', 'asyncio', 'docker', 'ollama', 'bug', 'test')):
            return WorkloadProfile(workload_type=WorkloadType.CODING_ASSISTANT, complexity_score=0.8, latency_target_ms=15000, min_quality_score=75, preferred_size_classes=['9b', '14b'], disallowed_size_classes=['4b'])
        if f.requires_json_schema or f.requires_tools:
            return WorkloadProfile(workload_type=WorkloadType.TOOL_CALLING, complexity_score=0.65, latency_target_ms=10000, min_quality_score=65, preferred_size_classes=['7b', '9b'], disallowed_size_classes=['4b'])
        return WorkloadProfile(workload_type=WorkloadType.FAST_CHAT, complexity_score=0.35, latency_target_ms=6000, min_quality_score=50, preferred_size_classes=['4b', '7b'])
class PolicyEngine:
    def build_execution_plan(self, request: UserRequest, model_catalog: list[ModelProfile], nodes: list[NodeCapability]) -> ExecutionPlan:
        workload = RequestClassifier().classify(request); placements: list[PlacementCandidate] = []
        for model in model_catalog:
            if model.size_class not in workload.preferred_size_classes or model.size_class in workload.disallowed_size_classes: continue
            if request.features.requires_json_schema and not model.supports_json_schema: continue
            if request.features.requires_tools and not model.supports_tools: continue
            fit = (model.coding_score * 0.45 + model.reasoning_score * 0.25 + model.speed_score * 0.10) / 100.0 if workload.workload_type == WorkloadType.CODING_ASSISTANT else (model.reasoning_score * 0.30 + model.speed_score * 0.25) / 100.0
            for node in nodes:
                installed = {m.model_id: m.residency for m in node.installed_models}; residency = installed.get(model.model_id, ModelResidency.COLD)
                if node.ram_free_gb < model.ram_required_gb or node.disk_free_gb < model.disk_size_gb: continue
                resource_score = min(max((node.ram_free_gb - model.ram_required_gb) / max(node.ram_total_gb, 1.0), 0.0) * 2.0, 1.0)
                warmness_score = {ModelResidency.HOT: 1.0, ModelResidency.WARM: 0.7, ModelResidency.COLD: 0.2}[residency]
                pull_cost_score = 0.0 if residency != ModelResidency.COLD else min(model.disk_size_gb / max(node.disk_free_gb, 1.0), 1.0)
                final = 0.40 * fit + 0.25 * warmness_score + 0.20 * resource_score - 0.10 * pull_cost_score - 0.05 * node.current_load
                placements.append(PlacementCandidate(node_id=node.node_id, model_id=model.model_id, residency=residency, fit_score=fit, resource_score=resource_score, warmness_score=warmness_score, pull_cost_score=pull_cost_score, load_penalty=node.current_load, final_score=final, needs_pull=(residency == ModelResidency.COLD)))
        placements.sort(key=lambda x: x.final_score, reverse=True)
        if not placements: pull = PullDecision(decision=PullDecisionType.REJECT, reason='No placement available')
        else:
            best = placements[0]; pull = PullDecision(decision=PullDecisionType.YES if best.needs_pull else PullDecisionType.NO, node_id=best.node_id, model_id=best.model_id, reason='Validation-graph execution plan ready')
        return ExecutionPlan(request_id=request.request_id, workload=workload, selected_node_id=pull.node_id, selected_model_id=pull.model_id, pull_decision=pull, placement_candidates=placements[:10])
