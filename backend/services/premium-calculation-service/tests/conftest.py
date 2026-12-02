from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.errors import UpstreamUnavailableError
from suraksha_common.testing import settings_kwargs

HEALTH_ID = "11111111-1111-1111-1111-111111111111"
MOTOR_ID = "22222222-2222-2222-2222-222222222222"
INACTIVE_ID = "33333333-3333-3333-3333-333333333333"


def product(pid: str, category: str, *, active: bool = True, **kw: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": pid,
        "code": f"{category[:4]}-X",
        "name": f"{category.title()} Plan",
        "category": category,
        "insurer_name": "Test Insurer",
        "description": "",
        "base_rate_per_thousand": "2.5",
        "min_sum_insured": "100000.00",
        "max_sum_insured": "5000000.00",
        "min_age": 18,
        "max_age": 65,
        "allowed_terms": [1, 2, 3],
        "features": [],
        "is_active": active,
        "created_at": "2026-12-01T00:00:00Z",
        "updated_at": "2026-12-01T00:00:00Z",
    }
    data.update(kw)
    return data


class FakeCatalog:
    def __init__(self) -> None:
        self.down = False
        self.products = {
            HEALTH_ID: product(HEALTH_ID, "HEALTH"),
            MOTOR_ID: product(MOTOR_ID, "MOTOR"),
            INACTIVE_ID: product(INACTIVE_ID, "LIFE", active=False),
        }

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        if self.down:
            raise UpstreamUnavailableError()
        return self.products.get(product_id)


@pytest.fixture
def catalog() -> FakeCatalog:
    return FakeCatalog()


@pytest.fixture
def client(catalog: FakeCatalog) -> Iterator[TestClient]:
    settings = Settings(**settings_kwargs("premium-calculation-service"))
    with TestClient(create_app(settings, catalog_client=catalog)) as c:
        yield c
