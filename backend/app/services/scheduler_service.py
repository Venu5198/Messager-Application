"""Scheduled message persistence and background delivery service."""

import logging
from datetime import timezone

from fastapi import HTTPException, status

from backend.app.models.scheduled_message import ScheduledMessage
from backend.app.models.user import User
from backend.app.schemas.message import ScheduleMessageRequest, ScheduledMessageOut, SendMessageRequest
from backend.app.services.conversation_service import ConversationService
from backend.app.services.message_service import MessageService
from backend.app.utils import ensure_utc, parse_object_id, utc_now

logger = logging.getLogger(__name__)


class SchedulerService:
    """Manages future-scheduled chat messages."""

    def __init__(self) -> None:
        self.conv_service = ConversationService()
        self.msg_service = MessageService()

    @staticmethod
    def to_out(doc: ScheduledMessage) -> ScheduledMessageOut:
        return ScheduledMessageOut(
            id=str(doc.id),
            conversation_id=str(doc.conversation_id),
            content=doc.content,
            scheduled_for=ensure_utc(doc.scheduled_for) or utc_now(),
            status=doc.status,
            created_at=ensure_utc(doc.created_at) or utc_now(),
        )

    async def schedule_message(
        self, conversation_id_str: str, current_user: User, payload: ScheduleMessageRequest
    ) -> ScheduledMessageOut:
        conv_oid = parse_object_id(conversation_id_str, "conversation_id")
        await self.conv_service.require_member(conv_oid, current_user.id)

        content = payload.content.strip()
        if not content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message content cannot be empty")

        sched_dt = payload.scheduled_for
        if sched_dt.tzinfo is None:
            sched_dt = sched_dt.replace(tzinfo=timezone.utc)
        now = utc_now()
        if sched_dt <= now:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scheduled time must be in the future",
            )

        doc = ScheduledMessage(
            conversation_id=conv_oid,
            sender_id=current_user.id,
            content=content,
            scheduled_for=sched_dt,
            status="pending",
            created_at=now,
        )
        await doc.insert()
        return self.to_out(doc)

    async def list_scheduled(self, conversation_id_str: str, current_user: User) -> list[ScheduledMessageOut]:
        conv_oid = parse_object_id(conversation_id_str, "conversation_id")
        await self.conv_service.require_member(conv_oid, current_user.id)
        rows = (
            await ScheduledMessage.find(
                {
                    "conversation_id": conv_oid,
                    "sender_id": current_user.id,
                    "status": "pending",
                }
            )
            .sort(+ScheduledMessage.scheduled_for)
            .to_list()
        )
        return [self.to_out(r) for r in rows]

    async def cancel_scheduled(self, scheduled_id_str: str, current_user: User) -> dict[str, str]:
        sched_oid = parse_object_id(scheduled_id_str, "scheduled_id")
        doc = await ScheduledMessage.find_one(
            {"_id": sched_oid, "sender_id": current_user.id, "status": "pending"}
        )
        if doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending scheduled message not found")
        doc.status = "cancelled"
        await doc.save()
        return {"status": "cancelled", "id": str(doc.id)}

    async def process_due_scheduled_messages(self) -> int:
        now = utc_now()
        due_items = await ScheduledMessage.find(
            {"status": "pending", "scheduled_for": {"$lte": now}}
        ).limit(50).to_list()
        sender_ids = list({item.sender_id for item in due_items if item.sender_id is not None})
        user_map = (
            {u.id: u for u in await User.find({"_id": {"$in": sender_ids}}).to_list()}
            if sender_ids
            else {}
        )
        sent_count = 0
        for item in due_items:
            try:
                user = user_map.get(item.sender_id)
                if user is None or not user.is_active:
                    item.status = "cancelled"
                    await item.save()
                    continue
                await self.msg_service.send_message(
                    str(item.conversation_id),
                    user,
                    SendMessageRequest(content=item.content, message_type="text"),
                )
                item.status = "sent"
                item.sent_at = utc_now()
                await item.save()
                sent_count += 1
            except Exception as exc:
                logger.warning("Failed delivering scheduled message %s: %s", item.id, exc)
        return sent_count
