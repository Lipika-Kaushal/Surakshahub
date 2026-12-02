from __future__ import annotations

from fastapi import FastAPI

from app.api import router
from app.clients import CatalogClient, HttpCatalogClient, HttpQuoteClient, QuoteClient
from app.config import Settings
from app.models import Base
from app.service import PolicyService
from suraksha_common.app_factory import build_event_bus, create_service_app
from suraksha_common.events import EventBus


def create_app(
    settings: Settings | None = None,
    bus: EventBus | None = None,
    quote_client: QuoteClient | None = None,
    catalog_client: CatalogClient | None = None,
) -> FastAPI:
    settings = settings or Settings()  # values come from environment variables
    bus = bus or build_event_bus(settings)
    service = PolicyService(
        bus,
        quote_client or HttpQuoteClient(settings),
        catalog_client or HttpCatalogClient(settings),
    )
    app = create_service_app(
        settings=settings,
        routers=[router],
        metadata=Base.metadata,
        bus=bus,
        subscriptions={
            "payment.completed": service.on_payment_completed,
            "payment.failed": service.on_payment_failed,
        },
    )
    app.state.policy_service = service
    return app
