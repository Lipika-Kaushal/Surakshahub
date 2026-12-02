from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.testing import settings_kwargs

PRODUCT_ID = "11111111-1111-1111-1111-111111111111"
USER = "user-1"


def make_quote(qid: str, user_id: str | None = USER, *, expired: bool = False) -> dict[str, Any]:
    now = datetime.now(UTC)
    valid = now - timedelta(days=1) if expired else now + timedelta(days=30)
    return {
        "id": qid,
        "product_id": PRODUCT_ID,
        "product_name": "Health Plan",
        "category": "HEALTH",
        "user_id": user_id,
        "age": 35,
        "sum_insured": "500000.00",
        "term_years": 2,
        "smoker": False,
        "riders": [],
        "base_premium": "1250.00",
        "age_loading": "250.00",
        "smoker_loading": "0.00",
        "rider_premium": "0.00",
        "annual_premium": "1500.00",
        "gst": "270.00",
        "total_payable": "1770.00",
        "created_at": now.isoformat(),
        "valid_until": valid.isoformat(),
    }


PRODUCT = {
    "id": PRODUCT_ID,
    "code": "HLTH-X",
    "name": "Suraksha Health",
    "category": "HEALTH",
    "insurer_name": "Test",
    "description": "",
    "base_rate_per_thousand": "2.5",
    "min_sum_insured": "100000.00",
    "max_sum_insured": "5000000.00",
    "min_age": 18,
    "max_age": 65,
    "allowed_terms": [1, 2],
    "features": [],
    "is_active": True,
    "created_at": "2026-12-01T00:00:00Z",
    "updated_at": "2026-12-01T00:00:00Z",
}


class FakeQuotes:
    def __init__(self) -> None:
        self.quotes = {
            "q-own": make_quote("q-own"),
            "q-anon": make_quote("q-anon", None),
            "q-other": make_quote("q-other", "someone-else"),
            "q-expired": make_quote("q-expired", expired=True),
        }

    def get_quote(self, quote_id: str) -> dict[str, Any] | None:
        return self.quotes.get(quote_id)


class FakeCatalog:
    def __init__(self) -> None:
        self.product: dict[str, Any] | None = dict(PRODUCT)

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        return self.product


@pytest.fixture
def bus() -> InMemoryEventBus:
    return InMemoryEventBus("policy-service")


@pytest.fixture
def catalog() -> FakeCatalog:
    return FakeCatalog()


@pytest.fixture
def client(bus: InMemoryEventBus, catalog: FakeCatalog) -> Iterator[TestClient]:
    settings = Settings(**settings_kwargs("policy-service"))
    app = create_app(settings, bus, quote_client=FakeQuotes(), catalog_client=catalog)
    with TestClient(app) as c:
        yield c
