"""MemoryManager: user-isolated long-term and episodic memory storage and retrieval."""

from typing import Literal, Optional

from beanie import PydanticObjectId
from fastapi import HTTPException, status

from backend.app.models.agent.agent_memory import AgentMemory, MemorySource
from backend.app.models.user import User
from backend.app.repositories.agent.memory_repository import MemoryRepository
from backend.app.schemas.agent import AgentMemoryCreateRequest, AgentMemoryOut
from backend.app.services.agent.agent_manager import AgentManager
from backend.app.utils import ensure_utc, parse_object_id, utc_now


class MemoryManager:
    """Stores, searches, and deletes user-specific AI memories."""

    def __init__(self) -> None:
        self.repo = MemoryRepository()
        self.agent_manager = AgentManager()

    @staticmethod
    def to_out(mem: AgentMemory) -> AgentMemoryOut:
        return AgentMemoryOut(
            id=str(mem.id),
            memory_type=mem.memory_type,
            content=mem.content,
            importance=mem.importance,
            source_type=mem.source.type,
            created_at=ensure_utc(mem.created_at) or utc_now(),
            updated_at=ensure_utc(mem.updated_at) or utc_now(),
        )

    async def list_memories(
        self, current_user: User, *, memory_type: Optional[str] = None
    ) -> list[AgentMemoryOut]:
        await self.agent_manager.ensure_user_agent(current_user.id)
        rows = await self.repo.list_for_user(current_user.id, memory_type=memory_type)
        return [self.to_out(m) for m in rows]

    async def save_memory(
        self,
        current_user: User,
        payload: AgentMemoryCreateRequest,
        *,
        source_type: Literal["user_explicit", "agent_session", "conversation", "system"] = "user_explicit",
        conversation_id: Optional[PydanticObjectId] = None,
        session_id: Optional[PydanticObjectId] = None,
    ) -> AgentMemoryOut:
        agent, perm = await self.agent_manager.ensure_user_agent(current_user.id)
        if source_type != "user_explicit" and (not agent.settings.memory_enabled or not perm.permissions.save_memories):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Automatic memory saving is disabled by your agent settings",
            )
        cleaned = payload.content.strip()
        if not cleaned:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Memory content cannot be blank")

        now = utc_now()
        mem = AgentMemory(
            user_id=current_user.id,
            agent_id=agent.id,
            memory_type=payload.memory_type,
            content=cleaned,
            importance=payload.importance,
            source=MemorySource(
                type=source_type,
                conversation_id=conversation_id,
                session_id=session_id,
            ),
            created_at=now,
            updated_at=now,
        )
        await self.repo.create(mem)
        return self.to_out(mem)

    async def retrieve_for_prompt(self, user_id: PydanticObjectId, query_text: str) -> list[AgentMemory]:
        agent, _ = await self.agent_manager.ensure_user_agent(user_id)
        if not agent.settings.memory_enabled:
            return []
        return await self.repo.search_relevant(user_id, query_text, limit=8)

    async def delete_memory(self, current_user: User, memory_id_str: str) -> None:
        mem_oid = parse_object_id(memory_id_str, "memory_id")
        deleted = await self.repo.delete_for_user(mem_oid, current_user.id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found")
