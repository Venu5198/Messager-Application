"""Categorized medical lab, imaging, and pathology report document."""

from datetime import datetime
from typing import Literal, Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel

from backend.app.models.medical.care_circle import CancerLocalization
from backend.app.utils import utc_now


class BiomarkerItem(BaseModel):
    """Structured biomarker extracted from a clinical lab report."""

    name: str
    value: float
    unit: str = ""
    ref_range: str = ""
    flag: Literal["normal", "low", "high", "critical"] = "normal"


class MedicalReport(Document):
    """Uploaded clinical report with extracted biomarkers and plain-language AI summary."""

    care_circle_id: PydanticObjectId
    patient_id: PydanticObjectId
    uploaded_by_id: PydanticObjectId
    title: str = Field(..., min_length=1, max_length=160)
    category: Literal["cbc", "cmp", "pathology", "imaging", "discharge", "prescription", "other"] = "cbc"
    report_date: datetime = Field(default_factory=utc_now)
    original_filename: str = Field(..., max_length=255)
    stored_filename: str = Field(..., max_length=255)
    mime_type: str = Field(..., max_length=120)
    size: int = Field(..., ge=0)
    storage_path: str = Field(..., max_length=500)
    extracted_text: str = ""
    biomarkers: list[BiomarkerItem] = Field(default_factory=list)
    ai_plain_summary: Optional[str] = None
    doctor_questions: list[str] = Field(default_factory=list)
    cancer_localization: Optional[CancerLocalization] = None
    reviewed_by_id: Optional[PydanticObjectId] = None
    reviewed_by_name: Optional[str] = Field(default=None, max_length=100)
    reviewed_at: Optional[datetime] = None
    clinician_note: Optional[str] = Field(default=None, max_length=1000)
    hold_for_clinician_review: bool = False
    released_to_patient_at: Optional[datetime] = None
    released_by_name: Optional[str] = Field(default=None, max_length=100)
    disclaimer: str = (
        "Informational support only — not a medical diagnosis. Always review lab results and treatment changes with your oncology team."
    )
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "medical_reports"
        indexes = [
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("report_date", pymongo.DESCENDING)],
                name="idx_reports_circle_date",
            ),
            IndexModel(
                [("care_circle_id", pymongo.ASCENDING), ("category", pymongo.ASCENDING)],
                name="idx_reports_category",
            ),
        ]
