"""Per-user Personal AI Agent profile and configuration document."""

from datetime import datetime, timezone
from typing import Literal

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AgentSettings(BaseModel):
    """Configurable per-user assistant settings."""

    model: str = "grok-3-mini"
    language: str = "English"
    personality: str = "professional, concise, and helpful"
    timezone: str = "Asia/Kolkata"
    memory_enabled: bool = True
    auto_summarize: bool = False


class UserAgent(Document):
    """One isolated personal AI agent configuration per registered user."""

    user_id: PydanticObjectId
    name: str = Field(default="My Assistant", min_length=1, max_length=64)
    status: Literal["active", "paused"] = "active"
    settings: AgentSettings = Field(default_factory=AgentSettings)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "user_agents"
        indexes = [
            IndexModel([("user_id", pymongo.ASCENDING)], unique=True, name="idx_user_agents_user_unique"),
        ]
