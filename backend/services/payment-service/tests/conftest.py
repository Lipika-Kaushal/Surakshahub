from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.errors import UpstreamUnavailableError
from suraksha_common.events import InMemoryEventBus
from suraksha_common.testing import settings_kwargs

USER = "user-1"


def make_policy(pid: str, user_id: str = USER, status: str = "PENDING_PAYMENT") -> dict[str, Any]:
    return {
        "id": pid,
        "policy_number": None,
        "user_id": user_id,
        "quote_id": f"q-{pid}",
        "product_id": "prod-1",
        "product_name": "Health",
        "category": "HEALTH",
        "sum_insured": "500000.00",
        "term_years": 1,
        "premium_amount": "1770.00",
        "status": status,
        "start_date": None,
        "end_date": None,
        "created_at": "2026-12-01T00:00:00Z",
        "updated_at": "2026-12-01T00:00:00Z",
    }


class FakePolicies:
    def __init__(self) -> None:
        self.down = False
        self.policies = {
            "pol-1": make_policy("pol-1"),
            "pol-2": make_policy("pol-2"),
            "pol-other": make_policy("pol-other", "someone-else"),
            "pol-active": make_policy("pol-active", status="ACTIVE"),
        }

    def get_policy(self, policy_id: str) -> dict[str, Any] | None:
        if self.down:
            raise UpstreamUnavailableError()
        return self.policies.get(policy_id)


@pytest.fixture
def bus() -> InMemoryEventBus:
    return InMemoryEventBus("payment-service")


@pytest.fixture
def policies() -> FakePolicies:
    return FakePolicies()


@pytest.fixture
def client(bus: InMemoryEventBus, policies: FakePolicies) -> Iterator[TestClient]:
    settings = Settings(**settings_kwargs("payment-service", payment_allow_simulated_failure=True))
    with TestClient(create_app(settings, bus, policy_client=policies)) as c:
        yield c
