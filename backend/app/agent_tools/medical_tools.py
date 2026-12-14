"""Controlled oncology tools for OncoGuide AI scoped to authorized CareCircles."""

from typing import Any, Optional

from pydantic import BaseModel, Field

from backend.app.models.medical.medical_report import MedicalReport
from backend.app.models.medical.medication import Medication, MedicationLog
from backend.app.models.medical.symptom_log import SymptomLog
from backend.app.models.medical.treatment_cycle import TreatmentCycle
from backend.app.models.medical.triage_alert import TriageAlert
from backend.app.models.user import User
from backend.app.services.medical.care_circle_service import CareCircleService
from backend.app.services.medical.report_service import NON_DIAGNOSTIC_DISCLAIMER
from backend.app.utils import utc_now


class CircleToolArgs(BaseModel):
    care_circle_id: Optional[str] = Field(default=None, description="Optional CareCircle ID; defaults to the user's active circle.")


class SymptomTrendsArgs(CircleToolArgs):
    limit: int = Field(default=7, ge=1, le=30)


async def _resolve_circle(user: User, care_circle_id: Optional[str], scope: str = "general"):
    svc = CareCircleService()
    if care_circle_id:
        return await svc.require_access(user, care_circle_id, scope=scope)  # type: ignore[arg-type]
    circles = await svc.list_accessible_circles(user)
    return circles[0] if circles else None


async def tool_get_symptom_trends(user: User, args: SymptomTrendsArgs) -> tuple[dict[str, Any], str]:
    circle = await _resolve_circle(user, args.care_circle_id, scope="symptoms")
    if circle is None:
        return {"symptoms": [], "alerts": []}, "No CareCircle found"
    logs = (
        await SymptomLog.find(SymptomLog.care_circle_id == circle.id)
        .sort("-recorded_at")
        .limit(args.limit)
        .to_list()
    )
    alerts = (
        await TriageAlert.find(
            TriageAlert.care_circle_id == circle.id,
            TriageAlert.status != "resolved",
        )
        .sort("-created_at")
        .limit(5)
        .to_list()
    )
    items = [
        {
            "recorded_at": l.recorded_at.isoformat(),
            "temperature_c": l.temperature_c,
            "spo2": l.spo2,
            "pain_score": l.pain_score,
            "nausea_score": l.nausea_score,
            "fatigue_score": l.fatigue_score,
            "triage_level": l.triage_level,
            "red_flags": l.red_flags,
            "notes": l.notes,
        }
        for l in logs
    ]
    alert_items = [
        {"severity": a.severity, "title": a.title, "status": a.status, "details": a.details}
        for a in alerts
    ]
    return (
        {
            "care_circle_id": str(circle.id),
            "symptom_count": len(items),
            "symptoms": items,
            "open_alerts": alert_items,
            "disclaimer": NON_DIAGNOSTIC_DISCLAIMER,
        },
        f"Loaded {len(items)} symptom log(s) and {len(alert_items)} open alert(s)",
    )


async def tool_get_medication_schedule(user: User, args: CircleToolArgs) -> tuple[dict[str, Any], str]:
    circle = await _resolve_circle(user, args.care_circle_id, scope="meds")
    if circle is None:
        return {"medications": [], "cycles": []}, "No CareCircle found"
    meds = await Medication.find(
        Medication.care_circle_id == circle.id,
        Medication.active == True,  # noqa: E712
    ).to_list()
    cycles = await TreatmentCycle.find(
        TreatmentCycle.care_circle_id == circle.id,
        TreatmentCycle.status == "active",
    ).to_list()
    day_start = utc_now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_logs = await MedicationLog.find(
        MedicationLog.care_circle_id == circle.id,
        MedicationLog.acted_at >= day_start,
    ).to_list()
    taken_ids = {l.medication_id for l in today_logs if l.status == "taken"}
    open_alerts = (
        await TriageAlert.find(
            TriageAlert.care_circle_id == circle.id,
            TriageAlert.status != "resolved",
        )
        .sort("-created_at")
        .limit(5)
        .to_list()
    )
    return (
        {
            "care_circle_id": str(circle.id),
            "active_cycles": [
                {
                    "modality": c.modality,
                    "regimen_name": c.regimen_name,
                    "cycle_number": c.cycle_number,
                    "total_cycles": c.total_cycles,
                    "cycle_length_days": c.cycle_length_days,
                    "start_date": c.start_date.isoformat(),
                }
                for c in cycles
            ],
            "medications": [
                {
                    "name": m.name,
                    "dosage": m.dosage,
                    "schedule_times": m.schedule_times,
                    "is_critical": m.is_critical,
                    "instructions": m.instructions,
                    "taken_today": m.id in taken_ids,
                }
                for m in meds
            ],
            "open_alerts": [
                {"severity": a.severity, "source_type": a.source_type, "title": a.title, "details": a.details}
                for a in open_alerts
            ],
        },
        f"Loaded {len(meds)} medication(s) and {len(cycles)} active cycle(s)",
    )


async def tool_explain_medical_reports(user: User, args: CircleToolArgs) -> tuple[dict[str, Any], str]:
    circle = await _resolve_circle(user, args.care_circle_id, scope="reports")
    if circle is None:
        return {"reports": []}, "No CareCircle found"
    reps = (
        await MedicalReport.find(MedicalReport.care_circle_id == circle.id)
        .sort("-report_date")
        .limit(3)
        .to_list()
    )
    return (
        {
            "reports": [
                {
                    "title": r.title,
                    "category": r.category,
                    "report_date": r.report_date.isoformat(),
                    "biomarkers": [b.model_dump() for b in r.biomarkers],
                    "ai_plain_summary": r.ai_plain_summary,
                    "doctor_questions": r.doctor_questions,
                }
                for r in reps
            ],
            "disclaimer": NON_DIAGNOSTIC_DISCLAIMER,
        },
        f"Loaded {len(reps)} recent report(s)",
    )


async def tool_prepare_doctor_visit_brief(user: User, args: CircleToolArgs) -> tuple[dict[str, Any], str]:
    sym_data, _ = await tool_get_symptom_trends(user, SymptomTrendsArgs(care_circle_id=args.care_circle_id, limit=7))
    med_data, _ = await tool_get_medication_schedule(user, args)
    rep_data, _ = await tool_explain_medical_reports(user, args)
    return (
        {
            "symptoms": sym_data.get("symptoms", []),
            "open_alerts": sym_data.get("open_alerts", []),
            "active_cycles": med_data.get("active_cycles", []),
            "medications": med_data.get("medications", []),
            "recent_reports": rep_data.get("reports", []),
            "disclaimer": NON_DIAGNOSTIC_DISCLAIMER,
        },
        "Compiled pre-visit oncology brief",
    )
