"""Hospital Operations service (Phase 1): e-Prescriptions, OPD/Infusion Queue, and Lab Sample Tracking."""

import html
import secrets
from typing import Optional

from fastapi import HTTPException, status

from backend.app.models.medical.appointment import CareAppointment
from backend.app.models.medical.care_circle import CareCircle
from backend.app.models.medical.clinical_note import ClinicalOrder
from backend.app.models.medical.hospital_ops import EPrescription, RxMedicationItem
from backend.app.models.medical.medication import Medication
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.clinician import ClinicalOrderOut
from backend.app.schemas.hospital_ops import (
    AdminQueueItemOut,
    EPrescriptionCreateRequest,
    EPrescriptionOut,
    LabSampleBookingRequest,
    QueueUpdateRequest,
    RescheduleRequest,
    RxMedicationItemSchema,
    RxRefillDecisionRequest,
    RxRefillRequest,
)
from backend.app.schemas.medical import AppointmentOut
from backend.app.schemas.message import SendMessageRequest
from backend.app.services.medical.appointment_service import AppointmentService
from backend.app.services.medical.audit_service import AuditService
from backend.app.services.medical.care_circle_service import CareCircleService
from backend.app.services.medical.clinician_service import ClinicianService
from backend.app.utils import ensure_utc, parse_object_id, utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager

ALLERGY_CLASS_SYNONYMS: dict[str, tuple[str, ...]] = {
    "sulfa": ("sulfamethoxazole", "bactrim", "cotrimoxazole", "sulfa", "dapsone"),
    "penicillin": ("penicillin", "amoxicillin", "ampicillin", "piperacillin", "augmentin"),
    "nsaid": ("ibuprofen", "naproxen", "diclofenac", "ketorolac", "aspirin", "nsaid"),
    "platinum": ("cisplatin", "carboplatin", "oxaliplatin", "platinum"),
    "taxane": ("paclitaxel", "docetaxel", "taxane"),
    "iodine": ("iodine", "contrast"),
}


def _frequency_to_schedule(freq_code: str) -> list[str]:
    clean = (freq_code or "").strip().lower()
    mapping = {
        "1-0-1": ["08:00", "20:00"],
        "1-1-1": ["08:00", "14:00", "20:00"],
        "1-0-0": ["08:00"],
        "0-0-1": ["21:00"],
        "0-1-0": ["14:00"],
        "1-1-1-1": ["07:00", "12:00", "17:00", "22:00"],
    }
    if clean in mapping:
        return mapping[clean]
    if "twice" in clean or "bd" in clean:
        return ["08:00", "20:00"]
    if "thrice" in clean or "tds" in clean:
        return ["08:00", "14:00", "20:00"]
    return ["09:00"]


def _detect_drug_allergy_conflict(drug_name: str, allergies: list[str]) -> Optional[str]:
    low_drug = (drug_name or "").strip().lower()
    if not low_drug or not allergies:
        return None
    for raw_allergy in allergies:
        low_allergy = (raw_allergy or "").strip().lower()
        if not low_allergy:
            continue
        if low_allergy in low_drug or low_drug in low_allergy:
            return f"Matches documented allergy: {raw_allergy}"
        for group_key, members in ALLERGY_CLASS_SYNONYMS.items():
            if any(k in low_allergy for k in (group_key, *members)) and any(k in low_drug for k in members):
                return f"Cross-reactivity alert ({group_key} class) with documented allergy: {raw_allergy}"
    return None


