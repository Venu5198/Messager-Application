"""Daily patient activity monitoring, cycle-phase / Nadir watch, and inline chat quick-logging."""

from typing import Optional

from fastapi import HTTPException, status

from backend.app.models.medical.activity_log import ActivityLog
from backend.app.models.medical.symptom_log import SymptomLog
from backend.app.models.medical.treatment_cycle import TreatmentCycle
from backend.app.models.user import User
from backend.app.schemas.medical import (
    ActivityLogCreate,
    ActivityLogOut,
    ActivitySummaryOut,
    CyclePhaseOut,
    InlineQuickLogRequest,
    MedicationLogCreateRequest,
    SymptomLogCreateRequest,
)
from backend.app.schemas.message import SendMessageRequest
from backend.app.services.medical.care_circle_service import CareCircleService
from backend.app.services.medical.comfort_service import ComfortService
from backend.app.services.medical.medication_service import MedicationService
from backend.app.services.medical.triage_service import TriageService
from backend.app.services.message_service import MessageService
from backend.app.utils import ensure_utc, utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager


class ActivityService:
    """Tracks hydration, gentle steps, meals, sleep, Nadir immunity windows, and inline chat quick logs."""

    def __init__(self) -> None:
        self.circle_service = CareCircleService()

    @staticmethod
    def _to_out(item: ActivityLog) -> ActivityLogOut:
        return ActivityLogOut(
            id=str(item.id),
            care_circle_id=str(item.care_circle_id),
            patient_id=str(item.patient_id),
            logged_by_id=str(item.logged_by_id),
            recorded_at=ensure_utc(item.recorded_at) or utc_now(),
            date_key=item.date_key,
            water_ml=item.water_ml,
            steps=item.steps,
            movement_minutes=item.movement_minutes,
            nutrition_status=item.nutrition_status,
            sleep_hours=item.sleep_hours,
            energy_score=item.energy_score,
            notes=item.notes,
        )

    @staticmethod
    def compute_cycle_phase(cycles: list[TreatmentCycle]) -> CyclePhaseOut:
        active = next((c for c in cycles if c.status == "active"), None)
        if active is None:
            return CyclePhaseOut(
                has_active_cycle=False,
                phase_label="No active cycle",
                is_nadir_window=False,
                water_goal_ml=2000,
                guidance="Maintain steady daily hydration and log how you feel each morning.",
            )
        now = utc_now()
        start = ensure_utc(active.start_date) or now
        cycle_len = max(1, active.cycle_length_days)
        cycle_day = ((max(0, (now - start).days)) % cycle_len) + 1

        if cycle_day == 1:
            return CyclePhaseOut(
                has_active_cycle=True,
                regimen_name=active.regimen_name,
                cycle_number=active.cycle_number,
                total_cycles=active.total_cycles,
                cycle_day=cycle_day,
                cycle_length_days=cycle_len,
                phase_label="Treatment / Infusion Day",
                is_nadir_window=False,
                water_goal_ml=2400,
                guidance="Extra hydration day (target 2400 ml) + take pre-meds as prescribed.",
            )
        if 2 <= cycle_day <= 6:
            return CyclePhaseOut(
                has_active_cycle=True,
                regimen_name=active.regimen_name,
                cycle_number=active.cycle_number,
                total_cycles=active.total_cycles,
                cycle_day=cycle_day,
                cycle_length_days=cycle_len,
                phase_label="Early Recovery Window",
                is_nadir_window=False,
                water_goal_ml=2200,
                guidance="Prioritize rest, small bland snacks, and anti-nausea medication schedule.",
            )
        if 7 <= cycle_day <= 14:
            return CyclePhaseOut(
                has_active_cycle=True,
                regimen_name=active.regimen_name,
                cycle_number=active.cycle_number,
                total_cycles=active.total_cycles,
                cycle_day=cycle_day,
                cycle_length_days=cycle_len,
                phase_label="Nadir / Low-Immunity Watch (Days 7-14)",
                is_nadir_window=True,
                water_goal_ml=2000,
                guidance="White blood cells may dip during this window — check temp promptly if chills occur (>= 38.0°C = urgent alert).",
            )
        return CyclePhaseOut(
            has_active_cycle=True,
            regimen_name=active.regimen_name,
            cycle_number=active.cycle_number,
            total_cycles=active.total_cycles,
            cycle_day=cycle_day,
            cycle_length_days=cycle_len,
            phase_label="Rest & Rebuilding Phase",
            is_nadir_window=False,
            water_goal_ml=2000,
            guidance="Gentle short walks and protein-rich meals help rebuild strength before next cycle.",
        )

    async def log_activity(
        self, current_user: User, circle_id: str, payload: ActivityLogCreate
    ) -> ActivityLogOut:
        circle = await self.circle_service.require_access(
            current_user, circle_id, scope="general", audit_action="log_activity"
        )
        now = utc_now()
        entry = ActivityLog(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            logged_by_id=current_user.id,
            recorded_at=now,
            date_key=now.strftime("%Y-%m-%d"),
            water_ml=payload.water_ml,
            steps=payload.steps,
            movement_minutes=payload.movement_minutes,
            nutrition_status=payload.nutrition_status,
            sleep_hours=payload.sleep_hours,
            energy_score=payload.energy_score,
            notes=payload.notes.strip() if payload.notes else None,
        )
        await entry.insert()
        out = self._to_out(entry)
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(recipients, WSEventType.ACTIVITY_UPDATED, out.model_dump(mode="json"))
        return out

    async def list_activities(self, current_user: User, circle_id: str, limit: int = 30) -> list[ActivityLogOut]:
        circle = await self.circle_service.require_access(current_user, circle_id)
        rows = (
            await ActivityLog.find(ActivityLog.care_circle_id == circle.id)
            .sort("-recorded_at")
            .limit(min(max(limit, 1), 100))
            .to_list()
        )
        return [self._to_out(r) for r in rows]

    async def get_daily_summary(self, current_user: User, circle_id: str) -> ActivitySummaryOut:
        circle = await self.circle_service.require_access(current_user, circle_id)
        today_key = utc_now().strftime("%Y-%m-%d")
        today_rows = await ActivityLog.find(
            ActivityLog.care_circle_id == circle.id,
            ActivityLog.date_key == today_key,
        ).sort("-recorded_at").to_list()

        cycles = await TreatmentCycle.find(TreatmentCycle.care_circle_id == circle.id).to_list()
        phase = self.compute_cycle_phase(cycles)

        water_today = sum(r.water_ml for r in today_rows)
        steps_today = sum(r.steps for r in today_rows)
        move_today = sum(r.movement_minutes for r in today_rows)
        meals_today = sum(1 for r in today_rows if r.nutrition_status in ("full_meal", "small_snack"))
        sleep_latest = next((r.sleep_hours for r in today_rows if r.sleep_hours is not None), None)
        energy_latest = next((r.energy_score for r in today_rows if r.energy_score is not None), None)
        nutrition_latest = next((r.nutrition_status for r in today_rows if r.nutrition_status is not None), None)

        topic = "general"
        latest_sym = await SymptomLog.find(SymptomLog.care_circle_id == circle.id).sort("-recorded_at").limit(1).to_list()
        if water_today < 750 and (nutrition_latest == "unable_to_eat" or (latest_sym and (latest_sym[0].hydration_ml or 9999) < 500)):
            topic = "dehydration"
        elif latest_sym:
            s = latest_sym[0]
            if s.nausea_score >= 4:
                topic = "nausea"
            elif s.neuropathy_score >= 4:
                topic = "neuropathy"
            elif s.fatigue_score >= 5 or (energy_latest is not None and energy_latest <= 4):
                topic = "fatigue"
            elif s.pain_score >= 4:
                topic = "pain"
        elif nutrition_latest in ("fluids_only", "unable_to_eat"):
            topic = "appetite"

        water_pct = min(100, round((water_today / max(1, phase.water_goal_ml)) * 100))
        return ActivitySummaryOut(
            care_circle_id=str(circle.id),
            date_key=today_key,
            water_ml_today=water_today,
            water_goal_ml=phase.water_goal_ml,
            water_pct=water_pct,
            steps_today=steps_today,
            movement_minutes_today=move_today,
            meals_logged_today=meals_today,
            sleep_hours_latest=sleep_latest,
            energy_score_latest=energy_latest,
            nutrition_latest=nutrition_latest,
            cycle_phase=phase,
            comfort_tips=ComfortService.get_tips(topic),
        )

    async def inline_quick_log(
        self, current_user: User, circle_id: str, payload: InlineQuickLogRequest
    ) -> dict[str, object]:
        circle = await self.circle_service.require_access(current_user, circle_id)
        target_conv_id = payload.conversation_id or (
            str(circle.clinical_conversation_id or circle.primary_conversation_id)
            if (circle.clinical_conversation_id or circle.primary_conversation_id)
            else None
        )
        summary_msg = ""
        tips = None

        if payload.action == "water":
            ml = payload.water_ml or 250
            await self.log_activity(current_user, circle_id, ActivityLogCreate(water_ml=ml))
            day_sum = await self.get_daily_summary(current_user, circle_id)
            summary_msg = f"💧 Quick-Log: +{ml} ml hydration ({day_sum.water_ml_today} / {day_sum.water_goal_ml} ml today)"
        elif payload.action == "med_taken":
            med_svc = MedicationService()
            if payload.medication_id:
                log_out = await med_svc.log_dose(current_user, payload.medication_id, MedicationLogCreateRequest(status="taken"))
                summary_msg = f"💊 Quick-Log: Marked {log_out.medication_name} as TAKEN"
            else:
                meds = await med_svc.list_medications(current_user, circle_id)
                pending = next((m for m in meds if not m.taken_today), None)
                if pending is None:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No pending scheduled medication found today")
                await med_svc.log_dose(current_user, pending.id, MedicationLogCreateRequest(status="taken"))
                summary_msg = f"💊 Quick-Log: Marked {pending.name} ({pending.dosage}) as TAKEN"
        elif payload.action == "pain":
            score = payload.pain_score if payload.pain_score is not None else 4
            sym = await TriageService().log_symptom(
                current_user,
                SymptomLogCreateRequest(care_circle_id=circle_id, pain_score=score),
            )
            summary_msg = f"🩺 Quick-Log: Logged Pain {score}/10 (Triage: {sym.triage_level.upper()})"
            if score >= 4:
                tips = ComfortService.get_tips("pain")

        posted_message = None
        if target_conv_id and summary_msg:
            msg_svc = MessageService()
            posted_message = await msg_svc.send_message(
                target_conv_id,
                current_user,
                SendMessageRequest(
                    content=summary_msg,
                    message_type="text",
                    on_behalf_of_id=str(circle.patient_id) if current_user.id in circle.caregiver_ids else None,
                ),
            )

        updated_summary = await self.get_daily_summary(current_user, circle_id)
        return {
            "summary": updated_summary.model_dump(mode="json"),
            "logged_text": summary_msg,
            "message": posted_message.model_dump(mode="json") if posted_message else None,
            "comfort_tips": tips or updated_summary.comfort_tips,
        }
