"""Message, reaction, receipt, and search schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.attachment import AttachmentOut


class SendMessageRequest(BaseModel):
    """Create a new message in a conversation."""

    content: str = Field(default="", max_length=10000)
    message_type: Literal["text", "media", "voice"] = "text"
    reply_to_id: Optional[str] = None
    attachment_ids: list[str] = Field(default_factory=list)
    on_behalf_of_id: Optional[str] = None


class EditMessageRequest(BaseModel):
    """Edit an existing message's text content."""

    content: str = Field(..., min_length=1, max_length=10000)


class ForwardMessageRequest(BaseModel):
    """Forward a message to another conversation."""

    target_conversation_id: str


class ReactionRequest(BaseModel):
    """Add or update an emoji reaction."""

    emoji: str = Field(..., min_length=1, max_length=16)


class StarToggleRequest(BaseModel):
    """Optionally specify star value, or toggle when omitted."""

    starred: Optional[bool] = None


class PinToggleRequest(BaseModel):
    """Optionally specify pin value, or toggle when omitted."""

    pinned: Optional[bool] = None


class ReactionSummary(BaseModel):
    """Grouped reaction summary on a message."""

    emoji: str
    count: int
    user_ids: list[str]
    reacted_by_me: bool = False


class ReplyPreview(BaseModel):
    """Excerpt of the replied-to message."""

    id: str
    sender_id: str
    sender_name: str
    content: str
    message_type: str
    deleted: bool = False


class PollOptionOut(BaseModel):
    """Poll option vote totals and current user's vote status."""

    text: str
    count: int
    voter_ids: list[str] = Field(default_factory=list)
    voted_by_me: bool = False


class PollOut(BaseModel):
    """Interactive poll data attached to a message."""

    question: str
    allow_multiple: bool = False
    total_votes: int = 0
    options: list[PollOptionOut] = Field(default_factory=list)


class CreatePollRequest(BaseModel):
    """Create a poll inside a conversation."""

    question: str = Field(..., min_length=1, max_length=240)
    options: list[str] = Field(..., min_length=2, max_length=6)
    allow_multiple: bool = False


class VotePollRequest(BaseModel):
    """Toggle a vote on a poll option index."""

    option_index: int = Field(..., ge=0, le=10)


class ScheduleMessageRequest(BaseModel):
    """Schedule a text message for future delivery."""

    content: str = Field(..., min_length=1, max_length=10000)
    scheduled_for: datetime


class ScheduledMessageOut(BaseModel):
    """Scheduled message summary."""

    id: str
    conversation_id: str
    content: str
    scheduled_for: datetime
    status: str
    created_at: datetime


class MessageOut(BaseModel):
    """Message representation returned by REST and WebSocket events."""

    id: str
    conversation_id: str
    sender_id: str
    sender_name: str
    sender_username: str
    on_behalf_of_id: Optional[str] = None
    on_behalf_of_name: Optional[str] = None
    content: str
    message_type: Literal["text", "media", "voice", "system", "poll", "telemetry", "comfort_tip"]
    poll: Optional[PollOut] = None
    reply_to_id: Optional[str] = None
    reply_preview: Optional[ReplyPreview] = None
    forwarded_from_id: Optional[str] = None
    forwarded_from_sender_name: Optional[str] = None
    attachments: list[AttachmentOut] = Field(default_factory=list)
    reactions: list[ReactionSummary] = Field(default_factory=list)
    is_starred: bool = False
    is_pinned: bool = False
    pinned_by: Optional[str] = None
    pinned_at: Optional[datetime] = None
    status: Literal["sent", "delivered", "read"] = "sent"
    created_at: datetime
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class MessagePageOut(BaseModel):
    """Cursor-paginated messages response."""

    items: list[MessageOut]
    next_cursor: Optional[str] = None
    has_more: bool = False


class SearchMessagePageOut(BaseModel):
    """Paginated search results."""

    items: list[MessageOut]
    total: int
    page: int
    limit: int
    has_more: bool


class ReceiptEntryOut(BaseModel):
    """Per-recipient receipt timestamp details."""

    user_id: str
    username: str
    display_name: str
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None


class MessageInfoOut(BaseModel):
    """Detailed message metadata and delivery/read receipts."""

    message: MessageOut
    receipts: list[ReceiptEntryOut]
