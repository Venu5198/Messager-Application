"""User-controlled capability permissions for their personal AI agent."""

from datetime import datetime, timezone

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PermissionPolicy(BaseModel):
    """Granular capability toggles owned by the user."""

    read_messages: bool = True
    search_messages: bool = True
    draft_messages: bool = True
    send_messages: bool = False  # Requires user approval when false
    manage_reminders: bool = True
    access_attachments: bool = True
    save_memories: bool = True


class AgentPermission(Document):
    """Per-user agent permission policy document."""

    user_id: PydanticObjectId
    agent_id: PydanticObjectId
    permissions: PermissionPolicy = Field(default_factory=PermissionPolicy)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "agent_permissions"
        indexes = [
            IndexModel([("user_id", pymongo.ASCENDING)], unique=True, name="idx_agent_perm_user_unique"),
        ]
