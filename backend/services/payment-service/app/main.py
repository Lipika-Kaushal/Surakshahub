from __future__ import annotations

from fastapi import FastAPI

from app.api import router
from app.clients import HttpPolicyClient, MockPaymentGateway, PolicyClient
from app.config import Settings
from app.models import Base
from app.service import PaymentService
from suraksha_common.app_factory import build_event_bus, create_service_app
from suraksha_common.events import EventBus


def create_app(
    settings: Settings | None = None,
    bus: EventBus | None = None,
    policy_client: PolicyClient | None = None,
) -> FastAPI:
    settings = settings or Settings()  # values come from environment variables
    bus = bus or build_event_bus(settings)
    app = create_service_app(settings=settings, routers=[router], metadata=Base.metadata, bus=bus)
    app.state.payment_service = PaymentService(
        settings, bus, policy_client or HttpPolicyClient(settings), MockPaymentGateway()
    )
    return app
