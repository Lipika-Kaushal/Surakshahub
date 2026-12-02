"""Builds a FastAPI app with all cross-cutting concerns wired consistently."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import MetaData
from sqlalchemy.orm import Session

from suraksha_common.config import BaseServiceSettings
from suraksha_common.db import Database
from suraksha_common.errors import install_error_handlers
from suraksha_common.events import Event, EventBus, InMemoryEventBus, RabbitMQEventBus
from suraksha_common.logging import configure_logging, correlation_id_var, sanitize_correlation_id

logger = logging.getLogger(__name__)

SessionEventHandler = Callable[[Event, Session], None]


def build_event_bus(settings: BaseServiceSettings) -> EventBus:
    if settings.event_bus == "rabbitmq":
        if settings.rabbitmq_url is None:
            raise RuntimeError("RABBITMQ_URL is required when EVENT_BUS=rabbitmq")
        return RabbitMQEventBus(
            settings.rabbitmq_url.get_secret_value(),
            producer=settings.service_name,
            queue_name=f"{settings.service_name}.events",
        )
    return InMemoryEventBus(producer=settings.service_name)


def _transactional(db: Database, handler: SessionEventHandler) -> Callable[[Event], None]:
    def _run(event: Event) -> None:
        with db.session() as session:
            try:
                handler(event, session)
                session.commit()
            except Exception:
                session.rollback()
                raise

    return _run


def create_service_app(
    *,
    settings: BaseServiceSettings,
    routers: Sequence[APIRouter],
    metadata: MetaData | None = None,
    bus: EventBus | None = None,
    subscriptions: dict[str, SessionEventHandler] | None = None,
    on_startup: Callable[[FastAPI], None] | None = None,
    version: str = "1.0.0",
) -> FastAPI:
    configure_logging(settings.service_name, settings.log_level)
    db = Database(settings.database_url) if settings.database_url else None
    event_bus = bus or build_event_bus(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if db is not None and metadata is not None:
            metadata.create_all(db.engine)
        if on_startup is not None:
            on_startup(app)
        if subscriptions:
            if db is None:
                raise RuntimeError("event subscriptions require a database")
            for event_type, handler in subscriptions.items():
                event_bus.subscribe(event_type, _transactional(db, handler))
        event_bus.start()
        logger.info("service started", extra={"environment": settings.environment})
        yield
        event_bus.stop()

    docs = None if settings.is_production else "/docs"
    app = FastAPI(
        title=settings.service_name,
        version=version,
        lifespan=lifespan,
        docs_url=docs,
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.state.settings = settings
    app.state.db = db
    app.state.bus = event_bus

    @app.middleware("http")
    async def correlation_and_access_log(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        cid = sanitize_correlation_id(request.headers.get("x-correlation-id"))
        token = correlation_id_var.set(cid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            correlation_id_var.reset(token)
        response.headers["X-Correlation-ID"] = cid
        if request.url.path not in ("/health", "/ready"):
            logger.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                    "correlation_id_req": cid,
                },
            )
        return response

    install_error_handlers(app)

    @app.get("/health", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok", "service": settings.service_name}

    @app.get("/ready", include_in_schema=False)
    def ready() -> JSONResponse:
        ok = db.ping() if db is not None else True
        return JSONResponse(
            status_code=200 if ok else 503,
            content={"status": "ready" if ok else "not_ready", "service": settings.service_name},
        )

    for router in routers:
        app.include_router(router)
    return app
