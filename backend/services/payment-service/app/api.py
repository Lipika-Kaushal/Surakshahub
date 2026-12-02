from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.schemas import PaymentIn, PaymentOut, PaymentPage
from app.service import PaymentService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


def get_service(request: Request) -> PaymentService:
    service: PaymentService = request.app.state.payment_service
    return service


@router.post("", response_model=PaymentOut, status_code=201)
def pay(
    body: PaymentIn,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_roles(Role.CLIENT)),
    session: Session = Depends(get_session),
    svc: PaymentService = Depends(get_service),
) -> PaymentOut:
    payment, created = svc.pay(session, principal, body, idempotency_key)
    if not created:
        response.status_code = 200
    return payment


@router.get("/mine", response_model=PaymentPage)
def my_payments(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: Principal = Depends(require_roles(Role.CLIENT)),
    session: Session = Depends(get_session),
    svc: PaymentService = Depends(get_service),
) -> PaymentPage:
    return svc.list(session, user_id=principal.user_id, limit=limit, offset=offset)


@router.get("", response_model=PaymentPage)
def all_payments(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: PaymentService = Depends(get_service),
) -> PaymentPage:
    return svc.list(session, user_id=None, limit=limit, offset=offset)
