"""Test helpers shared by service test suites. Never import from production code."""

from __future__ import annotations

import uuid

from suraksha_common.security import Role, create_access_token

TEST_JWT_SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"  # noqa: S105
TEST_ISSUER = "surakshahub-auth"


def settings_kwargs(service_name: str, **overrides: object) -> dict[str, object]:
    """Keyword arguments for a service Settings class in tests (SQLite in-memory, memory bus)."""
    env: dict[str, object] = {
        "service_name": service_name,
        "environment": "test",
        "database_url": "sqlite://",
        "jwt_secret": TEST_JWT_SECRET,
        "event_bus": "memory",
        "log_level": "WARNING",
    }
    env.update(overrides)
    return env


def token_for(
    role: Role, user_id: str | None = None, email: str | None = None, ttl_minutes: int = 15
) -> str:
    return create_access_token(
        subject=user_id or str(uuid.uuid4()),
        role=role,
        email=email,
        secret=TEST_JWT_SECRET,
        issuer=TEST_ISSUER,
        ttl_minutes=ttl_minutes,
    )


def auth_header(role: Role, user_id: str | None = None, email: str | None = None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(role, user_id, email)}"}


def assert_matches_contract(contract_path: str, schema_name: str, payload: object) -> None:
    """Consumer-side contract check: validate a fake upstream payload against the provider's
    committed OpenAPI schema (contracts/openapi/<service>.json)."""
    import json  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    from jsonschema import Draft202012Validator  # noqa: PLC0415

    document = json.loads(Path(contract_path).read_text())
    schemas = document["components"]["schemas"]
    name = schema_name if schema_name in schemas else f"{schema_name}-Output"
    root = {"$ref": f"#/components/schemas/{name}", "components": document["components"]}
    Draft202012Validator(root).validate(payload)
