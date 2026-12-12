"""AI interaction session and short-term turn history document."""

from datetime import datetime, timezone
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AgentTurn(BaseModel):
    """Single turn in an AI session (short-term memory)."""

    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=12000)
    execution_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class AgentSession(Document):
    """Individual interaction session between a user and their personal AI agent."""

    user_id: PydanticObjectId
    agent_id: PydanticObjectId
    title: str = Field(default="New Assistant Chat", max_length=120)
    status: Literal["active", "archived"] = "active"
    turns: list[AgentTurn] = Field(default_factory=list)
    context_conversation_id: Optional[PydanticObjectId] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "agent_sessions"
        indexes = [
            IndexModel([("user_id", pymongo.ASCENDING), ("updated_at", pymongo.DESCENDING)], name="idx_agent_sessions_user_updated"),
            IndexModel([("agent_id", pymongo.ASCENDING)], name="idx_agent_sessions_agent"),
        ]
