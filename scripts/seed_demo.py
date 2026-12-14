"""Idempotent demo data seeder for live OncoCircle AI (Cancer-Care 2.0) presentations.

Run inside Docker:
    docker compose exec -T backend python scripts/seed_demo.py --reset
Or from project root:
    .\\.venv\\Scripts\\python.exe scripts\\seed_demo.py --reset
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.config import get_settings
from backend.app.database.mongodb import MongoDatabaseManager
from backend.app.models.conversation import Conversation
from backend.app.models.medical.activity_log import ActivityLog
from backend.app.models.medical.audit_log import PhiAuditLog
from backend.app.models.medical.care_circle import CareCircle
from backend.app.models.medical.help_request import HelpRequest
from backend.app.models.medical.medical_report import MedicalReport
from backend.app.models.medical.medication import Medication, MedicationLog
from backend.app.models.medical.symptom_log import SymptomLog
from backend.app.models.medical.treatment_cycle import TreatmentCycle
from backend.app.models.medical.triage_alert import TriageAlert
from backend.app.models.message import Message
from backend.app.models.user import User
from backend.app.schemas.auth import RegisterRequest
from backend.app.schemas.medical import (
    CareCircleCreateRequest,
    CareCircleMemberRequest,
    HelpRequestCreate,
    MedicationCreateRequest,
    TreatmentCycleCreateRequest,
)
from backend.app.schemas.message import SendMessageRequest
from backend.app.services.auth_service import AuthService
from backend.app.services.medical.care_circle_service import CareCircleService
from backend.app.services.medical.help_service import HelpService
from backend.app.services.medical.medication_service import MedicationService
from backend.app.services.message_service import MessageService
from backend.app.utils import utc_now

DEMO_PASSWORD = "DemoPass123!"


async def get_or_register_user(
    auth: AuthService,
    *,
    username: str,
    display_name: str,
    role: str,
    specialty: str | None = None,
) -> User:
    existing = await User.find_one(User.username == username)
    if existing is not None:
        existing.password_hash = auth.hash_password(DEMO_PASSWORD)
        existing.role = role
        existing.specialty = specialty
        existing.is_active = True
        await existing.save()
        return existing
    await auth.register(
        RegisterRequest(
            username=username,
            display_name=display_name,
            password=DEMO_PASSWORD,
            role=role,
            specialty=specialty,
        ),
        device_info="demo-seed",
    )
    created = await User.find_one(User.username == username)
    assert created is not None
    return created


async def seed_demo(*, reset: bool = False) -> None:
    settings = get_settings()
    db = MongoDatabaseManager()
    await db.connect(settings)
    try:
        auth = AuthService()
        circle_svc = CareCircleService()
        med_svc = MedicationService()
        msg_svc = MessageService()
        help_svc = HelpService()

        # 1. Create / fetch the 5 demo personas
        maya = await get_or_register_user(auth, username="maya", display_name="Maya Lin", role="patient")
        mark = await get_or_register_user(
            auth,
            username="mark",
            display_name="Mark Lin",
            role="caregiver",
            specialty="Spouse / Primary Caregiver",
        )
        dr_rao = await get_or_register_user(
            auth,
            username="dr_rao",
            display_name="Dr. Ananya Rao",
            role="clinician",
            specialty="Medical Oncologist",
        )
        sara = await get_or_register_user(auth, username="sara", display_name="Sara Patel", role="patient")
        liam = await get_or_register_user(
            auth,
            username="liam",
            display_name="Liam Chen",
            role="caregiver",
            specialty="Family Friend",
        )

        # 2. Initialize Care Circles (Maya + Sara for Peer Buddy match)
        maya_circle_out = await circle_svc.create_or_update_circle(
            maya,
            CareCircleCreateRequest(
                cancer_type="Breast Cancer",
                stage="Stage II",
                diagnosis_summary="Stage II ER+ Breast Cancer on AC-T regimen",
                allergies=["Penicillin", "Latex"],
                emergency_contact_name="Mark Lin",
                emergency_contact_phone="+1-555-0199",
            ),
        )
        await circle_svc.create_or_update_circle(
            sara,
            CareCircleCreateRequest(
                cancer_type="Breast Cancer",
                stage="Stage II (Survivor)",
                diagnosis_summary="Completed AC-T chemotherapy; open for Peer Buddy chat",
            ),
        )

        circle = await CareCircle.find_one(CareCircle.patient_id == maya.id)
        assert circle is not None

        # Link Mark (caregiver) and Dr. Rao (clinician) if not already linked
        if mark.id not in circle.caregiver_ids:
            await circle_svc.add_member(
                maya, maya_circle_out.id, CareCircleMemberRequest(user_id=str(mark.id), circle_role="caregiver")
            )
        if dr_rao.id not in circle.clinician_ids:
            await circle_svc.add_member(
                maya, maya_circle_out.id, CareCircleMemberRequest(user_id=str(dr_rao.id), circle_role="clinician")
            )

        circle = await CareCircle.find_one(CareCircle.patient_id == maya.id)
        assert circle is not None

        if reset:
            # Wipe Maya's CareCircle history & alerts so demo restarts from a spotless baseline
            await TriageAlert.find(TriageAlert.care_circle_id == circle.id).delete()
            await MedicalReport.find(MedicalReport.care_circle_id == circle.id).delete()
            await TreatmentCycle.find(TreatmentCycle.care_circle_id == circle.id).delete()
            await Medication.find(Medication.care_circle_id == circle.id).delete()
            await MedicationLog.find(MedicationLog.care_circle_id == circle.id).delete()
            await SymptomLog.find(SymptomLog.care_circle_id == circle.id).delete()
            await ActivityLog.find(ActivityLog.care_circle_id == circle.id).delete()
            await HelpRequest.find(HelpRequest.care_circle_id == circle.id).delete()
            await PhiAuditLog.find(PhiAuditLog.care_circle_id == circle.id).delete()
            for conv_id in (circle.clinical_conversation_id, circle.family_conversation_id):
                if conv_id is not None:
                    await Message.find(Message.conversation_id == conv_id).delete()
            circle.status_broadcast = None
            await circle.save()

        # 3. Isolate Liam ONLY inside Maya's Family & Friends room (outside Clinical & Vault)
        if circle.family_conversation_id:
            fam_conv = await Conversation.get(circle.family_conversation_id)
            if fam_conv and liam.id not in fam_conv.member_ids:
                fam_conv.member_ids.append(liam.id)
                fam_conv.updated_at = utc_now()
                await fam_conv.save()

        # Status broadcast banner
        if not circle.status_broadcast:
            circle.status_broadcast = "Resting quietly this morning — texts welcome, calls after 5 PM."
            circle.status_updated_at = utc_now()
            await circle.save()

        # 4. Seed AC-T Chemotherapy Cycle in Day 10 (Nadir Watch Days 7-14)
        existing_cycles = await TreatmentCycle.find(TreatmentCycle.care_circle_id == circle.id).to_list()
        if not existing_cycles:
            now = utc_now()
            await med_svc.create_cycle(
                maya,
                maya_circle_out.id,
                TreatmentCycleCreateRequest(
                    modality="chemotherapy",
                    regimen_name="AC-T",
                    cycle_number=2,
                    total_cycles=4,
                    cycle_length_days=21,
                    start_date=now - timedelta(days=9),  # Day 10 of 21 -> Nadir Watch active
                    location="Oncology Daycare Ward B",
                    notes="Monitor temperature closely during Days 7-14 Nadir window.",
                ),
            )

        # 5. Seed daily medications (pending today so + Took Med works live)
        existing_meds = await Medication.find(Medication.care_circle_id == circle.id).to_list()
        if not existing_meds:
            await med_svc.create_medication(
                maya,
                maya_circle_out.id,
                MedicationCreateRequest(
                    name="Ondansetron",
                    dosage="8 mg",
                    schedule_times=["08:00", "20:00"],
                    instructions="Take 30 minutes before meals for nausea prevention",
                    is_critical=True,
                ),
            )
            await med_svc.create_medication(
                maya,
                maya_circle_out.id,
                MedicationCreateRequest(
                    name="Dexamethasone",
                    dosage="4 mg",
                    schedule_times=["09:00"],
                    instructions="Take with breakfast",
                    is_critical=False,
                ),
            )

        # 6. Seed 5 days of realistic symptom check-ins for rich 28-Day Doctor Visit Summary
        existing_syms = await SymptomLog.find(SymptomLog.care_circle_id == circle.id).to_list()
        if not existing_syms:
            now = utc_now()
            history = [
                (5, 36.7, 2, 1, 5, 1, 1800, "Mild fatigue after Day 5, hydrated well."),
                (4, 36.8, 3, 2, 5, 2, 1750, "Some tingling in fingertips in morning."),
                (3, 36.9, 3, 3, 6, 3, 1500, "Afternoon nausea, ginger tea helped."),
                (2, 37.0, 2, 2, 5, 2, 1900, "Better appetite with small meals."),
                (1, 36.8, 2, 1, 4, 2, 2100, "Slept 7.5 hours, short 15 min indoor walk."),
            ]
            for days_ago, temp_c, pain, nausea, fatigue, neuro, hydro, note in history:
                await SymptomLog(
                    care_circle_id=circle.id,
                    patient_id=maya.id,
                    logged_by_id=maya.id,
                    recorded_at=now - timedelta(days=days_ago),
                    temperature_c=temp_c,
                    pain_score=pain,
                    nausea_score=nausea,
                    fatigue_score=fatigue,
                    neuropathy_score=neuro,
                    hydration_ml=hydro,
                    notes=note,
                    triage_level="green",
                ).insert()

        # 7. Seed today's morning baseline activity (500 / 2000 ml so +250 ml animates live)
        now = utc_now()
        today_key = now.strftime("%Y-%m-%d")
        existing_today_acts = await ActivityLog.find(
            ActivityLog.care_circle_id == circle.id, ActivityLog.date_key == today_key
        ).to_list()
        if not existing_today_acts:
            await ActivityLog(
                care_circle_id=circle.id,
                patient_id=maya.id,
                logged_by_id=maya.id,
                recorded_at=now - timedelta(hours=2),
                date_key=today_key,
                water_ml=500,
                steps=1250,
                movement_minutes=15,
                nutrition_status="small_snack",
                sleep_hours=7.5,
                energy_score=6,
                notes="Morning tea & toast",
            ).insert()

        # 8. Seed initial messages in Clinical & Family rooms
        if circle.clinical_conversation_id:
            existing_clin_msgs = await Message.find(
                Message.conversation_id == circle.clinical_conversation_id
            ).to_list()
            if not existing_clin_msgs:
                await msg_svc.send_message(
                    str(circle.clinical_conversation_id),
                    dr_rao,
                    SendMessageRequest(
                        content="Hi Maya & Mark — you are entering Day 10 (Nadir watch). Please keep hydrating and message here right away if chills or elevated temperature start."
                    ),
                )

        if circle.family_conversation_id:
            existing_fam_msgs = await Message.find(
                Message.conversation_id == circle.family_conversation_id
            ).to_list()
            if not existing_fam_msgs:
                await msg_svc.send_message(
                    str(circle.family_conversation_id),
                    mark,
                    SendMessageRequest(
                        content="Thanks everyone for checking in! Check the Help Board above if anyone can grab Tuesday's infusion ride."
                    ),
                )

        # 9. Seed Help Board items
        existing_helps = await HelpRequest.find(HelpRequest.care_circle_id == circle.id).to_list()
        if not existing_helps:
            await help_svc.create_request(
                mark,
                maya_circle_out.id,
                HelpRequestCreate(
                    title="Ride to Tuesday 9:00 AM Oncology Clinic",
                    category="ride",
                    notes="Pickup 8:15 AM from home",
                ),
            )
            await help_svc.create_request(
                maya,
                maya_circle_out.id,
                HelpRequestCreate(
                    title="Groceries & soft fruit drop-off",
                    category="groceries",
                ),
            )

        print("\n=== OncoCircle AI Demo Seeded Successfully ===")
        print(f"Password for all demo users: {DEMO_PASSWORD}\n")
        print("Accounts:")
        print("  1. maya   (Patient - Breast Cancer, Stage II, Cycle 2/4 Day 10 Nadir)")
        print("  2. mark   (Caregiver - Spouse, full Clinical + Family + Vault access)")
        print("  3. dr_rao (Clinician - Medical Oncologist, Clinical + Vault)")
        print("  4. liam   (Family Friend - isolated strictly to Family & Friends room)")
        print("  5. sara   (Peer Buddy - Breast Cancer survivor for 1:1 matching)")
        print("\nReady sample CBC file for Vault upload: docs/sample_cbc_report.txt")
    finally:
        await db.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed or reset OncoCircle AI demo data.")
    parser.add_argument("--reset", action="store_true", help="Clear Maya's Care Circle data and re-seed fresh")
    cli_args = parser.parse_args()
    asyncio.run(seed_demo(reset=cli_args.reset))
