from hyperspace_node.domain.models import ModelProfile
MODEL_CATALOG = [
    ModelProfile(model_id='qwen2.5:4b-instruct-q4_K_M', family='qwen2.5', size_class='4b', quantization='Q4_K_M', ram_required_gb=4.5, disk_size_gb=3.2, supports_json_schema=True, supports_tools=True, max_context_tokens=8192, reasoning_score=58, coding_score=52, speed_score=90),
    ModelProfile(model_id='qwen2.5-coder:7b-q4_K_M', family='qwen2.5-coder', size_class='7b', quantization='Q4_K_M', ram_required_gb=7.5, disk_size_gb=5.1, supports_json_schema=True, supports_tools=True, max_context_tokens=32768, reasoning_score=72, coding_score=80, speed_score=74),
    ModelProfile(model_id='qwen2.5-coder:9b-q4_K_M', family='qwen2.5-coder', size_class='9b', quantization='Q4_K_M', ram_required_gb=10.5, disk_size_gb=6.6, supports_json_schema=True, supports_tools=True, max_context_tokens=32768, reasoning_score=79, coding_score=86, speed_score=64),
    ModelProfile(model_id='qwen2.5-coder:14b-q4_K_M', family='qwen2.5-coder', size_class='14b', quantization='Q4_K_M', ram_required_gb=14.5, disk_size_gb=9.3, supports_json_schema=True, supports_tools=True, max_context_tokens=32768, reasoning_score=86, coding_score=92, speed_score=48),
]
