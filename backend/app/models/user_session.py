"""User session MongoDB document model."""

from datetime import datetime, timezone
from typing import Optional

import pymongo
from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import IndexModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserSession(Document):
    """Authenticated user session stored with hashed opaque token."""

    user_id: PydanticObjectId
    token_hash: str
    device_info: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    expires_at: datetime
    revoked_at: Optional[datetime] = None

    class Settings:
        name = "user_sessions"
        indexes = [
            IndexModel([("token_hash", pymongo.ASCENDING)], unique=True, name="idx_sessions_token_hash_unique"),
            IndexModel(
                [("user_id", pymongo.ASCENDING), ("revoked_at", pymongo.ASCENDING), ("expires_at", pymongo.ASCENDING)],
                name="idx_sessions_user_active",
            ),
            IndexModel([("expires_at", pymongo.ASCENDING)], expireAfterSeconds=0, name="idx_sessions_ttl"),
        ]
