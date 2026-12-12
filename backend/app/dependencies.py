"""FastAPI dependencies for authentication, authorization, and rate limiting."""

import time
from collections import defaultdict, deque
from typing import Deque, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.config import get_settings
from backend.app.models.user import User
from backend.app.services.auth_service import AuthService

SESSION_COOKIE_NAME = "lan_session"
_bearer_scheme = HTTPBearer(auto_error=False)


class InMemoryRateLimiter:
    """Simple sliding-window rate limiter keyed by client IP and route bucket."""

    def __init__(self) -> None:
        self._hits: dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please slow down and try again.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def rate_limit(bucket_name: str, max_requests: int, window_seconds: int):
    """Dependency factory enforcing per-IP sliding-window rate limits."""

    async def _dependency(request: Request) -> None:
        client_host = request.client.host if request.client else "unknown"
        rate_limiter.check(f"{bucket_name}:{client_host}", max_requests, window_seconds)

    return _dependency


def extract_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Optional[str]:
    """Extract session token from Bearer header first, falling back to HttpOnly cookie."""
    if credentials and credentials.scheme.lower() == "bearer" and credentials.credentials:
        return credentials.credentials.strip()
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


async def get_current_user(
    token: Optional[str] = Depends(extract_token),
) -> User:
    """Validate session token and return the authenticated active User."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    auth_service = AuthService()
    user = await auth_service.validate_token(token)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_token(
    token: Optional[str] = Depends(extract_token),
) -> str:
    """Return raw validated token string for logout or current-session checks."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return token
