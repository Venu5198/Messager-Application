"""Hospital operations document models: e-Prescriptions, Billing/Insurance, and Discharge Summaries."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel

from backend.app.utils import utc_now


class RxMedicationItem(BaseModel):
    """Single prescribed drug line inside a structured Hospital e-Prescription."""

    drug_name: str = Field(..., min_length=1, max_length=120)
    strength: str = Field(default="", max_length=60)
    frequency_code: str = Field(default="1-0-1", max_length=32)
    timing: str = Field(default="After Food", max_length=60)
    duration_days: int = Field(default=7, ge=1, le=365)
    instructions: Optional[str] = Field(default=None, max_length=300)
    allergy_conflict: Optional[str] = Field(default=None, max_length=160)


class EPrescription(Document):
    """Structured hospital e-Prescription with allergy checks, printable output, and refill workflow."""

    rx_number: str = Field(..., min_length=4, max_length=40)
    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    prescribed_by_id: PydanticObjectId
    doctor_name: str = Field(..., min_length=1, max_length=120)
    doctor_specialty: Optional[str] = Field(default="Medical Oncology", max_length=120)
    doctor_reg_no: Optional[str] = Field(default=None, max_length=60)
    diagnosis_snapshot: Optional[str] = Field(default=None, max_length=240)
    items: list[RxMedicationItem] = Field(default_factory=list)
    allergy_warnings: list[str] = Field(default_factory=list)
    notes: Optional[str] = Field(default=None, max_length=1000)
    status: Literal["active", "completed", "cancelled"] = "active"
    refill_status: Literal["none", "requested", "approved", "dispensed", "declined"] = "none"
    refill_requested_at: Optional[datetime] = None
    refill_note: Optional[str] = Field(default=None, max_length=300)
    refill_updated_at: Optional[datetime] = None
    issued_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "eprescriptions"
        indexes = [
            IndexModel([("care_circle_id", pymongo.ASCENDING), ("issued_at", pymongo.DESCENDING)], name="idx_rx_circle_issued"),
            IndexModel([("care_circle_id", pymongo.ASCENDING), ("refill_status", pymongo.ASCENDING), ("issued_at", pymongo.DESCENDING)], name="idx_rx_circle_refill_issued"),
            IndexModel([("rx_number", pymongo.ASCENDING)], unique=True, name="idx_rx_number_unique"),
        ]


class BillingLedgerItem(Document):
    """Hospital billing estimate, itemized invoice, smart-card deposit, or paid receipt."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    created_by_id: PydanticObjectId
    item_type: Literal["estimate", "invoice", "deposit", "receipt"] = "invoice"
    title: str = Field(..., min_length=2, max_length=160)
    category: Literal["chemo", "lab", "imaging", "admission", "pharmacy", "consultation", "other"] = "chemo"
    amount: float = Field(..., ge=0, le=50000000)
    paid_amount: float = Field(default=0.0, ge=0, le=50000000)
    currency: str = Field(default="INR", max_length=8)
    payment_status: Literal["estimated", "pending", "partial", "paid", "covered_by_insurance"] = "pending"
    receipt_number: Optional[str] = Field(default=None, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=400)
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "billing_records"
        indexes = [
            IndexModel([("care_circle_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)], name="idx_billing_circle_created"),
        ]


class InsurancePreAuth(Document):
    """Cashless insurance, TPA, or government oncology scheme pre-authorization tracker."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    updated_by_id: PydanticObjectId
    insurer_name: str = Field(..., min_length=2, max_length=140)
    policy_number: str = Field(..., min_length=2, max_length=80)
    tpa_name: Optional[str] = Field(default=None, max_length=120)
    scheme_name: Optional[str] = Field(default="Cashless TPA", max_length=120)
    requested_amount: float = Field(..., ge=0, le=50000000)
    approved_amount: float = Field(default=0.0, ge=0, le=50000000)
    status: Literal["not_submitted", "submitted", "query_raised", "approved", "rejected", "disbursed"] = "submitted"
    reference_no: Optional[str] = Field(default=None, max_length=80)
    remarks: Optional[str] = Field(default=None, max_length=500)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "insurance_preauths"
        indexes = [
            IndexModel([("care_circle_id", pymongo.ASCENDING), ("updated_at", pymongo.DESCENDING)], name="idx_preauth_circle_updated"),
        ]


class DischargeSummary(Document):
    """Structured hospital inpatient/daycare admission & discharge summary."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    authored_by_id: PydanticObjectId
    admission_type: Literal["inpatient", "daycare_chemo", "emergency", "surgery"] = "daycare_chemo"
    admitted_at: datetime
    discharged_at: datetime
    attending_doctor: str = Field(..., min_length=2, max_length=120)
    final_diagnosis: str = Field(..., min_length=2, max_length=240)
    procedures_done: Optional[str] = Field(default=None, max_length=1500)
    hospital_course: str = Field(..., min_length=4, max_length=4000)
    discharge_vitals: Optional[str] = Field(default=None, max_length=300)
    home_care_instructions: str = Field(..., min_length=4, max_length=2500)
    red_flag_warnings: Optional[str] = Field(default=None, max_length=1000)
    next_review_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "discharge_summaries"
        indexes = [
            IndexModel([("care_circle_id", pymongo.ASCENDING), ("discharged_at", pymongo.DESCENDING)], name="idx_discharge_circle_date"),
        ]


class TumorBoardConsensus(Document):
    """Multidisciplinary Virtual Tumor Board consensus plan incorporating patient preferences (TMC-Navya style)."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    authored_by_id: PydanticObjectId
    board_title: str = Field(..., min_length=2, max_length=180)
    medical_oncology_view: Optional[str] = Field(default=None, max_length=1000)
    surgical_oncology_view: Optional[str] = Field(default=None, max_length=1000)
    radiation_oncology_view: Optional[str] = Field(default=None, max_length=1000)
    consensus_plan: str = Field(..., min_length=4, max_length=3000)
    patient_constraints: Optional[str] = Field(default=None, max_length=600)
    evidence_summary: Optional[str] = Field(default=None, max_length=1000)
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "tumor_board_notes"
        indexes = [
            IndexModel([("care_circle_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)], name="idx_tb_circle_created"),
        ]
