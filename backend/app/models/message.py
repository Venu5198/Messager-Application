"""Message MongoDB document model."""

from datetime import datetime, timezone
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PollOption(BaseModel):
    """Single poll option with voter IDs."""

    text: str = Field(..., min_length=1, max_length=120)
    voter_ids: list[PydanticObjectId] = Field(default_factory=list)


class PollData(BaseModel):
    """Interactive poll embedded on a poll message."""

    question: str = Field(..., min_length=1, max_length=240)
    allow_multiple: bool = False
    options: list[PollOption] = Field(default_factory=list)


class Message(Document):
    """Individual chat message stored as its own document."""

    conversation_id: PydanticObjectId
    sender_id: PydanticObjectId
    on_behalf_of_id: Optional[PydanticObjectId] = None
    on_behalf_of_name: Optional[str] = None
    content: str = Field(default="", max_length=10000)
    message_type: Literal["text", "media", "voice", "system", "poll", "telemetry", "comfort_tip"] = "text"
    poll: Optional[PollData] = None
    reply_to_id: Optional[PydanticObjectId] = None
    forwarded_from_id: Optional[PydanticObjectId] = None
    forwarded_from_sender_id: Optional[PydanticObjectId] = None
    attachment_ids: list[PydanticObjectId] = Field(default_factory=list)
    is_pinned: bool = False
    pinned_by: Optional[PydanticObjectId] = None
    pinned_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None

    class Settings:
        name = "messages"
        indexes = [
            IndexModel(
                [("conversation_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING), ("_id", pymongo.DESCENDING)],
                name="idx_messages_conv_created_id",
            ),
            IndexModel([("sender_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)], name="idx_messages_sender"),
            IndexModel(
                [("conversation_id", pymongo.ASCENDING), ("is_pinned", pymongo.ASCENDING), ("pinned_at", pymongo.DESCENDING)],
                name="idx_messages_conv_pinned",
            ),
            IndexModel([("content", pymongo.TEXT)], name="idx_messages_content_text"),
            IndexModel([("expires_at", pymongo.ASCENDING)], expireAfterSeconds=0, name="idx_messages_expires_ttl"),
        ]
