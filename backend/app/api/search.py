"""Message search API route."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query

from backend.app.dependencies import get_current_user
from backend.app.models.user import User
from backend.app.schemas.message import SearchMessagePageOut
from backend.app.services.search_service import SearchService

router = APIRouter(prefix="/api/messages", tags=["search"])


@router.get("/search", response_model=SearchMessagePageOut)
async def search_messages(
    q: str = Query(..., min_length=1, max_length=200),
    conversation_id: Optional[str] = Query(default=None),
    sender_id: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
) -> SearchMessagePageOut:
    return await SearchService().search_messages(
        current_user,
        q=q,
        conversation_id_str=conversation_id,
        sender_id_str=sender_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        limit=limit,
    )
