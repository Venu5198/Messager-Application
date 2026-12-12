"""Controlled agent tool implementations with strict user authorization."""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field

from backend.app.models.user import User
from backend.app.schemas.agent import AgentMemoryCreateRequest, AgentTaskCreateRequest
from backend.app.schemas.message import SendMessageRequest
from backend.app.services.agent.context_manager import ContextManager
from backend.app.services.agent.memory_manager import MemoryManager
from backend.app.services.agent.task_manager import TaskManager
from backend.app.services.message_service import MessageService
from backend.app.utils import parse_object_id, utc_now


class SearchMessagesArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=200)
    conversation_ref: Optional[str] = None
    sender_ref: Optional[str] = None


class SummarizeConversationArgs(BaseModel):
    conversation_ref: Optional[str] = None
    limit: int = Field(default=25, ge=1, le=50)


class EmptyArgs(BaseModel):
    pass


class FindContactArgs(BaseModel):
    query: str = Field(default="", max_length=64)


class DraftMessageArgs(BaseModel):
    conversation_ref: Optional[str] = None
    draft_text: str = Field(..., min_length=1, max_length=4000)


class SendMessageArgs(BaseModel):
    conversation_ref: Optional[str] = None
    content: str = Field(..., min_length=1, max_length=4000)


class SearchAttachmentsArgs(BaseModel):
    query: str = Field(default="", max_length=120)


class ReadAttachmentArgs(BaseModel):
    attachment_id: str = Field(..., min_length=1)


class CreateReminderArgs(BaseModel):
    description: str = Field(..., min_length=1, max_length=500)
    scheduled_at_iso: Optional[str] = None
    task_type: str = Field(default="reminder")


class ListTasksArgs(BaseModel):
    status: Optional[str] = None


class SaveMemoryArgs(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)
    memory_type: str = Field(default="preference")


def _parse_schedule_time(raw: Optional[str]) -> Optional[datetime]:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip()
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        lower = cleaned.lower()
        now = utc_now()
        if "tomorrow" in lower:
            return (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        return None


async def tool_search_messages(user: User, args: SearchMessagesArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    conv_id: Optional[str] = None
    if args.conversation_ref:
        conv_id = await ctx.resolve_conversation_for_user(user, args.conversation_ref)
        if conv_id is None:
            return {"matches": [], "note": "No matching authorized conversation found."}, "0 matches"
    matches = await ctx.search_authorized_messages(
        user, args.query, conversation_id_str=conv_id, sender_name_or_id=args.sender_ref
    )
    return {"matches": matches, "count": len(matches)}, f"Found {len(matches)} message(s)"


async def tool_summarize_conversation(user: User, args: SummarizeConversationArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    conv_id = await ctx.resolve_conversation_for_user(user, args.conversation_ref)
    if not conv_id:
        return {"error": "Conversation not found or not authorized"}, "Conversation not found"
    msgs = await ctx.get_authorized_conversation_messages(user, conv_id, limit=args.limit)
    return {"conversation_id": conv_id, "messages": msgs, "count": len(msgs)}, f"Loaded {len(msgs)} message(s)"


async def tool_get_unread_summary(user: User, _args: EmptyArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    overview = await ctx.get_unread_overview(user)
    return {"unread_conversations": overview, "count": len(overview)}, f"{len(overview)} unread conversation(s)"


async def tool_find_contact(user: User, args: FindContactArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    contacts = await ctx.find_accessible_contacts(user, args.query)
    return {"contacts": contacts, "count": len(contacts)}, f"Found {len(contacts)} contact(s)"


async def tool_draft_message(user: User, args: DraftMessageArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    conv_id = await ctx.resolve_conversation_for_user(user, args.conversation_ref)
    if not conv_id:
        return {"error": "Target conversation not found or not authorized"}, "Target conversation not found"
    return {
        "conversation_id": conv_id,
        "draft_text": args.draft_text,
        "status": "draft_ready",
    }, f"Prepared draft for conversation {conv_id}"


async def tool_send_message(user: User, args: SendMessageArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    conv_id = await ctx.resolve_conversation_for_user(user, args.conversation_ref)
    if not conv_id:
        return {"error": "Target conversation not found or not authorized"}, "Target conversation not found"
    sent = await MessageService().send_message(
        conv_id,
        user,
        SendMessageRequest(content=args.content, message_type="text"),
    )
    return {"message_id": sent.id, "conversation_id": conv_id, "status": "sent"}, f"Sent message {sent.id}"


async def tool_search_attachments(user: User, args: SearchAttachmentsArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    files = await ctx.search_authorized_attachments(user, args.query)
    return {"attachments": files, "count": len(files)}, f"Found {len(files)} file(s)"


async def tool_read_attachment_text(user: User, args: ReadAttachmentArgs) -> tuple[dict[str, Any], str]:
    ctx = ContextManager()
    data = await ctx.read_authorized_text_attachment(user, args.attachment_id)
    return data, f"Read excerpt from {data.get('filename', 'attachment')}"


async def tool_create_reminder(user: User, args: CreateReminderArgs) -> tuple[dict[str, Any], str]:
    tm = TaskManager()
    ttype = args.task_type if args.task_type in ("reminder", "todo", "follow_up") else "reminder"
    sched = _parse_schedule_time(args.scheduled_at_iso)
    created = await tm.create_task(
        user,
        AgentTaskCreateRequest(task_type=ttype, description=args.description, scheduled_at=sched),  # type: ignore[arg-type]
    )
    return created.model_dump(mode="json"), f"Created {ttype} {created.id}"


async def tool_list_tasks(user: User, args: ListTasksArgs) -> tuple[dict[str, Any], str]:
    tm = TaskManager()
    tasks = await tm.list_tasks(user, status_filter=args.status)
    return {"tasks": [t.model_dump(mode="json") for t in tasks], "count": len(tasks)}, f"Listed {len(tasks)} task(s)"


async def tool_save_memory(user: User, args: SaveMemoryArgs) -> tuple[dict[str, Any], str]:
    mm = MemoryManager()
    mtype = args.memory_type if args.memory_type in ("preference", "fact", "note", "contact", "episodic") else "preference"
    saved = await mm.save_memory(
        user,
        AgentMemoryCreateRequest(memory_type=mtype, content=args.content, importance=0.85),  # type: ignore[arg-type]
        source_type="agent_session",
    )
    return saved.model_dump(mode="json"), f"Saved memory {saved.id}"


def json_dumps_safe(obj: Any) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)
