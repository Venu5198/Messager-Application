"""Medication schedule and adherence log documents."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel

from backend.app.utils import utc_now


class Medication(Document):
    """Configured medication or supportive oncology treatment."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    created_by_id: PydanticObjectId
    name: str = Field(..., min_length=1, max_length=120)
    dosage: str = Field(..., min_length=1, max_length=80)
    schedule_times: list[str] = Field(default_factory=lambda: ["08:00"])
    frequency_type: Literal["daily", "cycle_days", "prn"] = "daily"
    instructions: Optional[str] = Field(default=None, max_length=300)
    is_critical: bool = False
    active: bool = True
    last_reminded_slot: Optional[str] = None
    last_escalated_slot: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "medications"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("active", pymongo.ASCENDING)],
                name="idx_meds_circle_active",
            ),
            IndexModel([("active", pymongo.ASCENDING)], name="idx_meds_active"),
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("active", pymongo.ASCENDING), ("name", pymongo.ASCENDING)],
                name="idx_meds_circle_active_name",
            ),
        ]


class MedicationLog(Document):
    """Per-dose medication adherence entry."""

    medication_id: PydanticObjectId
    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    medication_name: str = Field(..., max_length=120)
    slot_key: Optional[str] = Field(default=None, max_length=32)
    scheduled_for: datetime = Field(default_factory=utc_now)
    status: Literal["taken", "skipped", "snoozed", "missed"] = "taken"
    acted_at: datetime = Field(default_factory=utc_now)
    acted_by_id: PydanticObjectId
    skip_reason: Optional[str] = Field(default=None, max_length=300)

    class Settings:
        name = "medication_logs"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("acted_at", pymongo.DESCENDING)],
                name="idx_medlogs_circle_acted",
            ),
            IndexModel(
                [("medication_id", pymongo.ASCENDING), ("slot_key", pymongo.ASCENDING)],
                name="idx_medlogs_med_slot",
            ),
            IndexModel(
                [("medication_id", pymongo.ASCENDING), ("acted_at", pymongo.DESCENDING)],
                name="idx_medlogs_med_acted",
            ),
        ]
