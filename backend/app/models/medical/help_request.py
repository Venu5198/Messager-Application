"""Family & caregiver practical Help Request Board document model."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel

from backend.app.utils import utc_now


class HelpRequest(Document):
    """Practical day-to-day support request (rides, meals, groceries, errands)."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    created_by_id: PydanticObjectId
    title: str = Field(..., min_length=2, max_length=140)
    category: Literal["ride", "meal", "groceries", "errand", "other"] = "errand"
    needed_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    status: Literal["open", "claimed", "completed"] = "open"
    claimed_by_id: Optional[PydanticObjectId] = None
    claimed_by_name: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "help_requests"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("status", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
                name="idx_help_circle_status_created",
            ),
        ]
