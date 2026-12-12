"""Repository for user reminders and tasks."""

from datetime import datetime
from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.agent.agent_task import AgentTask


class TaskRepository:
    """Data access for reminders and follow-up tasks."""

    async def list_for_user(
        self, user_id: PydanticObjectId, *, status: Optional[str] = None, limit: int = 50
    ) -> list[AgentTask]:
        query: dict = {"user_id": user_id}
        if status:
            query["status"] = status
        return await AgentTask.find(query).sort(+AgentTask.scheduled_at, -AgentTask.created_at).limit(limit).to_list()

    async def get_by_id_for_user(self, task_id: PydanticObjectId, user_id: PydanticObjectId) -> Optional[AgentTask]:
        return await AgentTask.find_one({"_id": task_id, "user_id": user_id})

    async def create(self, task: AgentTask) -> AgentTask:
        await task.insert()
        return task

    async def find_due_pending_tasks(self, now: datetime, limit: int = 50) -> list[AgentTask]:
        return (
            await AgentTask.find(
                {
                    "status": "pending",
                    "scheduled_at": {"$ne": None, "$lte": now},
                    "notified_at": None,
                }
            )
            .limit(limit)
            .to_list()
        )
