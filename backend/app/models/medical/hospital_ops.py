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
            IndexModel([("rx_number", pymongo.ASCENDING)], unique=True, name="idx_rx_number_unique"),
        ]
