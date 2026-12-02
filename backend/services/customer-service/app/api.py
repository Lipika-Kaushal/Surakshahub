from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.schemas import NomineeIn, NomineeOut, ProfileOut, ProfilePage, ProfileUpdate
from app.service import CustomerService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/customers", tags=["customers"])
_service = CustomerService()
client_only = require_roles(Role.CLIENT)


@router.get("/me", response_model=ProfileOut)
def get_me(
    principal: Principal = Depends(client_only), session: Session = Depends(get_session)
) -> ProfileOut:
    return _service.get_profile(session, principal)


@router.put("/me", response_model=ProfileOut)
def update_me(
    body: ProfileUpdate,
    principal: Principal = Depends(client_only),
    session: Session = Depends(get_session),
) -> ProfileOut:
    return _service.update_profile(session, principal, body)


@router.get("/me/nominees", response_model=list[NomineeOut])
def list_nominees(
    principal: Principal = Depends(client_only), session: Session = Depends(get_session)
) -> list[NomineeOut]:
    return _service.list_nominees(session, principal)


@router.post("/me/nominees", response_model=NomineeOut, status_code=201)
def add_nominee(
    body: NomineeIn,
    principal: Principal = Depends(client_only),
    session: Session = Depends(get_session),
) -> NomineeOut:
    return _service.add_nominee(session, principal, body)


@router.delete("/me/nominees/{nominee_id}", status_code=204)
def delete_nominee(
    nominee_id: str,
    principal: Principal = Depends(client_only),
    session: Session = Depends(get_session),
) -> Response:
    _service.delete_nominee(session, principal, nominee_id)
    return Response(status_code=204)


@router.get("", response_model=ProfilePage)
def list_customers(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
) -> ProfilePage:
    return _service.list_profiles(session, limit, offset)
