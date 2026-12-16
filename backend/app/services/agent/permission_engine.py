"""PermissionEngine: enforces capability and approval policies before tool execution."""

from dataclasses import dataclass
from typing import Literal

from backend.app.models.agent.agent_permission import AgentPermission

PermissionDecision = Literal["allow", "require_approval", "deny"]


@dataclass(frozen=True)
class ToolPolicyRule:
    permission_field: str
    can_require_approval: bool = False


TOOL_POLICY_MAP: dict[str, ToolPolicyRule] = {
    "search_messages": ToolPolicyRule("search_messages"),
    "summarize_conversation": ToolPolicyRule("read_messages"),
    "get_unread_summary": ToolPolicyRule("read_messages"),
    "find_contact": ToolPolicyRule("read_messages"),
    "draft_message": ToolPolicyRule("draft_messages"),
    "send_message": ToolPolicyRule("send_messages", can_require_approval=True),
    "search_attachments": ToolPolicyRule("access_attachments"),
    "read_attachment_text": ToolPolicyRule("access_attachments"),
    "create_reminder": ToolPolicyRule("manage_reminders"),
    "list_tasks": ToolPolicyRule("manage_reminders"),
    "save_memory": ToolPolicyRule("save_memories"),
    "update_user_preferences": ToolPolicyRule("save_memories"),
    "get_symptom_trends": ToolPolicyRule("read_messages"),
    "get_medication_schedule": ToolPolicyRule("read_messages"),
    "explain_medical_reports": ToolPolicyRule("access_attachments"),
    "prepare_doctor_visit_brief": ToolPolicyRule("read_messages"),
    "get_comfort_tips": ToolPolicyRule("read_messages"),
    "log_hydration": ToolPolicyRule("manage_care_logs", can_require_approval=True),
    "update_status": ToolPolicyRule("send_messages", can_require_approval=True),
}


class PermissionEngine:
    """Evaluates whether an agent tool call is allowed, needs user approval, or is denied."""

    def evaluate(self, tool_name: str, perm: AgentPermission) -> PermissionDecision:
        rule = TOOL_POLICY_MAP.get(tool_name)
        if rule is None:
            return "deny"
        allowed = bool(getattr(perm.permissions, rule.permission_field, False))
        if allowed:
            return "allow"
        if rule.can_require_approval:
            return "require_approval"
        return "deny"
