"""Symptom check-in and clinical trend API routes."""

from fastapi import APIRouter, Depends, Query, Request, status

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.medical import SymptomLogCreateRequest, SymptomLogOut
from backend.app.services.medical.triage_service import TriageService

router = APIRouter(prefix="/api", tags=["symptoms"])


@router.post("/symptoms", response_model=SymptomLogOut, status_code=status.HTTP_201_CREATED)
async def create_symptom_log(
    payload: SymptomLogCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> SymptomLogOut:
    ip = request.client.host if request.client else None
    return await TriageService().log_symptom(current_user, payload, ip_address=ip)


@router.get("/care-circles/{circle_id}/symptoms", response_model=list[SymptomLogOut])
async def list_circle_symptoms(
    circle_id: str,
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
) -> list[SymptomLogOut]:
    ip = request.client.host if request.client else None
    return await TriageService().list_symptoms(current_user, circle_id, limit=limit, ip_address=ip)
