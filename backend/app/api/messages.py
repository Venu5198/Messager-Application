"""Message CRUD, reply, forward, star, pin, and info API routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.message import (
    CreatePollRequest,
    EditMessageRequest,
    ForwardMessageRequest,
    MessageInfoOut,
    MessageOut,
    MessagePageOut,
    PinToggleRequest,
    ScheduleMessageRequest,
    ScheduledMessageOut,
    SendMessageRequest,
    StarToggleRequest,
    VotePollRequest,
)
from backend.app.services.message_service import MessageService
from backend.app.services.poll_service import PollService
from backend.app.services.receipt_service import ReceiptService
from backend.app.services.scheduler_service import SchedulerService
from backend.app.utils import parse_object_id

router = APIRouter(tags=["messages"])


class DeliveryAckRequest(BaseModel):
    message_ids: list[str]


@router.get("/api/conversations/{conversation_id}/messages", response_model=MessagePageOut)
async def list_messages(
    conversation_id: str,
    before: Optional[str] = Query(default=None),
    after: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
) -> MessagePageOut:
    return await MessageService().list_messages(conversation_id, current_user, before=before, after=after, limit=limit)


@router.get("/api/conversations/{conversation_id}/pinned", response_model=list[MessageOut])
async def list_pinned(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
) -> list[MessageOut]:
    return await MessageService().list_pinned_messages(conversation_id, current_user)


@router.post(
    "/api/conversations/{conversation_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await MessageService().send_message(conversation_id, current_user, payload)


@router.get("/api/messages/starred", response_model=list[MessageOut])
async def list_starred_messages(current_user: User = Depends(get_current_user)) -> list[MessageOut]:
    return await MessageService().list_starred_messages(current_user)


@router.post("/api/messages/delivered")
async def acknowledge_delivered(
    payload: DeliveryAckRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, int]:
    oids = [parse_object_id(mid, "message_id") for mid in payload.message_ids]
    await ReceiptService().acknowledge_delivery(current_user.id, oids)
    return {"acknowledged": len(oids)}


@router.patch("/api/messages/{message_id}", response_model=MessageOut)
async def edit_message(
    message_id: str,
    payload: EditMessageRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await MessageService().edit_message(message_id, current_user, payload)


@router.delete("/api/messages/{message_id}")
async def delete_for_me(
    message_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    return await MessageService().delete_for_me(message_id, current_user)


@router.post("/api/messages/{message_id}/delete-everyone", response_model=MessageOut)
async def delete_for_everyone(
    message_id: str,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await MessageService().delete_for_everyone(message_id, current_user)


@router.post("/api/messages/{message_id}/reply", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def reply_to_message(
    message_id: str,
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    target = await MessageService().msg_repo.get_by_id(parse_object_id(message_id, "message_id"))
    if target is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    return await MessageService().send_message(
        str(target.conversation_id),
        current_user,
        payload,
        override_reply_to_id=message_id,
    )


@router.post("/api/messages/{message_id}/forward", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def forward_message(
    message_id: str,
    payload: ForwardMessageRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await MessageService().forward_message(message_id, current_user, payload)


@router.post("/api/messages/{message_id}/star")
async def star_message(
    message_id: str,
    payload: StarToggleRequest = StarToggleRequest(),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await MessageService().toggle_star(message_id, current_user, starred=payload.starred)


@router.post("/api/messages/{message_id}/pin", response_model=MessageOut)
async def pin_message(
    message_id: str,
    payload: PinToggleRequest = PinToggleRequest(),
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await MessageService().toggle_pin(message_id, current_user, pinned=payload.pinned)


@router.get("/api/messages/{message_id}/info", response_model=MessageInfoOut)
async def get_message_info(
    message_id: str,
    current_user: User = Depends(get_current_user),
) -> MessageInfoOut:
    return await MessageService().get_message_info(message_id, current_user)


@router.post(
    "/api/conversations/{conversation_id}/polls",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_poll(
    conversation_id: str,
    payload: CreatePollRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await PollService().create_poll(conversation_id, current_user, payload)


@router.post("/api/messages/{message_id}/vote", response_model=MessageOut)
async def vote_poll(
    message_id: str,
    payload: VotePollRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await PollService().vote_poll(message_id, current_user, payload.option_index)


@router.post(
    "/api/conversations/{conversation_id}/schedule",
    response_model=ScheduledMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def schedule_message(
    conversation_id: str,
    payload: ScheduleMessageRequest,
    current_user: User = Depends(get_current_user),
) -> ScheduledMessageOut:
    return await SchedulerService().schedule_message(conversation_id, current_user, payload)


@router.get("/api/conversations/{conversation_id}/scheduled", response_model=list[ScheduledMessageOut])
async def list_scheduled_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
) -> list[ScheduledMessageOut]:
    return await SchedulerService().list_scheduled(conversation_id, current_user)


@router.delete("/api/scheduled-messages/{scheduled_id}")
async def cancel_scheduled_message(
    scheduled_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    return await SchedulerService().cancel_scheduled(scheduled_id, current_user)
