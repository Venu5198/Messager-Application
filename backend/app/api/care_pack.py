"""Cancer-specific daily check-in packs, ER emergency card, and visit summary routes."""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.medical import (
    DailyCheckinRequest,
    ErEmergencyCardOut,
    QuestionPackOut,
    VisitSummaryOut,
)
from backend.app.services.medical.care_pack_service import CarePackService

router = APIRouter(prefix="/api", tags=["care-pack"])


@router.get("/care-circles/{circle_id}/question-pack", response_model=QuestionPackOut)
async def get_cancer_question_pack(
    circle_id: str,
    current_user: User = Depends(get_current_user),
) -> QuestionPackOut:
    return await CarePackService().get_question_pack(current_user, circle_id)


@router.post("/care-circles/{circle_id}/daily-checkin")
async def submit_conversational_checkin(
    circle_id: str,
    payload: DailyCheckinRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await CarePackService().submit_daily_checkin(current_user, circle_id, payload)


@router.get("/care-circles/{circle_id}/er-card", response_model=ErEmergencyCardOut)
async def get_er_emergency_card(
    circle_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> ErEmergencyCardOut:
    ip = request.client.host if request.client else None
    return await CarePackService().get_er_emergency_card(current_user, circle_id, ip_address=ip)


@router.get("/care-circles/{circle_id}/visit-summary", response_model=VisitSummaryOut)
async def get_doctor_visit_summary(
    circle_id: str,
    request: Request,
    days: int = Query(default=28, ge=7, le=60),
    current_user: User = Depends(get_current_user),
) -> VisitSummaryOut:
    ip = request.client.host if request.client else None
    return await CarePackService().build_visit_summary(current_user, circle_id, days=days, ip_address=ip)


@router.get("/care-circles/{circle_id}/visit-summary/export")
async def export_doctor_visit_summary(
    circle_id: str,
    request: Request,
    days: int = Query(default=28, ge=7, le=60),
    current_user: User = Depends(get_current_user),
) -> Response:
    ip = request.client.host if request.client else None
    summary = await CarePackService().build_visit_summary(current_user, circle_id, days=days, ip_address=ip)
    return Response(
        content=summary.printable_markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="oncocircle-visit-summary-{days}d.md"'},
    )
