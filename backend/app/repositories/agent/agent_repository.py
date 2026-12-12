"""Repository for user_agents and agent_permissions."""

from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.agent.agent_permission import AgentPermission
from backend.app.models.agent.user_agent import UserAgent


class AgentRepository:
    """Data access for personal agent configs and permission policies."""

    async def get_by_user_id(self, user_id: PydanticObjectId) -> Optional[UserAgent]:
        return await UserAgent.find_one(UserAgent.user_id == user_id)

    async def create_agent(self, agent: UserAgent) -> UserAgent:
        await agent.insert()
        return agent

    async def get_permissions_by_user_id(self, user_id: PydanticObjectId) -> Optional[AgentPermission]:
        return await AgentPermission.find_one(AgentPermission.user_id == user_id)

    async def create_permissions(self, perm: AgentPermission) -> AgentPermission:
        await perm.insert()
        return perm
