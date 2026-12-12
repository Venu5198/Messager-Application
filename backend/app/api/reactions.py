"""Emoji reactions API routes."""

from fastapi import APIRouter, Depends

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.message import MessageOut, ReactionRequest
from backend.app.services.reaction_service import ReactionService

router = APIRouter(prefix="/api/messages", tags=["reactions"])


@router.post("/{message_id}/reactions", response_model=MessageOut)
async def add_or_change_reaction(
    message_id: str,
    payload: ReactionRequest,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await ReactionService().set_reaction(message_id, current_user, payload)


@router.delete("/{message_id}/reactions", response_model=MessageOut)
async def remove_reaction(
    message_id: str,
    current_user: User = Depends(get_current_user),
) -> MessageOut:
    return await ReactionService().remove_reaction(message_id, current_user)
