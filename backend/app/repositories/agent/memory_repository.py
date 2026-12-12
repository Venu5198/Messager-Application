"""Repository for user-scoped agent memories."""

import re
from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.agent.agent_memory import AgentMemory


class MemoryRepository:
    """Data access for long-term and episodic user memories."""

    async def list_for_user(
        self,
        user_id: PydanticObjectId,
        *,
        memory_type: Optional[str] = None,
        limit: int = 50,
    ) -> list[AgentMemory]:
        query: dict = {"user_id": user_id}
        if memory_type:
            query["memory_type"] = memory_type
        return await AgentMemory.find(query).sort(-AgentMemory.importance, -AgentMemory.updated_at).limit(limit).to_list()

    async def search_relevant(self, user_id: PydanticObjectId, query_text: str, limit: int = 8) -> list[AgentMemory]:
        cleaned = query_text.strip()
        if not cleaned:
            return await self.list_for_user(user_id, limit=limit)
        words = [re.escape(w) for w in cleaned.split() if len(w) >= 3][:5]
        if words:
            pattern = "|".join(words)
            matched = (
                await AgentMemory.find({"user_id": user_id, "content": {"$regex": pattern, "$options": "i"}})
                .sort(-AgentMemory.importance)
                .limit(limit)
                .to_list()
            )
            if matched:
                return matched
        return await self.list_for_user(user_id, limit=limit)

    async def get_by_id_for_user(
        self, memory_id: PydanticObjectId, user_id: PydanticObjectId
    ) -> Optional[AgentMemory]:
        return await AgentMemory.find_one({"_id": memory_id, "user_id": user_id})

    async def create(self, memory: AgentMemory) -> AgentMemory:
        await memory.insert()
        return memory

    async def delete_for_user(self, memory_id: PydanticObjectId, user_id: PydanticObjectId) -> bool:
        res = await AgentMemory.find_one({"_id": memory_id, "user_id": user_id}).delete()
        return bool(res and getattr(res, "deleted_count", 0) > 0)
