from fastapi import APIRouter, Depends
from hyperspace_node.api.dependencies import get_container
router = APIRouter(tags=['health'])
@router.get('/healthz')
async def healthz(container=Depends(get_container)):
    docker_ok = await container.docker.ping()
    ollama_ok = await container.ollama.healthy()
    models = await container.ollama.list_models() if ollama_ok else []
    latest_dream = await container.submit_chat.latest_dream()
    return {'status': 'ok', 'docker_reachable': docker_ok, 'ollama_reachable': ollama_ok, 'models': models, 'latest_dream': latest_dream}
