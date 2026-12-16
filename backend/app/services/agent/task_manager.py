"""TaskManager: user reminders, follow-ups, and due notification loop."""

import logging
from datetime import datetime, timezone
from typing import Optional

from beanie import PydanticObjectId
from fastapi import HTTPException, status

from backend.app.models.agent.agent_task import AgentTask
from backend.app.models.user import User
from backend.app.repositories.agent.task_repository import TaskRepository
from backend.app.schemas.agent import AgentTaskCreateRequest, AgentTaskOut, AgentTaskUpdateRequest
from backend.app.services.agent.agent_manager import AgentManager
from backend.app.utils import ensure_utc, parse_object_id, utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)


class TaskManager:
    """Creates, updates, lists, and dispatches notifications for agent tasks."""

    def __init__(self) -> None:
        self.repo = TaskRepository()
        self.agent_manager = AgentManager()

    @staticmethod
    def to_out(task: AgentTask) -> AgentTaskOut:
        return AgentTaskOut(
            id=str(task.id),
            task_type=task.task_type,
            description=task.description,
            scheduled_at=ensure_utc(task.scheduled_at),
            status=task.status,
            created_at=ensure_utc(task.created_at) or utc_now(),
            updated_at=ensure_utc(task.updated_at) or utc_now(),
        )

    async def list_tasks(
        self, current_user: User, *, status_filter: Optional[str] = None
    ) -> list[AgentTaskOut]:
        await self.agent_manager.ensure_user_agent(current_user.id)
        rows = await self.repo.list_for_user(current_user.id, status=status_filter)
        return [self.to_out(t) for t in rows]

    async def create_task(
        self,
        current_user: User,
        payload: AgentTaskCreateRequest,
        *,
        source_conversation_id: Optional[PydanticObjectId] = None,
    ) -> AgentTaskOut:
        agent, perm = await self.agent_manager.ensure_user_agent(current_user.id)
        if not perm.permissions.manage_reminders:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Reminder/task management is disabled in your agent permissions",
            )
        cleaned = payload.description.strip()
        if not cleaned:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task description cannot be empty")

        scheduled: Optional[datetime] = payload.scheduled_at
        if scheduled is not None and scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=timezone.utc)

        now = utc_now()
        task = AgentTask(
            user_id=current_user.id,
            agent_id=agent.id,
            task_type=payload.task_type,
            description=cleaned,
            scheduled_at=scheduled,
            status="pending",
            source_conversation_id=source_conversation_id,
            created_at=now,
            updated_at=now,
        )
        await self.repo.create(task)
        return self.to_out(task)

    async def update_task(
        self, current_user: User, task_id_str: str, payload: AgentTaskUpdateRequest
    ) -> AgentTaskOut:
        task_oid = parse_object_id(task_id_str, "task_id")
        task = await self.repo.get_by_id_for_user(task_oid, current_user.id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

        reschedule_or_reopen = False
        if payload.status is not None:
            task.status = payload.status
            if payload.status == "pending":
                reschedule_or_reopen = True
        if payload.description is not None:
            cleaned = payload.description.strip()
            if not cleaned:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Description cannot be empty")
            task.description = cleaned
        if "scheduled_at" in payload.model_fields_set:
            sched = payload.scheduled_at
            if sched is not None and sched.tzinfo is None:
                sched = sched.replace(tzinfo=timezone.utc)
            task.scheduled_at = sched
            reschedule_or_reopen = True
        if reschedule_or_reopen:
            task.notified_at = None
        task.updated_at = utc_now()
        await task.save()
        return self.to_out(task)

    async def process_due_reminders(self) -> int:
        """Mark due pending tasks and push WebSocket notifications to their owners."""
        now = utc_now()
        due_tasks = await self.repo.find_due_pending_tasks(now, limit=50)
        count = 0
        for task in due_tasks:
            try:
                task.status = "due"
                task.notified_at = now
                task.updated_at = now
                await task.save()
                await ws_manager.send_to_user(
                    str(task.user_id),
                    WSEventType.AGENT_REMINDER_DUE,
                    self.to_out(task).model_dump(mode="json"),
                )
                count += 1
            except Exception as exc:
                logger.warning("Failed dispatching due reminder %s: %s", task.id, exc)
        return count
