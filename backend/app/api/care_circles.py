"""CareCircle management, consent settings, audit logs, and WebRTC ICE config routes."""

from fastapi import APIRouter, Depends, Query, Request, status

from backend.app.config import get_settings
from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.medical import (
    CareCircleCreateRequest,
    CareCircleMemberRequest,
    CareCircleOut,
    CareCircleUpdateRequest,
    ConsentUpdateRequest,
    PhiAuditLogOut,
    RtcConfigOut,
)
from backend.app.services.medical.audit_service import AuditService
from backend.app.services.medical.care_circle_service import CareCircleService

router = APIRouter(prefix="/api", tags=["care-circles"])


@router.get("/care-circles/me", response_model=list[CareCircleOut])
async def list_my_care_circles(current_user: User = Depends(get_current_user)) -> list[CareCircleOut]:
    return await CareCircleService().list_my_circles(current_user)


@router.post("/care-circles", response_model=CareCircleOut, status_code=status.HTTP_201_CREATED)
async def create_or_update_care_circle(
    payload: CareCircleCreateRequest,
    current_user: User = Depends(get_current_user),
) -> CareCircleOut:
    return await CareCircleService().create_or_update_circle(current_user, payload)


@router.get("/care-circles/{circle_id}", response_model=CareCircleOut)
async def get_care_circle(
    circle_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> CareCircleOut:
    svc = CareCircleService()
    circle = await svc.require_access(
        current_user,
        circle_id,
        scope="general",
        audit_action="view_care_circle",
        ip_address=request.client.host if request.client else None,
    )
    return await svc.to_out(circle)


@router.patch("/care-circles/{circle_id}", response_model=CareCircleOut)
async def update_care_circle(
    circle_id: str,
    payload: CareCircleUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> CareCircleOut:
    return await CareCircleService().update_circle(current_user, circle_id, payload)


@router.post("/care-circles/{circle_id}/members", response_model=CareCircleOut)
async def add_care_circle_member(
    circle_id: str,
    payload: CareCircleMemberRequest,
    current_user: User = Depends(get_current_user),
) -> CareCircleOut:
    return await CareCircleService().add_member(current_user, circle_id, payload)


@router.delete("/care-circles/{circle_id}/members/{member_user_id}", response_model=CareCircleOut)
async def remove_care_circle_member(
    circle_id: str,
    member_user_id: str,
    current_user: User = Depends(get_current_user),
) -> CareCircleOut:
    return await CareCircleService().remove_member(current_user, circle_id, member_user_id)


@router.patch("/care-circles/{circle_id}/consent", response_model=CareCircleOut)
async def update_care_circle_consent(
    circle_id: str,
    payload: ConsentUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> CareCircleOut:
    return await CareCircleService().update_consent(current_user, circle_id, payload)


@router.get("/care-circles/{circle_id}/audit-logs", response_model=list[PhiAuditLogOut])
async def get_care_circle_audit_logs(
    circle_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
) -> list[PhiAuditLogOut]:
    circle = await CareCircleService().require_access(current_user, circle_id)
    return await AuditService().list_for_circle(circle.id, limit=limit)


@router.get("/rtc-config", response_model=RtcConfigOut)
async def get_rtc_config(_current_user: User = Depends(get_current_user)) -> RtcConfigOut:
    settings = get_settings()
    servers: list[dict[str, object]] = []
    stun = [s.strip() for s in settings.rtc_stun_urls.split(",") if s.strip()]
    if stun:
        servers.append({"urls": stun})
    turn = [s.strip() for s in settings.rtc_turn_urls.split(",") if s.strip()]
    if turn:
        turn_entry: dict[str, object] = {"urls": turn}
        if settings.rtc_turn_username:
            turn_entry["username"] = settings.rtc_turn_username
        if settings.rtc_turn_credential:
            turn_entry["credential"] = settings.rtc_turn_credential
        servers.append(turn_entry)
    return RtcConfigOut(iceServers=servers)
