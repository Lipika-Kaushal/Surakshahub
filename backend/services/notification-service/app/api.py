from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas import NotificationOut, NotificationPage
from app.service import NotificationService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])
service = NotificationService()
user_roles = require_roles(Role.CLIENT, Role.ADMIN)


@router.get("/mine", response_model=NotificationPage)
def my_notifications(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: Principal = Depends(user_roles),
    session: Session = Depends(get_session),
) -> NotificationPage:
    return service.mine(session, principal, limit, offset)


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str,
    principal: Principal = Depends(user_roles),
    session: Session = Depends(get_session),
) -> NotificationOut:
    return service.mark_read(session, principal, notification_id)
