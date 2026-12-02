from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.embeddings import HashingEmbedder
from app.llm import (
    ContextClause,
    Draft,
    DraftFinding,
    DraftPart,
    PolicyFacts,
    ProductBrief,
)
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header, settings_kwargs

OPTIMA = "11111111-1111-1111-1111-111111111111"
TERM = "22222222-2222-2222-2222-222222222222"
USER = "user-1"
ADMIN_H = auth_header(Role.ADMIN, "admin-1")
CLIENT_H = auth_header(Role.CLIENT, USER)
OTHER_H = auth_header(Role.CLIENT, "intruder")

OPTIMA_V1 = """# Suraksha Health Optima - Policy Wording

This document sets out the terms of the Suraksha Health Optima plan.

## 1 Definitions
1.1 Pre-existing disease means any condition diagnosed within 48 months before the policy start.

## 4 Waiting Periods
4.1 An initial waiting period of 30 days applies to all illnesses, except accidents.
4.2 Cataract surgery is covered after a waiting period of 24 months.
4.3 Pre-existing diseases are covered after 36 months of continuous coverage.

## 5 Exclusions
5.1 Cosmetic surgery is not covered unless needed after an accident.
5.2 Physiotherapy is covered only when prescribed following hospitalisation, up to 10 sessions.

## 7 Claims
7.1 To file a claim, notify the insurer within 48 hours of hospitalisation through the helpline.
"""
OPTIMA_V2 = OPTIMA_V1.replace("waiting period of 24 months", "waiting period of 12 months")
TERM_V1 = """# Suraksha Term Plus - Policy Wording

## 2 Benefits
2.1 The sum insured is paid to the nominee on death of the life assured during the term.

## 3 Exclusions
3.1 Suicide within 12 months of the policy start is not covered.
3.2 Pre-existing conditions not disclosed at proposal are excluded for 4 years.
"""


def product(pid: str, name: str, *, active: bool = True, **extra: Any) -> dict[str, Any]:
    data = {
        "id": pid,
        "code": name.upper().replace(" ", "-")[:20],
        "name": name,
        "category": "HEALTH" if pid == OPTIMA else "LIFE",
        "insurer_name": "Suraksha General",
        "description": "",
        "base_rate_per_thousand": "2.5000",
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
    data.update(extra)
    return data


def make_policy(pid: str, user_id: str, created_at: datetime) -> dict[str, Any]:
    return {
        "id": pid,
        "policy_number": "SH-0001",
        "user_id": user_id,
        "quote_id": f"q-{pid}",
        "product_id": OPTIMA,
        "product_name": "Suraksha Health Optima",
        "category": "HEALTH",
        "sum_insured": "500000.00",
        "term_years": 1,
        "premium_amount": "1770.00",
        "status": "ACTIVE",
        "start_date": created_at.date().isoformat(),
        "end_date": (created_at + timedelta(days=365)).date().isoformat(),
        "created_at": created_at.isoformat(),
        "updated_at": created_at.isoformat(),
    }


def make_quote(payload: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(UTC)
    return {
        "id": "quote-1",
        "product_id": payload["product_id"],
        "product_name": "Suraksha Health Optima",
        "category": "HEALTH",
        "user_id": None,
        "age": payload["age"],
        "sum_insured": "500000.00",
        "term_years": payload["term_years"],
        "smoker": payload["smoker"],
        "riders": [],
        "base_premium": "1250.00",
        "age_loading": "250.00",
        "smoker_loading": "0.00",
        "rider_premium": "0.00",
        "annual_premium": "1500.00",
        "gst": "270.00",
        "total_payable": "1770.00",
        "created_at": now.isoformat(),
        "valid_until": (now + timedelta(days=30)).isoformat(),
    }


class FakeCatalog:
    def __init__(self) -> None:
        self.products = {
            OPTIMA: product(OPTIMA, "Suraksha Health Optima"),
            TERM: product(TERM, "Suraksha Term Plus"),
        }

        self.list_calls = 0

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        return self.products.get(product_id)

    def list_products(self) -> list[dict[str, Any]]:
        self.list_calls += 1
        return [p for p in self.products.values() if p["is_active"]]


class FakePolicies:
    def __init__(self) -> None:
        self.policies: dict[str, dict[str, Any]] = {}

    def get_policy(self, policy_id: str) -> dict[str, Any] | None:
        return self.policies.get(policy_id)


class FakeQuotes:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.reject: dict[str, Any] | None = None

    def create_quote(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        self.calls.append(payload)
        if self.reject is not None:
            return 400, self.reject
        return 201, make_quote(payload)


def cite_first(question: str, clauses: list[ContextClause], *_: Any) -> Draft:
    if not clauses:
        return Draft(status="NOT_IN_DOCUMENTS")
    return Draft(
        status="ANSWERED",
        parts=[DraftPart(text=f"From {clauses[0].label}.", clause_keys=[clauses[0].key])],
    )


class FakeModel:
    """Records what the model was given; behaviour is set per test via ``responder``."""

    def __init__(self) -> None:
        self.responder: Callable[..., Draft] = cite_first
        self.calls: list[dict[str, Any]] = []
        self.findings: list[DraftFinding] = []
        self.consistency_calls: list[dict[str, Any]] = []

    def answer(
        self,
        question: str,
        clauses: list[ContextClause],
        products: list[ProductBrief],
        policy: PolicyFacts | None,
    ) -> Draft:
        self.calls.append(
            {"question": question, "clauses": clauses, "products": products, "policy": policy}
        )
        return self.responder(question, clauses, products, policy)

    def check_consistency(
        self, product: ProductBrief, statements: list[str], clauses: list[ContextClause]
    ) -> list[DraftFinding]:
        self.consistency_calls.append(
            {"product": product, "statements": statements, "clauses": clauses}
        )
        return self.findings


@pytest.fixture
def bus() -> InMemoryEventBus:
    return InMemoryEventBus("assistant-service")


@pytest.fixture
def catalog() -> FakeCatalog:
    return FakeCatalog()


@pytest.fixture
def policies() -> FakePolicies:
    return FakePolicies()


@pytest.fixture
def quotes() -> FakeQuotes:
    return FakeQuotes()


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def client(
    bus: InMemoryEventBus,
    catalog: FakeCatalog,
    policies: FakePolicies,
    quotes: FakeQuotes,
    model: FakeModel,
) -> Iterator[TestClient]:
    settings = Settings(**settings_kwargs("assistant-service", llm_provider="extractive"))
    app = create_app(
        settings,
        bus,
        catalog_client=catalog,
        policy_client=policies,
        quote_client=quotes,
        embedder=HashingEmbedder(),
        model=model,
    )
    with TestClient(app) as c:
        yield c


def upload(
    client: TestClient,
    product_id: str = OPTIMA,
    content: str = OPTIMA_V1,
    effective_from: datetime | None = None,
    headers: dict[str, str] = ADMIN_H,
) -> Any:
    body: dict[str, Any] = {"product_id": product_id, "title": "Policy wording", "content": content}
    if effective_from is not None:
        body["effective_from"] = effective_from.isoformat()
    return client.post("/api/v1/assistant/documents", json=body, headers=headers)
