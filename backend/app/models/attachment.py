"""Attachment metadata MongoDB document model."""

from datetime import datetime, timezone
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Attachment(Document):
    """Stored media, document, or voice message metadata."""

    message_id: Optional[PydanticObjectId] = None
    conversation_id: Optional[PydanticObjectId] = None
    uploaded_by: PydanticObjectId
    original_filename: str = Field(..., max_length=255)
    stored_filename: str = Field(..., max_length=255)
    mime_type: str = Field(..., max_length=128)
    size: int = Field(..., ge=0)
    storage_path: str = Field(..., max_length=512)
    kind: Literal["attachment", "voice"] = "attachment"
    duration_seconds: Optional[float] = Field(default=None, ge=0.0)
    waveform_peaks: list[float] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "attachments"
        indexes = [
            IndexModel([("message_id", pymongo.ASCENDING)], name="idx_attachments_message"),
            IndexModel([("uploaded_by", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)], name="idx_attachments_uploader"),
            IndexModel([("conversation_id", pymongo.ASCENDING)], name="idx_attachments_conversation"),
        ]
