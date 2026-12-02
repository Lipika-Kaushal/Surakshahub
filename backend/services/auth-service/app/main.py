from __future__ import annotations

from fastapi import FastAPI

from app.api import router
from app.config import Settings
from app.models import Base
from app.service import AuthService
from suraksha_common.app_factory import build_event_bus, create_service_app
from suraksha_common.events import EventBus


def create_app(settings: Settings | None = None, bus: EventBus | None = None) -> FastAPI:
    settings = settings or Settings()  # values come from environment variables
    bus = bus or build_event_bus(settings)
    service = AuthService(settings, bus)

    def on_startup(app: FastAPI) -> None:
        with app.state.db.session() as session:
            service.bootstrap_admin(session)
            service.bootstrap_demo_client(session)

    app = create_service_app(
        settings=settings, routers=[router], metadata=Base.metadata, bus=bus, on_startup=on_startup
    )
    app.state.auth_service = service
    return app
