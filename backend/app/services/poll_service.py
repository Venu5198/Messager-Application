"""Interactive group and private poll service."""

from datetime import timedelta

from fastapi import HTTPException, status

from backend.app.models.message import Message, PollData, PollOption
from backend.app.models.user import User
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.message_repository import MessageRepository
from backend.app.schemas.message import CreatePollRequest, MessageOut
from backend.app.services.conversation_service import ConversationService
from backend.app.services.message_service import MessageService
from backend.app.utils import parse_object_id, utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager


class PollService:
    """Handles poll creation and real-time voting."""

    def __init__(self) -> None:
        self.conv_service = ConversationService()
        self.conv_repo = ConversationRepository()
        self.msg_repo = MessageRepository()
        self.msg_service = MessageService()

    async def create_poll(
        self, conversation_id_str: str, current_user: User, payload: CreatePollRequest
    ) -> MessageOut:
        conv_oid = parse_object_id(conversation_id_str, "conversation_id")
        conv = await self.conv_service.require_member(conv_oid, current_user.id)

        question = payload.question.strip()
        cleaned_options = [opt.strip() for opt in payload.options if opt.strip()]
        if not question:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Poll question cannot be empty")
        if len(cleaned_options) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least 2 poll options")

        now = utc_now()
        expires_at = (
            now + timedelta(seconds=conv.disappearing_seconds)
            if conv.disappearing_seconds and conv.disappearing_seconds > 0
            else None
        )

        msg = Message(
            conversation_id=conv_oid,
            sender_id=current_user.id,
            content=f"📊 {question}",
            message_type="poll",
            poll=PollData(
                question=question,
                allow_multiple=payload.allow_multiple,
                options=[PollOption(text=text) for text in cleaned_options],
            ),
            created_at=now,
            expires_at=expires_at,
        )
        await self.msg_repo.create(msg)
        await self.conv_repo.update_last_message(conv_oid, msg.id, now, f"📊 {question}", current_user.id)

        out = (await self.msg_service.build_message_outputs([msg], current_user.id, conv=conv))[0]
        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            WSEventType.MESSAGE_CREATED,
            out.model_dump(mode="json"),
        )
        return out

    async def vote_poll(
        self, message_id_str: str, current_user: User, option_index: int
    ) -> MessageOut:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None or msg.deleted_at is not None or msg.poll is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Poll not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)

        if option_index < 0 or option_index >= len(msg.poll.options):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid poll option index")

        target_opt = msg.poll.options[option_index]
        already_voted = current_user.id in target_opt.voter_ids

        if not msg.poll.allow_multiple:
            for opt in msg.poll.options:
                if current_user.id in opt.voter_ids:
                    opt.voter_ids.remove(current_user.id)

        if already_voted:
            if msg.poll.allow_multiple and current_user.id in target_opt.voter_ids:
                target_opt.voter_ids.remove(current_user.id)
        else:
            target_opt.voter_ids.append(current_user.id)

        await msg.save()
        out = (await self.msg_service.build_message_outputs([msg], current_user.id, conv=conv))[0]
        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            WSEventType.MESSAGE_UPDATED,
            out.model_dump(mode="json"),
        )
        return out
