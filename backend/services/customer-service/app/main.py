from __future__ import annotations

from fastapi import FastAPI

from app.api import _service, router
from app.config import Settings
from app.models import Base
from suraksha_common.app_factory import create_service_app
from suraksha_common.events import EventBus


def create_app(settings: Settings | None = None, bus: EventBus | None = None) -> FastAPI:
    settings = settings or Settings()  # values come from environment variables
    return create_service_app(
        settings=settings,
        routers=[router],
        metadata=Base.metadata,
        bus=bus,
        subscriptions={"user.registered": _service.on_user_registered},
    )
