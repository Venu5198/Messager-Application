"""Per-user message state (starred, hidden/deleted-for-me) MongoDB document."""

from datetime import datetime, timezone

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MessageState(Document):
    """Private per-user flags for a message."""

    message_id: PydanticObjectId
    user_id: PydanticObjectId
    is_starred: bool = False
    is_hidden: bool = False
    is_pinned: bool = False
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "message_states"
        indexes = [
            IndexModel(
                [("message_id", pymongo.ASCENDING), ("user_id", pymongo.ASCENDING)],
                unique=True,
                name="idx_msg_state_msg_user_unique",
            ),
            IndexModel([("user_id", pymongo.ASCENDING), ("is_starred", pymongo.ASCENDING)], name="idx_msg_state_user_starred"),
            IndexModel([("user_id", pymongo.ASCENDING), ("is_hidden", pymongo.ASCENDING)], name="idx_msg_state_user_hidden"),
        ]
