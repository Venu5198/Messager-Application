"""Daily patient activity monitoring, inline chat quick-logs, and verified comfort tips routes."""

from fastapi import APIRouter, Depends, Query, Response, status

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.medical import (
    ActivityLogCreate,
    ActivityLogOut,
    ActivitySummaryOut,
    InlineQuickLogRequest,
)
from backend.app.services.medical.activity_service import ActivityService
from backend.app.services.medical.comfort_service import ComfortService

router = APIRouter(prefix="/api", tags=["activity-wellness"])


@router.post("/care-circles/{circle_id}/activities", response_model=ActivityLogOut, status_code=status.HTTP_201_CREATED)
async def create_activity_log(
    circle_id: str,
    payload: ActivityLogCreate,
    current_user: User = Depends(get_current_user),
) -> ActivityLogOut:
    return await ActivityService().log_activity(current_user, circle_id, payload)


@router.get("/care-circles/{circle_id}/activities", response_model=list[ActivityLogOut])
async def list_activity_logs(
    circle_id: str,
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
) -> list[ActivityLogOut]:
    return await ActivityService().list_activities(current_user, circle_id, limit=limit)


@router.get("/care-circles/{circle_id}/activities/summary", response_model=ActivitySummaryOut)
async def get_daily_activity_summary(
    circle_id: str,
    current_user: User = Depends(get_current_user),
) -> ActivitySummaryOut:
    return await ActivityService().get_daily_summary(current_user, circle_id)


@router.post("/care-circles/{circle_id}/quick-log")
async def inline_chat_quick_log(
    circle_id: str,
    payload: InlineQuickLogRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    return await ActivityService().inline_quick_log(current_user, circle_id, payload)


@router.get("/comfort-tips")
async def get_verified_comfort_tips(
    response: Response,
    topic: str = Query(default="general"),
    _current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    response.headers["Cache-Control"] = "public, max-age=3600"
    return ComfortService.get_tips(topic)
