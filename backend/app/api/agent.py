"""Personal AI Agent REST API routes."""

import asyncio
import json
import re
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from backend.app.agent_tools.registry import ToolRegistry
from backend.app.dependencies import get_current_user, rate_limit
from backend.app.models.user import User
from backend.app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    AgentExecutionOut,
    AgentMemoryCreateRequest,
    AgentMemoryOut,
    AgentPermissionsOut,
    AgentProfileOut,
    AgentSessionOut,
    AgentTaskCreateRequest,
    AgentTaskOut,
    AgentTaskUpdateRequest,
    UpdateAgentPermissionsRequest,
    UpdateAgentSettingsRequest,
)
from backend.app.services.agent.agent_manager import AgentManager
from backend.app.services.agent.memory_manager import MemoryManager
from backend.app.services.agent.orchestrator import AIOrchestrator
from backend.app.services.agent.task_manager import TaskManager

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post(
    "/chat",
    response_model=AgentChatResponse,
    dependencies=[Depends(rate_limit("agent_chat", max_requests=40, window_seconds=60))],
)
async def agent_chat(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
) -> AgentChatResponse:
    return await AIOrchestrator().handle_chat(current_user, payload)


@router.post(
    "/chat/stream",
    dependencies=[Depends(rate_limit("agent_chat", max_requests=40, window_seconds=60))],
)
async def agent_chat_stream(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Stream OncoGuide AI answers token-by-token over Server-Sent Events."""

    async def event_gen():
        res = await AIOrchestrator().handle_chat(current_user, payload)
        tokens = re.findall(r"\S+\s*", res.reply or "")
        if not tokens:
            tokens = [res.reply or ""]
        # Batch ~2 words per SSE event for crisp 60fps streaming without framing overhead
        step = 2
        for i in range(0, len(tokens), step):
            chunk = "".join(tokens[i : i + step])
            yield f"event: delta\ndata: {json.dumps({'delta': chunk})}\n\n"
            await asyncio.sleep(0.014)
        yield f"event: done\ndata: {json.dumps(res.model_dump(mode='json'))}\n\n"

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/sessions", response_model=list[AgentSessionOut])
async def list_agent_sessions(current_user: User = Depends(get_current_user)) -> list[AgentSessionOut]:
    return await AIOrchestrator().list_sessions(current_user)


@router.get("/sessions/{session_id}", response_model=AgentSessionOut)
async def get_agent_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
) -> AgentSessionOut:
    return await AIOrchestrator().get_session(current_user, session_id)


@router.get("/profile", response_model=AgentProfileOut)
async def get_agent_profile(current_user: User = Depends(get_current_user)) -> AgentProfileOut:
    return await AgentManager().get_profile(current_user)


@router.patch("/settings", response_model=AgentProfileOut)
async def update_agent_settings(
    payload: UpdateAgentSettingsRequest,
    current_user: User = Depends(get_current_user),
) -> AgentProfileOut:
    return await AgentManager().update_settings(current_user, payload)


@router.get("/memories", response_model=list[AgentMemoryOut])
async def list_memories(
    memory_type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
) -> list[AgentMemoryOut]:
    return await MemoryManager().list_memories(current_user, memory_type=memory_type)


@router.post("/memories", response_model=AgentMemoryOut, status_code=status.HTTP_201_CREATED)
async def save_memory(
    payload: AgentMemoryCreateRequest,
    current_user: User = Depends(get_current_user),
) -> AgentMemoryOut:
    return await MemoryManager().save_memory(current_user, payload, source_type="user_explicit")


@router.delete("/memories/{memory_id}")
async def delete_memory(
    memory_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    await MemoryManager().delete_memory(current_user, memory_id)
    return {"status": "deleted"}


@router.get("/tasks", response_model=list[AgentTaskOut])
async def list_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
) -> list[AgentTaskOut]:
    return await TaskManager().list_tasks(current_user, status_filter=status_filter)


@router.post("/tasks", response_model=AgentTaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: AgentTaskCreateRequest,
    current_user: User = Depends(get_current_user),
) -> AgentTaskOut:
    return await TaskManager().create_task(current_user, payload)


@router.patch("/tasks/{task_id}", response_model=AgentTaskOut)
async def update_task(
    task_id: str,
    payload: AgentTaskUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> AgentTaskOut:
    return await TaskManager().update_task(current_user, task_id, payload)


@router.get("/executions", response_model=list[AgentExecutionOut])
async def list_executions(current_user: User = Depends(get_current_user)) -> list[AgentExecutionOut]:
    return await AIOrchestrator().list_executions(current_user)


@router.post("/executions/{execution_id}/approve", response_model=AgentExecutionOut)
async def approve_execution(
    execution_id: str,
    current_user: User = Depends(get_current_user),
) -> AgentExecutionOut:
    return await ToolRegistry().approve_execution(current_user, execution_id, approve=True)


@router.post("/executions/{execution_id}/reject", response_model=AgentExecutionOut)
async def reject_execution(
    execution_id: str,
    current_user: User = Depends(get_current_user),
) -> AgentExecutionOut:
    return await ToolRegistry().approve_execution(current_user, execution_id, approve=False)


@router.get("/permissions", response_model=AgentPermissionsOut)
async def get_permissions(current_user: User = Depends(get_current_user)) -> AgentPermissionsOut:
    return await AgentManager().get_permissions(current_user)


@router.patch("/permissions", response_model=AgentPermissionsOut)
async def update_permissions(
    payload: UpdateAgentPermissionsRequest,
    current_user: User = Depends(get_current_user),
) -> AgentPermissionsOut:
    return await AgentManager().update_permissions(current_user, payload)
