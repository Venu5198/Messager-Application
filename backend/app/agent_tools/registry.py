"""ToolRegistry: validates, authorizes, audits, and executes controlled AI tools."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Callable, Coroutine, Optional, Type

from beanie import PydanticObjectId
from fastapi import HTTPException, status
from pydantic import BaseModel, ValidationError

from backend.app.agent_tools.medical_tools import (
    CircleToolArgs,
    ComfortTipsArgs,
    LogHydrationArgs,
    SymptomTrendsArgs,
    UpdateStatusArgs,
    tool_explain_medical_reports,
    tool_get_comfort_tips,
    tool_get_medication_schedule,
    tool_get_symptom_trends,
    tool_log_hydration,
    tool_prepare_doctor_visit_brief,
    tool_update_status,
)
from backend.app.agent_tools.tools import (
    CreateReminderArgs,
    DraftMessageArgs,
    EmptyArgs,
    FindContactArgs,
    ListTasksArgs,
    ReadAttachmentArgs,
    SaveMemoryArgs,
    SearchAttachmentsArgs,
    SearchMessagesArgs,
    SendMessageArgs,
    SummarizeConversationArgs,
    tool_create_reminder,
    tool_draft_message,
    tool_find_contact,
    tool_get_unread_summary,
    tool_list_tasks,
    tool_read_attachment_text,
    tool_save_memory,
    tool_search_attachments,
    tool_search_messages,
    tool_send_message,
    tool_summarize_conversation,
)
from backend.app.models.agent.agent_execution import AgentExecution
from backend.app.models.agent.agent_permission import AgentPermission
from backend.app.models.agent.user_agent import UserAgent
from backend.app.models.user import User
from backend.app.repositories.agent.session_repository import SessionRepository
from backend.app.schemas.agent import AgentExecutionOut
from backend.app.services.agent.permission_engine import PermissionEngine
from backend.app.utils import ensure_utc, parse_object_id, utc_now

logger = logging.getLogger(__name__)
TOOL_TIMEOUT_SECONDS = 15.0


@dataclass(frozen=True)
class RegisteredTool:
    name: str
    description: str
    args_model: Type[BaseModel]
    handler: Callable[[User, Any], Coroutine[Any, Any, tuple[dict[str, Any], str]]]


class ToolRegistry:
    """Central registry enforcing validation, permissions, timeouts, and audit logging."""

    def __init__(self) -> None:
        self.permission_engine = PermissionEngine()
        self.session_repo = SessionRepository()
        self._tools: dict[str, RegisteredTool] = {
            t.name: t
            for t in (
                RegisteredTool(
                    name="search_messages",
                    description="Search the authenticated user's authorized messages by keyword, optional conversation/contact reference, or sender.",
                    args_model=SearchMessagesArgs,
                    handler=tool_search_messages,
                ),
                RegisteredTool(
                    name="summarize_conversation",
                    description="Fetch recent authorized messages in a conversation (by conversation ID or contact/group name) so you can summarize them.",
                    args_model=SummarizeConversationArgs,
                    handler=tool_summarize_conversation,
                ),
                RegisteredTool(
                    name="get_unread_summary",
                    description="Retrieve all conversations that currently have unread messages for the user along with those unread messages.",
                    args_model=EmptyArgs,
                    handler=tool_get_unread_summary,
                ),
                RegisteredTool(
                    name="find_contact",
                    description="Find registered users/contacts in the LAN Messenger directory.",
                    args_model=FindContactArgs,
                    handler=tool_find_contact,
                ),
                RegisteredTool(
                    name="draft_message",
                    description="Prepare a reply draft for a conversation without sending it.",
                    args_model=DraftMessageArgs,
                    handler=tool_draft_message,
                ),
                RegisteredTool(
                    name="send_message",
                    description="Send a text message to an authorized conversation. Requires user approval unless auto-send permission is enabled.",
                    args_model=SendMessageArgs,
                    handler=tool_send_message,
                ),
                RegisteredTool(
                    name="search_attachments",
                    description="Search files and attachments shared inside the user's authorized conversations.",
                    args_model=SearchAttachmentsArgs,
                    handler=tool_search_attachments,
                ),
                RegisteredTool(
                    name="read_attachment_text",
                    description="Read text excerpt from an authorized text, markdown, CSV, or JSON attachment by attachment_id.",
                    args_model=ReadAttachmentArgs,
                    handler=tool_read_attachment_text,
                ),
                RegisteredTool(
                    name="create_reminder",
                    description="Create a reminder, todo, or follow-up task for the user. Pass scheduled_at_iso in ISO-8601 UTC when a date/time is given.",
                    args_model=CreateReminderArgs,
                    handler=tool_create_reminder,
                ),
                RegisteredTool(
                    name="list_tasks",
                    description="List the user's reminders and tasks, optionally filtered by status (pending, due, completed, cancelled).",
                    args_model=ListTasksArgs,
                    handler=tool_list_tasks,
                ),
                RegisteredTool(
                    name="save_memory",
                    description="Save a user-stated preference, fact, or note to long-term memory when appropriate.",
                    args_model=SaveMemoryArgs,
                    handler=tool_save_memory,
                ),
                RegisteredTool(
                    name="get_symptom_trends",
                    description="Retrieve the authorized patient's recent oncology symptom check-ins, vitals, and open triage alerts.",
                    args_model=SymptomTrendsArgs,
                    handler=tool_get_symptom_trends,
                ),
                RegisteredTool(
                    name="get_medication_schedule",
                    description="Retrieve active treatment cycles, today's prescribed medications, and taken/missed status.",
                    args_model=CircleToolArgs,
                    handler=tool_get_medication_schedule,
                ),
                RegisteredTool(
                    name="explain_medical_reports",
                    description="Retrieve recent lab/pathology reports, parsed biomarkers (WBC, ANC, Hb, Platelets), and suggested doctor questions.",
                    args_model=CircleToolArgs,
                    handler=tool_explain_medical_reports,
                ),
                RegisteredTool(
                    name="prepare_doctor_visit_brief",
                    description="Compile a concise pre-visit summary combining treatment cycles, symptoms, medication adherence, and recent lab reports.",
                    args_model=CircleToolArgs,
                    handler=tool_prepare_doctor_visit_brief,
                ),
                RegisteredTool(
                    name="get_comfort_tips",
                    description="Retrieve verified non-medical comfort tips (e.g. radiation_throat, nausea, neuropathy, fatigue, dehydration, mouth_sores, pain).",
                    args_model=ComfortTipsArgs,
                    handler=tool_get_comfort_tips,
                ),
                RegisteredTool(
                    name="log_hydration",
                    description="Log patient fluid intake (water_ml) into Today & Activity. Always requires user/caregiver approval.",
                    args_model=LogHydrationArgs,
                    handler=tool_log_hydration,
                ),
                RegisteredTool(
                    name="update_status",
                    description="Update the Care Circle Status Broadcast banner (e.g. resting status). Always requires user/caregiver approval.",
                    args_model=UpdateStatusArgs,
                    handler=tool_update_status,
                ),
            )
        }

    def llm_tool_definitions(self) -> list[dict[str, Any]]:
        """Export OpenAI/Grok/Ollama compatible JSON tool schemas."""
        defs: list[dict[str, Any]] = []
        for tool in self._tools.values():
            schema = tool.args_model.model_json_schema()
            schema.pop("title", None)
            defs.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": schema,
                    },
                }
            )
        return defs

    @staticmethod
    def to_execution_out(ex: AgentExecution) -> AgentExecutionOut:
        return AgentExecutionOut(
            id=str(ex.id),
            tool_name=ex.tool_name,
            tool_args=ex.tool_args,
            status=ex.status,
            approval_required=ex.approval_required,
            result_summary=ex.result_summary,
            error_message=ex.error_message,
            created_at=ensure_utc(ex.created_at) or utc_now(),
            completed_at=ensure_utc(ex.completed_at),
        )

    async def execute_tool(
        self,
        *,
        user: User,
        agent: UserAgent,
        perm: AgentPermission,
        session_id: Optional[PydanticObjectId],
        tool_name: str,
        raw_args: dict[str, Any],
        fallback_conversation_id: Optional[str] = None,
    ) -> tuple[dict[str, Any], AgentExecution]:
        """Validate, authorize, execute (or queue for approval), and audit a tool call."""
        tool = self._tools.get(tool_name)
        now = utc_now()
        if tool is None:
            ex = AgentExecution(
                user_id=user.id,
                agent_id=agent.id,
                session_id=session_id,
                tool_name=tool_name,
                tool_args={},
                status="failed",
                approval_required=False,
                error_message="Unknown tool",
                created_at=now,
                completed_at=now,
            )
            await self.session_repo.create_execution(ex)
            return {"error": f"Unknown tool: {tool_name}"}, ex

        try:
            validated = tool.args_model.model_validate(raw_args)
        except ValidationError as exc:
            ex = AgentExecution(
                user_id=user.id,
                agent_id=agent.id,
                session_id=session_id,
                tool_name=tool_name,
                tool_args={},
                status="failed",
                approval_required=False,
                error_message="Invalid tool arguments",
                created_at=now,
                completed_at=now,
            )
            await self.session_repo.create_execution(ex)
            return {"error": "Invalid tool arguments", "details": exc.errors()}, ex

        safe_args = validated.model_dump(mode="json")
        if hasattr(validated, "conversation_ref") and fallback_conversation_id:
            ref_val = (getattr(validated, "conversation_ref") or "").strip()
            if not ref_val or ref_val.lower() in ("current", "this", "active", "<conversation_id>", "conversation_id", "?"):
                setattr(validated, "conversation_ref", fallback_conversation_id)
                safe_args["conversation_ref"] = fallback_conversation_id
            elif tool_name in ("draft_message", "send_message", "summarize_conversation"):
                # Resolve user IDs or contact names immediately so approval records store the real conversation_id
                from backend.app.services.agent.context_manager import ContextManager

                resolved_cid = await ContextManager().resolve_conversation_for_user(
                    user, ref_val, fallback_conversation_id=fallback_conversation_id
                )
                if resolved_cid:
                    setattr(validated, "conversation_ref", resolved_cid)
                    safe_args["conversation_ref"] = resolved_cid

        decision = self.permission_engine.evaluate(tool_name, perm)

        if decision == "deny":
            ex = AgentExecution(
                user_id=user.id,
                agent_id=agent.id,
                session_id=session_id,
                tool_name=tool_name,
                tool_args=safe_args if tool_name != "send_message" else {"conversation_ref": safe_args.get("conversation_ref")},
                status="failed",
                approval_required=False,
                error_message=f"Permission denied for {tool_name}",
                created_at=now,
                completed_at=now,
            )
            await self.session_repo.create_execution(ex)
            return {"error": f"Permission denied by your agent policy for '{tool_name}'."}, ex

        if decision == "require_approval":
            ex = AgentExecution(
                user_id=user.id,
                agent_id=agent.id,
                session_id=session_id,
                tool_name=tool_name,
                tool_args=safe_args,
                status="pending_approval",
                approval_required=True,
                result_summary="Waiting for user approval before executing",
                created_at=now,
            )
            await self.session_repo.create_execution(ex)
            return {
                "status": "pending_approval",
                "execution_id": str(ex.id),
                "message": "Action queued for explicit user approval before sending.",
            }, ex

        # Execute allowed tool with timeout
        try:
            result_data, summary = await asyncio.wait_for(tool.handler(user, validated), timeout=TOOL_TIMEOUT_SECONDS)
            done_at = utc_now()
            has_error = isinstance(result_data, dict) and bool(result_data.get("error"))
            ex = AgentExecution(
                user_id=user.id,
                agent_id=agent.id,
                session_id=session_id,
                tool_name=tool_name,
                tool_args=safe_args,
                status="failed" if has_error else "completed",
                approval_required=False,
                result_summary=None if has_error else summary[:900],
                error_message=str(result_data["error"])[:450] if has_error else None,
                created_at=now,
                completed_at=done_at,
            )
            await self.session_repo.create_execution(ex)
            return result_data, ex
        except Exception as exc:
            logger.warning("Agent tool %s failed for user %s: %s", tool_name, user.id, exc)
            done_at = utc_now()
            ex = AgentExecution(
                user_id=user.id,
                agent_id=agent.id,
                session_id=session_id,
                tool_name=tool_name,
                tool_args=safe_args,
                status="failed",
                approval_required=False,
                error_message=str(exc)[:450],
                created_at=now,
                completed_at=done_at,
            )
            await self.session_repo.create_execution(ex)
            return {"error": f"Tool execution failed: {exc}"}, ex

    async def approve_execution(self, user: User, execution_id_str: str, *, approve: bool = True) -> AgentExecutionOut:
        ex_oid = parse_object_id(execution_id_str, "execution_id")
        ex = await self.session_repo.get_execution_for_user(ex_oid, user.id)
        if ex is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution record not found")
        if ex.status != "pending_approval":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Execution is already in '{ex.status}' state",
            )

        if not approve:
            ex.status = "rejected"
            ex.result_summary = "Rejected by user"
            ex.completed_at = utc_now()
            await ex.save()
            return self.to_execution_out(ex)

        tool = self._tools.get(ex.tool_name)
        if tool is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported tool")

        validated = tool.args_model.model_validate(ex.tool_args)
        try:
            result_data, summary = await asyncio.wait_for(tool.handler(user, validated), timeout=TOOL_TIMEOUT_SECONDS)
            if isinstance(result_data, dict) and result_data.get("error"):
                ex.status = "failed"
                ex.error_message = str(result_data["error"])[:450]
                ex.completed_at = utc_now()
                await ex.save()
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(result_data["error"]))
            ex.status = "completed"
            ex.result_summary = summary[:900]
            ex.completed_at = utc_now()
            await ex.save()
            return self.to_execution_out(ex)
        except HTTPException:
            raise
        except Exception as exc:
            ex.status = "failed"
            ex.error_message = str(exc)[:450]
            ex.completed_at = utc_now()
            await ex.save()
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
