"""Hospital Operations REST API routes: e-Rx, pharmacy refills, OPD queue tokens, and lab sample tracking."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import HTMLResponse

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.clinician import ClinicalOrderOut
from backend.app.schemas.hospital_ops import (
    AdminQueueItemOut,
    EPrescriptionCreateRequest,
    EPrescriptionOut,
    LabSampleBookingRequest,
    QueueUpdateRequest,
    RescheduleRequest,
    RxRefillDecisionRequest,
    RxRefillRequest,
)
from backend.app.schemas.medical import AppointmentOut
from backend.app.services.medical.hospital_ops_service import HospitalOpsService

router = APIRouter(prefix="/api", tags=["hospital-ops"])


@router.post(
    "/care-circles/{circle_id}/prescriptions",
    response_model=EPrescriptionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_eprescription(
    circle_id: str,
    payload: EPrescriptionCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> EPrescriptionOut:
    ip = request.client.host if request.client else None
    return await HospitalOpsService().create_prescription(current_user, circle_id, payload, ip_address=ip)


@router.get("/care-circles/{circle_id}/prescriptions", response_model=list[EPrescriptionOut])
async def list_eprescriptions(
    circle_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> list[EPrescriptionOut]:
    ip = request.client.host if request.client else None
    return await HospitalOpsService().list_prescriptions(current_user, circle_id, ip_address=ip)


@router.get("/prescriptions/refills/pending", response_model=list[EPrescriptionOut])
async def list_pending_refills(
    current_user: User = Depends(get_current_user),
) -> list[EPrescriptionOut]:
    return await HospitalOpsService().list_all_refill_requests(current_user)


@router.get("/prescriptions/{rx_id}/printable", response_class=HTMLResponse)
async def get_printable_prescription(
    rx_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    ip = request.client.host if request.client else None
    doc_html = await HospitalOpsService().render_printable_rx(current_user, rx_id, ip_address=ip)
    return HTMLResponse(content=doc_html)


@router.post("/prescriptions/{rx_id}/refill", response_model=EPrescriptionOut)
async def request_rx_refill(
    rx_id: str,
    payload: RxRefillRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> EPrescriptionOut:
    ip = request.client.host if request.client else None
    return await HospitalOpsService().request_refill(current_user, rx_id, payload, ip_address=ip)


@router.patch("/prescriptions/{rx_id}/refill", response_model=EPrescriptionOut)
async def decide_rx_refill(
    rx_id: str,
    payload: RxRefillDecisionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> EPrescriptionOut:
    ip = request.client.host if request.client else None
    return await HospitalOpsService().decide_refill(current_user, rx_id, payload, ip_address=ip)


@router.post("/appointments/{appointment_id}/reschedule", response_model=AppointmentOut)
async def request_appointment_reschedule(
    appointment_id: str,
    payload: RescheduleRequest,
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    return await HospitalOpsService().request_reschedule(current_user, appointment_id, payload)


@router.patch("/appointments/{appointment_id}/queue", response_model=AppointmentOut)
async def update_appointment_queue(
    appointment_id: str,
    payload: QueueUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    return await HospitalOpsService().update_queue(current_user, appointment_id, payload)


@router.get("/admin/queue", response_model=list[AdminQueueItemOut])
async def list_hospital_queue(
    current_user: User = Depends(get_current_user),
) -> list[AdminQueueItemOut]:
    return await HospitalOpsService().list_hospital_queue(current_user)


@router.post(
    "/care-circles/{circle_id}/lab-bookings",
    response_model=ClinicalOrderOut,
    status_code=status.HTTP_201_CREATED,
)
async def book_lab_sample(
    circle_id: str,
    payload: LabSampleBookingRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> ClinicalOrderOut:
    ip = request.client.host if request.client else None
    return await HospitalOpsService().book_lab_sample(current_user, circle_id, payload, ip_address=ip)


@router.get("/care-circles/{circle_id}/lab-bookings", response_model=list[ClinicalOrderOut])
async def list_lab_sample_bookings(
    circle_id: str,
    current_user: User = Depends(get_current_user),
) -> list[ClinicalOrderOut]:
    return await HospitalOpsService().list_lab_orders(current_user, circle_id)
