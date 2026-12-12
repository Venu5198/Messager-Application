"""Delivery and read receipt tracking and offline synchronization service."""

from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.message import Message
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.message_repository import MessageRepository
from backend.app.services.message_service import MessageService
from backend.app.utils import utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ConnectionEntry, ws_manager


class ReceiptService:
    """Processes client-acknowledged delivery and read receipts and offline sync."""

    def __init__(self) -> None:
        self.msg_repo = MessageRepository()
        self.conv_repo = ConversationRepository()
        self.msg_service = MessageService()

    async def sync_pending_deliveries_for_user(self, user_id: PydanticObjectId, entry: ConnectionEntry) -> None:
        """Push missed messages to a newly connected client; do NOT auto-mark delivered until client acks."""
        convs = await self.conv_repo.list_for_user(user_id)
        conv_ids = [c.id for c in convs]
        missed = await self.msg_repo.list_undelivered_for_user(conv_ids, user_id, limit=200)
        if missed:
            outputs = await self.msg_service.build_message_outputs(missed, user_id)
            for out in outputs:
                await ws_manager.send_to_connection(entry, WSEventType.MESSAGE_CREATED, out.model_dump(mode="json"))
        await ws_manager.send_to_connection(
            entry, WSEventType.SYNC_COMPLETE, {"missed_count": len(missed)}
        )

    async def acknowledge_delivery(self, user_id: PydanticObjectId, message_ids: list[PydanticObjectId]) -> None:
        """Record client-confirmed delivery and notify senders."""
        if not message_ids:
            return
        messages = await self.msg_repo.get_by_ids(message_ids)
        now = utc_now()
        for msg in messages:
            if msg.sender_id == user_id:
                continue
            conv = await self.conv_repo.get_by_id(msg.conversation_id)
            if conv is None or user_id not in conv.member_ids:
                continue
            receipt = await self.msg_repo.upsert_delivered(msg.id, user_id, when=now)
            out = (await self.msg_service.build_message_outputs([msg], msg.sender_id, conv=conv))[0]
            await ws_manager.broadcast_to_users(
                [str(uid) for uid in conv.member_ids],
                WSEventType.MESSAGE_DELIVERED,
                {
                    "message_id": str(msg.id),
                    "conversation_id": str(conv.id),
                    "user_id": str(user_id),
                    "delivered_at": (receipt.delivered_at or now).isoformat(),
                    "status": out.status,
                },
            )

    async def acknowledge_read(
        self,
        user_id: PydanticObjectId,
        conversation_id: PydanticObjectId,
        last_read_message_id: Optional[PydanticObjectId] = None,
    ) -> None:
        """Record client-confirmed read receipts for unread incoming messages in a conversation."""
        conv = await self.conv_repo.get_by_id(conversation_id)
        if conv is None or user_id not in conv.member_ids:
            return

        now = utc_now()
        query: dict = {
            "conversation_id": conversation_id,
            "sender_id": {"$ne": user_id},
        }
        if last_read_message_id is not None:
            query["_id"] = {"$lte": last_read_message_id}

        msgs = await Message.find(query).sort(-Message.id).limit(200).to_list()
        candidate_ids = [m.id for m in msgs]
        newly_read_ids = await self.msg_repo.upsert_read_batch(candidate_ids, user_id, when=now)

        effective_last_id = last_read_message_id or (msgs[0].id if msgs else conv.last_message_id)
        await self.conv_repo.mark_read(conversation_id, user_id, now, effective_last_id)

        if newly_read_ids:
            # Recompute aggregate statuses for updated messages
            updated_msgs = [m for m in msgs if m.id in set(newly_read_ids)]
            outs = await self.msg_service.build_message_outputs(updated_msgs, user_id, conv=conv)
            status_map = {o.id: o.status for o in outs}
            await ws_manager.broadcast_to_users(
                [str(uid) for uid in conv.member_ids],
                WSEventType.MESSAGE_READ,
                {
                    "conversation_id": str(conversation_id),
                    "user_id": str(user_id),
                    "message_ids": [str(mid) for mid in newly_read_ids],
                    "statuses": status_map,
                    "read_at": now.isoformat(),
                },
            )
