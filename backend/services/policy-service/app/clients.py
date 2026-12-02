"""Approved sync edges: policy -> premium-calculation (quote), policy -> catalog (product)."""

from __future__ import annotations

from typing import Any, Protocol

from app.config import Settings
from suraksha_common.http import ServiceClient


class QuoteClient(Protocol):
    def get_quote(self, quote_id: str) -> dict[str, Any] | None: ...


class CatalogClient(Protocol):
    def get_product(self, product_id: str) -> dict[str, Any] | None: ...


class HttpQuoteClient:
    def __init__(self, settings: Settings) -> None:
        self._client = ServiceClient(base_url=settings.calculation_url, settings=settings)

    def get_quote(self, quote_id: str) -> dict[str, Any] | None:
        return self._client.get_json(f"/api/v1/quotes/{quote_id}")


class HttpCatalogClient:
    def __init__(self, settings: Settings) -> None:
        self._client = ServiceClient(base_url=settings.catalog_url, settings=settings)

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        return self._client.get_json(f"/api/v1/catalog/products/{product_id}")
