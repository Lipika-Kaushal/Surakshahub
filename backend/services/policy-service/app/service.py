from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clients import CatalogClient, QuoteClient
from app.models import ACTIVE, CANCELLED, PENDING_PAYMENT, Policy, ProcessedEvent
from app.schemas import PolicyOut, PolicyPage
from suraksha_common.clock import ensure_utc, utcnow
from suraksha_common.errors import BusinessRuleError, ConflictError, NotFoundError
from suraksha_common.events import Event, EventBus
from suraksha_common.security import Principal, Role

logger = logging.getLogger(__name__)


def add_years(start: date, years: int) -> date:
    try:
        return start.replace(year=start.year + years)
    except ValueError:  # 29 Feb -> 28 Feb
        return start.replace(year=start.year + years, day=28)


def new_policy_number(today: date) -> str:
    return f"SH-{today.year}-{uuid.uuid4().hex[:8].upper()}"


def _already_processed(session: Session, event: Event) -> bool:
    if session.get(ProcessedEvent, event.event_id) is not None:
        return True
    session.add(ProcessedEvent(event_id=event.event_id))
    return False


class PolicyService:
    def __init__(self, bus: EventBus, quotes: QuoteClient, catalog: CatalogClient) -> None:
        self.bus = bus
        self.quotes = quotes
        self.catalog = catalog

    # ---- commands -------------------------------------------------------------------------
    def purchase(self, session: Session, principal: Principal, quote_id: str) -> PolicyOut:
        quote = self.quotes.get_quote(quote_id)
        if quote is None or quote.get("user_id") not in (None, principal.user_id):
            raise NotFoundError("Quote not found", code="QUOTE_NOT_FOUND")
        valid_until = ensure_utc(datetime.fromisoformat(quote["valid_until"]))
        if valid_until <= utcnow():
            raise BusinessRuleError("QUOTE_EXPIRED", "Quote has expired; please recalculate")
        if session.scalar(select(Policy).where(Policy.quote_id == quote_id)) is not None:
            raise ConflictError("QUOTE_ALREADY_USED", "This quote has already been used")
        product = self.catalog.get_product(quote["product_id"])
        if product is None or not product.get("is_active", False):
            raise BusinessRuleError("PRODUCT_UNAVAILABLE", "This product is no longer on sale")

        policy = Policy(
            user_id=principal.user_id,
            quote_id=quote_id,
            product_id=quote["product_id"],
            product_name=product["name"],
            category=product["category"],
            sum_insured=Decimal(quote["sum_insured"]),
            term_years=int(quote["term_years"]),
            premium_amount=Decimal(quote["total_payable"]),  # authoritative, from calc service
            status=PENDING_PAYMENT,
        )
        session.add(policy)
        session.commit()
        self.bus.publish(
            "policy.created",
            {
                "policy_id": policy.id,
                "user_id": policy.user_id,
                "product_id": policy.product_id,
                "premium_amount": str(policy.premium_amount),
            },
        )
        logger.info("policy created", extra={"policy_id": policy.id})
        return PolicyOut.model_validate(policy)

    def cancel(self, session: Session, principal: Principal, policy_id: str) -> PolicyOut:
        policy = self._visible(session, principal, policy_id)
        if policy.status == CANCELLED:
            raise ConflictError("INVALID_STATE", "Policy is already cancelled")
        policy.status = CANCELLED
        session.commit()
        self.bus.publish(
            "policy.cancelled",
            {"policy_id": policy.id, "user_id": policy.user_id, "cancelled_by": principal.role},
        )
        return PolicyOut.model_validate(policy)

    # ---- queries --------------------------------------------------------------------------
    def _visible(self, session: Session, principal: Principal, policy_id: str) -> Policy:
        policy = session.get(Policy, policy_id)
        if policy is None or (
            principal.role == Role.CLIENT and policy.user_id != principal.user_id
        ):
            raise NotFoundError("Policy not found", code="POLICY_NOT_FOUND")
        return policy

    def get(self, session: Session, principal: Principal, policy_id: str) -> PolicyOut:
        return PolicyOut.model_validate(self._visible(session, principal, policy_id))

    def list(
        self,
        session: Session,
        *,
        user_id: str | None,
        status: str | None,
        limit: int,
        offset: int,
    ) -> PolicyPage:
        query = select(Policy)
        if user_id:
            query = query.where(Policy.user_id == user_id)
        if status:
            query = query.where(Policy.status == status)
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = session.scalars(
            query.order_by(Policy.created_at.desc()).limit(limit).offset(offset)
        ).all()
        return PolicyPage(items=[PolicyOut.model_validate(p) for p in rows], total=total)

    # ---- event handlers (idempotent) ------------------------------------------------------
    def on_payment_completed(self, event: Event, session: Session) -> None:
        if _already_processed(session, event):
            return
        data = event.data
        policy = session.get(Policy, data["policy_id"])
        if policy is None or policy.status != PENDING_PAYMENT:
            logger.warning("payment for non-pending policy ignored", extra={"data": data})
            return
        if Decimal(data["amount"]) != policy.premium_amount or data["user_id"] != policy.user_id:
            logger.error("payment does not match policy; not activating", extra={"data": data})
            return
        today = utcnow().date()
        policy.status = ACTIVE
        policy.policy_number = new_policy_number(today)
        policy.start_date = today
        policy.end_date = add_years(today, policy.term_years) - timedelta(days=1)
        session.commit()  # commit before publishing so consumers never see unsaved state
        self.bus.publish(
            "policy.issued",
            {
                "policy_id": policy.id,
                "policy_number": policy.policy_number,
                "user_id": policy.user_id,
                "product_name": policy.product_name,
                "premium_amount": str(policy.premium_amount),
                "start_date": policy.start_date.isoformat(),
                "end_date": policy.end_date.isoformat(),
            },
        )
        logger.info("policy issued", extra={"policy_id": policy.id})

    def on_payment_failed(self, event: Event, session: Session) -> None:
        if _already_processed(session, event):
            return
        logger.info("payment failed; policy stays pending", extra={"data": event.data})
