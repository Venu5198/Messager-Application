"""Treatment cycles, chemotherapy timeline, and medication adherence routes."""

from fastapi import APIRouter, Depends, status

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.medical import (
    MedicationCreateRequest,
    MedicationLogCreateRequest,
    MedicationLogOut,
    MedicationOut,
    TreatmentCycleCreateRequest,
    TreatmentCycleOut,
    TreatmentCycleUpdateRequest,
)
from backend.app.services.medical.medication_service import MedicationService

router = APIRouter(prefix="/api", tags=["treatments-meds"])


@router.get("/care-circles/{circle_id}/cycles", response_model=list[TreatmentCycleOut])
async def list_treatment_cycles(
    circle_id: str,
    current_user: User = Depends(get_current_user),
) -> list[TreatmentCycleOut]:
    return await MedicationService().list_cycles(current_user, circle_id)


@router.post(
    "/care-circles/{circle_id}/cycles",
    response_model=TreatmentCycleOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_treatment_cycle(
    circle_id: str,
    payload: TreatmentCycleCreateRequest,
    current_user: User = Depends(get_current_user),
) -> TreatmentCycleOut:
    return await MedicationService().create_cycle(current_user, circle_id, payload)


@router.patch("/cycles/{cycle_id}", response_model=TreatmentCycleOut)
async def update_treatment_cycle(
    cycle_id: str,
    payload: TreatmentCycleUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> TreatmentCycleOut:
    return await MedicationService().update_cycle(current_user, cycle_id, payload)


@router.get("/care-circles/{circle_id}/medications", response_model=list[MedicationOut])
async def list_medications(
    circle_id: str,
    current_user: User = Depends(get_current_user),
) -> list[MedicationOut]:
    return await MedicationService().list_medications(current_user, circle_id)


@router.post(
    "/care-circles/{circle_id}/medications",
    response_model=MedicationOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_medication(
    circle_id: str,
    payload: MedicationCreateRequest,
    current_user: User = Depends(get_current_user),
) -> MedicationOut:
    return await MedicationService().create_medication(current_user, circle_id, payload)


@router.post(
    "/medications/{med_id}/log",
    response_model=MedicationLogOut,
    status_code=status.HTTP_201_CREATED,
)
async def log_medication_dose(
    med_id: str,
    payload: MedicationLogCreateRequest,
    current_user: User = Depends(get_current_user),
) -> MedicationLogOut:
    return await MedicationService().log_dose(current_user, med_id, payload)


@router.delete("/medications/{med_id}")
async def deactivate_medication(
    med_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    return await MedicationService().deactivate_medication(current_user, med_id)
