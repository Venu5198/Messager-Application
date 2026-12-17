"""Symptom and vitals log document for cancer patients."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel

from backend.app.utils import utc_now


class BodyMapEntry(BaseModel):
    """Single clickable body-region symptom entry."""

    region_code: str = Field(..., min_length=1, max_length=40)
    region_label: str = Field(..., min_length=1, max_length=80)
    symptom_type: Literal["pain", "neuropathy", "rash", "swelling"] = "pain"
    severity: int = Field(default=5, ge=1, le=10)


class SymptomLog(Document):
    """Structured daily symptom, vitals, and side-effect check-in."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    logged_by_id: PydanticObjectId
    recorded_at: datetime = Field(default_factory=utc_now)
    temperature_c: Optional[float] = Field(default=None, ge=33.0, le=43.0)
    spo2: Optional[int] = Field(default=None, ge=50, le=100)
    heart_rate: Optional[int] = Field(default=None, ge=30, le=240)
    systolic_bp: Optional[int] = Field(default=None, ge=50, le=260)
    diastolic_bp: Optional[int] = Field(default=None, ge=30, le=160)
    weight_kg: Optional[float] = Field(default=None, ge=15.0, le=300.0)
    urine_output_ml: Optional[int] = Field(default=None, ge=0, le=10000)
    pain_score: int = Field(default=0, ge=0, le=10)
    nausea_score: int = Field(default=0, ge=0, le=10)
    fatigue_score: int = Field(default=0, ge=0, le=10)
    neuropathy_score: int = Field(default=0, ge=0, le=10)
    appetite_score: int = Field(default=5, ge=0, le=10)
    mood_score: int = Field(default=5, ge=0, le=10)
    distress_score: Optional[int] = Field(default=None, ge=0, le=10)
    distress_factors: list[str] = Field(default_factory=list)
    hydration_ml: Optional[int] = Field(default=None, ge=0, le=10000)
    red_flags: list[str] = Field(default_factory=list)
    stools_per_day: Optional[int] = Field(default=None, ge=0, le=40)
    oral_intake: Optional[Literal["normal", "reduced", "liquids_only", "unable"]] = None
    adl_impact: Optional[Literal["none", "mild_iadl", "self_care_limited", "urgent"]] = None
    body_map_entries: list[BodyMapEntry] = Field(default_factory=list)
    ctcae_grades: dict[str, int] = Field(default_factory=dict)
    notes: Optional[str] = Field(default=None, max_length=2000)
    voice_attachment_id: Optional[PydanticObjectId] = None
    triage_level: Literal["green", "amber", "red"] = "green"
    triage_reasons: list[str] = Field(default_factory=list)

    class Settings:
        name = "symptom_logs"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("recorded_at", pymongo.DESCENDING)],
                name="idx_symptoms_circle_recorded",
            ),
            IndexModel(
                [("triage_level", pymongo.ASCENDING), ("recorded_at", pymongo.DESCENDING)],
                name="idx_symptoms_triage_level",
            ),
        ]
