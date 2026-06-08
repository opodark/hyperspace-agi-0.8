import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from hyperspace_node.api.dependencies import get_container
from hyperspace_node.domain.models import NodeStatus
from hyperspace_node.infrastructure.auth import require_api_key

router = APIRouter(
    prefix="/runtime",
    tags=["runtime"],
    dependencies=[Depends(require_api_key)],
)


class NodeStatePayload(BaseModel):
    status: NodeStatus


# --- NODES ---


@router.get("/nodes")
async def nodes(container=Depends(get_container)):
    return await container.submit_chat.list_nodes()


@router.get("/nodes/local")
async def local_node(container=Depends(get_container)):
    result = await container.submit_chat.get_local_node()
    if not result:
        raise HTTPException(status_code=404, detail="local node not found")
    return result


@router.post("/nodes/local/state")
async def set_local_node_state(
    payload: NodeStatePayload, container=Depends(get_container)
):
    result = await container.submit_chat.set_local_node_state(payload.status)
    if not result:
        raise HTTPException(status_code=404, detail="local node not found")
    return result


# --- WORKERS ---


@router.get("/workers")
async def workers(container=Depends(get_container)):
    return await container.submit_chat.list_workers()


# --- TASKS ---


@router.get("/tasks")
async def tasks(container=Depends(get_container)):
    return await container.submit_chat.list_tasks()


@router.get("/tasks/{task_id}/history")
async def task_history(task_id: str, container=Depends(get_container)):
    return await container.submit_chat.list_task_events(task_id)


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str, container=Depends(get_container)):
    result = await container.submit_chat.cancel_task(task_id)
    if not result:
        raise HTTPException(status_code=404, detail="task not found")
    return result


@router.get("/tasks/{task_id}")
async def task(task_id: str, container=Depends(get_container)):
    result = await container.submit_chat.get_task(task_id)
    if not result:
        raise HTTPException(status_code=404, detail="task not found")
    return result


@router.get("/tasks/{task_id}/events")
async def task_events(task_id: str, container=Depends(get_container)):
    initial_task = await container.submit_chat.get_task(task_id)
    if not initial_task:
        raise HTTPException(status_code=404, detail="task not found")

    async def gen():
        seen = set()

        while True:
            events = await container.submit_chat.list_task_events(task_id)

            if not events:
                current_task = await container.submit_chat.get_task(task_id)
                if not current_task:
                    err_data = json.dumps({"detail": "task not found"})
                    yield f"event: error\ndata: {err_data}\n\n"
                    break

            for event in events:
                event_id = event.get("event_id")
                if event_id in seen:
                    continue
                if event_id:
                    seen.add(event_id)

                json_data = json.dumps(event)
                event_type = event.get("type", "message")
                yield f"event: {event_type}\ndata: {json_data}\n\n"

            current_task = await container.submit_chat.get_task(task_id)
            if current_task and current_task.get("status") in {
                "completed",
                "failed",
                "canceled",
                "timeout",
            }:
                done_data = json.dumps({"status": current_task.get("status")})
                yield f"event: done\ndata: {done_data}\n\n"
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(gen(), media_type="text/event-stream")


# --- MEMORY ---


@router.get("/memory/{session_id}")
async def memory(session_id: str, container=Depends(get_container)):
    return await container.submit_chat.list_memory(session_id)


@router.get("/memory/{session_id}/quarantine")
async def quarantine(session_id: str, container=Depends(get_container)):
    return await container.submit_chat.list_quarantine(session_id)


@router.get("/memory/{session_id}/graph")
async def memory_graph(session_id: str, container=Depends(get_container)):
    return await container.submit_chat.memory_graph(session_id)


@router.post("/memory/promote/{memory_id}")
async def promote_memory(memory_id: str, container=Depends(get_container)):
    result = await container.submit_chat.promote_memory(memory_id)
    if not result:
        raise HTTPException(status_code=404, detail="memory not found")
    return result


# --- DREAMS ---


@router.get("/dreams/latest")
async def latest_dream(container=Depends(get_container)):
    result = await container.submit_chat.latest_dream()
    if not result:
        raise HTTPException(status_code=404, detail="no dream found")
    return result


@router.get("/dreams/report")
async def dream_report(container=Depends(get_container)):
    return await container.submit_chat.dream_report()