"""CareCircle management, role-based consent checks, and care-team chat syncing."""

from typing import Literal, Optional

from beanie import PydanticObjectId
from beanie.operators import Or
from fastapi import HTTPException, status

from backend.app.models.conversation import Conversation
from backend.app.models.medical.care_circle import CareCircle, ConsentSettings
from backend.app.models.user import User
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.medical import (
    CareCircleCreateRequest,
    CareCircleMemberRequest,
    CareCircleOut,
    CareCircleUpdateRequest,
    ConsentSettingsSchema,
    ConsentUpdateRequest,
)
from backend.app.services.auth_service import AuthService
from backend.app.services.medical.audit_service import AuditService
from backend.app.utils import ensure_utc, parse_object_id, utc_now


class CareCircleService:
    """Manages patient CareCircles, consent rules, and linked group chats."""

    def __init__(self) -> None:
        self.user_repo = UserRepository()
        self.conv_repo = ConversationRepository()
        self.auth_service = AuthService()
        self.audit = AuditService()

    async def _sync_circle_conversation(self, circle: CareCircle, patient: User) -> Optional[PydanticObjectId]:
        members: list[PydanticObjectId] = [circle.patient_id]
        for uid in [*circle.caregiver_ids, *circle.clinician_ids]:
            if uid not in members:
                members.append(uid)

        now = utc_now()
        if circle.primary_conversation_id is not None:
            conv = await self.conv_repo.get_by_id(circle.primary_conversation_id)
            if conv is not None:
                conv.member_ids = members
                conv.admin_ids = [circle.patient_id, *circle.clinician_ids]
                conv.updated_at = now
                await conv.save()
                return conv.id

        conv = Conversation(
            type="group",
            name=f"{patient.display_name}'s Care Circle",
            member_ids=members,
            admin_ids=[circle.patient_id, *circle.clinician_ids],
            created_by=circle.patient_id,
            created_at=now,
            updated_at=now,
        )
        await self.conv_repo.create(conv)
        circle.primary_conversation_id = conv.id
        await circle.save()
        return conv.id

    async def ensure_patient_circle(self, patient: User) -> CareCircle:
        """Get or create a CareCircle for a patient user."""
        existing = await CareCircle.find_one(CareCircle.patient_id == patient.id)
        if existing is not None:
            if existing.primary_conversation_id is None:
                await self._sync_circle_conversation(existing, patient)
            return existing
        now = utc_now()
        circle = CareCircle(
            patient_id=patient.id,
            consent_settings=ConsentSettings(),
            created_at=now,
            updated_at=now,
        )
        await circle.insert()
        await self._sync_circle_conversation(circle, patient)
        return circle

    async def create_or_update_circle(
        self, current_user: User, payload: CareCircleCreateRequest
    ) -> CareCircleOut:
        target_patient = current_user
        if payload.patient_id and payload.patient_id != str(current_user.id):
            if current_user.role not in ("clinician", "caregiver"):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not permitted to create circle for another patient")
            pid = parse_object_id(payload.patient_id, "patient_id")
            found = await self.user_repo.get_by_id(pid)
            if found is None or not found.is_active:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient user not found")
            target_patient = found

        circle = await self.ensure_patient_circle(target_patient)
        if current_user.role == "clinician" and current_user.id not in circle.clinician_ids:
            circle.clinician_ids.append(current_user.id)
        elif current_user.role == "caregiver" and current_user.id not in circle.caregiver_ids and target_patient.id != current_user.id:
            circle.caregiver_ids.append(current_user.id)

        if payload.cancer_type is not None:
            circle.cancer_type = payload.cancer_type.strip() or None
        if payload.diagnosis_summary is not None:
            circle.diagnosis_summary = payload.diagnosis_summary.strip() or None
        if payload.stage is not None:
            circle.stage = payload.stage.strip() or None
        if payload.allergies:
            circle.allergies = [a.strip() for a in payload.allergies if a.strip()][:20]
        if payload.emergency_contact_name is not None:
            circle.emergency_contact_name = payload.emergency_contact_name.strip() or None
        if payload.emergency_contact_phone is not None:
            circle.emergency_contact_phone = payload.emergency_contact_phone.strip() or None
        circle.updated_at = utc_now()
        await circle.save()
        await self._sync_circle_conversation(circle, target_patient)
        return await self.to_out(circle)

    async def require_access(
        self,
        user: User,
        circle_id_str: str,
        *,
        scope: Literal["general", "reports", "symptoms", "meds", "ai_briefs"] = "general",
        audit_action: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> CareCircle:
        cid = parse_object_id(circle_id_str, "care_circle_id")
        circle = await CareCircle.get(cid)
        if circle is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care circle not found")

        is_patient = circle.patient_id == user.id
        is_caregiver = user.id in circle.caregiver_ids
        is_clinician = user.id in circle.clinician_ids

        if not (is_patient or is_caregiver or is_clinician):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this Care Circle")

        if is_caregiver and not is_patient:
            if scope == "reports" and not circle.consent_settings.caregiver_reports:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient has restricted caregiver access to lab reports")
            if scope == "symptoms" and not circle.consent_settings.caregiver_symptoms:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient has restricted caregiver access to symptom logs")
            if scope == "meds" and not circle.consent_settings.caregiver_meds:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient has restricted caregiver access to medications")

        if is_clinician and not is_patient and scope == "ai_briefs" and not circle.consent_settings.clinician_ai_briefs:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient has restricted clinician access to AI briefs")

        if audit_action and not is_patient:
            await self.audit.record(
                actor_id=user.id,
                patient_id=circle.patient_id,
                care_circle_id=circle.id,
                action=audit_action,
                resource_type=scope,
                resource_id=str(circle.id),
                ip_address=ip_address,
            )
        return circle

    async def list_accessible_circles(self, user: User) -> list[CareCircle]:
        circles = await CareCircle.find(
            Or(
                CareCircle.patient_id == user.id,
                CareCircle.caregiver_ids == user.id,
                CareCircle.clinician_ids == user.id,
            )
        ).sort("-updated_at").to_list()
        if not circles and user.role == "patient":
            circles = [await self.ensure_patient_circle(user)]
        return circles

    async def list_my_circles(self, user: User) -> list[CareCircleOut]:
        circles = await self.list_accessible_circles(user)
        return [await self.to_out(c) for c in circles]

    async def update_circle(
        self, user: User, circle_id: str, payload: CareCircleUpdateRequest
    ) -> CareCircleOut:
        circle = await self.require_access(user, circle_id)
        if user.id != circle.patient_id and user.id not in circle.clinician_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only patient or assigned clinician can edit diagnosis metadata")
        if payload.cancer_type is not None:
            circle.cancer_type = payload.cancer_type.strip() or None
        if payload.diagnosis_summary is not None:
            circle.diagnosis_summary = payload.diagnosis_summary.strip() or None
        if payload.stage is not None:
            circle.stage = payload.stage.strip() or None
        if payload.allergies is not None:
            circle.allergies = [a.strip() for a in payload.allergies if a.strip()][:20]
        if payload.emergency_contact_name is not None:
            circle.emergency_contact_name = payload.emergency_contact_name.strip() or None
        if payload.emergency_contact_phone is not None:
            circle.emergency_contact_phone = payload.emergency_contact_phone.strip() or None
        circle.updated_at = utc_now()
        await circle.save()
        return await self.to_out(circle)

    async def add_member(
        self, user: User, circle_id: str, payload: CareCircleMemberRequest
    ) -> CareCircleOut:
        circle = await self.require_access(user, circle_id)
        if user.id != circle.patient_id and user.id not in circle.clinician_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only patient or assigned clinician can add care team members")
        target_oid = parse_object_id(payload.user_id, "user_id")
        target_user = await self.user_repo.get_by_id(target_oid)
        if target_user is None or not target_user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found")
        if target_oid == circle.patient_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Patient is already the circle owner")

        if payload.circle_role == "caregiver":
            if target_oid not in circle.caregiver_ids:
                circle.caregiver_ids.append(target_oid)
            if target_oid in circle.clinician_ids:
                circle.clinician_ids.remove(target_oid)
        else:
            if target_oid not in circle.clinician_ids:
                circle.clinician_ids.append(target_oid)
            if target_oid in circle.caregiver_ids:
                circle.caregiver_ids.remove(target_oid)

        circle.updated_at = utc_now()
        await circle.save()
        patient = await self.user_repo.get_by_id(circle.patient_id)
        if patient:
            await self._sync_circle_conversation(circle, patient)
        return await self.to_out(circle)

    async def remove_member(self, user: User, circle_id: str, member_user_id: str) -> CareCircleOut:
        circle = await self.require_access(user, circle_id)
        target_oid = parse_object_id(member_user_id, "user_id")
        if user.id != circle.patient_id and user.id != target_oid:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the patient or member themselves can remove this link")
        if target_oid in circle.caregiver_ids:
            circle.caregiver_ids.remove(target_oid)
        if target_oid in circle.clinician_ids:
            circle.clinician_ids.remove(target_oid)
        circle.updated_at = utc_now()
        await circle.save()
        patient = await self.user_repo.get_by_id(circle.patient_id)
        if patient:
            await self._sync_circle_conversation(circle, patient)
        return await self.to_out(circle)

    async def update_consent(
        self, user: User, circle_id: str, payload: ConsentUpdateRequest
    ) -> CareCircleOut:
        circle = await self.require_access(user, circle_id)
        if user.id != circle.patient_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the patient can change privacy consent settings")
        if payload.caregiver_reports is not None:
            circle.consent_settings.caregiver_reports = payload.caregiver_reports
        if payload.caregiver_symptoms is not None:
            circle.consent_settings.caregiver_symptoms = payload.caregiver_symptoms
        if payload.caregiver_meds is not None:
            circle.consent_settings.caregiver_meds = payload.caregiver_meds
        if payload.clinician_ai_briefs is not None:
            circle.consent_settings.clinician_ai_briefs = payload.clinician_ai_briefs
        circle.updated_at = utc_now()
        await circle.save()
        return await self.to_out(circle)

    async def to_out(self, circle: CareCircle) -> CareCircleOut:
        all_ids = list({circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids})
        users = await self.user_repo.get_by_ids(all_ids)
        umap = {u.id: self.auth_service.to_user_summary(u) for u in users}
        return CareCircleOut(
            id=str(circle.id),
            patient_id=str(circle.patient_id),
            patient=umap.get(circle.patient_id),
            caregivers=[umap[uid] for uid in circle.caregiver_ids if uid in umap],
            clinicians=[umap[uid] for uid in circle.clinician_ids if uid in umap],
            primary_conversation_id=str(circle.primary_conversation_id) if circle.primary_conversation_id else None,
            cancer_type=circle.cancer_type,
            diagnosis_summary=circle.diagnosis_summary,
            stage=circle.stage,
            allergies=circle.allergies,
            emergency_contact_name=circle.emergency_contact_name,
            emergency_contact_phone=circle.emergency_contact_phone,
            consent_settings=ConsentSettingsSchema(**circle.consent_settings.model_dump()),
            created_at=ensure_utc(circle.created_at) or utc_now(),
            updated_at=ensure_utc(circle.updated_at) or utc_now(),
        )
