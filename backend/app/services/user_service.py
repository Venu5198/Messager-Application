"""User lookup and profile service."""

from typing import Optional

from fastapi import HTTPException, status

from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.auth import UserSummary
from backend.app.schemas.user import UpdateProfileRequest
from backend.app.services.auth_service import AuthService
from backend.app.utils import parse_object_id


class UserService:
    """Manages user listing, lookup, and profile updates."""

    def __init__(self) -> None:
        self.user_repo = UserRepository()
        self.auth_service = AuthService()

    async def list_users(self, current_user: User, query: Optional[str] = None) -> list[UserSummary]:
        users = await self.user_repo.list_users(query=query)
        return [self.auth_service.to_user_summary(u) for u in users if u.id != current_user.id]

    async def get_user(self, user_id_str: str) -> UserSummary:
        oid = parse_object_id(user_id_str, "user_id")
        user = await self.user_repo.get_by_id(oid)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return self.auth_service.to_user_summary(user)

    async def update_profile(self, current_user: User, payload: UpdateProfileRequest) -> UserSummary:
        if payload.display_name is not None:
            current_user.display_name = payload.display_name
        if payload.avatar is not None:
            current_user.avatar = payload.avatar.strip() or None
        if payload.bio is not None:
            current_user.bio = payload.bio.strip() or None
        await current_user.save()
        return self.auth_service.to_user_summary(current_user)
