"""Attachment schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class AttachmentOut(BaseModel):
    """Attachment metadata exposed to authorized users."""

    id: str
    message_id: Optional[str] = None
    conversation_id: Optional[str] = None
    uploaded_by: str
    original_filename: str
    mime_type: str
    size: int
    kind: Literal["attachment", "voice"]
    duration_seconds: Optional[float] = None
    waveform_peaks: list[float] = Field(default_factory=list)
    download_url: str
    created_at: datetime
