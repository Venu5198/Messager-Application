"""Emoji reaction service."""

from fastapi import HTTPException, status

from backend.app.models.user import User
from backend.app.repositories.message_repository import MessageRepository
from backend.app.schemas.message import MessageOut, ReactionRequest
from backend.app.services.conversation_service import ConversationService
from backend.app.services.message_service import MessageService
from backend.app.utils import parse_object_id
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager


class ReactionService:
    """Handles adding, updating, and removing emoji reactions on messages."""

    def __init__(self) -> None:
        self.msg_repo = MessageRepository()
        self.conv_service = ConversationService()
        self.msg_service = MessageService()

    async def set_reaction(self, message_id_str: str, current_user: User, payload: ReactionRequest) -> MessageOut:
        emoji = payload.emoji.strip()
        if not emoji:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Emoji cannot be empty")

        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)
        if msg.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot react to a deleted message")

        await self.msg_repo.upsert_reaction(msg.id, current_user.id, emoji)
        out = (await self.msg_service.build_message_outputs([msg], current_user.id, conv=conv))[0]

        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            WSEventType.MESSAGE_REACTION_ADDED,
            {
                "message_id": str(msg.id),
                "conversation_id": str(conv.id),
                "user_id": str(current_user.id),
                "emoji": emoji,
                "reactions": [r.model_dump(mode="json") for r in out.reactions],
            },
        )
        return out

    async def remove_reaction(self, message_id_str: str, current_user: User) -> MessageOut:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)

        await self.msg_repo.remove_reaction(msg.id, current_user.id)
        out = (await self.msg_service.build_message_outputs([msg], current_user.id, conv=conv))[0]

        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            WSEventType.MESSAGE_REACTION_REMOVED,
            {
                "message_id": str(msg.id),
                "conversation_id": str(conv.id),
                "user_id": str(current_user.id),
                "reactions": [r.model_dump(mode="json") for r in out.reactions],
            },
        )
        return out
