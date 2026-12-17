"""Core messaging operations service: send, history, edit, delete, reply, forward, star, pin, info, expiration."""

import logging
from datetime import timedelta
from typing import Optional

from beanie import PydanticObjectId
from fastapi import HTTPException, status

from backend.app.config import get_settings
from backend.app.models.attachment import Attachment
from backend.app.models.conversation import Conversation
from backend.app.models.message import Message, PollData, PollOption
from backend.app.models.user import User
from backend.app.repositories.attachment_repository import AttachmentRepository
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.message_repository import MessageRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.message import (
    EditMessageRequest,
    ForwardMessageRequest,
    MessageInfoOut,
    MessageOut,
    MessagePageOut,
    PollOptionOut,
    PollOut,
    ReactionSummary,
    ReceiptEntryOut,
    ReplyPreview,
    SendMessageRequest,
)
from backend.app.services.attachment_service import AttachmentService
from backend.app.services.conversation_service import ConversationService
from backend.app.utils import ensure_utc, parse_object_id, utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)
DELETED_TOMBSTONE_TEXT = "This message was deleted"


class MessageService:
    """Implements all message operations and output enrichment."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.msg_repo = MessageRepository()
        self.conv_repo = ConversationRepository()
        self.user_repo = UserRepository()
        self.att_repo = AttachmentRepository()
        self.conv_service = ConversationService()
        self.att_service = AttachmentService()

    async def build_message_outputs(
        self,
        messages: list[Message],
        viewer_id: PydanticObjectId,
        conv: Optional[Conversation] = None,
    ) -> list[MessageOut]:
        """Batch-enrich message documents with sender, reply, attachments, reactions, states, and receipts."""
        if not messages:
            return []

        msg_ids = [m.id for m in messages]
        conv_ids = {m.conversation_id for m in messages}
        convs_by_id: dict[PydanticObjectId, Conversation] = {}
        if conv is not None:
            convs_by_id[conv.id] = conv
        missing_conv_ids = [cid for cid in conv_ids if cid not in convs_by_id]
        if missing_conv_ids:
            for loaded in await self.conv_repo.get_by_ids(missing_conv_ids):
                convs_by_id[loaded.id] = loaded

        # Collect reply targets and attachment IDs
        reply_ids = [m.reply_to_id for m in messages if m.reply_to_id is not None]
        reply_msgs = await self.msg_repo.get_by_ids(reply_ids)
        reply_by_id = {rm.id: rm for rm in reply_msgs}

        att_ids = [aid for m in messages for aid in m.attachment_ids]
        atts = await self.att_repo.get_by_ids(att_ids)
        atts_by_id = {a.id: a for a in atts}

        # Collect all user IDs needed for display names
        user_ids: set[PydanticObjectId] = set()
        for m in messages:
            user_ids.add(m.sender_id)
            if m.forwarded_from_sender_id:
                user_ids.add(m.forwarded_from_sender_id)
        for rm in reply_msgs:
            user_ids.add(rm.sender_id)

        users = await self.user_repo.get_by_ids(user_ids)
        users_by_id = {u.id: u for u in users}

        states_by_msg = await self.msg_repo.get_states_for_messages(msg_ids, viewer_id)
        reactions_by_msg = await self.msg_repo.get_reactions_for_messages(msg_ids)
        receipts_by_msg = await self.msg_repo.get_receipts_for_messages(msg_ids)

        results: list[MessageOut] = []
        for m in messages:
            sender = users_by_id.get(m.sender_id)
            sender_name = sender.display_name if sender else "Unknown"
            sender_username = sender.username if sender else "unknown"

            is_deleted = m.deleted_at is not None
            display_content = DELETED_TOMBSTONE_TEXT if is_deleted else m.content

            reply_preview: Optional[ReplyPreview] = None
            if m.reply_to_id and m.reply_to_id in reply_by_id:
                rm = reply_by_id[m.reply_to_id]
                r_sender = users_by_id.get(rm.sender_id)
                r_deleted = rm.deleted_at is not None
                reply_preview = ReplyPreview(
                    id=str(rm.id),
                    sender_id=str(rm.sender_id),
                    sender_name=r_sender.display_name if r_sender else "Unknown",
                    content=DELETED_TOMBSTONE_TEXT if r_deleted else (rm.content or f"[{rm.message_type}]"),
                    message_type=rm.message_type,
                    deleted=r_deleted,
                )

            fwd_sender_name: Optional[str] = None
            if m.forwarded_from_sender_id:
                fs = users_by_id.get(m.forwarded_from_sender_id)
                fwd_sender_name = fs.display_name if fs else "Unknown"

            msg_atts = []
            if not is_deleted:
                for aid in m.attachment_ids:
                    a = atts_by_id.get(aid)
                    if a is not None:
                        msg_atts.append(self.att_service.to_out(a))

            # Group reactions by emoji
            emoji_buckets: dict[str, list[str]] = {}
            for r in reactions_by_msg.get(m.id, []):
                emoji_buckets.setdefault(r.emoji, []).append(str(r.user_id))
            reaction_summaries = [
                ReactionSummary(
                    emoji=emoji,
                    count=len(uids),
                    user_ids=uids,
                    reacted_by_me=(str(viewer_id) in uids),
                )
                for emoji, uids in emoji_buckets.items()
            ]

            state = states_by_msg.get(m.id)
            is_starred = bool(state and state.is_starred)

            # Aggregate delivery/read status across other conversation members
            c = convs_by_id.get(m.conversation_id)
            other_members = [uid for uid in c.member_ids if uid != m.sender_id] if c else []
            msg_receipts = {r.user_id: r for r in receipts_by_msg.get(m.id, [])}
            status_val: str = "sent"
            if other_members:
                if all(msg_receipts.get(uid) and msg_receipts[uid].read_at is not None for uid in other_members):
                    status_val = "read"
                elif all(msg_receipts.get(uid) and msg_receipts[uid].delivered_at is not None for uid in other_members):
                    status_val = "delivered"

            poll_out: Optional[PollOut] = None
            if m.poll is not None and not is_deleted:
                opt_outs: list[PollOptionOut] = []
                total_votes = 0
                for opt in m.poll.options:
                    vids = [str(v) for v in opt.voter_ids]
                    total_votes += len(vids)
                    opt_outs.append(
                        PollOptionOut(
                            text=opt.text,
                            count=len(vids),
                            voter_ids=vids,
                            voted_by_me=(str(viewer_id) in vids),
                        )
                    )
                poll_out = PollOut(
                    question=m.poll.question,
                    allow_multiple=m.poll.allow_multiple,
                    total_votes=total_votes,
                    options=opt_outs,
                )

            results.append(
                MessageOut(
                    id=str(m.id),
                    conversation_id=str(m.conversation_id),
                    sender_id=str(m.sender_id),
                    sender_name=sender_name,
                    sender_username=sender_username,
                    on_behalf_of_id=str(m.on_behalf_of_id) if m.on_behalf_of_id else None,
                    on_behalf_of_name=m.on_behalf_of_name,
                    content=display_content,
                    message_type=m.message_type,
                    poll=poll_out,
                    reply_to_id=str(m.reply_to_id) if m.reply_to_id else None,
                    reply_preview=reply_preview,
                    forwarded_from_id=str(m.forwarded_from_id) if m.forwarded_from_id else None,
                    forwarded_from_sender_name=fwd_sender_name,
                    attachments=msg_atts,
                    reactions=reaction_summaries,
                    is_starred=is_starred,
                    is_pinned=m.is_pinned and not is_deleted,
                    pinned_by=str(m.pinned_by) if m.pinned_by and not is_deleted else None,
                    pinned_at=ensure_utc(m.pinned_at) if not is_deleted else None,
                    status=status_val,  # type: ignore[arg-type]
                    created_at=ensure_utc(m.created_at) or utc_now(),
                    edited_at=ensure_utc(m.edited_at),
                    deleted_at=ensure_utc(m.deleted_at),
                    expires_at=ensure_utc(m.expires_at),
                )
            )
        return results

    async def list_messages(
        self,
        conversation_id_str: str,
        current_user: User,
        *,
        before: Optional[str] = None,
        after: Optional[str] = None,
        limit: int = 30,
    ) -> MessagePageOut:
        conv_oid = parse_object_id(conversation_id_str, "conversation_id")
        conv = await self.conv_service.require_member(conv_oid, current_user.id)
        hidden_ids = await self.msg_repo.get_hidden_message_ids_for_user(current_user.id)

        before_oid = parse_object_id(before, "before") if before else None
        after_oid = parse_object_id(after, "after") if after else None

        rows = await self.msg_repo.list_paginated(
            conv_oid,
            hidden_ids,
            before_id=before_oid,
            after_id=after_oid,
            limit=limit,
        )

        has_more = False
        if after_oid is None:
            if len(rows) > limit:
                has_more = True
                rows = rows[:limit]
            rows.reverse()  # Oldest -> newest for chat display
        next_cursor = str(rows[0].id) if (has_more and rows) else None

        items = await self.build_message_outputs(rows, current_user.id, conv=conv)
        return MessagePageOut(items=items, next_cursor=next_cursor, has_more=has_more)

    async def list_pinned_messages(self, conversation_id_str: str, current_user: User) -> list[MessageOut]:
        conv_oid = parse_object_id(conversation_id_str, "conversation_id")
        conv = await self.conv_service.require_member(conv_oid, current_user.id)
        hidden_ids = await self.msg_repo.get_hidden_message_ids_for_user(current_user.id)
        pinned = await self.msg_repo.list_pinned(conv_oid, hidden_ids)
        return await self.build_message_outputs(pinned, current_user.id, conv=conv)

    async def list_starred_messages(self, current_user: User) -> list[MessageOut]:
        states = await self.msg_repo.list_starred_states_for_user(current_user.id)
        if not states:
            return []
        msg_ids = [s.message_id for s in states]
        messages = await self.msg_repo.get_by_ids(msg_ids)
        conv_by_id = {
            c.id: c
            for c in await self.conv_repo.get_by_ids([m.conversation_id for m in messages])
        }
        now = utc_now()
        visible: list[Message] = []
        for m in messages:
            if m.deleted_at is not None:
                continue
            exp = ensure_utc(m.expires_at)
            if exp is not None and exp <= now:
                continue
            conv = conv_by_id.get(m.conversation_id)
            if conv is not None and current_user.id in conv.member_ids:
                visible.append(m)
        visible.sort(key=lambda x: ensure_utc(x.created_at) or now, reverse=True)
        return await self.build_message_outputs(visible, current_user.id)

    async def send_message(
        self,
        conversation_id_str: str,
        current_user: User,
        payload: SendMessageRequest,
        *,
        override_reply_to_id: Optional[str] = None,
        override_message_type: Optional[str] = None,
        skip_red_flag_scan: bool = False,
    ) -> MessageOut:
        conv_oid = parse_object_id(conversation_id_str, "conversation_id")
        conv = await self.conv_service.require_member(conv_oid, current_user.id)

        content = payload.content.strip()
        if len(content) > self.settings.max_message_length:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Message exceeds maximum length of {self.settings.max_message_length} characters",
            )
        if not content and not payload.attachment_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message must contain text or at least one attachment",
            )

        reply_to_oid: Optional[PydanticObjectId] = None
        reply_ref = override_reply_to_id or payload.reply_to_id
        if reply_ref:
            reply_to_oid = parse_object_id(reply_ref, "reply_to_id")
            reply_msg = await self.msg_repo.get_by_id(reply_to_oid)
            if reply_msg is None or reply_msg.conversation_id != conv_oid:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Replied-to message not found in this conversation",
                )

        att_oids: list[PydanticObjectId] = []
        atts: list[Attachment] = []
        if payload.attachment_ids:
            seen_att: set[PydanticObjectId] = set()
            for raw_aid in payload.attachment_ids:
                oid = parse_object_id(raw_aid, "attachment_id")
                if oid not in seen_att:
                    seen_att.add(oid)
                    att_oids.append(oid)
            atts = await self.att_repo.get_by_ids(att_oids)
            if len(atts) != len(att_oids):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more attachments not found")
            for a in atts:
                if a.uploaded_by != current_user.id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Cannot attach files uploaded by another user",
                    )
                if a.message_id is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Attachment is already attached to a message",
                    )
                if a.conversation_id is not None and a.conversation_id != conv_oid:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Attachment belongs to a different conversation",
                    )

        msg_type = override_message_type or payload.message_type
        if att_oids and msg_type == "text":
            msg_type = "voice" if any(a.kind == "voice" for a in atts) else "media"

        on_behalf_oid = None
        on_behalf_name = None
        if payload.on_behalf_of_id and payload.on_behalf_of_id != str(current_user.id):
            on_behalf_oid = parse_object_id(payload.on_behalf_of_id, "on_behalf_of_id")
            from backend.app.models.medical.care_circle import CareCircle

            circle = await CareCircle.find_one(CareCircle.patient_id == on_behalf_oid)
            if circle is None or current_user.id not in circle.caregiver_ids or on_behalf_oid not in conv.member_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Proxy posting requires linked caregiver authorization for that patient",
                )
            patient_user = await self.user_repo.get_by_id(on_behalf_oid)
            on_behalf_name = patient_user.display_name if patient_user else "Patient"

        now = utc_now()
        expires_at = (
            now + timedelta(seconds=conv.disappearing_seconds)
            if conv.disappearing_seconds and conv.disappearing_seconds > 0
            else None
        )

        msg = Message(
            conversation_id=conv_oid,
            sender_id=current_user.id,
            on_behalf_of_id=on_behalf_oid,
            on_behalf_of_name=on_behalf_name,
            content=content,
            message_type=msg_type,
            reply_to_id=reply_to_oid,
            attachment_ids=att_oids,
            created_at=now,
            expires_at=expires_at,
        )
        await self.msg_repo.create(msg)
        if att_oids:
            linked_count = await self.att_repo.link_to_message(att_oids, msg.id, conv_oid)
            if linked_count != len(att_oids):
                await self.msg_repo.delete_message_and_related(msg.id)
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Attachment is already attached to a message",
                )

        preview = content if content else ("Voice message" if msg_type == "voice" else "Attachment")
        await self.conv_repo.update_last_message(conv_oid, msg.id, now, preview, current_user.id)

        out = (await self.build_message_outputs([msg], current_user.id, conv=conv))[0]
        member_id_strs = [str(uid) for uid in conv.member_ids]
        await ws_manager.broadcast_to_users(
            member_id_strs,
            WSEventType.MESSAGE_CREATED,
            out.model_dump(mode="json"),
        )
        if (
            not skip_red_flag_scan
            and msg_type != "system"
            and getattr(conv, "room_type", None) in ("clinical", "family")
            and getattr(conv, "care_circle_id", None)
            and content
        ):
            from backend.app.services.medical.triage_service import TriageService

            await TriageService().inspect_chat_red_flags(conv.care_circle_id, current_user, conv_oid, content)
        return out

    async def edit_message(
        self, message_id_str: str, current_user: User, payload: EditMessageRequest
    ) -> MessageOut:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)

        if msg.sender_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own messages")
        if msg.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot edit a deleted message")
        if msg.message_type in ("voice", "poll", "system"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot edit {msg.message_type} messages",
            )

        new_content = payload.content.strip()
        if not new_content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Edited content cannot be empty")
        if len(new_content) > self.settings.max_message_length:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message exceeds maximum length")

        msg.content = new_content
        msg.edited_at = utc_now()
        await msg.save()

        if conv.last_message_id == msg.id:
            await self.conv_repo.update_last_message(conv.id, msg.id, conv.last_message_at or msg.created_at, new_content, msg.sender_id)

        out = (await self.build_message_outputs([msg], current_user.id, conv=conv))[0]
        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            WSEventType.MESSAGE_UPDATED,
            out.model_dump(mode="json"),
        )
        return out

    async def delete_for_me(self, message_id_str: str, current_user: User) -> dict[str, str]:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        await self.conv_service.require_member(msg.conversation_id, current_user.id)

        await self.msg_repo.upsert_message_state(msg.id, current_user.id, is_hidden=True, is_starred=False)
        await ws_manager.send_to_user(
            str(current_user.id),
            WSEventType.MESSAGE_HIDDEN,
            {"message_id": str(msg.id), "conversation_id": str(msg.conversation_id)},
        )
        return {"status": "hidden", "message_id": str(msg.id)}

    async def delete_for_everyone(self, message_id_str: str, current_user: User) -> MessageOut:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)

        if msg.sender_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the sender can delete a message for everyone",
            )
        if msg.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message already deleted")

        now = utc_now()
        created_at = ensure_utc(msg.created_at) or now
        window = timedelta(minutes=self.settings.delete_for_everyone_window_minutes)
        if now - created_at > window:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Delete for everyone is only allowed within {self.settings.delete_for_everyone_window_minutes} minutes",
            )

        # Clean up stored attachments on disk when message is deleted for everyone
        if msg.attachment_ids:
            atts = await self.att_repo.get_by_ids(msg.attachment_ids)
            for att in atts:
                await self.att_service.remove_attachment_record_and_file(att)

        msg.deleted_at = now
        msg.content = DELETED_TOMBSTONE_TEXT
        msg.attachment_ids = []
        msg.is_pinned = False
        msg.pinned_by = None
        msg.pinned_at = None
        await msg.save()

        if conv.last_message_id == msg.id:
            await self.conv_repo.update_last_message(
                conv.id, msg.id, conv.last_message_at or msg.created_at, DELETED_TOMBSTONE_TEXT, msg.sender_id
            )

        out = (await self.build_message_outputs([msg], current_user.id, conv=conv))[0]
        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            WSEventType.MESSAGE_DELETED,
            out.model_dump(mode="json"),
        )
        return out

    async def forward_message(
        self, message_id_str: str, current_user: User, payload: ForwardMessageRequest
    ) -> MessageOut:
        src_oid = parse_object_id(message_id_str, "message_id")
        src_msg = await self.msg_repo.get_by_id(src_oid)
        if src_msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source message not found")
        await self.conv_service.require_member(src_msg.conversation_id, current_user.id)

        if src_msg.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot forward a deleted message")
        if src_msg.expires_at is not None and ensure_utc(src_msg.expires_at) <= utc_now():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source message has expired")
        src_state = (await self.msg_repo.get_states_for_messages([src_msg.id], current_user.id)).get(src_msg.id)
        if src_state and src_state.is_hidden:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source message not found")

        target_oid = parse_object_id(payload.target_conversation_id, "target_conversation_id")
        target_conv = await self.conv_service.require_member(target_oid, current_user.id)

        # Clone attachment references safely by creating new metadata pointing to a copied file.
        new_att_oids: list[PydanticObjectId] = []
        if src_msg.attachment_ids:
            src_atts = await self.att_repo.get_by_ids(src_msg.attachment_ids)
            for src_att in src_atts:
                src_disk = self.att_service.resolve_safe_disk_path(src_att.storage_path)
                if not src_disk.is_file():
                    continue
                import shutil
                import uuid
                from pathlib import Path

                ext = Path(src_att.stored_filename).suffix
                new_stored = f"{uuid.uuid4().hex}{ext}"
                subdir = "voice" if src_att.kind == "voice" else "attachments"
                new_rel = f"{subdir}/{new_stored}"
                dst_disk = self.att_service.resolve_safe_disk_path(new_rel)
                dst_disk.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_disk, dst_disk)
                cloned = Attachment(
                    conversation_id=target_oid,
                    uploaded_by=current_user.id,
                    original_filename=src_att.original_filename,
                    stored_filename=new_stored,
                    mime_type=src_att.mime_type,
                    size=src_att.size,
                    storage_path=new_rel,
                    kind=src_att.kind,
                    duration_seconds=src_att.duration_seconds,
                    waveform_peaks=src_att.waveform_peaks,
                    created_at=utc_now(),
                )
                await self.att_repo.create(cloned)
                new_att_oids.append(cloned.id)

        if not src_msg.content and src_msg.message_type != "poll" and not new_att_oids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source attachment file is unavailable to forward",
            )

        cloned_poll = None
        if src_msg.message_type == "poll" and src_msg.poll is not None:
            cloned_poll = PollData(
                question=src_msg.poll.question,
                allow_multiple=src_msg.poll.allow_multiple,
                options=[PollOption(text=opt.text, voter_ids=[]) for opt in src_msg.poll.options],
            )

        now = utc_now()
        expires_at = (
            now + timedelta(seconds=target_conv.disappearing_seconds)
            if target_conv.disappearing_seconds and target_conv.disappearing_seconds > 0
            else None
        )
        orig_sender_id = src_msg.forwarded_from_sender_id or src_msg.sender_id

        fwd_msg = Message(
            conversation_id=target_oid,
            sender_id=current_user.id,
            content=src_msg.content,
            message_type=src_msg.message_type,
            poll=cloned_poll,
            forwarded_from_id=src_msg.id,
            forwarded_from_sender_id=orig_sender_id,
            attachment_ids=new_att_oids,
            created_at=now,
            expires_at=expires_at,
        )
        await self.msg_repo.create(fwd_msg)
        if new_att_oids:
            await self.att_repo.link_to_message(new_att_oids, fwd_msg.id, target_oid)

        preview = src_msg.content if src_msg.content else f"Forwarded {src_msg.message_type}"
        await self.conv_repo.update_last_message(target_oid, fwd_msg.id, now, preview, current_user.id)

        out = (await self.build_message_outputs([fwd_msg], current_user.id, conv=target_conv))[0]
        await ws_manager.broadcast_to_users(
            [str(uid) for uid in target_conv.member_ids],
            WSEventType.MESSAGE_CREATED,
            out.model_dump(mode="json"),
        )
        return out

    async def toggle_star(
        self, message_id_str: str, current_user: User, starred: Optional[bool] = None
    ) -> dict[str, object]:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        await self.conv_service.require_member(msg.conversation_id, current_user.id)

        existing = (await self.msg_repo.get_states_for_messages([msg.id], current_user.id)).get(msg.id)
        if existing and existing.is_hidden:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")

        new_val = (not (existing.is_starred if existing else False)) if starred is None else starred
        state = await self.msg_repo.upsert_message_state(msg.id, current_user.id, is_starred=new_val)
        return {"message_id": str(msg.id), "is_starred": state.is_starred}

    async def toggle_pin(
        self, message_id_str: str, current_user: User, pinned: Optional[bool] = None
    ) -> MessageOut:
        """Shared conversation pin: any member in private chats, group admins only in group chats."""
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)

        if conv.type == "group" and current_user.id not in conv.admin_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group admins can pin or unpin messages in group chats",
            )
        if msg.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot pin a deleted message")

        new_val = (not msg.is_pinned) if pinned is None else pinned
        msg.is_pinned = new_val
        msg.pinned_by = current_user.id if new_val else None
        msg.pinned_at = utc_now() if new_val else None
        await msg.save()

        out = (await self.build_message_outputs([msg], current_user.id, conv=conv))[0]
        event = WSEventType.MESSAGE_PINNED if new_val else WSEventType.MESSAGE_UNPINNED
        await ws_manager.broadcast_to_users(
            [str(uid) for uid in conv.member_ids],
            event,
            out.model_dump(mode="json"),
        )
        return out

    async def get_message_info(self, message_id_str: str, current_user: User) -> MessageInfoOut:
        msg_oid = parse_object_id(message_id_str, "message_id")
        msg = await self.msg_repo.get_by_id(msg_oid)
        if msg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        conv = await self.conv_service.require_member(msg.conversation_id, current_user.id)

        out = (await self.build_message_outputs([msg], current_user.id, conv=conv))[0]
        receipts_by_msg = await self.msg_repo.get_receipts_for_messages([msg.id])
        receipt_map = {r.user_id: r for r in receipts_by_msg.get(msg.id, [])}

        # Show per-recipient receipts to sender (or any group member for transparency in LAN chat)
        other_ids = [uid for uid in conv.member_ids if uid != msg.sender_id]
        users = await self.user_repo.get_by_ids(other_ids)
        users_by_id = {u.id: u for u in users}

        receipt_entries: list[ReceiptEntryOut] = []
        if msg.sender_id == current_user.id or conv.type == "group":
            for uid in other_ids:
                u = users_by_id.get(uid)
                r = receipt_map.get(uid)
                receipt_entries.append(
                    ReceiptEntryOut(
                        user_id=str(uid),
                        username=u.username if u else "unknown",
                        display_name=u.display_name if u else "Unknown",
                        delivered_at=ensure_utc(r.delivered_at) if r else None,
                        read_at=ensure_utc(r.read_at) if r else None,
                    )
                )

        return MessageInfoOut(message=out, receipts=receipt_entries)

    async def cleanup_expired_messages(self) -> int:
        """Delete expired messages, remove their files, and notify connected clients."""
        expired = await self.msg_repo.find_expired_messages(limit=100)
        if not expired:
            return 0
        count = 0
        for msg in expired:
            try:
                if msg.attachment_ids:
                    atts = await self.att_repo.get_by_ids(msg.attachment_ids)
                    for att in atts:
                        await self.att_service.remove_attachment_record_and_file(att)
                conv = await self.conv_repo.get_by_id(msg.conversation_id)
                await self.msg_repo.delete_message_and_related(msg.id)
                if conv is not None:
                    if conv.last_message_id == msg.id:
                        latest = (
                            await Message.find(
                                {
                                    "conversation_id": conv.id,
                                    "$or": [{"expires_at": None}, {"expires_at": {"$gt": utc_now()}}],
                                }
                            )
                            .sort(-Message.id)
                            .first_or_none()
                        )
                        if latest is not None:
                            preview = (
                                latest.content
                                if latest.content
                                else ("Voice message" if latest.message_type == "voice" else "Attachment")
                            )
                            await Conversation.find_one({"_id": conv.id}).update(
                                {
                                    "$set": {
                                        "last_message_id": latest.id,
                                        "last_message_at": latest.created_at,
                                        "last_message_preview": preview[:160],
                                        "updated_at": latest.created_at,
                                    }
                                }
                            )
                        else:
                            await Conversation.find_one({"_id": conv.id}).update(
                                {
                                    "$set": {
                                        "last_message_id": None,
                                        "last_message_at": None,
                                        "last_message_preview": None,
                                    }
                                }
                            )
                        refreshed = await self.conv_repo.get_by_id(conv.id)
                        if refreshed is not None:
                            await self.conv_service._broadcast_conversation_update(refreshed)
                    await ws_manager.broadcast_to_users(
                        [str(uid) for uid in conv.member_ids],
                        WSEventType.MESSAGE_EXPIRED,
                        {"message_id": str(msg.id), "conversation_id": str(msg.conversation_id)},
                    )
                count += 1
            except Exception as exc:
                logger.warning("Failed expiring message %s: %s", msg.id, exc)
        return count
