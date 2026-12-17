"""Hospital Operations service (Phase 1): e-Prescriptions, OPD/Infusion Queue, and Lab Sample Tracking."""

import html
import secrets
from typing import Optional

from fastapi import HTTPException, status

from backend.app.models.medical.appointment import CareAppointment
from backend.app.models.medical.care_circle import CareCircle
from backend.app.models.medical.clinical_note import ClinicalOrder
from backend.app.models.medical.hospital_ops import (
    BillingLedgerItem,
    DischargeSummary,
    EPrescription,
    InsurancePreAuth,
    RxMedicationItem,
)
from backend.app.models.medical.medical_report import MedicalReport
from backend.app.models.medical.medication import Medication
from backend.app.models.medical.treatment_cycle import TreatmentCycle
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.clinician import ClinicalOrderOut
from backend.app.schemas.hospital_ops import (
    AdminQueueItemOut,
    BillingItemCreateRequest,
    BillingItemPatchRequest,
    BillingLedgerItemOut,
    BillingSummaryOut,
    CircleBillingOverviewOut,
    DischargeSummaryCreateRequest,
    DischargeSummaryOut,
    EPrescriptionCreateRequest,
    EPrescriptionOut,
    InsurancePreAuthOut,
    LabSampleBookingRequest,
    PreAuthCreateRequest,
    PreAuthPatchRequest,
    QueueUpdateRequest,
    RescheduleRequest,
    RxMedicationItemSchema,
    RxRefillDecisionRequest,
    RxRefillRequest,
    TreatmentTimelineEventOut,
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

    @staticmethod
    def _to_billing_out(item: BillingLedgerItem) -> BillingLedgerItemOut:
        return BillingLedgerItemOut(
            id=str(item.id),
            care_circle_id=str(item.care_circle_id),
            patient_id=str(item.patient_id),
            item_type=item.item_type,
            title=item.title,
            category=item.category,
            amount=item.amount,
            paid_amount=item.paid_amount,
            currency=item.currency,
            payment_status=item.payment_status,
            receipt_number=item.receipt_number,
            notes=item.notes,
            created_at=ensure_utc(item.created_at) or utc_now(),
        )

    @staticmethod
    def _to_preauth_out(p: InsurancePreAuth) -> InsurancePreAuthOut:
        return InsurancePreAuthOut(
            id=str(p.id),
            care_circle_id=str(p.care_circle_id),
            patient_id=str(p.patient_id),
            insurer_name=p.insurer_name,
            policy_number=p.policy_number,
            tpa_name=p.tpa_name,
            scheme_name=p.scheme_name,
            requested_amount=p.requested_amount,
            approved_amount=p.approved_amount,
            status=p.status,
            reference_no=p.reference_no,
            remarks=p.remarks,
            updated_at=ensure_utc(p.updated_at) or utc_now(),
        )

    @staticmethod
    def _to_discharge_out(ds: DischargeSummary) -> DischargeSummaryOut:
        return DischargeSummaryOut(
            id=str(ds.id),
            care_circle_id=str(ds.care_circle_id),
            patient_id=str(ds.patient_id),
            admission_type=ds.admission_type,
            admitted_at=ensure_utc(ds.admitted_at) or utc_now(),
            discharged_at=ensure_utc(ds.discharged_at) or utc_now(),
            attending_doctor=ds.attending_doctor,
            final_diagnosis=ds.final_diagnosis,
            procedures_done=ds.procedures_done,
            hospital_course=ds.hospital_course,
            discharge_vitals=ds.discharge_vitals,
            home_care_instructions=ds.home_care_instructions,
            red_flag_warnings=ds.red_flag_warnings,
            next_review_at=ensure_utc(ds.next_review_at),
            created_at=ensure_utc(ds.created_at) or utc_now(),
        )

    async def get_billing_overview(self, user: User, circle_id: str) -> CircleBillingOverviewOut:
        scope = "hospital_ops" if user.role == "hospital_admin" else "general"
        circle = await self.circle_service.require_access(user, circle_id, scope=scope)
        items = (
            await BillingLedgerItem.find(BillingLedgerItem.care_circle_id == circle.id)
            .sort("-created_at")
            .to_list()
        )
        preauths = (
            await InsurancePreAuth.find(InsurancePreAuth.care_circle_id == circle.id)
            .sort("-updated_at")
            .to_list()
        )
        total_estimated = sum(i.amount for i in items if i.item_type == "estimate")
        total_billed = sum(i.amount for i in items if i.item_type == "invoice")
        deposits_total = sum(i.amount for i in items if i.item_type == "deposit")
        invoices_paid = sum(i.paid_amount for i in items if i.item_type == "invoice")
        receipts_total = sum(max(i.paid_amount, i.amount) for i in items if i.item_type == "receipt")
        total_paid = deposits_total + invoices_paid + receipts_total
        insurance_approved = sum(p.approved_amount for p in preauths if p.status in ("approved", "disbursed"))
        outstanding_due = max(0.0, total_billed - total_paid - insurance_approved)
        currency = items[0].currency if items else "INR"
        return CircleBillingOverviewOut(
            summary=BillingSummaryOut(
                total_estimated=round(total_estimated, 2),
                total_billed=round(total_billed, 2),
                total_paid=round(total_paid, 2),
                smart_card_balance=round(deposits_total, 2),
                insurance_approved=round(insurance_approved, 2),
                outstanding_due=round(outstanding_due, 2),
                currency=currency,
            ),
            items=[self._to_billing_out(i) for i in items],
            preauths=[self._to_preauth_out(p) for p in preauths],
        )

    async def add_billing_item(
        self, user: User, circle_id: str, payload: BillingItemCreateRequest, *, ip_address: Optional[str] = None
    ) -> BillingLedgerItemOut:
        if user.role != "hospital_admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hospital Admin role required to post billing records")
        circle = await self.circle_service.require_access(
            user, circle_id, scope="hospital_ops", audit_action="create_billing_item", ip_address=ip_address
        )
        now = utc_now()
        p_status = payload.payment_status or (
            "estimated"
            if payload.item_type == "estimate"
            else ("paid" if payload.item_type in ("deposit", "receipt") or payload.paid_amount >= payload.amount else "pending")
        )
        paid = payload.amount if payload.item_type in ("deposit", "receipt") and payload.paid_amount == 0 else payload.paid_amount
        rcpt = f"RCPT-{now.strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}" if (payload.item_type in ("deposit", "receipt") or paid > 0) else None
        item = BillingLedgerItem(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            created_by_id=user.id,
            item_type=payload.item_type,
            title=payload.title.strip(),
            category=payload.category,
            amount=payload.amount,
            paid_amount=paid,
            currency=payload.currency.strip().upper() or "INR",
            payment_status=p_status,
            receipt_number=rcpt,
            notes=payload.notes.strip() if payload.notes else None,
            created_at=now,
        )
        await item.insert()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.BILLING_UPDATED,
            {"care_circle_id": str(circle.id), "item_id": str(item.id)},
        )
        return self._to_billing_out(item)

    async def patch_billing_item(
        self, user: User, item_id: str, payload: BillingItemPatchRequest
    ) -> BillingLedgerItemOut:
        if user.role != "hospital_admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hospital Admin role required")
        item = await BillingLedgerItem.get(parse_object_id(item_id, "item_id"))
        if item is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Billing item not found")
        circle = await self.circle_service.require_access(user, str(item.care_circle_id), scope="hospital_ops")
        if payload.paid_amount is not None:
            item.paid_amount = payload.paid_amount
            if item.paid_amount > 0 and not item.receipt_number:
                item.receipt_number = f"RCPT-{utc_now().strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"
        if payload.payment_status is not None:
            item.payment_status = payload.payment_status
        elif payload.paid_amount is not None:
            item.payment_status = "paid" if item.paid_amount >= item.amount else ("partial" if item.paid_amount > 0 else "pending")
        if payload.notes is not None:
            item.notes = payload.notes.strip() or None
        await item.save()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.BILLING_UPDATED,
            {"care_circle_id": str(circle.id), "item_id": str(item.id)},
        )
        return self._to_billing_out(item)

    async def create_preauth(
        self, user: User, circle_id: str, payload: PreAuthCreateRequest
    ) -> InsurancePreAuthOut:
        scope = "hospital_ops" if user.role == "hospital_admin" else "general"
        circle = await self.circle_service.require_access(user, circle_id, scope=scope)
        pa = InsurancePreAuth(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            updated_by_id=user.id,
            insurer_name=payload.insurer_name.strip(),
            policy_number=payload.policy_number.strip(),
            tpa_name=payload.tpa_name.strip() if payload.tpa_name else None,
            scheme_name=payload.scheme_name.strip() if payload.scheme_name else "Cashless TPA",
            requested_amount=payload.requested_amount,
            approved_amount=0.0,
            status="submitted",
            reference_no=payload.reference_no.strip() if payload.reference_no else None,
            remarks=payload.remarks.strip() if payload.remarks else None,
            updated_at=utc_now(),
        )
        await pa.insert()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.BILLING_UPDATED,
            {"care_circle_id": str(circle.id), "preauth_id": str(pa.id)},
        )
        return self._to_preauth_out(pa)

    async def patch_preauth(
        self, user: User, preauth_id: str, payload: PreAuthPatchRequest
    ) -> InsurancePreAuthOut:
        if user.role != "hospital_admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hospital Admin role required to update Pre-Auth status")
        pa = await InsurancePreAuth.get(parse_object_id(preauth_id, "preauth_id"))
        if pa is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pre-Auth record not found")
        circle = await self.circle_service.require_access(user, str(pa.care_circle_id), scope="hospital_ops")
        pa.status = payload.status
        if payload.approved_amount is not None:
            pa.approved_amount = payload.approved_amount
        if payload.reference_no is not None:
            pa.reference_no = payload.reference_no.strip() or None
        if payload.remarks is not None:
            pa.remarks = payload.remarks.strip() or None
        pa.updated_by_id = user.id
        pa.updated_at = utc_now()
        await pa.save()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.BILLING_UPDATED,
            {"care_circle_id": str(circle.id), "preauth_id": str(pa.id)},
        )
        return self._to_preauth_out(pa)

    async def create_discharge_summary(
        self,
        user: User,
        circle_id: str,
        payload: DischargeSummaryCreateRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> DischargeSummaryOut:
        if user.role not in ("clinician", "hospital_admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Clinician or Hospital Admin required")
        scope = "hospital_ops" if user.role == "hospital_admin" else "reports"
        circle = await self.circle_service.require_access(
            user, circle_id, scope=scope, audit_action="create_discharge_summary", ip_address=ip_address
        )
        now = utc_now()
        ds = DischargeSummary(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            authored_by_id=user.id,
            admission_type=payload.admission_type,
            admitted_at=ensure_utc(payload.admitted_at) or now,
            discharged_at=ensure_utc(payload.discharged_at) or now,
            attending_doctor=(payload.attending_doctor or user.display_name).strip(),
            final_diagnosis=payload.final_diagnosis.strip(),
            procedures_done=payload.procedures_done.strip() if payload.procedures_done else None,
            hospital_course=payload.hospital_course.strip(),
            discharge_vitals=payload.discharge_vitals.strip() if payload.discharge_vitals else None,
            home_care_instructions=payload.home_care_instructions.strip(),
            red_flag_warnings=payload.red_flag_warnings.strip() if payload.red_flag_warnings else None,
            next_review_at=ensure_utc(payload.next_review_at),
            created_at=now,
        )
        await ds.insert()
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(
            recipients,
            WSEventType.CLINICAL_UPDATED,
            {"care_circle_id": str(circle.id), "kind": "discharge", "discharge_id": str(ds.id)},
        )
        return self._to_discharge_out(ds)

    async def list_discharge_summaries(
        self, user: User, circle_id: str, *, ip_address: Optional[str] = None
    ) -> list[DischargeSummaryOut]:
        scope = "hospital_ops" if user.role == "hospital_admin" else "reports"
        circle = await self.circle_service.require_access(
            user, circle_id, scope=scope, audit_action="list_discharge_summaries", ip_address=ip_address
        )
        rows = (
            await DischargeSummary.find(DischargeSummary.care_circle_id == circle.id)
            .sort("-discharged_at")
            .to_list()
        )
        return [self._to_discharge_out(r) for r in rows]

    async def render_printable_discharge(
        self, user: User, summary_id: str, *, ip_address: Optional[str] = None
    ) -> str:
        ds = await DischargeSummary.get(parse_object_id(summary_id, "summary_id"))
        if ds is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discharge summary not found")
        scope = "hospital_ops" if user.role == "hospital_admin" else "reports"
        circle = await self.circle_service.require_access(
            user, str(ds.care_circle_id), scope=scope, audit_action="print_discharge_summary", ip_address=ip_address
        )
        patient = await self.user_repo.get_by_id(circle.patient_id)
        e = html.escape
        return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8" /><title>Hospital Discharge Summary</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 28px; color: #0f172a; line-height: 1.5; }}
  .hdr {{ border-bottom: 2px solid #0d9488; padding-bottom: 10px; margin-bottom: 16px; display:flex; justify-content:space-between; }}
  .sec {{ margin-bottom: 14px; padding: 12px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }}
  .sec h3 {{ margin: 0 0 6px; font-size: 14px; color: #0f766e; text-transform: uppercase; letter-spacing: 0.04em; }}
  .warn {{ background: #fef2f2; border-color: #fecaca; color: #991b1b; }}
  @media print {{ .no-print {{ display:none; }} }}
</style></head>
<body>
  <div class="no-print" style="margin-bottom:12px;"><button onclick="window.print()">Print / Save PDF</button></div>
  <div class="hdr">
    <div><h2 style="margin:0;color:#0f766e;">OncoCircle AI Hospital Discharge Summary</h2><div>Patient: <strong>{e(patient.display_name if patient else 'Patient')}</strong> · Type: {e(ds.admission_type.replace('_', ' ').title())}</div></div>
    <div style="text-align:right;font-size:13px;">Admitted: {e(ds.admitted_at.strftime('%Y-%m-%d'))}<br/>Discharged: <strong>{e(ds.discharged_at.strftime('%Y-%m-%d'))}</strong><br/>Attending: {e(ds.attending_doctor)}</div>
  </div>
  <div class="sec"><h3>Final Diagnosis &amp; Procedures</h3><p><strong>Diagnosis:</strong> {e(ds.final_diagnosis)}</p>{f'<p><strong>Procedures:</strong> {e(ds.procedures_done)}</p>' if ds.procedures_done else ''}</div>
  <div class="sec"><h3>Hospital Course</h3><p>{e(ds.hospital_course)}</p>{f'<p><strong>Discharge Vitals:</strong> {e(ds.discharge_vitals)}</p>' if ds.discharge_vitals else ''}</div>
  <div class="sec"><h3>Home Care &amp; Medications</h3><p>{e(ds.home_care_instructions)}</p>{f'<p><strong>Next Review:</strong> {e(ds.next_review_at.strftime("%Y-%m-%d %H:%M"))}</p>' if ds.next_review_at else ''}</div>
  {f'<div class="sec warn"><h3>When to Seek Urgent Oncology Care</h3><p>{e(ds.red_flag_warnings)}</p></div>' if ds.red_flag_warnings else ''}
</body></html>"""

    async def get_treatment_timeline(self, user: User, circle_id: str) -> list[TreatmentTimelineEventOut]:
        scope = "hospital_ops" if user.role == "hospital_admin" else "reports"
        circle = await self.circle_service.require_access(user, circle_id, scope=scope)
        events: list[TreatmentTimelineEventOut] = []

        events.append(
            TreatmentTimelineEventOut(
                event_id=f"diag-{circle.id}",
                event_type="diagnosis",
                title=f"Diagnosis Profile: {circle.cancer_type or 'Oncology Care'}{f' ({circle.stage})' if circle.stage else ''}",
                subtitle=circle.diagnosis_summary or "Care Circle initialized",
                status="active",
                occurred_at=ensure_utc(circle.created_at) or utc_now(),
                resource_id=str(circle.id),
            )
        )

        cycles = await TreatmentCycle.find(TreatmentCycle.care_circle_id == circle.id).to_list()
        for c in cycles:
            events.append(
                TreatmentTimelineEventOut(
                    event_id=f"cyc-{c.id}",
                    event_type="cycle",
                    title=f"{c.modality.title()} Cycle #{c.cycle_number}/{c.total_cycles}: {c.regimen_name}",
                    subtitle=f"{c.cycle_length_days}-day cycle",
                    status=c.status,
                    occurred_at=ensure_utc(c.start_date) or ensure_utc(c.created_at) or utc_now(),
                    resource_id=str(c.id),
                )
            )

        if not (user.role == "hospital_admin" and getattr(circle.consent_settings, "hospital_admin_dropbox_only", False)):
            reports = await MedicalReport.find(MedicalReport.care_circle_id == circle.id).to_list()
            for r in reports:
                events.append(
                    TreatmentTimelineEventOut(
                        event_id=f"rep-{r.id}",
                        event_type="report",
                        title=f"{r.category.upper()} Report: {r.title}",
                        subtitle=r.patient_summary[:140] if r.patient_summary else None,
                        status="reviewed" if getattr(r, "reviewed_by_id", None) else "uploaded",
                        occurred_at=ensure_utc(r.uploaded_at) or utc_now(),
                        resource_id=str(r.id),
                    )
                )

        discharges = await DischargeSummary.find(DischargeSummary.care_circle_id == circle.id).to_list()
        for d in discharges:
            events.append(
                TreatmentTimelineEventOut(
                    event_id=f"dis-{d.id}",
                    event_type="discharge",
                    title=f"Discharge Summary: {d.admission_type.replace('_', ' ').title()}",
                    subtitle=d.final_diagnosis,
                    status="discharged",
                    occurred_at=ensure_utc(d.discharged_at) or utc_now(),
                    resource_id=str(d.id),
                )
            )

        rxs = await EPrescription.find(EPrescription.care_circle_id == circle.id).to_list()
        for rx in rxs:
            events.append(
                TreatmentTimelineEventOut(
                    event_id=f"rx-{rx.id}",
                    event_type="prescription",
                    title=f"e-Prescription {rx.rx_number} (Dr. {rx.doctor_name})",
                    subtitle=", ".join(i.drug_name for i in rx.items[:3]),
                    status=rx.refill_status if rx.refill_status != "none" else rx.status,
                    occurred_at=ensure_utc(rx.issued_at) or utc_now(),
                    resource_id=str(rx.id),
                )
            )

        appts = await CareAppointment.find(CareAppointment.care_circle_id == circle.id).to_list()
        for a in appts:
            events.append(
                TreatmentTimelineEventOut(
                    event_id=f"appt-{a.id}",
                    event_type="appointment",
                    title=f"{a.appointment_type.replace('_', ' ').title()}: {a.title}",
                    subtitle=f"Token {a.queue_token}" if getattr(a, "queue_token", None) else a.location,
                    status=a.status,
                    occurred_at=ensure_utc(a.scheduled_at) or utc_now(),
                    resource_id=str(a.id),
                )
            )

        events.sort(key=lambda ev: ev.occurred_at, reverse=True)
        return events
