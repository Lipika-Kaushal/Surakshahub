from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.testing import settings_kwargs


class Upstream:
    """Records proxied requests; behaves like the downstream services."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.down = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("boom", request=request)
        self.requests.append(request)
        return httpx.Response(
            200,
            json={"host": request.url.host, "path": request.url.path},
            headers={"Server": "uvicorn", "X-Internal": "secret"},
        )


@pytest.fixture
def upstream() -> Upstream:
    return Upstream()


def make_client(upstream: Upstream, **overrides: object) -> TestClient:
    settings = Settings(**settings_kwargs("api-gateway", database_url=None, **overrides))
    return TestClient(create_app(settings, transport=httpx.MockTransport(upstream)))


@pytest.fixture
def client(upstream: Upstream) -> Iterator[TestClient]:
    with make_client(upstream) as c:
        yield c
