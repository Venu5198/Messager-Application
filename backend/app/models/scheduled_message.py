"""Scheduled message MongoDB document model."""

from datetime import datetime, timezone
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ScheduledMessage(Document):
    """Message queued to be delivered automatically at a future UTC timestamp."""

    conversation_id: PydanticObjectId
    sender_id: PydanticObjectId
    content: str = Field(..., min_length=1, max_length=10000)
    scheduled_for: datetime
    status: Literal["pending", "sent", "cancelled"] = "pending"
    sent_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "scheduled_messages"
        indexes = [
            IndexModel([("status", pymongo.ASCENDING), ("scheduled_for", pymongo.ASCENDING)], name="idx_sched_due"),
            IndexModel(
                [("conversation_id", pymongo.ASCENDING), ("sender_id", pymongo.ASCENDING), ("status", pymongo.ASCENDING)],
                name="idx_sched_conv_sender",
            ),
        ]
