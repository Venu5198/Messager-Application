"""Data access repository for attachments."""

from typing import Iterable, Optional

from beanie import PydanticObjectId
from beanie.operators import In

from backend.app.models.attachment import Attachment


class AttachmentRepository:
    """Encapsulates attachment metadata persistence."""

    async def create(self, attachment: Attachment) -> Attachment:
        await attachment.insert()
        return attachment

    async def get_by_id(self, attachment_id: PydanticObjectId) -> Optional[Attachment]:
        return await Attachment.get(attachment_id)

    async def get_by_ids(self, attachment_ids: Iterable[PydanticObjectId]) -> list[Attachment]:
        ids = list(set(attachment_ids))
        if not ids:
            return []
        return await Attachment.find(In(Attachment.id, ids)).to_list()

    async def link_to_message(
        self, attachment_ids: list[PydanticObjectId], message_id: PydanticObjectId, conversation_id: PydanticObjectId
    ) -> int:
        if not attachment_ids:
            return 0
        res = await Attachment.get_pymongo_collection().update_many(
            {"_id": {"$in": attachment_ids}, "message_id": None},
            {"$set": {"message_id": message_id, "conversation_id": conversation_id}},
        )
        return int(res.modified_count)

    async def delete_by_id(self, attachment_id: PydanticObjectId) -> None:
        await Attachment.find_one(Attachment.id == attachment_id).delete()
