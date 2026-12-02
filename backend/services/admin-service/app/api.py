from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas import AuditPage, Dashboard
from app.service import AdminService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
service = AdminService()
admin_only = require_roles(Role.ADMIN)


@router.get("/dashboard", response_model=Dashboard)
def dashboard(
    _: Principal = Depends(admin_only), session: Session = Depends(get_session)
) -> Dashboard:
    return service.dashboard(session)


@router.get("/audit-events", response_model=AuditPage)
def audit_events(
    event_type: str | None = Query(default=None, max_length=40),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
) -> AuditPage:
    return service.audit(session, event_type, limit, offset)
