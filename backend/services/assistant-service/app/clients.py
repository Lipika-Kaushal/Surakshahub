"""Approved sync edges (ADR-0002): assistant -> catalog (product), assistant -> policy (the
caller's policy, ownership re-checked here), assistant -> premium-calculation (quote)."""

from __future__ import annotations

from typing import Any, Protocol

from app.config import Settings
from suraksha_common.http import ServiceClient


class CatalogClient(Protocol):
    def get_product(self, product_id: str) -> dict[str, Any] | None: ...
    def list_products(self) -> list[dict[str, Any]]: ...


class PolicyClient(Protocol):
    def get_policy(self, policy_id: str) -> dict[str, Any] | None: ...


class QuoteClient(Protocol):
    def create_quote(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]: ...


class HttpCatalogClient:
    def __init__(self, settings: Settings) -> None:
        self._client = ServiceClient(base_url=settings.catalog_url, settings=settings)

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        return self._client.get_json(f"/api/v1/catalog/products/{product_id}")

    def list_products(self) -> list[dict[str, Any]]:
        """Active plans (one page of up to 100; the catalog holds a handful of plans)."""
        page = self._client.get_json("/api/v1/catalog/products?limit=100") or {}
        items: list[dict[str, Any]] = page.get("items", [])
        return items


class HttpPolicyClient:
    def __init__(self, settings: Settings) -> None:
        self._client = ServiceClient(base_url=settings.policy_url, settings=settings)

    def get_policy(self, policy_id: str) -> dict[str, Any] | None:
        return self._client.get_json(f"/api/v1/policies/{policy_id}")


class HttpQuoteClient:
    def __init__(self, settings: Settings) -> None:
        self._client = ServiceClient(
            base_url=settings.calculation_url, settings=settings, timeout=5.0
        )

    def create_quote(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return self._client.post_json("/api/v1/quotes", payload)
