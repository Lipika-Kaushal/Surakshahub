from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.testing import settings_kwargs

ADMIN_EMAIL = "admin@surakshahub.example.com"
ADMIN_PASSWORD = "AdminPass123"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        **settings_kwargs(
            "auth-service",
            bcrypt_rounds=4,
            admin_bootstrap_email=ADMIN_EMAIL,
            admin_bootstrap_password=ADMIN_PASSWORD,
        )
    )


@pytest.fixture
def bus() -> InMemoryEventBus:
    return InMemoryEventBus("auth-service")


@pytest.fixture
def client(settings: Settings, bus: InMemoryEventBus) -> Iterator[TestClient]:
    with TestClient(create_app(settings, bus)) as c:
        yield c


VALID_USER = {
    "email": "Priya@Example.com",
    "password": "Secret123",
    "full_name": "Priya Sharma",
    "phone": "+919876543210",
}
