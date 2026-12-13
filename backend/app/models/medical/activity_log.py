"""Daily patient activity, hydration, nutrition, sleep, and gentle movement log."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel

from backend.app.utils import utc_now


class ActivityLog(Document):
    """Patient daily wellness & activity telemetry entry."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    logged_by_id: PydanticObjectId
    recorded_at: datetime = Field(default_factory=utc_now)
    date_key: str = Field(..., max_length=10)
    water_ml: int = Field(default=0, ge=0, le=5000)
    steps: int = Field(default=0, ge=0, le=50000)
    movement_minutes: int = Field(default=0, ge=0, le=600)
    nutrition_status: Optional[Literal["full_meal", "small_snack", "fluids_only", "unable_to_eat"]] = None
    sleep_hours: Optional[float] = Field(default=None, ge=0.0, le=24.0)
    energy_score: Optional[int] = Field(default=None, ge=1, le=10)
    notes: Optional[str] = Field(default=None, max_length=500)

    class Settings:
        name = "activity_logs"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("date_key", pymongo.DESCENDING), ("recorded_at", pymongo.DESCENDING)],
                name="idx_activity_circle_date",
            ),
        ]
