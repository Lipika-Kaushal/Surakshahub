"""Approved sync edge payment -> policy, plus the mock payment gateway."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from app.config import Settings
from suraksha_common.http import ServiceClient


class PolicyClient(Protocol):
    def get_policy(self, policy_id: str) -> dict[str, Any] | None: ...


class HttpPolicyClient:
    def __init__(self, settings: Settings) -> None:
        self._client = ServiceClient(base_url=settings.policy_url, settings=settings)

    def get_policy(self, policy_id: str) -> dict[str, Any] | None:
        return self._client.get_json(f"/api/v1/policies/{policy_id}")


@dataclass(frozen=True)
class GatewayResult:
    success: bool
    reference: str
    reason: str | None = None


class MockPaymentGateway:
    """Stand-in for a real PG (docs/open-questions.md Q2). Never receives card/UPI secrets."""

    def charge(self, amount: Decimal, method: str, *, fail: bool) -> GatewayResult:
        reference = f"MOCK-{method}-{secrets.token_hex(6).upper()}"
        if fail or amount <= 0:
            return GatewayResult(False, reference, "DECLINED_BY_GATEWAY")
        return GatewayResult(True, reference)
