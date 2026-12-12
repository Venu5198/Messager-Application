"""Repository for agent sessions and tool execution audit records."""

from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.agent.agent_execution import AgentExecution
from backend.app.models.agent.agent_session import AgentSession


class SessionRepository:
    """Data access for AI sessions and tool executions."""

    async def get_session_for_user(
        self, session_id: PydanticObjectId, user_id: PydanticObjectId
    ) -> Optional[AgentSession]:
        return await AgentSession.find_one({"_id": session_id, "user_id": user_id})

    async def list_sessions_for_user(self, user_id: PydanticObjectId, limit: int = 20) -> list[AgentSession]:
        return (
            await AgentSession.find({"user_id": user_id})
            .sort(-AgentSession.updated_at)
            .limit(limit)
            .to_list()
        )

    async def create_session(self, session: AgentSession) -> AgentSession:
        await session.insert()
        return session

    async def create_execution(self, execution: AgentExecution) -> AgentExecution:
        await execution.insert()
        return execution

    async def get_execution_for_user(
        self, execution_id: PydanticObjectId, user_id: PydanticObjectId
    ) -> Optional[AgentExecution]:
        return await AgentExecution.find_one({"_id": execution_id, "user_id": user_id})

    async def list_executions_for_user(
        self, user_id: PydanticObjectId, limit: int = 40
    ) -> list[AgentExecution]:
        return (
            await AgentExecution.find({"user_id": user_id})
            .sort(-AgentExecution.created_at)
            .limit(limit)
            .to_list()
        )
