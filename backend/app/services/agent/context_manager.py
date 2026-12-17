"""ContextManager: retrieves strictly authorized conversations, messages, contacts, and file text."""

from typing import Optional

from beanie import PydanticObjectId

from backend.app.models.user import User
from backend.app.repositories.attachment_repository import AttachmentRepository
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.message_repository import MessageRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.services.attachment_service import AttachmentService
from backend.app.services.conversation_service import ConversationService
from backend.app.services.message_service import MessageService
from backend.app.services.search_service import SearchService
from backend.app.utils import ensure_utc, parse_object_id


class ContextManager:
    """Authorized bridge between Personal AI Agent and Messenger services."""

    def __init__(self) -> None:
        self.conv_service = ConversationService()
        self.msg_service = MessageService()
        self.search_service = SearchService()
        self.user_repo = UserRepository()
        self.conv_repo = ConversationRepository()
        self.msg_repo = MessageRepository()
        self.att_repo = AttachmentRepository()
        self.att_service = AttachmentService()

    async def find_accessible_contacts(self, current_user: User, query: str) -> list[dict]:
        """Find registered active contacts matching query."""
        users = await self.user_repo.list_users(query=query, limit=10)
        return [
            {
                "id": str(u.id),
                "username": u.username,
                "display_name": u.display_name,
            }
            for u in users
            if u.id != current_user.id
        ]

    async def resolve_conversation_for_user(
        self,
        current_user: User,
        conversation_id_or_contact: Optional[str],
        *,
        fallback_conversation_id: Optional[str] = None,
    ) -> Optional[str]:
        """Resolve a conversation ID, user ID, contact name, or active UI fallback to an authorized conversation_id."""
        ref = (conversation_id_or_contact or "").strip()
        if not ref or ref.lower() in ("current", "this", "active", "<conversation_id>", "conversation_id", "?"):
            ref = (fallback_conversation_id or "").strip()
        if not ref:
            return None

        # Try direct ObjectId as conversation_id first, then as target user_id for a private chat
        try:
            oid = parse_object_id(ref, "conversation_id")
            conv = await self.conv_repo.get_by_id(oid)
            if conv is not None and current_user.id in conv.member_ids:
                return str(conv.id)
            if oid != current_user.id:
                pair_sorted = sorted([str(current_user.id), str(oid)])
                priv = await self.conv_repo.get_private_by_pair_key(f"{pair_sorted[0]}:{pair_sorted[1]}")
                if priv is not None:
                    return str(priv.id)
        except Exception:
            pass

        # Otherwise match by conversation title or member username/display_name
        convs = await self.conv_service.list_conversations(current_user)
        ref_lower = ref.lower()
        for c in convs:
            if c.name and ref_lower in c.name.lower():
                return c.id
            for m in c.members:
                if m.user.id != current_user.id and (
                    ref_lower in m.user.username.lower() or ref_lower in m.user.display_name.lower()
                ):
                    return c.id

        # Final fallback to active UI conversation if provided and authorized
        if fallback_conversation_id and fallback_conversation_id != ref:
            return await self.resolve_conversation_for_user(current_user, fallback_conversation_id)
        return None

    async def get_authorized_conversation_messages(
        self, current_user: User, conversation_id_str: str, limit: int = 25
    ) -> list[dict]:
        """Return recent non-deleted, non-hidden messages from an authorized conversation."""
        page = await self.msg_service.list_messages(conversation_id_str, current_user, limit=min(limit, 50))
        return [
            {
                "id": m.id,
                "sender_id": m.sender_id,
                "sender_name": m.sender_name,
                "content": m.content,
                "message_type": m.message_type,
                "created_at": m.created_at.isoformat(),
            }
            for m in page.items
            if m.deleted_at is None
        ]

    async def get_unread_overview(self, current_user: User) -> list[dict]:
        """Summarize unread counts and recent unread messages across authorized conversations."""
        convs = await self.conv_service.list_conversations(current_user)
        hidden_ids = await self.msg_repo.get_hidden_message_ids_for_user(current_user.id)
        unread_convs = [c for c in convs if c.unread_count > 0]
        conv_docs_by_id = {
            doc.id: doc
            for doc in await self.conv_repo.get_by_ids([parse_object_id(c.id) for c in unread_convs])
        }
        overview: list[dict] = []

        for c in unread_convs:
            conv_oid = parse_object_id(c.id)
            conv_doc = conv_docs_by_id.get(conv_oid)
            if conv_doc is None:
                continue
            state = conv_doc.member_states.get(str(current_user.id))
            since = ensure_utc(state.last_read_at) if state else None
            page = await self.msg_service.list_messages(c.id, current_user, limit=15)
            unread_msgs = [
                {
                    "sender_name": m.sender_name,
                    "content": m.content or f"[{m.message_type}]",
                    "created_at": m.created_at.isoformat(),
                }
                for m in page.items
                if m.sender_id != current_user.id
                and m.deleted_at is None
                and (since is None or m.created_at > since)
                and parse_object_id(m.id) not in hidden_ids
            ]
            title = c.name or next(
                (m.user.display_name for m in c.members if m.user.id != current_user.id),
                "Conversation",
            )
            overview.append(
                {
                    "conversation_id": c.id,
                    "title": title,
                    "unread_count": c.unread_count,
                    "messages": unread_msgs[-10:],
                }
            )
        return overview

    async def search_authorized_messages(
        self,
        current_user: User,
        query: str,
        *,
        conversation_id_str: Optional[str] = None,
        sender_name_or_id: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        sender_id_str: Optional[str] = None
        if sender_name_or_id:
            try:
                parse_object_id(sender_name_or_id, "sender_id")
                sender_id_str = sender_name_or_id
            except Exception:
                matches = await self.user_repo.list_users(query=sender_name_or_id, limit=1)
                if matches:
                    sender_id_str = str(matches[0].id)

        res = await self.search_service.search_messages(
            current_user,
            q=query,
            conversation_id_str=conversation_id_str,
            sender_id_str=sender_id_str,
            page=1,
            limit=min(limit, 20),
        )
        return [
            {
                "id": m.id,
                "conversation_id": m.conversation_id,
                "sender_name": m.sender_name,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
            }
            for m in res.items
        ]

    async def search_authorized_attachments(self, current_user: User, query: str = "", limit: int = 15) -> list[dict]:
        """List attachments shared inside conversations where current_user is a member."""
        convs = await self.conv_service.list_conversations(current_user)
        conv_oids = [parse_object_id(c.id) for c in convs]
        if not conv_oids:
            return []

        from backend.app.models.attachment import Attachment

        mongo_q: dict = {"conversation_id": {"$in": conv_oids}, "message_id": {"$ne": None}}
        if query.strip():
            import re

            mongo_q["original_filename"] = {"$regex": re.escape(query.strip()), "$options": "i"}

        atts = await Attachment.find(mongo_q).sort(-Attachment.created_at).limit(limit).to_list()
        return [
            {
                "id": str(a.id),
                "filename": a.original_filename,
                "mime_type": a.mime_type,
                "size": a.size,
                "conversation_id": str(a.conversation_id) if a.conversation_id else None,
                "created_at": a.created_at.isoformat(),
            }
            for a in atts
        ]

    async def read_authorized_text_attachment(self, current_user: User, attachment_id_str: str) -> dict:
        """Read bounded UTF-8 text from an authorized text/code/markdown/json/csv attachment."""
        att, disk_path = await self.att_service.authorize_and_get(attachment_id_str, current_user)
        text_mimes = {"text/plain", "text/csv", "text/markdown", "application/json"}
        if att.mime_type not in text_mimes:
            return {
                "attachment_id": str(att.id),
                "filename": att.original_filename,
                "mime_type": att.mime_type,
                "excerpt": f"Binary file ({att.mime_type}, {att.size} bytes). Direct text extraction only supports plain text/markdown/csv/json files.",
            }
        raw = disk_path.read_bytes()[:12000]
        return {
            "attachment_id": str(att.id),
            "filename": att.original_filename,
            "mime_type": att.mime_type,
            "excerpt": raw.decode("utf-8", errors="replace"),
        }
