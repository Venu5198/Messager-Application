"""Long-term and episodic user-scoped AI memory document."""

from datetime import datetime, timezone
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MemorySource(BaseModel):
    """Provenance of a stored memory item."""

    type: Literal["user_explicit", "agent_session", "conversation", "system"] = "user_explicit"
    conversation_id: Optional[PydanticObjectId] = None
    message_id: Optional[PydanticObjectId] = None
    session_id: Optional[PydanticObjectId] = None


class AgentMemory(Document):
    """Persistent user-approved memory item scoped to one user and agent."""

    user_id: PydanticObjectId
    agent_id: PydanticObjectId
    memory_type: Literal["preference", "fact", "note", "contact", "episodic"] = "preference"
    content: str = Field(..., min_length=1, max_length=1000)
    source: MemorySource = Field(default_factory=MemorySource)
    importance: float = Field(default=0.7, ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "agent_memories"
        indexes = [
            IndexModel([("user_id", pymongo.ASCENDING), ("memory_type", pymongo.ASCENDING)], name="idx_agent_mem_user_type"),
            IndexModel([("agent_id", pymongo.ASCENDING), ("importance", pymongo.DESCENDING)], name="idx_agent_mem_agent_imp"),
            IndexModel([("content", pymongo.TEXT)], name="idx_agent_mem_content_text"),
        ]
