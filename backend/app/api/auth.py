"""Authentication and active session API routes."""

from fastapi import APIRouter, Depends, Request, Response, status

from backend.app.config import get_settings
from backend.app.dependencies import SESSION_COOKIE_NAME, get_current_token, get_current_user, rate_limit
from backend.app.models.user import User
from backend.app.schemas.auth import AuthResponse, ClaimAccountRequest, LoginRequest, RegisterRequest, SessionInfo, UserSummary
from backend.app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("auth_register", max_requests=20, window_seconds=60))],
)
async def register(payload: RegisterRequest, request: Request, response: Response) -> AuthResponse:
    service = AuthService()
    device_info = request.headers.get("user-agent")
    auth_res = await service.register(payload, device_info=device_info)
    _set_session_cookie(response, auth_res.access_token)
    return auth_res


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit("auth_login", max_requests=30, window_seconds=60))],
)
async def login(payload: LoginRequest, request: Request, response: Response) -> AuthResponse:
    service = AuthService()
    device_info = request.headers.get("user-agent")
    auth_res = await service.login(payload, device_info=device_info)
    _set_session_cookie(response, auth_res.access_token)
    return auth_res


@router.post(
    "/claim",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit("auth_claim", max_requests=20, window_seconds=60))],
)
async def claim_account(payload: ClaimAccountRequest, request: Request, response: Response) -> AuthResponse:
    service = AuthService()
    device_info = request.headers.get("user-agent")
    auth_res = await service.claim_patient_account(payload, device_info=device_info)
    _set_session_cookie(response, auth_res.access_token)
    return auth_res


@router.post("/logout")
async def logout(
    response: Response,
    token: str = Depends(get_current_token),
    _user: User = Depends(get_current_user),
) -> dict[str, str]:
    service = AuthService()
    await service.logout(token)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"status": "logged_out"}


@router.get("/me", response_model=UserSummary)
async def me(current_user: User = Depends(get_current_user)) -> UserSummary:
    return AuthService().to_user_summary(current_user)


@router.get("/sessions", response_model=list[SessionInfo])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    token: str = Depends(get_current_token),
) -> list[SessionInfo]:
    return await AuthService().list_sessions(current_user.id, token)


@router.delete("/sessions/{session_id}")
async def revoke_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    await AuthService().revoke_session(current_user.id, session_id)
    return {"status": "revoked"}
