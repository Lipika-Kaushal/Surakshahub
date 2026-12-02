from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header, settings_kwargs, token_for
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, VALID_USER


def register(client: TestClient, **overrides: Any) -> Any:
    return client.post("/api/v1/auth/register", json={**VALID_USER, **overrides})


def login(client: TestClient, email: str, password: str) -> Any:
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_auth_01_register_creates_client_and_publishes_event(
    client: TestClient, bus: InMemoryEventBus
) -> None:
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "priya@example.com"
    assert body["role"] == "CLIENT"
    assert "password" not in r.text
    events = bus.of_type("user.registered")
    assert len(events) == 1
    assert events[0].data["user_id"] == body["id"]


def test_auth_01_duplicate_email_case_insensitive(client: TestClient) -> None:
    assert register(client).status_code == 201
    r = register(client, email="PRIYA@example.com")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_TAKEN"


@pytest.mark.parametrize(
    "overrides",
    [
        {"password": "short1"},
        {"password": "onlyletters"},
        {"password": "12345678"},
        {"email": "not-an-email"},
        {"phone": "12ab"},
        {"role": "ADMIN"},
    ],
)
def test_auth_01_validation(client: TestClient, overrides: dict[str, str]) -> None:
    r = register(client, **overrides)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "Secret123" not in r.text  # never echo input


def test_auth_02_login_success_and_failures(client: TestClient) -> None:
    register(client)
    r = login(client, "priya@example.com", "Secret123")
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["user"]["role"] == "CLIENT"

    wrong = login(client, "priya@example.com", "Wrong1234")
    unknown = login(client, "nobody@example.com", "Secret123")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_auth_03_refresh_rotates_and_rejects_reuse(client: TestClient) -> None:
    register(client)
    pair = login(client, "priya@example.com", "Secret123").json()
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert r.status_code == 200
    assert r.json()["refresh_token"] != pair["refresh_token"]
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"
    bogus = client.post("/api/v1/auth/refresh", json={"refresh_token": "x" * 40})
    assert bogus.status_code == 401


def test_auth_04_logout_revokes(client: TestClient) -> None:
    register(client)
    pair = login(client, "priya@example.com", "Secret123").json()
    assert (
        client.post(
            "/api/v1/auth/logout", json={"refresh_token": pair["refresh_token"]}
        ).status_code
        == 204
    )
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert r.status_code == 401
    assert client.post("/api/v1/auth/logout", json={"refresh_token": "y" * 40}).status_code == 204


def test_auth_05_me(client: TestClient) -> None:
    register(client)
    pair = login(client, "priya@example.com", "Secret123").json()
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {pair['access_token']}"})
    assert r.status_code == 200
    assert r.json()["email"] == "priya@example.com"
    assert client.get("/api/v1/auth/me").status_code == 401
    expired = token_for(Role.CLIENT, ttl_minutes=-1)
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "TOKEN_EXPIRED"
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


def test_auth_06_bootstrap_admin_can_login(client: TestClient) -> None:
    r = login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "ADMIN"


def test_auth_06_empty_optional_bootstrap_env_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", "")
    settings = Settings(**settings_kwargs("auth-service"))
    assert settings.admin_bootstrap_email is None
    assert settings.admin_bootstrap_password is None


def test_auth_06_demo_client_bootstrap_is_development_only(bus: InMemoryEventBus) -> None:
    email = "demo@surakshahub.example.com"
    password = "DemoUser123"
    settings = Settings(
        **settings_kwargs(
            "auth-service",
            bcrypt_rounds=4,
            environment="development",
            demo_bootstrap_email=email,
            demo_bootstrap_password=password,
        )
    )
    with TestClient(create_app(settings, bus)) as demo_client:
        response = login(demo_client, email, password)
        assert response.status_code == 200
        assert response.json()["user"]["role"] == "CLIENT"
        events = bus.of_type("user.registered")
        assert len(events) == 1
        assert events[0].data["role"] == "CLIENT"

    test_settings = Settings(
        **settings_kwargs(
            "auth-service",
            bcrypt_rounds=4,
            demo_bootstrap_email=email,
            demo_bootstrap_password=password,
        )
    )
    with TestClient(create_app(test_settings, bus)) as test_client:
        assert login(test_client, email, password).status_code == 401


def test_auth_07_list_users_admin_only(client: TestClient) -> None:
    register(client)
    assert client.get("/api/v1/auth/users", headers=auth_header(Role.CLIENT)).status_code == 403
    assert client.get("/api/v1/auth/users").status_code == 401
    admin_token = login(client, ADMIN_EMAIL, ADMIN_PASSWORD).json()["access_token"]
    r = client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert r.status_code == 200
    assert r.json()["total"] == 2


def test_security_sql_injection_string_is_treated_as_data(client: TestClient) -> None:
    r = login(client, "a@example.com", "' OR '1'='1")
    assert r.status_code == 401


def test_health_and_ready(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "service": "auth-service"}
    assert client.get("/ready").status_code == 200
