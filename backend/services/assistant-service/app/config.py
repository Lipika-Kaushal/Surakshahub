from __future__ import annotations

from typing import Literal

from pydantic import Field, SecretStr

from suraksha_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "assistant-service"
    catalog_url: str = "http://catalog-service:8003"
    policy_url: str = "http://policy-service:8005"
    calculation_url: str = "http://premium-calculation-service:8004"
    azure_storage_connection_string: SecretStr | None = None
    azure_storage_container: str = "surakshahub-docs"
    max_blob_bytes: int = Field(default=20_000_000, ge=1_000)
    max_blob_count: int = Field(default=100, ge=1, le=1_000)

    # Answer generation. "anthropic" calls Claude; "extractive" returns the matching clauses
    # verbatim without an LLM (local dev / tests / outage fallback).
    llm_provider: Literal["anthropic", "extractive"] = "anthropic"
    anthropic_api_key: SecretStr | None = None
    assistant_model: str = "claude-opus-5-5"
    assistant_effort: Literal["low", "medium", "high"] = "medium"
    llm_timeout_seconds: float = Field(default=60.0, gt=0, le=300)

    # Retrieval. "hashing" is a local, deterministic embedder (no external calls); "voyage"
    # calls the Voyage AI embeddings API for semantic vectors.
    embedding_provider: Literal["hashing", "voyage"] = "hashing"
    voyage_api_key: SecretStr | None = None
    voyage_model: str = "voyage-3.5"
    retrieval_top_k: int = Field(default=8, ge=1, le=20)
    retrieval_min_score: float = Field(default=0.12, ge=0.0, le=1.0)
    max_document_chars: int = Field(default=400_000, ge=1_000)
