"""Data access repository for conversations."""

from datetime import datetime
from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.conversation import Conversation
from backend.app.utils import utc_now


class ConversationRepository:
    """Encapsulates conversation persistence and atomic updates."""

    async def get_by_id(self, conversation_id: PydanticObjectId) -> Optional[Conversation]:
        return await Conversation.get(conversation_id)

    async def get_by_ids(self, conversation_ids: list[PydanticObjectId]) -> list[Conversation]:
        unique_ids = list({cid for cid in conversation_ids if cid is not None})
        if not unique_ids:
            return []
        return await Conversation.find({"_id": {"$in": unique_ids}}).to_list()

    async def get_private_by_pair_key(self, pair_key: str) -> Optional[Conversation]:
        return await Conversation.find_one(Conversation.private_pair_key == pair_key)

    async def list_for_user(self, user_id: PydanticObjectId) -> list[Conversation]:
        return (
            await Conversation.find({"member_ids": user_id})
            .sort(-Conversation.updated_at)
            .to_list()
        )

    async def create(self, conversation: Conversation) -> Conversation:
        await conversation.insert()
        return conversation

    async def add_member(self, conversation_id: PydanticObjectId, user_id: PydanticObjectId) -> Optional[Conversation]:
        now = utc_now()
        await Conversation.find_one({"_id": conversation_id}).update(
            {
                "$addToSet": {"member_ids": user_id},
                "$set": {
                    f"member_states.{user_id}": {
                        "last_read_at": now,
                        "last_read_message_id": None,
                        "marked_unread": False,
                    },
                    "updated_at": now,
                },
            }
        )
        return await Conversation.get(conversation_id)

    async def remove_member(self, conversation_id: PydanticObjectId, user_id: PydanticObjectId) -> Optional[Conversation]:
        now = utc_now()
        await Conversation.find_one({"_id": conversation_id}).update(
            {
                "$pull": {"member_ids": user_id, "admin_ids": user_id},
                "$unset": {f"member_states.{user_id}": ""},
                "$set": {"updated_at": now},
            }
        )
        return await Conversation.get(conversation_id)

    async def update_last_message(
        self,
        conversation_id: PydanticObjectId,
        message_id: PydanticObjectId,
        message_at: datetime,
        preview: str,
        sender_id: PydanticObjectId,
    ) -> None:
        await Conversation.find_one({"_id": conversation_id}).update(
            {
                "$set": {
                    "last_message_id": message_id,
                    "last_message_at": message_at,
                    "last_message_preview": preview[:160],
                    "updated_at": message_at,
                    f"member_states.{sender_id}.last_read_at": message_at,
                    f"member_states.{sender_id}.last_read_message_id": message_id,
                    f"member_states.{sender_id}.marked_unread": False,
                }
            }
        )

    async def mark_read(
        self,
        conversation_id: PydanticObjectId,
        user_id: PydanticObjectId,
        read_at: datetime,
        last_read_message_id: Optional[PydanticObjectId],
    ) -> None:
        update_fields: dict = {
            f"member_states.{user_id}.last_read_at": read_at,
            f"member_states.{user_id}.marked_unread": False,
        }
        if last_read_message_id is not None:
            update_fields[f"member_states.{user_id}.last_read_message_id"] = last_read_message_id
        await Conversation.find_one({"_id": conversation_id}).update({"$set": update_fields})

    async def mark_unread(self, conversation_id: PydanticObjectId, user_id: PydanticObjectId) -> None:
        await Conversation.find_one({"_id": conversation_id}).update(
            {"$set": {f"member_states.{user_id}.marked_unread": True}}
        )

    async def update_settings(
        self,
        conversation_id: PydanticObjectId,
        *,
        name: Optional[str] = None,
        update_name: bool = False,
        disappearing_seconds: Optional[int] = None,
        update_disappearing: bool = False,
    ) -> Optional[Conversation]:
        fields: dict = {"updated_at": utc_now()}
        if update_name:
            fields["name"] = name
        if update_disappearing:
            fields["disappearing_seconds"] = disappearing_seconds if (disappearing_seconds and disappearing_seconds > 0) else None
        await Conversation.find_one({"_id": conversation_id}).update({"$set": fields})
        return await Conversation.get(conversation_id)
