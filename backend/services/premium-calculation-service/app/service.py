from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.clients import CatalogClient
from app.config import Settings
from app.models import Quote
from app.rating import ProductTerms, calculate
from app.schemas import QuoteIn, QuoteOut
from suraksha_common.clock import utcnow
from suraksha_common.errors import NotFoundError
from suraksha_common.security import Principal, Role

logger = logging.getLogger(__name__)


class QuoteService:
    def __init__(self, settings: Settings, catalog: CatalogClient) -> None:
        self.settings = settings
        self.catalog = catalog

    def create(self, session: Session, data: QuoteIn, principal: Principal | None) -> QuoteOut:
        product = self.catalog.get_product(data.product_id)
        if product is None or not product.get("is_active", False):
            raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
        terms = ProductTerms(
            category=product["category"],
            base_rate_per_thousand=Decimal(product["base_rate_per_thousand"]),
            min_sum_insured=Decimal(product["min_sum_insured"]),
            max_sum_insured=Decimal(product["max_sum_insured"]),
            min_age=int(product["min_age"]),
            max_age=int(product["max_age"]),
            allowed_terms=tuple(product["allowed_terms"]),
        )
        breakdown = calculate(
            terms,
            age=data.age,
            sum_insured=data.sum_insured,
            term_years=data.term_years,
            smoker=data.smoker,
            riders=list(data.riders),
        )
        quote = Quote(
            product_id=data.product_id,
            product_name=product["name"],
            category=product["category"],
            user_id=principal.user_id if principal and principal.role == Role.CLIENT else None,
            age=data.age,
            sum_insured=data.sum_insured,
            term_years=data.term_years,
            smoker=data.smoker,
            riders=list(data.riders),
            valid_until=utcnow() + timedelta(days=self.settings.quote_validity_days),
            **asdict(breakdown),
        )
        session.add(quote)
        session.commit()
        logger.info("quote created", extra={"quote_id": quote.id})
        return QuoteOut.model_validate(quote)

    def get(self, session: Session, quote_id: str, principal: Principal) -> QuoteOut:
        quote = session.get(Quote, quote_id)
        if quote is None:
            raise NotFoundError("Quote not found", code="QUOTE_NOT_FOUND")
        visible = (
            principal.role in (Role.ADMIN, Role.SERVICE)
            or quote.user_id is None
            or quote.user_id == principal.user_id
        )
        if not visible:
            raise NotFoundError("Quote not found", code="QUOTE_NOT_FOUND")
        return QuoteOut.model_validate(quote)
