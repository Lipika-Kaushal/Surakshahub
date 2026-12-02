from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.schemas import Category, ProductIn, ProductOut, ProductPage, ProductUpdate
from app.service import CatalogService
from suraksha_common.db import get_session
from suraksha_common.security import Principal, Role, get_optional_principal, require_roles

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])


def get_service(request: Request) -> CatalogService:
    return CatalogService(request.app.state.bus)


def _is_admin(principal: Principal | None) -> bool:
    return principal is not None and principal.is_admin


@router.get("/products", response_model=ProductPage)
def list_products(
    category: Category | None = None,
    include_inactive: bool = False,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: Principal | None = Depends(get_optional_principal),
    session: Session = Depends(get_session),
    svc: CatalogService = Depends(get_service),
) -> ProductPage:
    return svc.list(
        session,
        category=category,
        include_inactive=include_inactive and _is_admin(principal),
        limit=limit,
        offset=offset,
    )


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(
    product_id: str,
    principal: Principal | None = Depends(get_optional_principal),
    session: Session = Depends(get_session),
    svc: CatalogService = Depends(get_service),
) -> ProductOut:
    return svc.get(session, product_id, include_inactive=_is_admin(principal))


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(
    body: ProductIn,
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: CatalogService = Depends(get_service),
) -> ProductOut:
    return svc.create(session, body)


@router.put("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: str,
    body: ProductUpdate,
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: CatalogService = Depends(get_service),
) -> ProductOut:
    return svc.update(session, product_id, body)


@router.delete("/products/{product_id}", status_code=204)
def deactivate_product(
    product_id: str,
    _: Principal = Depends(require_roles(Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: CatalogService = Depends(get_service),
) -> Response:
    svc.deactivate(session, product_id)
    return Response(status_code=204)
