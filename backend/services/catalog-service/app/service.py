from __future__ import annotations

import logging
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Product
from app.schemas import ProductIn, ProductOut, ProductPage, ProductUpdate
from suraksha_common.errors import AppError, ConflictError, NotFoundError
from suraksha_common.events import EventBus

logger = logging.getLogger(__name__)

DEMO_PRODUCTS = [
    ProductIn(
        code="HLTH-OPTIMA",
        name="Suraksha Health Optima",
        category="HEALTH",
        insurer_name="Suraksha General Insurance",
        description="Family floater health cover with cashless hospitalisation.",
        base_rate_per_thousand=Decimal("2.5000"),
        min_sum_insured=Decimal("300000"),
        max_sum_insured=Decimal("5000000"),
        min_age=18,
        max_age=65,
        allowed_terms=[1, 2, 3],
        features=["Cashless at 10,000+ hospitals", "No-claim bonus 50%", "Day-care procedures"],
    ),
    ProductIn(
        code="LIFE-TERM-PLUS",
        name="Suraksha Term Plus",
        category="LIFE",
        insurer_name="Suraksha Life",
        description="Pure term life cover with optional riders.",
        base_rate_per_thousand=Decimal("0.9000"),
        min_sum_insured=Decimal("2500000"),
        max_sum_insured=Decimal("50000000"),
        min_age=18,
        max_age=60,
        allowed_terms=[10, 20, 30],
        features=["Life cover up to 5 crore", "Tax benefit u/s 80C"],
    ),
    ProductIn(
        code="MOTOR-CAR-COMP",
        name="Suraksha Car Comprehensive",
        category="MOTOR",
        insurer_name="Suraksha General Insurance",
        description="Own damage + third-party cover for private cars.",
        base_rate_per_thousand=Decimal("22.0000"),
        min_sum_insured=Decimal("100000"),
        max_sum_insured=Decimal("3000000"),
        min_age=18,
        max_age=75,
        allowed_terms=[1],
        features=["Zero depreciation add-on", "24x7 roadside assistance"],
    ),
    ProductIn(
        code="TRVL-GLOBAL",
        name="Suraksha Global Travel",
        category="TRAVEL",
        insurer_name="Suraksha General Insurance",
        description="International travel medical and baggage cover.",
        base_rate_per_thousand=Decimal("1.2000"),
        min_sum_insured=Decimal("500000"),
        max_sum_insured=Decimal("10000000"),
        min_age=1,
        max_age=70,
        allowed_terms=[1],
        features=["Medical emergencies abroad", "Lost baggage & passport"],
    ),
]


class CatalogService:
    def __init__(self, bus: EventBus) -> None:
        self.bus = bus

    def _emit(self, product: Product, action: str) -> None:
        self.bus.publish(
            "catalog.plan.changed",
            {"product_id": product.id, "code": product.code, "action": action},
        )

    def list(
        self,
        session: Session,
        *,
        category: str | None,
        include_inactive: bool,
        limit: int,
        offset: int,
    ) -> ProductPage:
        query = select(Product)
        if not include_inactive:
            query = query.where(Product.is_active.is_(True))
        if category:
            query = query.where(Product.category == category)
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = session.scalars(query.order_by(Product.name).limit(limit).offset(offset)).all()
        return ProductPage(items=[ProductOut.model_validate(p) for p in rows], total=total)

    def get(self, session: Session, product_id: str, *, include_inactive: bool) -> ProductOut:
        product = session.get(Product, product_id)
        if product is None or (not product.is_active and not include_inactive):
            raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
        return ProductOut.model_validate(product)

    def create(self, session: Session, data: ProductIn) -> ProductOut:
        if session.scalar(select(Product).where(Product.code == data.code)) is not None:
            raise ConflictError("PRODUCT_CODE_TAKEN", "A product with this code already exists")
        product = Product(**data.model_dump())
        session.add(product)
        session.commit()
        self._emit(product, "CREATED")
        logger.info("product created", extra={"product_id": product.id})
        return ProductOut.model_validate(product)

    def update(self, session: Session, product_id: str, data: ProductUpdate) -> ProductOut:
        product = session.get(Product, product_id)
        if product is None:
            raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
        changes = data.model_dump(exclude_unset=True)
        is_active = changes.pop("is_active", None)
        merged = (
            ProductOut.model_validate(product).model_dump(include=set(ProductIn.model_fields))
            | changes
        )
        try:
            validated = ProductIn.model_validate(merged)
        except ValidationError as exc:
            details = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
            raise AppError(422, "VALIDATION_ERROR", "Invalid product update", details) from exc
        for key, value in validated.model_dump().items():
            setattr(product, key, value)
        if is_active is not None:
            product.is_active = is_active
        session.commit()
        self._emit(product, "UPDATED")
        return ProductOut.model_validate(product)

    def deactivate(self, session: Session, product_id: str) -> None:
        product = session.get(Product, product_id)
        if product is None:
            raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
        product.is_active = False
        session.commit()
        self._emit(product, "DEACTIVATED")

    def seed(self, session: Session) -> None:
        if session.scalar(select(func.count()).select_from(Product)):
            return
        for item in DEMO_PRODUCTS:
            session.add(Product(**item.model_dump()))
        session.commit()
        logger.info("demo products seeded", extra={"count": len(DEMO_PRODUCTS)})
