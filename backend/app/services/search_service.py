"""Message search service using MongoDB indexes and pagination."""

import re
from datetime import datetime
from typing import Optional

from beanie import PydanticObjectId
from fastapi import HTTPException, status

from backend.app.models.message import Message
from backend.app.models.user import User
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.message_repository import MessageRepository
from backend.app.schemas.message import SearchMessagePageOut
from backend.app.services.message_service import MessageService
from backend.app.utils import parse_object_id, utc_now


class SearchService:
    """Searches messages accessible to the authenticated user."""

    def __init__(self) -> None:
        self.msg_repo = MessageRepository()
        self.conv_repo = ConversationRepository()
        self.msg_service = MessageService()

    async def search_messages(
        self,
        current_user: User,
        *,
        q: str,
        conversation_id_str: Optional[str] = None,
        sender_id_str: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        page: int = 1,
        limit: int = 20,
    ) -> SearchMessagePageOut:
        query_text = q.strip()
        if not query_text:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Search query cannot be empty")

        user_convs = await self.conv_repo.list_for_user(current_user.id)
        allowed_conv_ids = {c.id for c in user_convs}

        filter_conv_ids: list[PydanticObjectId]
        if conversation_id_str:
            cid = parse_object_id(conversation_id_str, "conversation_id")
            if cid not in allowed_conv_ids:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this conversation")
            filter_conv_ids = [cid]
        else:
            filter_conv_ids = list(allowed_conv_ids)

        if not filter_conv_ids:
            return SearchMessagePageOut(items=[], total=0, page=page, limit=limit, has_more=False)

        hidden_ids = await self.msg_repo.get_hidden_message_ids_for_user(current_user.id)
        now = utc_now()

        mongo_query: dict = {
            "conversation_id": {"$in": filter_conv_ids},
            "deleted_at": None,
            "$or": [{"expires_at": None}, {"expires_at": {"$gt": now}}],
        }
        if hidden_ids:
            mongo_query["_id"] = {"$nin": list(hidden_ids)}
        if sender_id_str:
            mongo_query["sender_id"] = parse_object_id(sender_id_str, "sender_id")
        if date_from or date_to:
            created_filter: dict = {}
            if date_from:
                created_filter["$gte"] = date_from
            if date_to:
                created_filter["$lte"] = date_to
            mongo_query["created_at"] = created_filter

        # Try MongoDB $text search first for multi-char word queries; fall back to indexed-conversation regex for substrings
        text_query = dict(mongo_query)
        text_query["$text"] = {"$search": query_text}

        total = await Message.find(text_query).count()
        skip = (page - 1) * limit
        if total > 0:
            rows = await Message.find(text_query).sort(-Message.created_at).skip(skip).limit(limit).to_list()
        else:
            escaped = re.escape(query_text)
            regex_query = dict(mongo_query)
            regex_query["content"] = {"$regex": escaped, "$options": "i"}
            total = await Message.find(regex_query).count()
            rows = await Message.find(regex_query).sort(-Message.created_at).skip(skip).limit(limit).to_list()

        items = await self.msg_service.build_message_outputs(rows, current_user.id)
        return SearchMessagePageOut(
            items=items,
            total=total,
            page=page,
            limit=limit,
            has_more=(skip + len(rows) < total),
        )
