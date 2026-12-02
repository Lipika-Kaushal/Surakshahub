from __future__ import annotations

from fastapi import FastAPI

from app.api import router
from app.clients import CatalogClient, HttpCatalogClient
from app.config import Settings
from app.models import Base
from suraksha_common.app_factory import create_service_app
from suraksha_common.events import EventBus


def create_app(
    settings: Settings | None = None,
    bus: EventBus | None = None,
    catalog_client: CatalogClient | None = None,
) -> FastAPI:
    settings = settings or Settings()  # values come from environment variables
    app = create_service_app(settings=settings, routers=[router], metadata=Base.metadata, bus=bus)
    app.state.catalog_client = catalog_client or HttpCatalogClient(settings)
    return app
