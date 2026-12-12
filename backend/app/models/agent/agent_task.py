"""Personal AI reminders and scheduled tasks document."""

from datetime import datetime, timezone
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AgentTask(Document):
    """User reminder or follow-up task managed by TaskManager."""

    user_id: PydanticObjectId
    agent_id: PydanticObjectId
    task_type: Literal["reminder", "todo", "follow_up"] = "reminder"
    description: str = Field(..., min_length=1, max_length=500)
    scheduled_at: Optional[datetime] = None
    status: Literal["pending", "due", "completed", "cancelled"] = "pending"
    notified_at: Optional[datetime] = None
    source_conversation_id: Optional[PydanticObjectId] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "agent_tasks"
        indexes = [
            IndexModel([("user_id", pymongo.ASCENDING), ("status", pymongo.ASCENDING), ("scheduled_at", pymongo.ASCENDING)], name="idx_agent_tasks_user_status"),
            IndexModel([("status", pymongo.ASCENDING), ("scheduled_at", pymongo.ASCENDING)], name="idx_agent_tasks_due"),
        ]
