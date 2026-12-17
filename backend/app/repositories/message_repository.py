"""Data access repository for messages, states, reactions, and receipts."""

from datetime import datetime
from typing import Iterable, Optional

from beanie import PydanticObjectId
from beanie.operators import In
from pymongo import UpdateOne

from backend.app.models.message import Message
from backend.app.models.message_state import MessageState
from backend.app.models.reaction import MessageReaction
from backend.app.models.receipt import MessageReceipt
from backend.app.utils import utc_now


class MessageRepository:
    """Encapsulates message and related state queries."""

    async def get_by_id(self, message_id: PydanticObjectId) -> Optional[Message]:
        return await Message.get(message_id)

    async def get_by_ids(self, message_ids: Iterable[PydanticObjectId]) -> list[Message]:
        ids = list(set(message_ids))
        if not ids:
            return []
        return await Message.find(In(Message.id, ids)).to_list()

    async def create(self, message: Message) -> Message:
        await message.insert()
        return message

    async def list_paginated(
        self,
        conversation_id: PydanticObjectId,
        hidden_message_ids: set[PydanticObjectId],
        before_id: Optional[PydanticObjectId] = None,
        after_id: Optional[PydanticObjectId] = None,
        limit: int = 30,
    ) -> list[Message]:
        now = utc_now()
        query: dict = {
            "conversation_id": conversation_id,
            "$or": [{"expires_at": None}, {"expires_at": {"$gt": now}}],
        }
        if hidden_message_ids:
            query["_id"] = {"$nin": list(hidden_message_ids)}

        if before_id is not None:
            query.setdefault("_id", {})
            if isinstance(query["_id"], dict):
                query["_id"]["$lt"] = before_id
            return await Message.find(query).sort(-Message.id).limit(limit + 1).to_list()

        if after_id is not None:
            query.setdefault("_id", {})
            if isinstance(query["_id"], dict):
                query["_id"]["$gt"] = after_id
            return await Message.find(query).sort(+Message.id).limit(limit).to_list()

        return await Message.find(query).sort(-Message.id).limit(limit + 1).to_list()

    async def list_pinned(
        self,
        conversation_id: PydanticObjectId,
        hidden_message_ids: set[PydanticObjectId],
    ) -> list[Message]:
        now = utc_now()
        query: dict = {
            "conversation_id": conversation_id,
            "is_pinned": True,
            "deleted_at": None,
            "$or": [{"expires_at": None}, {"expires_at": {"$gt": now}}],
        }
        if hidden_message_ids:
            query["_id"] = {"$nin": list(hidden_message_ids)}
        return await Message.find(query).sort(-Message.pinned_at).to_list()

    async def count_unread_since(
        self,
        conversation_id: PydanticObjectId,
        user_id: PydanticObjectId,
        since: Optional[datetime],
        hidden_message_ids: set[PydanticObjectId],
    ) -> int:
        now = utc_now()
        query: dict = {
            "conversation_id": conversation_id,
            "sender_id": {"$ne": user_id},
            "$or": [{"expires_at": None}, {"expires_at": {"$gt": now}}],
        }
        if since is not None:
            query["created_at"] = {"$gt": since}
        if hidden_message_ids:
            query["_id"] = {"$nin": list(hidden_message_ids)}
        return await Message.find(query).count()

    async def list_undelivered_for_user(
        self,
        conversation_ids: list[PydanticObjectId],
        user_id: PydanticObjectId,
        limit: int = 200,
    ) -> list[Message]:
        if not conversation_ids:
            return []
        now = utc_now()
        delivered_receipts = await MessageReceipt.find(
            {"user_id": user_id, "delivered_at": {"$ne": None}}
        ).to_list()
        delivered_ids = {r.message_id for r in delivered_receipts}
        query: dict = {
            "conversation_id": {"$in": conversation_ids},
            "sender_id": {"$ne": user_id},
            "$or": [{"expires_at": None}, {"expires_at": {"$gt": now}}],
        }
        if delivered_ids:
            query["_id"] = {"$nin": list(delivered_ids)}
        return await Message.find(query).sort(+Message.created_at).limit(limit).to_list()

    async def get_hidden_message_ids_for_user(self, user_id: PydanticObjectId) -> set[PydanticObjectId]:
        rows = await MessageState.find({"user_id": user_id, "is_hidden": True}).to_list()
        return {r.message_id for r in rows}

    async def get_states_for_messages(
        self, message_ids: list[PydanticObjectId], user_id: PydanticObjectId
    ) -> dict[PydanticObjectId, MessageState]:
        if not message_ids:
            return {}
        rows = await MessageState.find(
            {"user_id": user_id, "message_id": {"$in": message_ids}}
        ).to_list()
        return {r.message_id: r for r in rows}

    async def list_starred_states_for_user(self, user_id: PydanticObjectId) -> list[MessageState]:
        return await MessageState.find({"user_id": user_id, "is_starred": True, "is_hidden": False}).sort(
            -MessageState.updated_at
        ).to_list()

    async def upsert_message_state(
        self,
        message_id: PydanticObjectId,
        user_id: PydanticObjectId,
        *,
        is_starred: Optional[bool] = None,
        is_hidden: Optional[bool] = None,
    ) -> MessageState:
        now = utc_now()
        set_fields: dict = {"updated_at": now}
        set_on_insert: dict = {"message_id": message_id, "user_id": user_id, "is_pinned": False}
        if is_starred is not None:
            set_fields["is_starred"] = is_starred
        else:
            set_on_insert["is_starred"] = False
        if is_hidden is not None:
            set_fields["is_hidden"] = is_hidden
        else:
            set_on_insert["is_hidden"] = False

        collection = MessageState.get_pymongo_collection()
        await collection.update_one(
            {"message_id": message_id, "user_id": user_id},
            {"$set": set_fields, "$setOnInsert": set_on_insert},
            upsert=True,
        )
        state = await MessageState.find_one({"message_id": message_id, "user_id": user_id})
        assert state is not None
        return state

    async def get_reactions_for_messages(
        self, message_ids: list[PydanticObjectId]
    ) -> dict[PydanticObjectId, list[MessageReaction]]:
        if not message_ids:
            return {}
        rows = await MessageReaction.find({"message_id": {"$in": message_ids}}).to_list()
        grouped: dict[PydanticObjectId, list[MessageReaction]] = {}
        for r in rows:
            grouped.setdefault(r.message_id, []).append(r)
        return grouped

    async def upsert_reaction(
        self, message_id: PydanticObjectId, user_id: PydanticObjectId, emoji: str
    ) -> MessageReaction:
        now = utc_now()
        collection = MessageReaction.get_pymongo_collection()
        await collection.update_one(
            {"message_id": message_id, "user_id": user_id},
            {"$set": {"emoji": emoji, "created_at": now}},
            upsert=True,
        )
        reaction = await MessageReaction.find_one({"message_id": message_id, "user_id": user_id})
        assert reaction is not None
        return reaction

    async def remove_reaction(self, message_id: PydanticObjectId, user_id: PydanticObjectId) -> bool:
        collection = MessageReaction.get_pymongo_collection()
        result = await collection.delete_one({"message_id": message_id, "user_id": user_id})
        return result.deleted_count > 0

    async def get_receipts_for_messages(
        self, message_ids: list[PydanticObjectId]
    ) -> dict[PydanticObjectId, list[MessageReceipt]]:
        if not message_ids:
            return {}
        rows = await MessageReceipt.find({"message_id": {"$in": message_ids}}).to_list()
        grouped: dict[PydanticObjectId, list[MessageReceipt]] = {}
        for r in rows:
            grouped.setdefault(r.message_id, []).append(r)
        return grouped

    async def upsert_delivered(
        self, message_id: PydanticObjectId, user_id: PydanticObjectId, when: Optional[datetime] = None
    ) -> MessageReceipt:
        ts = when or utc_now()
        collection = MessageReceipt.get_pymongo_collection()
        await collection.update_one(
            {"message_id": message_id, "user_id": user_id},
            {
                "$setOnInsert": {"message_id": message_id, "user_id": user_id, "read_at": None},
                "$min": {"delivered_at": ts},
            },
            upsert=True,
        )
        # If document existed with delivered_at=None, $min on null doesn't replace null in older versions; ensure set if null
        await collection.update_one(
            {"message_id": message_id, "user_id": user_id, "delivered_at": None},
            {"$set": {"delivered_at": ts}},
        )
        receipt = await MessageReceipt.find_one({"message_id": message_id, "user_id": user_id})
        assert receipt is not None
        return receipt

    async def upsert_delivered_batch(
        self,
        message_ids: list[PydanticObjectId],
        user_id: PydanticObjectId,
        when: Optional[datetime] = None,
    ) -> dict[PydanticObjectId, datetime]:
        unique_ids = list({mid for mid in message_ids if mid is not None})
        if not unique_ids:
            return {}
        ts = when or utc_now()
        collection = MessageReceipt.get_pymongo_collection()
        existing_docs = await collection.find(
            {"message_id": {"$in": unique_ids}, "user_id": user_id}
        ).to_list(length=len(unique_ids))
        existing_by_mid = {doc["message_id"]: doc for doc in existing_docs}

        ops: list[UpdateOne] = []
        delivered_map: dict[PydanticObjectId, datetime] = {}
        for mid in unique_ids:
            existing = existing_by_mid.get(mid)
            prev_delivered = existing.get("delivered_at") if existing else None
            delivered_val = prev_delivered if (prev_delivered is not None and prev_delivered <= ts) else ts
            delivered_map[mid] = delivered_val
            if existing is None or prev_delivered is None or ts < prev_delivered:
                ops.append(
                    UpdateOne(
                        {"message_id": mid, "user_id": user_id},
                        {
                            "$set": {"delivered_at": delivered_val},
                            "$setOnInsert": {"message_id": mid, "user_id": user_id, "read_at": None},
                        },
                        upsert=True,
                    )
                )
        if ops:
            await collection.bulk_write(ops, ordered=False)
        return delivered_map

    async def upsert_read_batch(
        self,
        message_ids: list[PydanticObjectId],
        user_id: PydanticObjectId,
        when: Optional[datetime] = None,
    ) -> list[PydanticObjectId]:
        unique_ids = list({mid for mid in message_ids if mid is not None})
        if not unique_ids:
            return []
        ts = when or utc_now()
        collection = MessageReceipt.get_pymongo_collection()
        existing_docs = await collection.find(
            {"message_id": {"$in": unique_ids}, "user_id": user_id}
        ).to_list(length=len(unique_ids))
        existing_by_mid = {doc["message_id"]: doc for doc in existing_docs}

        ops: list[UpdateOne] = []
        updated_ids: list[PydanticObjectId] = []
        for mid in unique_ids:
            existing = existing_by_mid.get(mid)
            if existing and existing.get("read_at") is not None:
                continue
            delivered_val = (existing.get("delivered_at") if existing else None) or ts
            ops.append(
                UpdateOne(
                    {"message_id": mid, "user_id": user_id},
                    {
                        "$set": {"delivered_at": delivered_val, "read_at": ts},
                        "$setOnInsert": {"message_id": mid, "user_id": user_id},
                    },
                    upsert=True,
                )
            )
            updated_ids.append(mid)
        if ops:
            await collection.bulk_write(ops, ordered=False)
        return updated_ids

    async def find_expired_messages(self, limit: int = 100) -> list[Message]:
        now = utc_now()
        return await Message.find({"expires_at": {"$ne": None, "$lte": now}}).limit(limit).to_list()

    async def delete_message_and_related(self, message_id: PydanticObjectId) -> None:
        await MessageState.find({"message_id": message_id}).delete()
        await MessageReaction.find({"message_id": message_id}).delete()
        await MessageReceipt.find({"message_id": message_id}).delete()
        await Message.find({"_id": message_id}).delete()
