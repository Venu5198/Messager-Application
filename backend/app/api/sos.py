"""Emergency SOS and clinical triage queue API routes."""

from fastapi import APIRouter, Depends, Query, Request, status

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.medical import AlertResolveRequest, SosTriggerRequest, TriageAlertOut
from backend.app.services.medical.triage_service import TriageService

router = APIRouter(prefix="/api", tags=["triage-sos"])


@router.post("/sos", response_model=TriageAlertOut, status_code=status.HTTP_201_CREATED)
async def trigger_emergency_sos(
    payload: SosTriggerRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> TriageAlertOut:
    ip = request.client.host if request.client else None
    return await TriageService().trigger_sos(current_user, payload, ip_address=ip)


@router.get("/triage-alerts", response_model=list[TriageAlertOut])
async def list_triage_alerts(
    only_open: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
) -> list[TriageAlertOut]:
    return await TriageService().list_alerts_for_user(current_user, only_open=only_open)


@router.post("/alerts/{alert_id}/acknowledge", response_model=TriageAlertOut)
async def acknowledge_triage_alert(
    alert_id: str,
    current_user: User = Depends(get_current_user),
) -> TriageAlertOut:
    return await TriageService().acknowledge_alert(current_user, alert_id)


@router.post("/alerts/{alert_id}/resolve", response_model=TriageAlertOut)
async def resolve_triage_alert(
    alert_id: str,
    payload: AlertResolveRequest,
    current_user: User = Depends(get_current_user),
) -> TriageAlertOut:
    return await TriageService().resolve_alert(current_user, alert_id, payload)
