from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.schemas import PolicyCreate, PolicyOut, PolicyPage, PolicyStatus
from app.service import PolicyService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/policies", tags=["policies"])


def get_service(request: Request) -> PolicyService:
    service: PolicyService = request.app.state.policy_service
    return service


@router.post("", response_model=PolicyOut, status_code=201)
def purchase(
    body: PolicyCreate,
    principal: Principal = Depends(require_roles(Role.CLIENT)),
    session: Session = Depends(get_session),
    svc: PolicyService = Depends(get_service),
) -> PolicyOut:
    return svc.purchase(session, principal, body.quote_id)


@router.get("/mine", response_model=PolicyPage)
def my_policies(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: Principal = Depends(require_roles(Role.CLIENT)),
    session: Session = Depends(get_session),
    svc: PolicyService = Depends(get_service),
) -> PolicyPage:
    return svc.list(session, user_id=principal.user_id, status=None, limit=limit, offset=offset)


@router.get("", response_model=PolicyPage)
def all_policies(
    status: PolicyStatus | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: PolicyService = Depends(get_service),
) -> PolicyPage:
    return svc.list(session, user_id=None, status=status, limit=limit, offset=offset)


@router.get("/{policy_id}", response_model=PolicyOut)
def get_policy(
    policy_id: str,
    principal: Principal = Depends(require_roles(Role.CLIENT, Role.ADMIN, Role.SERVICE)),
    session: Session = Depends(get_session),
    svc: PolicyService = Depends(get_service),
) -> PolicyOut:
    return svc.get(session, principal, policy_id)


@router.post("/{policy_id}/cancel", response_model=PolicyOut)
def cancel_policy(
    policy_id: str,
    principal: Principal = Depends(require_roles(Role.CLIENT, Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: PolicyService = Depends(get_service),
) -> PolicyOut:
    return svc.cancel(session, principal, policy_id)
