"""Oncology treatment cycle and appointment timeline document."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel

from backend.app.utils import utc_now


class TreatmentCycle(Document):
    """Tracks chemotherapy, radiation, immunotherapy, or surgical follow-up cycles."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    created_by_id: PydanticObjectId
    modality: Literal["chemotherapy", "radiation", "immunotherapy", "targeted", "surgery", "followup"] = "chemotherapy"
    regimen_name: str = Field(..., min_length=1, max_length=120)
    cycle_number: int = Field(default=1, ge=1, le=99)
    total_cycles: int = Field(default=6, ge=1, le=99)
    start_date: datetime = Field(default_factory=utc_now)
    cycle_length_days: int = Field(default=21, ge=1, le=180)
    next_infusion_at: Optional[datetime] = None
    location: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=1000)
    status: Literal["active", "completed", "paused"] = "active"
    clearance_status: Literal["pending", "cleared", "deferred"] = "pending"
    cleared_by_id: Optional[PydanticObjectId] = None
    cleared_by_name: Optional[str] = Field(default=None, max_length=100)
    cleared_at: Optional[datetime] = None
    defer_reason: Optional[str] = Field(default=None, max_length=400)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "treatment_cycles"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("status", pymongo.ASCENDING)],
                name="idx_cycles_circle_status",
            ),
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("status", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
                name="idx_cycles_circle_status_created",
            ),
            IndexModel([("next_infusion_at", pymongo.ASCENDING)], name="idx_cycles_next_infusion"),
        ]
