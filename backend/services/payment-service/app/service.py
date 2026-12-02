from __future__ import annotations

import logging
import re
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clients import MockPaymentGateway, PolicyClient
from app.config import Settings
from app.models import FAILED, SUCCESS, Payment
from app.schemas import PaymentIn, PaymentOut, PaymentPage
from suraksha_common.errors import BusinessRuleError, ConflictError, NotFoundError
from suraksha_common.events import EventBus
from suraksha_common.security import Principal

logger = logging.getLogger(__name__)
IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9_\-]{8,64}$")


class PaymentService:
    def __init__(
        self, settings: Settings, bus: EventBus, policies: PolicyClient, gateway: MockPaymentGateway
    ) -> None:
        self.settings = settings
        self.bus = bus
        self.policies = policies
        self.gateway = gateway

    def _existing(self, session: Session, user_id: str, key: str) -> Payment | None:
        return session.scalar(
            select(Payment).where(Payment.user_id == user_id, Payment.idempotency_key == key)
        )

    def pay(
        self, session: Session, principal: Principal, data: PaymentIn, key: str | None
    ) -> tuple[PaymentOut, bool]:
        """Returns (payment, created). created=False means an idempotent replay."""
        if key is None or not IDEMPOTENCY_KEY.match(key):
            raise BusinessRuleError(
                "IDEMPOTENCY_KEY_REQUIRED", "Header Idempotency-Key (8-64 chars) is required"
            )
        existing = self._existing(session, principal.user_id, key)
        if existing is not None:
            return PaymentOut.model_validate(existing), False

        policy = self.policies.get_policy(data.policy_id)
        if policy is None or policy["user_id"] != principal.user_id:
            raise NotFoundError("Policy not found", code="POLICY_NOT_FOUND")
        if policy["status"] != "PENDING_PAYMENT":
            raise ConflictError("INVALID_STATE", "Policy is not awaiting payment")
        already_paid = session.scalar(
            select(Payment).where(Payment.policy_id == data.policy_id, Payment.status == SUCCESS)
        )
        if already_paid is not None:
            raise ConflictError("ALREADY_PAID", "This policy has already been paid")

        amount = Decimal(policy["premium_amount"])  # never from the client
        fail = data.simulate_failure and self.settings.payment_allow_simulated_failure
        result = self.gateway.charge(amount, data.method, fail=fail)
        payment = Payment(
            policy_id=data.policy_id,
            user_id=principal.user_id,
            amount=amount,
            method=data.method,
            status=SUCCESS if result.success else FAILED,
            failure_reason=result.reason,
            gateway_reference=result.reference,
            idempotency_key=key,
        )
        session.add(payment)
        try:
            session.commit()
        except IntegrityError:  # concurrent request with the same key won the race
            session.rollback()
            winner = self._existing(session, principal.user_id, key)
            if winner is None:
                raise
            return PaymentOut.model_validate(winner), False

        event_data = {
            "payment_id": payment.id,
            "policy_id": payment.policy_id,
            "user_id": payment.user_id,
            "amount": str(payment.amount),
            "method": payment.method,
        }
        if result.success:
            self.bus.publish("payment.completed", event_data)
        else:
            self.bus.publish("payment.failed", {**event_data, "reason": result.reason})
        logger.info("payment processed", extra={"payment_id": payment.id, "status": payment.status})
        return PaymentOut.model_validate(payment), True

    def list(
        self, session: Session, *, user_id: str | None, limit: int, offset: int
    ) -> PaymentPage:
        query = select(Payment)
        if user_id:
            query = query.where(Payment.user_id == user_id)
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = session.scalars(
            query.order_by(Payment.created_at.desc()).limit(limit).offset(offset)
        ).all()
        return PaymentPage(items=[PaymentOut.model_validate(p) for p in rows], total=total)
