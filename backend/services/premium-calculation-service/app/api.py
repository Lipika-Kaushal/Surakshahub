from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.schemas import QuoteIn, QuoteOut
from app.service import QuoteService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, get_optional_principal, require_roles

router = APIRouter(prefix="/api/v1/quotes", tags=["quotes"])


def get_service(request: Request) -> QuoteService:
    return QuoteService(request.app.state.settings, request.app.state.catalog_client)


@router.post("", response_model=QuoteOut, status_code=201)
def create_quote(
    body: QuoteIn,
    principal: Principal | None = Depends(get_optional_principal),
    session: Session = Depends(get_session),
    svc: QuoteService = Depends(get_service),
) -> QuoteOut:
    return svc.create(session, body, principal)


@router.get("/{quote_id}", response_model=QuoteOut)
def get_quote(
    quote_id: str,
    principal: Principal = Depends(require_roles(Role.CLIENT, Role.ADMIN, Role.SERVICE)),
    session: Session = Depends(get_session),
    svc: QuoteService = Depends(get_service),
) -> QuoteOut:
    return svc.get(session, quote_id, principal)
