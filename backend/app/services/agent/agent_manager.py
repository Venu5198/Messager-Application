"""AgentManager: creates and manages each user's isolated Personal AI Agent profile."""

from beanie import PydanticObjectId
from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError

from backend.app.config import get_settings
from backend.app.models.agent.agent_permission import AgentPermission, PermissionPolicy
from backend.app.models.agent.user_agent import AgentSettings, UserAgent
from backend.app.models.user import User
from backend.app.repositories.agent.agent_repository import AgentRepository
from backend.app.schemas.agent import (
    AgentPermissionsOut,
    AgentProfileOut,
    AgentSettingsOut,
    UpdateAgentPermissionsRequest,
    UpdateAgentSettingsRequest,
)
from backend.app.utils import ensure_utc, utc_now


class AgentManager:
    """Manages per-user personal agent lifecycle, settings, and default permissions."""

    def __init__(self) -> None:
        self.repo = AgentRepository()
        self.settings = get_settings()

    async def ensure_user_agent(self, user_id: PydanticObjectId) -> tuple[UserAgent, AgentPermission]:
        """Idempotently provision one UserAgent and AgentPermission for a user."""
        agent = await self.repo.get_by_user_id(user_id)
        if agent is None:
            now = utc_now()
            default_model = (
                self.settings.grok_model
                if self.settings.ai_provider == "grok"
                else self.settings.ollama_model
            )
            agent = UserAgent(
                user_id=user_id,
                name="My Assistant",
                status="active",
                settings=AgentSettings(model=default_model),
                created_at=now,
                updated_at=now,
            )
            try:
                await self.repo.create_agent(agent)
            except DuplicateKeyError:
                agent = await self.repo.get_by_user_id(user_id)
                assert agent is not None

        perm = await self.repo.get_permissions_by_user_id(user_id)
        if perm is None:
            perm = AgentPermission(
                user_id=user_id,
                agent_id=agent.id,
                permissions=PermissionPolicy(),
                updated_at=utc_now(),
            )
            try:
                await self.repo.create_permissions(perm)
            except DuplicateKeyError:
                perm = await self.repo.get_permissions_by_user_id(user_id)
                assert perm is not None

        return agent, perm

    def to_profile_out(self, agent: UserAgent) -> AgentProfileOut:
        llm_configured = (
            (self.settings.ai_provider in ("grok", "groq") and bool(self.settings.grok_api_key.strip()))
            or self.settings.ai_provider == "ollama"
        )
        effective_model = agent.settings.model
        if (
            self.settings.ai_provider in ("grok", "groq")
            and (self.settings.grok_api_key.strip().startswith("gsk_") or "groq.com" in self.settings.grok_base_url)
            and effective_model.startswith("grok-")
        ):
            effective_model = self.settings.grok_model

        return AgentProfileOut(
            id=str(agent.id),
            user_id=str(agent.user_id),
            name=agent.name,
            status=agent.status,
            settings=AgentSettingsOut(
                model=effective_model,
                language=agent.settings.language,
                personality=agent.settings.personality,
                timezone=agent.settings.timezone,
                memory_enabled=agent.settings.memory_enabled,
                auto_summarize=agent.settings.auto_summarize,
            ),
            provider=self.settings.ai_provider,
            llm_configured=llm_configured,
            created_at=ensure_utc(agent.created_at) or utc_now(),
            updated_at=ensure_utc(agent.updated_at) or utc_now(),
        )

    @staticmethod
    def to_permissions_out(perm: AgentPermission) -> AgentPermissionsOut:
        p = perm.permissions
        return AgentPermissionsOut(
            read_messages=p.read_messages,
            search_messages=p.search_messages,
            draft_messages=p.draft_messages,
            send_messages=p.send_messages,
            manage_reminders=p.manage_reminders,
            access_attachments=p.access_attachments,
            save_memories=p.save_memories,
            updated_at=ensure_utc(perm.updated_at) or utc_now(),
        )

    async def get_profile(self, current_user: User) -> AgentProfileOut:
        agent, _ = await self.ensure_user_agent(current_user.id)
        return self.to_profile_out(agent)

    async def update_settings(self, current_user: User, payload: UpdateAgentSettingsRequest) -> AgentProfileOut:
        agent, _ = await self.ensure_user_agent(current_user.id)
        if payload.name is not None:
            cleaned = payload.name.strip()
            if not cleaned:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Agent name cannot be empty")
            agent.name = cleaned
        if payload.status is not None:
            agent.status = payload.status
        if payload.model is not None:
            agent.settings.model = payload.model.strip()
        if payload.language is not None:
            agent.settings.language = payload.language.strip()
        if payload.personality is not None:
            agent.settings.personality = payload.personality.strip()
        if payload.timezone is not None:
            agent.settings.timezone = payload.timezone.strip()
        if payload.memory_enabled is not None:
            agent.settings.memory_enabled = payload.memory_enabled
        if payload.auto_summarize is not None:
            agent.settings.auto_summarize = payload.auto_summarize
        agent.updated_at = utc_now()
        await agent.save()
        return self.to_profile_out(agent)

    async def get_permissions(self, current_user: User) -> AgentPermissionsOut:
        _, perm = await self.ensure_user_agent(current_user.id)
        return self.to_permissions_out(perm)

    async def update_permissions(
        self, current_user: User, payload: UpdateAgentPermissionsRequest
    ) -> AgentPermissionsOut:
        _, perm = await self.ensure_user_agent(current_user.id)
        for field in (
            "read_messages",
            "search_messages",
            "draft_messages",
            "send_messages",
            "manage_reminders",
            "access_attachments",
            "save_memories",
        ):
            val = getattr(payload, field)
            if val is not None:
                setattr(perm.permissions, field, val)
        perm.updated_at = utc_now()
        await perm.save()
        return self.to_permissions_out(perm)
