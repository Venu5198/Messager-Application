"""Pydantic schemas for Hospital Operations (e-Rx, OPD Queue, Lab Sample Tracking)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class RxMedicationItemSchema(BaseModel):
    drug_name: str = Field(..., min_length=1, max_length=120)
    strength: str = Field(default="", max_length=60)
    frequency_code: str = Field(default="1-0-1", max_length=32)
    timing: str = Field(default="After Food", max_length=60)
    duration_days: int = Field(default=7, ge=1, le=365)
    instructions: Optional[str] = Field(default=None, max_length=300)
    allergy_conflict: Optional[str] = None


class EPrescriptionCreateRequest(BaseModel):
    items: list[RxMedicationItemSchema] = Field(..., min_length=1, max_length=20)
    doctor_reg_no: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=1000)
    sync_to_meds: bool = True
    notify_clinical_room: bool = True


class EPrescriptionOut(BaseModel):
    id: str
    rx_number: str
    care_circle_id: str
    patient_id: str
    patient_name: Optional[str] = None
    prescribed_by_id: str
    doctor_name: str
    doctor_specialty: Optional[str] = None
    doctor_reg_no: Optional[str] = None
    diagnosis_snapshot: Optional[str] = None
    items: list[RxMedicationItemSchema]
    allergy_warnings: list[str] = Field(default_factory=list)
    notes: Optional[str] = None
    status: str
    refill_status: str = "none"
    refill_requested_at: Optional[datetime] = None
    refill_note: Optional[str] = None
    refill_updated_at: Optional[datetime] = None
    issued_at: datetime


class RxRefillRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=300)


class RxRefillDecisionRequest(BaseModel):
    refill_status: Literal["approved", "dispensed", "declined"]
    note: Optional[str] = Field(default=None, max_length=300)


class QueueUpdateRequest(BaseModel):
    status: Optional[Literal["requested", "scheduled", "rescheduled", "completed", "cancelled"]] = None
    scheduled_at: Optional[datetime] = None
    queue_token: Optional[str] = Field(default=None, max_length=24)
    queue_stage: Optional[Literal["none", "checked_in", "vitals_done", "with_doctor", "in_chair", "completed"]] = None
    chair_or_room: Optional[str] = Field(default=None, max_length=60)
    estimated_wait_min: Optional[int] = Field(default=None, ge=0, le=600)
    prep_notes: Optional[str] = Field(default=None, max_length=500)


class RescheduleRequest(BaseModel):
    requested_slot_at: datetime
    reason: Optional[str] = Field(default=None, max_length=300)


class AdminQueueItemOut(BaseModel):
    appointment_id: str
    care_circle_id: str
    patient_id: str
    patient_name: str
    title: str
    appointment_type: str
    scheduled_at: datetime
    requested_slot_at: Optional[datetime] = None
    reschedule_reason: Optional[str] = None
    status: str
    queue_token: Optional[str] = None
    queue_stage: str = "none"
    chair_or_room: Optional[str] = None
    estimated_wait_min: Optional[int] = None


class LabSampleBookingRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=180)
    sample_mode: Literal["hospital_lab", "home_collection"] = "hospital_lab"
    collection_slot_at: Optional[datetime] = None
    collection_address: Optional[str] = Field(default=None, max_length=240)
    instructions: Optional[str] = Field(default=None, max_length=500)
