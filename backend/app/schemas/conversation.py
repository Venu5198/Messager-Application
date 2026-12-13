"""Conversation request and response schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.auth import UserSummary


class CreateConversationRequest(BaseModel):
    """Create a private or group conversation."""

    type: Literal["private", "group"]
    name: Optional[str] = Field(default=None, max_length=100)
    member_ids: list[str] = Field(..., min_length=1)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class AddMemberRequest(BaseModel):
    """Add a member to a group conversation."""

    user_id: str


class ConversationSettingsRequest(BaseModel):
    """Update conversation settings (e.g., disappearing messages, group name)."""

    name: Optional[str] = Field(default=None, max_length=100)
    disappearing_seconds: Optional[int] = Field(default=None, ge=0, le=2592000)


class MarkReadRequest(BaseModel):
    """Acknowledge reading up to a message or timestamp."""

    last_read_message_id: Optional[str] = None


class ConversationMemberOut(BaseModel):
    """Member info inside a conversation."""

    user: UserSummary
    is_admin: bool = False


class ConversationOut(BaseModel):
    """Conversation summary with members and per-user unread state."""

    id: str
    type: Literal["private", "group"]
    room_type: Literal["private", "group", "clinical", "family", "peer_buddy"] = "private"
    care_circle_id: Optional[str] = None
    name: Optional[str] = None
    avatar: Optional[str] = None
    created_by: str
    disappearing_seconds: Optional[int] = None
    members: list[ConversationMemberOut]
    last_message_id: Optional[str] = None
    last_message_at: Optional[datetime] = None
    last_message_preview: Optional[str] = None
    unread_count: int = 0
    marked_unread: bool = False
    created_at: datetime
    updated_at: datetime
