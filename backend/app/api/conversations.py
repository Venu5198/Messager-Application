"""Conversation management, settings, and read/unread routes."""

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.conversation import (
    AddMemberRequest,
    ConversationOut,
    ConversationSettingsRequest,
    CreateConversationRequest,
    MarkReadRequest,
)
from backend.app.services.conversation_service import ConversationService
from backend.app.services.receipt_service import ReceiptService
from backend.app.utils import parse_object_id

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationOut])
async def list_conversations(current_user: User = Depends(get_current_user)) -> list[ConversationOut]:
    return await ConversationService().list_conversations(current_user)


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    return await ConversationService().create_conversation(current_user, payload)


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    return await ConversationService().get_conversation(conversation_id, current_user)


@router.post("/{conversation_id}/members", response_model=ConversationOut)
async def add_member(
    conversation_id: str,
    payload: AddMemberRequest,
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    return await ConversationService().add_member(conversation_id, current_user, payload.user_id)


@router.delete("/{conversation_id}/members/{user_id}", response_model=ConversationOut)
async def remove_member(
    conversation_id: str,
    user_id: str,
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    return await ConversationService().remove_member(conversation_id, current_user, user_id)


@router.patch("/{conversation_id}/settings", response_model=ConversationOut)
async def update_settings(
    conversation_id: str,
    payload: ConversationSettingsRequest,
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    return await ConversationService().update_settings(conversation_id, current_user, payload)


@router.post("/{conversation_id}/read", response_model=ConversationOut)
async def mark_read(
    conversation_id: str,
    payload: MarkReadRequest = MarkReadRequest(),
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    conv_oid = parse_object_id(conversation_id, "conversation_id")
    last_read_oid = parse_object_id(payload.last_read_message_id, "last_read_message_id") if payload.last_read_message_id else None
    await ReceiptService().acknowledge_read(current_user.id, conv_oid, last_read_oid)
    return await ConversationService().get_conversation(conversation_id, current_user)


@router.post("/{conversation_id}/unread", response_model=ConversationOut)
async def mark_unread(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    return await ConversationService().mark_unread(conversation_id, current_user)
