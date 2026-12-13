"""Conversation MongoDB document model."""

from datetime import datetime, timezone
from typing import Dict, Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MemberReadState(BaseModel):
    """Per-user read tracking and manual unread flag inside a conversation."""

    last_read_at: Optional[datetime] = None
    last_read_message_id: Optional[PydanticObjectId] = None
    marked_unread: bool = False


class Conversation(Document):
    """Private (1-to-1) or group conversation."""

    type: Literal["private", "group"]
    room_type: Literal["private", "group", "clinical", "family", "peer_buddy"] = "private"
    care_circle_id: Optional[PydanticObjectId] = None
    name: Optional[str] = Field(default=None, max_length=100)
    avatar: Optional[str] = None
    member_ids: list[PydanticObjectId] = Field(default_factory=list)
    admin_ids: list[PydanticObjectId] = Field(default_factory=list)
    created_by: PydanticObjectId
    disappearing_seconds: Optional[int] = Field(default=None, ge=5)
    private_pair_key: Optional[str] = None
    member_states: Dict[str, MemberReadState] = Field(default_factory=dict)
    last_message_id: Optional[PydanticObjectId] = None
    last_message_at: Optional[datetime] = None
    last_message_preview: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "conversations"
        indexes = [
            IndexModel([("member_ids", pymongo.ASCENDING), ("updated_at", pymongo.DESCENDING)], name="idx_conv_members_updated"),
            IndexModel(
                [("private_pair_key", pymongo.ASCENDING)],
                unique=True,
                partialFilterExpression={"private_pair_key": {"$type": "string"}},
                name="idx_conv_private_pair_unique",
            ),
        ]
