from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.schemas import LoginIn, RefreshIn, RegisterIn, TokenPair, UserOut, UserPage
from app.service import AuthService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def get_service(request: Request) -> AuthService:
    service: AuthService = request.app.state.auth_service
    return service


@router.post("/register", response_model=UserOut, status_code=201)
def register(
    body: RegisterIn,
    session: Session = Depends(get_session),
    svc: AuthService = Depends(get_service),
) -> UserOut:
    return svc.register(session, body)


@router.post("/login", response_model=TokenPair)
def login(
    body: LoginIn, session: Session = Depends(get_session), svc: AuthService = Depends(get_service)
) -> TokenPair:
    return svc.login(session, body)


@router.post("/refresh", response_model=TokenPair)
def refresh(
    body: RefreshIn,
    session: Session = Depends(get_session),
    svc: AuthService = Depends(get_service),
) -> TokenPair:
    return svc.refresh(session, body.refresh_token)


@router.post("/logout", status_code=204)
def logout(
    body: RefreshIn,
    session: Session = Depends(get_session),
    svc: AuthService = Depends(get_service),
) -> Response:
    svc.logout(session, body.refresh_token)
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(
    principal: Principal = Depends(require_roles(Role.CLIENT, Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: AuthService = Depends(get_service),
) -> UserOut:
    return svc.get_user(session, principal.user_id)


@router.get("/users", response_model=UserPage)
def list_users(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: AuthService = Depends(get_service),
) -> UserPage:
    return svc.list_users(session, limit, offset)
