from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.testing import settings_kwargs


@pytest.fixture
def bus() -> InMemoryEventBus:
    return InMemoryEventBus("notification-service")


@pytest.fixture
def client(bus: InMemoryEventBus) -> Iterator[TestClient]:
    settings = Settings(**settings_kwargs("notification-service"))
    with TestClient(create_app(settings, bus)) as c:
        yield c
