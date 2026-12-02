from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header, settings_kwargs

ADMIN = auth_header(Role.ADMIN)
CLIENT = auth_header(Role.CLIENT)

NEW_PRODUCT = {
    "code": "HLTH-TEST",
    "name": "Test Health",
    "category": "HEALTH",
    "insurer_name": "Test Insurer",
    "base_rate_per_thousand": "2.5",
    "min_sum_insured": "100000",
    "max_sum_insured": "1000000",
    "min_age": 18,
    "max_age": 65,
    "allowed_terms": [3, 1, 1],
    "features": ["Cashless"],
}


@pytest.fixture
def bus() -> InMemoryEventBus:
    return InMemoryEventBus("catalog-service")


@pytest.fixture
def client(bus: InMemoryEventBus) -> Iterator[TestClient]:
    settings = Settings(**settings_kwargs("catalog-service", seed_demo_products=True))
    with TestClient(create_app(settings, bus)) as c:
        yield c
