from hyperspace_node.runtime.dream_validator import DreamValidator
from hyperspace_node.orchestration.policy_engine import PolicyEngine
from hyperspace_node.orchestration.catalog import MODEL_CATALOG
from hyperspace_node.domain.models import ChatMessage, RequestFeatures, ServiceTier, UserRequest, NodeCapability, MemoryRecord, MemoryTier
class DummySettings:
    validation_threshold = 0.62
    quarantine_threshold = 0.35

def test_policy_engine_selects_model():
    engine = PolicyEngine()
    request = UserRequest(model_alias='hyperspace/coder-pro', messages=[ChatMessage(role='user', content='Refactor Python asyncio docker project')], features=RequestFeatures(requires_code_quality=True, estimated_context_tokens=12000, user_priority=ServiceTier.QUALITY))
    node = NodeCapability(node_id='node', ram_total_gb=32, ram_free_gb=20, disk_free_gb=100)
    plan = engine.build_execution_plan(request, MODEL_CATALOG, [node])
    assert plan.selected_model_id is not None

def test_validator_scoring():
    validator = DreamValidator(None, DummySettings())
    mem = MemoryRecord(session_id='s', role='user', content='The node should remember docker network isolation')
    neighborhood = [MemoryRecord(session_id='s', role='assistant', content='docker network isolation is useful', tier=MemoryTier.SEMANTIC)]
    import asyncio
    decision, scores = asyncio.run(validator.evaluate(mem, neighborhood))
    assert decision in {'promote', 'quarantine', 'reject'}
    assert 'final_score' in scores
