from datetime import UTC, datetime
import json
import os

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field


app = FastAPI(title="HyperSpace Worker API")
STATE = {"last_heartbeat": None, "tasks": 0}


class Message(BaseModel):
    role: str
    content: str


class WorkerTask(BaseModel):
    task_id: str
    session_id: str
    model: str
    messages: list[Message]
    memory_context: list[str] = Field(default_factory=list)
    planner_system_prompt: str
    retry_count: int = 0


@app.get("/healthz")
async def healthz():
    STATE["last_heartbeat"] = datetime.now(UTC).isoformat()
    return {
        "status": "ok",
        "last_heartbeat": STATE["last_heartbeat"],
        "tasks": STATE["tasks"],
    }


def run_tool(messages: list[Message]) -> dict:
    text = " ".join(m.content.lower() for m in messages)

    if "validate" in text or "graph" in text:
        return {
            "name": "validate_memory_graph",
            "input": {"mode": "strict"},
            "result": {"decision": "quarantine"},
            "status": "completed",
        }

    if "dream" in text:
        return {
            "name": "dream_review",
            "input": {},
            "result": {
                "coherence_score": 0.84,
                "novelty_score": 0.63,
                "support_score": 0.71,
                "contradiction_score": 0.09,
            },
            "status": "completed",
        }

    return {
        "name": "noop",
        "input": {},
        "result": {"message": "No tool executed"},
        "status": "skipped",
    }


@app.post("/v1/execute")
async def execute(task: WorkerTask):
    STATE["tasks"] += 1
    ollama = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
    tool_result = run_tool(task.messages)

    messages: list[dict] = [
        {
            "role": "system",
            "content": task.planner_system_prompt,
        }
    ]

    if task.memory_context:
        messages.append(
            {
                "role": "system",
                "content": "Trusted memory context:\n" + "\n".join(task.memory_context),
            }
        )

    messages.extend(m.model_dump() for m in task.messages)

    if tool_result["status"] != "skipped":
        messages.append(
            {
                "role": "system",
                "content": "Tool contract result: " + json.dumps(tool_result),
            }
        )

    payload = {
        "model": task.model,
        "messages": messages,
        "stream": False,
        "format": "json",
    }

    async with httpx.AsyncClient(base_url=ollama, timeout=300.0) as client:
        await client.post("/api/pull", json={"model": task.model, "stream": False})
        resp = await client.post("/api/chat", json=payload)
        resp.raise_for_status()
        content = resp.json().get("message", {}).get("content", "")

    return {
        "status": "completed",
        "output": content,
        "tool_result": tool_result,
    }