class HospitalOpsService:
    """Manages hospital workflows: e-Prescriptions, refills, OPD/infusion queue tokens, and lab sample pipelines."""

    def __init__(self) -> None:
        self.user_repo = UserRepository()
        self.circle_service = CareCircleService()
        self.audit = AuditService()
        self.appt_service = AppointmentService()

    @staticmethod
    def _to_rx_out(rx: EPrescription, patient_name: Optional[str] = None) -> EPrescriptionOut:
        return EPrescriptionOut(
            id=str(rx.id),
            rx_number=rx.rx_number,
            care_circle_id=str(rx.care_circle_id),
            patient_id=str(rx.patient_id),
            patient_name=patient_name,
            prescribed_by_id=str(rx.prescribed_by_id),
            doctor_name=rx.doctor_name,
            doctor_specialty=rx.doctor_specialty,
            doctor_reg_no=rx.doctor_reg_no,
            diagnosis_snapshot=rx.diagnosis_snapshot,
            items=[RxMedicationItemSchema(**item.model_dump()) for item in rx.items],
            allergy_warnings=list(rx.allergy_warnings or []),
            notes=rx.notes,
            status=rx.status,
            refill_status=rx.refill_status,
            refill_requested_at=ensure_utc(rx.refill_requested_at),
            refill_note=rx.refill_note,
            refill_updated_at=ensure_utc(rx.refill_updated_at),
            issued_at=ensure_utc(rx.issued_at) or utc_now(),
        )

    async def create_prescription(
        self,
        clinician: User,
        circle_id: str,
        payload: EPrescriptionCreateRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> EPrescriptionOut:
        if clinician.role != "clinician":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only assigned clinicians can issue e-Prescriptions")
        circle = await self.circle_service.require_access(
            clinician, circle_id, scope="meds", audit_action="issue_eprescription", ip_address=ip_address
        )
        patient = await self.user_repo.get_by_id(circle.patient_id)
        now = utc_now()

        items: list[RxMedicationItem] = []
        warnings: list[str] = []
        for raw_item in payload.items:
            conflict = _detect_drug_allergy_conflict(raw_item.drug_name, circle.allergies or [])
            if conflict:
                warnings.append(f"{raw_item.drug_name}: {conflict}")
            items.append(
                RxMedicationItem(
                    drug_name=raw_item.drug_name.strip(),
                    strength=raw_item.strength.strip(),
                    frequency_code=raw_item.frequency_code.strip() or "1-0-1",
                    timing=raw_item.timing.strip() or "After Food",
                    duration_days=raw_item.duration_days,
                    instructions=raw_item.instructions.strip() if raw_item.instructions else None,
                    allergy_conflict=conflict,
                )
            )

        rx_number = f"RX-{now.strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"
        diag = f"{circle.cancer_type or 'Oncology Care'}{f' ({circle.stage})' if circle.stage else ''}"
        rx = EPrescription(
            rx_number=rx_number,
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            prescribed_by_id=clinician.id,
            doctor_name=clinician.display_name,
            doctor_specialty=clinician.specialty or "Medical Oncology",
            doctor_reg_no=payload.doctor_reg_no.strip() if payload.doctor_reg_no else f"ONC-{str(clinician.id)[-6:].upper()}",
            diagnosis_snapshot=diag,
            items=items,
            allergy_warnings=warnings,
            notes=payload.notes.strip() if payload.notes else None,
            status="active",
            refill_status="none",
            issued_at=now,
        )
        await rx.insert()

        if payload.sync_to_meds:
            for item in items:
                med_label = f"{item.drug_name} {item.strength}".strip()
                med = Medication(
                    care_circle_id=circle.id,
                    patient_id=circle.patient_id,
                    created_by_id=clinician.id,
                    name=med_label[:120],
                    dosage=f"{item.frequency_code} ({item.timing})"[:80],
                    schedule_times=_frequency_to_schedule(item.frequency_code),
                    instructions=item.instructions or f"For {item.duration_days} days ({rx_number})",
                    is_critical="chemo" in med_label.lower() or "ondansetron" in med_label.lower(),
                    active=True,
                    created_at=now,
                    updated_at=now,
                )
                await med.insert()

        if payload.notify_clinical_room and circle.clinical_conversation_id:
            from backend.app.services.message_service import MessageService

            drug_summary = ", ".join(f"{i.drug_name} {i.strength} ({i.frequency_code})".strip() for i in items[:4])
            msg = f"[e-Prescription {rx_number}] Dr. {clinician.display_name}: {drug_summary}"
            await MessageService().send_message(
                str(circle.clinical_conversation_id),
                clinician,
                SendMessageRequest(content=msg),
                override_message_type="system",
                skip_red_flag_scan=True,
            )

        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.RX_UPDATED,
            {"care_circle_id": str(circle.id), "rx_id": str(rx.id), "rx_number": rx.rx_number},
        )
        return self._to_rx_out(rx, patient.display_name if patient else None)

    async def list_prescriptions(
        self, user: User, circle_id: str, *, ip_address: Optional[str] = None
    ) -> list[EPrescriptionOut]:
        scope = "hospital_ops" if user.role == "hospital_admin" else "meds"
        circle = await self.circle_service.require_access(
            user, circle_id, scope=scope, audit_action="list_eprescriptions", ip_address=ip_address
        )
        patient = await self.user_repo.get_by_id(circle.patient_id)
        rows = (
            await EPrescription.find(EPrescription.care_circle_id == circle.id)
            .sort("-issued_at")
            .to_list()
        )
        pname = patient.display_name if patient else None
        return [self._to_rx_out(r, pname) for r in rows]

    async def list_all_refill_requests(self, user: User) -> list[EPrescriptionOut]:
        if user.role not in ("hospital_admin", "clinician"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff role required")
        query = EPrescription.refill_status != "none"
        rows = await EPrescription.find(query).sort("-refill_requested_at").to_list()
        if user.role == "clinician":
            circles = await CareCircle.find(CareCircle.clinician_ids == user.id).to_list()
            allowed_cids = {c.id for c in circles}
            rows = [r for r in rows if r.care_circle_id in allowed_cids]
        patient_ids = list({r.patient_id for r in rows})
        users = await self.user_repo.get_by_ids(patient_ids)
        umap = {u.id: u.display_name for u in users}
        return [self._to_rx_out(r, umap.get(r.patient_id)) for r in rows]

    async def request_refill(
        self, user: User, rx_id: str, payload: RxRefillRequest, *, ip_address: Optional[str] = None
    ) -> EPrescriptionOut:
        rx = await EPrescription.get(parse_object_id(rx_id, "rx_id"))
        if rx is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")
        circle = await self.circle_service.require_access(
            user, str(rx.care_circle_id), scope="meds", audit_action="request_rx_refill", ip_address=ip_address
        )
        rx.refill_status = "requested"
        rx.refill_requested_at = utc_now()
        rx.refill_note = payload.note.strip() if payload.note else "Patient requested refill"
        await rx.save()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.RX_UPDATED,
            {"care_circle_id": str(circle.id), "rx_id": str(rx.id), "refill_status": rx.refill_status},
        )
        patient = await self.user_repo.get_by_id(circle.patient_id)
        return self._to_rx_out(rx, patient.display_name if patient else None)

    async def decide_refill(
        self, user: User, rx_id: str, payload: RxRefillDecisionRequest, *, ip_address: Optional[str] = None
    ) -> EPrescriptionOut:
        if user.role not in ("clinician", "hospital_admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only clinician or hospital admin can fulfill refills")
        rx = await EPrescription.get(parse_object_id(rx_id, "rx_id"))
        if rx is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")
        scope = "hospital_ops" if user.role == "hospital_admin" else "meds"
        circle = await self.circle_service.require_access(
            user, str(rx.care_circle_id), scope=scope, audit_action="decide_rx_refill", ip_address=ip_address
        )
        rx.refill_status = payload.refill_status
        if payload.note is not None:
            rx.refill_note = payload.note.strip() or rx.refill_note
        rx.refill_updated_at = utc_now()
        await rx.save()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.RX_UPDATED,
            {"care_circle_id": str(circle.id), "rx_id": str(rx.id), "refill_status": rx.refill_status},
        )
        patient = await self.user_repo.get_by_id(circle.patient_id)
        return self._to_rx_out(rx, patient.display_name if patient else None)

    async def render_printable_rx(
        self, user: User, rx_id: str, *, ip_address: Optional[str] = None
    ) -> str:
        rx = await EPrescription.get(parse_object_id(rx_id, "rx_id"))
        if rx is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")
        scope = "hospital_ops" if user.role == "hospital_admin" else "meds"
        circle = await self.circle_service.require_access(
            user, str(rx.care_circle_id), scope=scope, audit_action="print_eprescription", ip_address=ip_address
        )
        patient = await self.user_repo.get_by_id(circle.patient_id)
        e = html.escape
        rows_html = "".join(
            f"<tr>"
            f"<td><strong>{e(it.drug_name)}</strong>"
            f"{f'<div class=\"warn\">⚠ {e(it.allergy_conflict)}</div>' if it.allergy_conflict else ''}</td>"
            f"<td>{e(it.strength or '-')}</td>"
            f"<td><code>{e(it.frequency_code)}</code></td>"
            f"<td>{e(it.timing)}</td>"
            f"<td>{it.duration_days} days</td>"
            f"<td>{e(it.instructions or '-')}</td>"
            f"</tr>"
            for it in rx.items
        )
        allergies_str = ", ".join(circle.allergies or []) or "No Known Allergies"
        warn_box = (
            f"<div class='alert'><strong>Allergy Safety Notices:</strong> {'; '.join(e(w) for w in rx.allergy_warnings)}</div>"
            if rx.allergy_warnings
            else ""
        )
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>e-Prescription {e(rx.rx_number)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 28px; color: #0f172a; line-height: 1.45; }}
  .hdr {{ display:flex; justify-content:space-between; border-bottom:2px solid #0d9488; padding-bottom:12px; margin-bottom:16px; }}
  .brand {{ font-size:20px; font-weight:800; color:#0f766e; }}
  .meta {{ font-size:13px; color:#475569; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; background:#f8fafc; padding:12px; border-radius:8px; margin-bottom:14px; font-size:13px; }}
  .alert {{ background:#fef2f2; border:1px solid #fecaca; color:#991b1b; padding:10px; border-radius:8px; margin-bottom:12px; font-size:13px; }}
  .warn {{ color:#b91c1c; font-size:11px; margin-top:2px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:8px; font-size:13px; }}
  th, td {{ border:1px solid #cbd5e1; padding:8px; text-align:left; vertical-align:top; }}
  th {{ background:#f1f5f9; }}
  .ftr {{ margin-top:22px; font-size:12px; color:#64748b; border-top:1px solid #e2e8f0; padding-top:10px; }}
  @media print {{ .no-print {{ display:none; }} }}
</style>
</head>
<body>
  <div class="no-print" style="margin-bottom:12px;"><button onclick="window.print()">Print / Save PDF</button></div>
  <div class="hdr">
    <div><div class="brand">OncoCircle AI Hospital Portal · e-Prescription</div><div class="meta">Rx No: <strong>{e(rx.rx_number)}</strong> · Issued: {e(rx.issued_at.strftime('%Y-%m-%d %H:%M UTC'))}</div></div>
    <div style="text-align:right;font-size:13px;"><strong>Dr. {e(rx.doctor_name)}</strong><br/>{e(rx.doctor_specialty or 'Oncology')}<br/>Reg: {e(rx.doctor_reg_no or 'N/A')}</div>
  </div>
  <div class="grid">
    <div><strong>Patient:</strong> {e(patient.display_name if patient else 'Patient')}<br/><strong>Diagnosis:</strong> {e(rx.diagnosis_snapshot or '-')}</div>
    <div><strong>Allergies:</strong> {e(allergies_str)}<br/><strong>Refill Status:</strong> {e(rx.refill_status.upper())}</div>
  </div>
  {warn_box}
  <table>
    <thead><tr><th>Medication</th><th>Strength</th><th>Frequency</th><th>Timing</th><th>Duration</th><th>Instructions</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
  {f'<p style="margin-top:12px;font-size:13px;"><strong>Clinical Notes:</strong> {e(rx.notes)}</p>' if rx.notes else ''}
  <div class="ftr">Informational digital e-Prescription copy. Verify dosing, renal adjustments, and dispensing with your oncology pharmacy team.</div>
</body>
</html>"""

    async def request_reschedule(
        self, user: User, appointment_id: str, payload: RescheduleRequest
    ) -> AppointmentOut:
        oid = parse_object_id(appointment_id, "appointment_id")
        appt = await CareAppointment.get(oid)
        if appt is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        circle = await self.circle_service.require_access(user, str(appt.care_circle_id), scope="general")
        appt.requested_slot_at = ensure_utc(payload.requested_slot_at)
        appt.reschedule_reason = payload.reason.strip() if payload.reason else None
        appt.status = "rescheduled"
        await appt.save()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.QUEUE_UPDATED,
            {"care_circle_id": str(circle.id), "appointment_id": str(appt.id), "status": appt.status},
        )
        return self.appt_service._to_out(appt)

    async def update_queue(
        self, user: User, appointment_id: str, payload: QueueUpdateRequest
    ) -> AppointmentOut:
        if user.role not in ("hospital_admin", "clinician"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hospital Admin or Clinician required to manage clinic queue")
        oid = parse_object_id(appointment_id, "appointment_id")
        appt = await CareAppointment.get(oid)
        if appt is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        circle = await self.circle_service.require_access(user, str(appt.care_circle_id), scope="hospital_ops")

        if payload.status is not None:
            appt.status = payload.status
        if payload.scheduled_at is not None:
            appt.scheduled_at = ensure_utc(payload.scheduled_at) or appt.scheduled_at
            if payload.status is None:
                appt.status = "scheduled"
        if payload.queue_stage is not None:
            appt.queue_stage = payload.queue_stage
            if payload.queue_stage == "completed" and payload.status is None:
                appt.status = "completed"
        if payload.queue_token is not None:
            appt.queue_token = payload.queue_token.strip() or None
        elif appt.queue_stage != "none" and not appt.queue_token:
            prefix = "INF" if appt.appointment_type == "chemo_infusion" else ("LAB" if appt.appointment_type == "lab_draw" else "OPD")
            existing_tokens = await CareAppointment.find(CareAppointment.queue_token != None).count()  # noqa: E711
            appt.queue_token = f"{prefix}-{existing_tokens + 1:02d}"
        if payload.chair_or_room is not None:
            appt.chair_or_room = payload.chair_or_room.strip() or None
        if payload.estimated_wait_min is not None:
            appt.estimated_wait_min = payload.estimated_wait_min
        if payload.prep_notes is not None:
            appt.prep_notes = payload.prep_notes.strip() or None

        await appt.save()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.QUEUE_UPDATED,
            {
                "care_circle_id": str(circle.id),
                "appointment_id": str(appt.id),
                "queue_token": appt.queue_token,
                "queue_stage": appt.queue_stage,
                "estimated_wait_min": appt.estimated_wait_min,
            },
        )
        return self.appt_service._to_out(appt)

    async def list_hospital_queue(self, user: User) -> list[AdminQueueItemOut]:
        if user.role not in ("hospital_admin", "clinician"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff role required")
        if user.role == "clinician":
            circles = await CareCircle.find(CareCircle.clinician_ids == user.id).to_list()
            cids = [c.id for c in circles]
            appts = await CareAppointment.find({"care_circle_id": {"$in": cids}}).sort("+scheduled_at").to_list() if cids else []
        else:
            appts = await CareAppointment.find().sort("+scheduled_at").to_list()
        pids = list({a.patient_id for a in appts})
        users = await self.user_repo.get_by_ids(pids)
        umap = {u.id: u.display_name for u in users}
        return [
            AdminQueueItemOut(
                appointment_id=str(a.id),
                care_circle_id=str(a.care_circle_id),
                patient_id=str(a.patient_id),
                patient_name=umap.get(a.patient_id, "Patient"),
                title=a.title,
                appointment_type=a.appointment_type,
                scheduled_at=ensure_utc(a.scheduled_at) or utc_now(),
                requested_slot_at=ensure_utc(getattr(a, "requested_slot_at", None)),
                reschedule_reason=getattr(a, "reschedule_reason", None),
                status=a.status,
                queue_token=getattr(a, "queue_token", None),
                queue_stage=getattr(a, "queue_stage", "none") or "none",
                chair_or_room=getattr(a, "chair_or_room", None),
                estimated_wait_min=getattr(a, "estimated_wait_min", None),
            )
            for a in appts
        ]

    async def book_lab_sample(
        self,
        user: User,
        circle_id: str,
        payload: LabSampleBookingRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> ClinicalOrderOut:
        scope = "hospital_ops" if user.role == "hospital_admin" else "reports"
        circle = await self.circle_service.require_access(
            user, circle_id, scope=scope, audit_action="book_lab_sample", ip_address=ip_address
        )
        now = utc_now()
        stage = "scheduled" if payload.collection_slot_at else "ordered"
        order = ClinicalOrder(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            ordered_by_id=user.id,
            order_type="lab",
            title=payload.title.strip(),
            instructions=payload.instructions.strip() if payload.instructions else None,
            priority="routine",
            status="in_progress" if stage == "scheduled" else "ordered",
            sample_mode=payload.sample_mode,
            tracking_stage=stage,
            collection_slot_at=ensure_utc(payload.collection_slot_at),
            collection_address=payload.collection_address.strip() if payload.collection_address else None,
            created_at=now,
            updated_at=now,
        )
        await order.insert()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.CLINICAL_UPDATED,
            {"care_circle_id": str(circle.id), "kind": "lab_order", "order_id": str(order.id)},
        )
        return ClinicianService._to_order_out(order, user.display_name)

    async def list_lab_orders(
        self, user: User, circle_id: str
    ) -> list[ClinicalOrderOut]:
        scope = "hospital_ops" if user.role == "hospital_admin" else "reports"
        circle = await self.circle_service.require_access(user, circle_id, scope=scope)
        rows = (
            await ClinicalOrder.find(
                ClinicalOrder.care_circle_id == circle.id,
                ClinicalOrder.order_type == "lab",
            )
            .sort("-created_at")
            .to_list()
        )
        uids = list({r.ordered_by_id for r in rows})
        users = await self.user_repo.get_by_ids(uids)
        umap = {u.id: u.display_name for u in users}
        return [ClinicianService._to_order_out(r, umap.get(r.ordered_by_id, "Care Team")) for r in rows]
