"""Scheduled clinic visit and infusion appointment tracking service."""

from fastapi import HTTPException, status

from backend.app.models.medical.appointment import CareAppointment
from backend.app.models.user import User
from backend.app.schemas.medical import (
    AppointmentCreateRequest,
    AppointmentOut,
    AppointmentUpdateRequest,
)
from backend.app.services.medical.care_circle_service import CareCircleService
from backend.app.utils import ensure_utc, parse_object_id, utc_now


class AppointmentService:
    """Manages oncology appointments within authorized CareCircles."""

    def __init__(self) -> None:
        self.circle_service = CareCircleService()

    @staticmethod
    def _to_out(appt: CareAppointment) -> AppointmentOut:
        return AppointmentOut(
            id=str(appt.id),
            care_circle_id=str(appt.care_circle_id),
            patient_id=str(appt.patient_id),
            title=appt.title,
            appointment_type=appt.appointment_type,
            scheduled_at=ensure_utc(appt.scheduled_at) or utc_now(),
            location=appt.location,
            doctor_name=appt.doctor_name,
            prep_notes=appt.prep_notes,
            status=appt.status,
            created_at=ensure_utc(appt.created_at) or utc_now(),
        )

    async def list_appointments(self, user: User, circle_id: str) -> list[AppointmentOut]:
        circle = await self.circle_service.require_access(user, circle_id)
        rows = (
            await CareAppointment.find(CareAppointment.care_circle_id == circle.id)
            .sort("+scheduled_at")
            .to_list()
        )
        return [self._to_out(r) for r in rows]

    async def create_appointment(
        self, user: User, circle_id: str, payload: AppointmentCreateRequest
    ) -> AppointmentOut:
        circle = await self.circle_service.require_access(
            user, circle_id, scope="general", audit_action="create_appointment"
        )
        appt = CareAppointment(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            created_by_id=user.id,
            title=payload.title.strip(),
            appointment_type=payload.appointment_type,
            scheduled_at=ensure_utc(payload.scheduled_at) or utc_now(),
            location=payload.location.strip() if payload.location else None,
            doctor_name=payload.doctor_name.strip() if payload.doctor_name else None,
            prep_notes=payload.prep_notes.strip() if payload.prep_notes else None,
            status="scheduled",
            created_at=utc_now(),
        )
        await appt.insert()
        return self._to_out(appt)

    async def update_appointment(
        self, user: User, appointment_id: str, payload: AppointmentUpdateRequest
    ) -> AppointmentOut:
        oid = parse_object_id(appointment_id, "appointment_id")
        appt = await CareAppointment.get(oid)
        if appt is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        await self.circle_service.require_access(user, str(appt.care_circle_id))
        if payload.status is not None:
            appt.status = payload.status
        if payload.scheduled_at is not None:
            appt.scheduled_at = ensure_utc(payload.scheduled_at) or appt.scheduled_at
        if payload.location is not None:
            appt.location = payload.location.strip() or None
        if payload.prep_notes is not None:
            appt.prep_notes = payload.prep_notes.strip() or None
        await appt.save()
        return self._to_out(appt)

    async def delete_appointment(self, user: User, appointment_id: str) -> dict[str, str]:
        oid = parse_object_id(appointment_id, "appointment_id")
        appt = await CareAppointment.get(oid)
        if appt is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        await self.circle_service.require_access(user, str(appt.care_circle_id))
        await appt.delete()
        return {"status": "deleted", "appointment_id": appointment_id}
