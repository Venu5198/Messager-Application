"""Message reaction MongoDB document model."""

from datetime import datetime, timezone

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MessageReaction(Document):
    """Emoji reaction by a user on a message."""

    message_id: PydanticObjectId
    user_id: PydanticObjectId
    emoji: str = Field(..., min_length=1, max_length=16)
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "message_reactions"
        indexes = [
            IndexModel(
                [("message_id", pymongo.ASCENDING), ("user_id", pymongo.ASCENDING)],
                unique=True,
                name="idx_reactions_msg_user_unique",
            ),
        ]
