"""Pydantic request and response schemas for the Personal AI Agent."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class AgentSettingsOut(BaseModel):
    model: str
    language: str
    personality: str
    timezone: str
    memory_enabled: bool
    auto_summarize: bool


class AgentProfileOut(BaseModel):
    id: str
    user_id: str
    name: str
    status: Literal["active", "paused"]
    settings: AgentSettingsOut
    provider: str
    llm_configured: bool
    created_at: datetime
    updated_at: datetime


class UpdateAgentSettingsRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    status: Optional[Literal["active", "paused"]] = None
    model: Optional[str] = Field(default=None, min_length=1, max_length=64)
    language: Optional[str] = Field(default=None, min_length=1, max_length=32)
    personality: Optional[str] = Field(default=None, min_length=1, max_length=200)
    timezone: Optional[str] = Field(default=None, min_length=1, max_length=64)
    memory_enabled: Optional[bool] = None
    auto_summarize: Optional[bool] = None


class AgentMemoryCreateRequest(BaseModel):
    memory_type: Literal["preference", "fact", "note", "contact", "episodic"] = "preference"
    content: str = Field(..., min_length=1, max_length=1000)
    importance: float = Field(default=0.8, ge=0.0, le=1.0)


class AgentMemoryOut(BaseModel):
    id: str
    memory_type: str
    content: str
    importance: float
    source_type: str
    created_at: datetime
    updated_at: datetime


class AgentTaskCreateRequest(BaseModel):
    task_type: Literal["reminder", "todo", "follow_up"] = "reminder"
    description: str = Field(..., min_length=1, max_length=500)
    scheduled_at: Optional[datetime] = None


class AgentTaskUpdateRequest(BaseModel):
    status: Optional[Literal["pending", "due", "completed", "cancelled"]] = None
    description: Optional[str] = Field(default=None, min_length=1, max_length=500)
    scheduled_at: Optional[datetime] = None


class AgentTaskOut(BaseModel):
    id: str
    task_type: str
    description: str
    scheduled_at: Optional[datetime] = None
    status: str
    created_at: datetime
    updated_at: datetime


class AgentPermissionsOut(BaseModel):
    read_messages: bool
    search_messages: bool
    draft_messages: bool
    send_messages: bool
    manage_reminders: bool
    access_attachments: bool
    save_memories: bool
    updated_at: datetime


class UpdateAgentPermissionsRequest(BaseModel):
    read_messages: Optional[bool] = None
    search_messages: Optional[bool] = None
    draft_messages: Optional[bool] = None
    send_messages: Optional[bool] = None
    manage_reminders: Optional[bool] = None
    access_attachments: Optional[bool] = None
    save_memories: Optional[bool] = None


class AgentExecutionOut(BaseModel):
    id: str
    tool_name: str
    tool_args: dict[str, Any] = Field(default_factory=dict)
    status: str
    approval_required: bool
    result_summary: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class AgentTurnOut(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    execution_ids: list[str] = Field(default_factory=list)
    created_at: datetime


class AgentSessionOut(BaseModel):
    id: str
    title: str
    status: str
    turns: list[AgentTurnOut] = Field(default_factory=list)
    context_conversation_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[str] = None
    conversation_id: Optional[str] = None


class AgentChatResponse(BaseModel):
    session_id: str
    reply: str
    executions: list[AgentExecutionOut] = Field(default_factory=list)
    pending_approvals: list[AgentExecutionOut] = Field(default_factory=list)
    suggested_draft: Optional[dict[str, str]] = None
    model_used: str
