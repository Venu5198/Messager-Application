"""AI tool execution audit and approval record document."""

from datetime import datetime, timezone
from typing import Any, Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AgentExecution(Document):
    """Audit log and approval state for every tool invocation by an agent."""

    user_id: PydanticObjectId
    agent_id: PydanticObjectId
    session_id: Optional[PydanticObjectId] = None
    tool_name: str = Field(..., max_length=64)
    tool_args: dict[str, Any] = Field(default_factory=dict)
    status: Literal["pending_approval", "approved", "completed", "rejected", "failed"] = "completed"
    approval_required: bool = False
    result_summary: Optional[str] = Field(default=None, max_length=1000)
    error_message: Optional[str] = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=utc_now)
    completed_at: Optional[datetime] = None

    class Settings:
        name = "agent_executions"
        indexes = [
            IndexModel([("user_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)], name="idx_agent_exec_user_created"),
            IndexModel([("user_id", pymongo.ASCENDING), ("status", pymongo.ASCENDING)], name="idx_agent_exec_user_status"),
        ]
