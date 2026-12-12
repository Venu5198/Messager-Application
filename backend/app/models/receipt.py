"""Message delivery and read receipt MongoDB document model."""

from datetime import datetime
from typing import Optional

import pymongo
from beanie import Document, PydanticObjectId
from pymongo import IndexModel


class MessageReceipt(Document):
    """Per-recipient delivery and read acknowledgement for a message."""

    message_id: PydanticObjectId
    user_id: PydanticObjectId
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None

    class Settings:
        name = "message_receipts"
        indexes = [
            IndexModel(
                [("message_id", pymongo.ASCENDING), ("user_id", pymongo.ASCENDING)],
                unique=True,
                name="idx_receipts_msg_user_unique",
            ),
            IndexModel([("user_id", pymongo.ASCENDING), ("delivered_at", pymongo.ASCENDING)], name="idx_receipts_user_delivered"),
            IndexModel([("message_id", pymongo.ASCENDING), ("read_at", pymongo.ASCENDING)], name="idx_receipts_msg_read"),
        ]
