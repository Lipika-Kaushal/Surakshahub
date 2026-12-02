from __future__ import annotations

from fastapi import FastAPI

from app.api import router
from app.clients import (
    CatalogClient,
    HttpCatalogClient,
    HttpPolicyClient,
    HttpQuoteClient,
    PolicyClient,
    QuoteClient,
)
from app.config import Settings
from app.embeddings import Embedder, HashingEmbedder, VoyageEmbedder
from app.llm import AnswerModel, ClaudeAnswerModel, ExtractiveAnswerModel
from app.models import Base
from app.service import AssistantService
from suraksha_common.app_factory import build_event_bus, create_service_app
from suraksha_common.events import EventBus


def build_embedder(settings: Settings) -> Embedder:
    if settings.embedding_provider == "voyage":
        if settings.voyage_api_key is None:
            raise RuntimeError("VOYAGE_API_KEY is required when EMBEDDING_PROVIDER=voyage")
        return VoyageEmbedder(settings.voyage_api_key.get_secret_value(), settings.voyage_model)
    return HashingEmbedder()


def build_model(settings: Settings) -> AnswerModel:
    if settings.llm_provider == "extractive":
        return ExtractiveAnswerModel()
    key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
    return ClaudeAnswerModel(
        model=settings.assistant_model,
        effort=settings.assistant_effort,
        api_key=key,
        timeout=settings.llm_timeout_seconds,
    )


def create_app(
    settings: Settings | None = None,
    bus: EventBus | None = None,
    catalog_client: CatalogClient | None = None,
    policy_client: PolicyClient | None = None,
    quote_client: QuoteClient | None = None,
    embedder: Embedder | None = None,
    model: AnswerModel | None = None,
) -> FastAPI:
    settings = settings or Settings()  # values come from environment variables
    bus = bus or build_event_bus(settings)
    service = AssistantService(
        settings,
        catalog_client or HttpCatalogClient(settings),
        policy_client or HttpPolicyClient(settings),
        quote_client or HttpQuoteClient(settings),
        embedder or build_embedder(settings),
        model or build_model(settings),
    )
    app = create_service_app(
        settings=settings,
        routers=[router],
        metadata=Base.metadata,
        bus=bus,
        subscriptions={"catalog.plan.changed": service.on_plan_changed},
    )
    app.state.assistant_service = service
    return app
