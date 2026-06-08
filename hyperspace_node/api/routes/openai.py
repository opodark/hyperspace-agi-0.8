from fastapi import APIRouter, Depends
from hyperspace_node.api.dependencies import get_container
from hyperspace_node.domain.models import ChatCompletionsRequest
from hyperspace_node.infrastructure.auth import require_api_key
router = APIRouter(prefix='/v1', tags=['openai-compatible'], dependencies=[Depends(require_api_key)])
@router.get('/models')
async def list_models(container=Depends(get_container)):
    return await container.submit_chat.list_models()
@router.post('/chat/completions')
async def chat_completions(payload: ChatCompletionsRequest, container=Depends(get_container)):
    return await container.submit_chat.submit(payload)
