from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.embeddings import HashingEmbedder
from app.llm import ContextClause, Draft, DraftFinding, DraftPart, QuoteRequest
from app.main import create_app
from suraksha_common.events import InMemoryEventBus
from suraksha_common.testing import settings_kwargs
from tests.conftest import (
    ADMIN_H,
    CLIENT_H,
    OPTIMA,
    OPTIMA_V1,
    OPTIMA_V2,
    OTHER_H,
    TERM,
    TERM_V1,
    USER,
    FakeCatalog,
    FakeModel,
    FakePolicies,
    FakeQuotes,
    make_policy,
    upload,
)

ASK = "/api/v1/assistant/ask"
DOCS = "/api/v1/assistant/documents"


def ask(client: TestClient, question: str, headers: dict[str, str] = CLIENT_H, **kw: Any) -> Any:
    return client.post(ASK, json={"question": question, **kw}, headers=headers)


# ---------------------------------------------------------------- documents
def test_ast_01_rbac_on_documents(client: TestClient) -> None:
    assert upload(client, headers={}).status_code == 401
    assert upload(client, headers=CLIENT_H).status_code == 403
    assert client.post(f"{DOCS}/sync-blob-storage", headers={}).status_code == 401
    assert client.post(f"{DOCS}/sync-blob-storage", headers=CLIENT_H).status_code == 403
    assert client.get(DOCS, headers=CLIENT_H).status_code == 403
    assert client.post(f"{DOCS}/reindex", headers=CLIENT_H).status_code == 403


def test_ast_01_blob_sync_reports_missing_storage_configuration(client: TestClient) -> None:
    response = client.post(f"{DOCS}/sync-blob-storage", headers=ADMIN_H)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "BLOB_STORAGE_NOT_CONFIGURED"


def test_ast_01_sync_blob_storage_indexes_policy_pdfs(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import api as assistant_api
    from app.blob_storage import BlobPolicyDocument, SkippedBlob

    monkeypatch.setattr(
        assistant_api,
        "load_policy_documents",
        lambda _settings, _resolve: (
            [
                BlobPolicyDocument(
                    blob_name="health/optima.pdf",
                    product_id=OPTIMA,
                    title="Suraksha Health Optima",
                    content=OPTIMA_V1,
                    effective_from=None,
                )
            ],
            [SkippedBlob("architecture/overview.pdf", "missing product_id blob metadata")],
        ),
    )

    response = client.post(f"{DOCS}/sync-blob-storage", headers=ADMIN_H)

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["imported"]) == 1
    assert body["imported"][0]["product_id"] == OPTIMA
    assert body["imported"][0]["clause_count"] == 8
    assert body["unchanged_blobs"] == []
    assert body["skipped_blobs"] == [
        {
            "blob_name": "architecture/overview.pdf",
            "reason": "missing product_id blob metadata",
        }
    ]


def test_ast_01_blob_sync_resolves_plan_codes_via_catalog_once(
    client: TestClient, catalog: FakeCatalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import api as assistant_api
    from app.blob_storage import BlobPolicyDocument

    def fake_load(_settings: object, resolve: Any) -> tuple[list[BlobPolicyDocument], list[Any]]:
        product_id = resolve(catalog.products[OPTIMA]["code"].lower())  # case-insensitive
        assert resolve("NOPE") is None
        doc = BlobPolicyDocument("optima.md", product_id, "Optima", OPTIMA_V1, None)
        return [doc], []

    monkeypatch.setattr(assistant_api, "load_policy_documents", fake_load)
    body = client.post(f"{DOCS}/sync-blob-storage", headers=ADMIN_H).json()
    assert body["imported"][0]["product_id"] == OPTIMA
    assert catalog.list_calls == 1
    again = client.post(f"{DOCS}/sync-blob-storage", headers=ADMIN_H).json()
    assert again["unchanged_blobs"] == ["optima.md"]


def test_ast_01_upload_splits_into_clauses_and_versions(client: TestClient) -> None:
    r = upload(client)
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["version"] == 1
    assert doc["clause_count"] == 8
    assert doc["uploaded_by"] == "admin-1"

    clauses = client.get(f"{DOCS}/{doc['id']}/clauses", headers=ADMIN_H).json()
    cataract = next(c for c in clauses if c["section_ref"] == "4.2")
    assert cataract["heading"] == "Waiting Periods"
    assert "24 months" in cataract["text"]

    assert upload(client).json()["error"]["code"] == "DOCUMENT_UNCHANGED"
    later = datetime.now(UTC) + timedelta(seconds=1)
    assert upload(client, content=OPTIMA_V2, effective_from=later).json()["version"] == 2
    listing = client.get(DOCS, params={"product_id": OPTIMA}, headers=ADMIN_H).json()
    assert [d["version"] for d in listing["items"]] == [2, 1]
    assert listing["total"] == 2


def test_ast_01_upload_errors(client: TestClient, catalog: FakeCatalog) -> None:
    assert upload(client, product_id="missing").json()["error"]["code"] == "PRODUCT_NOT_FOUND"
    assert upload(client, product_id="../etc").status_code == 422
    assert upload(client).status_code == 201
    early = datetime(2020, 1, 1, tzinfo=UTC)
    r = upload(client, content=OPTIMA_V2, effective_from=early)
    assert r.json()["error"]["code"] == "EFFECTIVE_DATE_NOT_AFTER_PREVIOUS"
    assert client.get(f"{DOCS}/nope/clauses", headers=ADMIN_H).status_code == 404


def test_ast_01_document_limits(catalog: FakeCatalog) -> None:
    settings = Settings(
        **settings_kwargs("assistant-service", llm_provider="extractive", max_document_chars=1000)
    )
    app = create_app(
        settings,
        InMemoryEventBus("assistant-service"),
        catalog_client=catalog,
        policy_client=FakePolicies(),
        quote_client=FakeQuotes(),
        embedder=HashingEmbedder(),
        model=FakeModel(),
    )
    with TestClient(app) as c:
        assert upload(c, content="x" * 1001).json()["error"]["code"] == "DOCUMENT_TOO_LARGE"
        headings_only = "## 1 Heading only\n## 2 Another heading\n"
        assert upload(c, content=headings_only).json()["error"]["code"] == "NO_CLAUSES"


# ---------------------------------------------------------------- ask: plans
def test_ast_02_ask_requires_login(client: TestClient) -> None:
    assert ask(client, "Is cataract covered?", headers={}).status_code == 401


def test_ast_02_answer_cites_the_matching_clause(client: TestClient, model: FakeModel) -> None:
    upload(client)
    r = ask(client, "Does Suraksha Health Optima cover cataract surgery?", product_ids=[OPTIMA])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ANSWERED"
    citation = body["parts"][0]["citations"][0]
    assert citation["section_ref"] == "4.2"
    assert citation["label"] == "Section 4.2, Waiting Periods"
    assert citation["product_name"] == "Suraksha Health Optima"
    assert citation["document_version"] == 1
    assert "24 months" in citation["excerpt"]
    assert body["scope"]["document_versions"] == {OPTIMA: 1}
    assert body["disclaimer"].startswith("This explains")


def test_ast_02_synonyms_retrieve_meaningfully(client: TestClient, model: FakeModel) -> None:
    upload(client)
    ask(client, "is physio included?", product_ids=[OPTIMA])
    assert model.calls[-1]["clauses"][0].section_ref == "5.2"
    ask(client, "What's the waiting period for pre-existing diseases?", product_ids=[OPTIMA])
    assert model.calls[-1]["clauses"][0].section_ref == "4.3"
    ask(client, "How do I file a claim?", product_ids=[OPTIMA])
    assert model.calls[-1]["clauses"][0].section_ref == "7.1"


def test_ast_02_compare_plans_keeps_both_plans_in_context(
    client: TestClient, model: FakeModel
) -> None:
    upload(client)
    upload(client, product_id=TERM, content=TERM_V1)
    ask(client, "What are the exclusions in each plan?", product_ids=[OPTIMA, TERM])
    names = {c.product_name for c in model.calls[-1]["clauses"]}
    assert names == {"Suraksha Health Optima", "Suraksha Term Plus"}


def test_ast_03_invented_citations_are_dropped(client: TestClient, model: FakeModel) -> None:
    upload(client)
    model.responder = lambda *_: Draft(
        status="ANSWERED", parts=[DraftPart(text="Made up.", clause_keys=["C99"])]
    )
    body = ask(client, "Is cataract covered?", product_ids=[OPTIMA]).json()
    assert body["status"] == "NOT_IN_DOCUMENTS"
    assert body["parts"] == []
    assert body["support_message"]
    assert body["answer"] == body["support_message"]


def test_ast_03_no_documents_means_not_in_documents(client: TestClient) -> None:
    body = ask(client, "Is cataract covered?", product_ids=[OPTIMA]).json()
    assert body["status"] == "NOT_IN_DOCUMENTS"
    assert body["scope"]["document_versions"] == {}


def test_ast_03_unrelated_question_finds_nothing(client: TestClient, model: FakeModel) -> None:
    upload(client)
    body = ask(client, "zzqx vvbn", product_ids=[OPTIMA]).json()
    assert model.calls[-1]["clauses"] == []
    assert body["status"] == "NOT_IN_DOCUMENTS"


def test_ast_04_client_sees_only_active_plans(
    client: TestClient, catalog: FakeCatalog, bus: InMemoryEventBus, model: FakeModel
) -> None:
    upload(client)
    upload(client, product_id=TERM, content=TERM_V1)
    catalog.products[TERM]["is_active"] = False
    event = {"product_id": TERM, "code": "T", "action": "DEACTIVATED"}
    delivered = bus.inject("catalog.plan.changed", event)
    bus.deliver(delivered)  # redelivery is ignored (idempotent)

    ask(client, "What is excluded?")
    assert {p.product_id for p in model.calls[-1]["products"]} == {OPTIMA}
    r = ask(client, "What is excluded?", product_ids=[TERM])
    assert r.json()["error"]["code"] == "PRODUCT_NOT_FOUND"

    # Staff search across all plans, including inactive ones.
    ask(client, "Which plans exclude pre-existing conditions?", headers=ADMIN_H)
    assert {p.product_id for p in model.calls[-1]["products"]} == {OPTIMA, TERM}


def test_ast_04_unknown_product_from_catalog_is_deactivated(
    client: TestClient, catalog: FakeCatalog, bus: InMemoryEventBus
) -> None:
    upload(client)
    del catalog.products[OPTIMA]
    bus.inject("catalog.plan.changed", {"product_id": OPTIMA, "code": "X", "action": "UPDATED"})
    r = ask(client, "Is cataract covered?", product_ids=[OPTIMA])
    assert r.json()["error"]["code"] == "PRODUCT_NOT_FOUND"


# ---------------------------------------------------------------- ask: my policy
def test_ast_05_answers_from_the_version_the_customer_bought(
    client: TestClient, policies: FakePolicies, model: FakeModel
) -> None:
    upload(client, effective_from=datetime(2026, 1, 1, tzinfo=UTC))
    upload(client, content=OPTIMA_V2, effective_from=datetime(2026, 6, 1, tzinfo=UTC))
    policies.policies["old"] = make_policy("old", USER, datetime(2026, 3, 1, tzinfo=UTC))
    policies.policies["new"] = make_policy("new", USER, datetime(2026, 7, 1, tzinfo=UTC))

    body = ask(client, "Is cataract surgery covered under my policy?", policy_id="old").json()
    assert body["scope"]["document_versions"] == {OPTIMA: 1}
    assert "24 months" in body["parts"][0]["citations"][0]["excerpt"]
    assert model.calls[-1]["policy"].status == "ACTIVE"

    body = ask(client, "Is cataract surgery covered under my policy?", policy_id="new").json()
    assert body["scope"]["document_versions"] == {OPTIMA: 2}
    assert "12 months" in body["parts"][0]["citations"][0]["excerpt"]

    # Pre-purchase questions use the terms in force now (v2).
    ask(client, "Is cataract surgery covered?", product_ids=[OPTIMA])
    assert {c.version for c in model.calls[-1]["clauses"]} == {2}


def test_ast_05_never_another_customers_policy(client: TestClient, policies: FakePolicies) -> None:
    upload(client)
    policies.policies["p1"] = make_policy("p1", USER, datetime.now(UTC))
    r = ask(client, "Is physiotherapy covered?", headers=OTHER_H, policy_id="p1")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "POLICY_NOT_FOUND"
    assert ask(client, "Is physio covered?", policy_id="missing").status_code == 404
    assert ask(client, "Is physio covered?", headers=ADMIN_H, policy_id="p1").status_code == 200
    r = ask(client, "x?!", policy_id="p1", product_ids=[OPTIMA])
    assert r.json()["error"]["code"] == "SCOPE_CONFLICT"


def test_ast_05_policy_bought_before_any_document(
    client: TestClient, policies: FakePolicies
) -> None:
    upload(client)
    policies.policies["p0"] = make_policy("p0", USER, datetime(2020, 1, 1, tzinfo=UTC))
    body = ask(client, "Is physiotherapy covered?", policy_id="p0").json()
    assert body["status"] == "NOT_IN_DOCUMENTS"
    assert body["support_message"]


# ---------------------------------------------------------------- ask: prices
def price(**kw: Any) -> Any:
    return lambda *_: Draft(status="PRICE_REQUEST", quote=QuoteRequest(**kw))


def test_ast_06_price_comes_from_the_calculator(
    client: TestClient, model: FakeModel, quotes: FakeQuotes
) -> None:
    upload(client)
    model.responder = price(age=40, sum_insured="5,00,000", term_years=1, smoker=False)
    body = ask(client, "How much would Health Optima cost me at age 40?", product_ids=[OPTIMA])
    body = body.json()
    assert body["status"] == "QUOTED"
    assert quotes.calls == [
        {
            "product_id": OPTIMA,
            "age": 40,
            "sum_insured": "500000",
            "term_years": 1,
            "smoker": False,
            "riders": [],
        }
    ]
    assert body["quote"]["total_payable"] == "1770.00"
    assert body["quote"]["quote_id"] == "quote-1"
    assert "₹1770.00" in body["answer"]


def test_ast_06_missing_details_are_requested(
    client: TestClient, model: FakeModel, quotes: FakeQuotes
) -> None:
    upload(client)
    upload(client, product_id=TERM, content=TERM_V1)
    model.responder = price(age=40, product_id="not-in-scope")
    body = ask(client, "How much would it cost at 40?").json()
    assert body["status"] == "NEEDS_DETAILS"
    assert set(body["missing_details"]) == {"product_id", "sum_insured", "term_years", "smoker"}
    assert "your age" not in body["answer"]
    assert quotes.calls == []
    assert body["quote"] is None


def test_ast_06_calculator_rejection_is_explained(
    client: TestClient, model: FakeModel, quotes: FakeQuotes
) -> None:
    upload(client)
    quotes.reject = {"error": {"code": "AGE_OUT_OF_RANGE", "message": "Age must be 18-65"}}
    model.responder = price(age=80, sum_insured="bad", term_years=1, smoker=True)
    body = ask(client, "price at 80?", product_ids=[OPTIMA]).json()
    assert body["missing_details"] == ["sum_insured"]
    model.responder = price(age=80, sum_insured="500000", term_years=1, smoker=True)
    body = ask(client, "price at 80?", product_ids=[OPTIMA]).json()
    assert body["status"] == "NEEDS_DETAILS"
    assert "Age must be 18-65" in body["answer"]


# ---------------------------------------------------------------- admin tools
def test_ast_07_consistency_check(
    client: TestClient, catalog: FakeCatalog, model: FakeModel
) -> None:
    catalog.products[OPTIMA]["description"] = (
        "Cataract surgery covered after just 12 months. Covers physiotherapy at home."
    )
    catalog.products[OPTIMA]["features"] = ["Cashless claims", "Cashless claims"]
    upload(client)
    model.findings = [
        DraftFinding("Cataract surgery covered after just 12 months.", "CONTRADICTS", "24", ["C1"]),
        DraftFinding("Covers physiotherapy at home.", "CONSISTENT", "no cite", []),
        DraftFinding("Cashless claims", "NOT_IN_DOCUMENT", "-", ["C1"]),
    ]
    url = "/api/v1/assistant/consistency-check"
    assert client.post(url, json={"product_id": OPTIMA}, headers=CLIENT_H).status_code == 403
    r = client.post(url, json={"product_id": OPTIMA}, headers=ADMIN_H)
    assert r.status_code == 200, r.text
    report = r.json()
    assert report["contradictions"] == 1
    assert report["document_version"] == 1
    statements = model.consistency_calls[-1]["statements"]
    assert statements == [
        "Cataract surgery covered after just 12 months.",
        "Covers physiotherapy at home.",
        "Cashless claims",
    ]
    contradiction, unsupported, absent = report["findings"]
    assert contradiction["citations"][0]["label"].startswith("Section")
    assert unsupported["verdict"] == "NOT_IN_DOCUMENT"
    assert absent["citations"] == []

    url_body = {"product_id": TERM}
    r = client.post(url, json=url_body, headers=ADMIN_H)
    assert r.json()["error"]["code"] == "DOCUMENT_NOT_FOUND"
    r = client.post(url, json={"product_id": "missing"}, headers=ADMIN_H)
    assert r.json()["error"]["code"] == "PRODUCT_NOT_FOUND"


def test_ast_07_consistency_without_marketing_text(client: TestClient, model: FakeModel) -> None:
    upload(client)
    r = client.post(
        "/api/v1/assistant/consistency-check", json={"product_id": OPTIMA}, headers=ADMIN_H
    )
    assert r.json()["findings"] == []
    assert model.consistency_calls == []


def test_ast_08_reindex(client: TestClient) -> None:
    upload(client)
    r = client.post(f"{DOCS}/reindex", headers=ADMIN_H)
    assert r.json() == {"embedding_model": "hashing-v1-1024", "clauses_reindexed": 8}


def test_ast_09_extractive_mode_end_to_end(
    catalog: FakeCatalog, policies: FakePolicies, quotes: FakeQuotes
) -> None:
    settings = Settings(**settings_kwargs("assistant-service", llm_provider="extractive"))
    app = create_app(
        settings,
        InMemoryEventBus("assistant-service"),
        catalog_client=catalog,
        policy_client=policies,
        quote_client=quotes,
    )
    with TestClient(app) as c:
        upload(c)
        body = ask(c, "Is cataract surgery covered?", product_ids=[OPTIMA]).json()
        assert body["status"] == "ANSWERED"
        assert body["parts"][0]["text"].startswith("Suraksha Health Optima, Section 4.2")
        body = ask(c, "Is physiotherapy covered?", product_ids=[OPTIMA]).json()
        assert [p["citations"][0]["section_ref"] for p in body["parts"]] == ["5.2"]
        body = ask(c, "Does it cover hair transplant in space?", product_ids=[OPTIMA]).json()
        assert body["status"] == "NOT_IN_DOCUMENTS"
        assert body["support_message"]
        body = ask(c, "How much will this plan cost me?", product_ids=[OPTIMA]).json()
        assert body["status"] == "NEEDS_DETAILS"
        assert quotes.calls == []
        assert set(body["missing_details"]) == {"age", "sum_insured", "term_years", "smoker"}
        body = ask(
            c,
            "What would be the premium? I am 35, non-smoker, 5 lakh cover for 1 year.",
            product_ids=[OPTIMA],
        ).json()
        assert body["status"] == "QUOTED"
        assert body["quote"]["total_payable"] == "1770.00"
        assert quotes.calls[-1]["sum_insured"] == "500000"
        r = c.post(
            "/api/v1/assistant/consistency-check", json={"product_id": OPTIMA}, headers=ADMIN_H
        )
        assert r.status_code == 200  # no marketing text -> nothing to check
        catalog.products[OPTIMA]["features"] = ["Cataract cover"]
        r = c.post(
            "/api/v1/assistant/consistency-check", json={"product_id": OPTIMA}, headers=ADMIN_H
        )
        assert r.status_code == 503
        assert r.json()["error"]["code"] == "ASSISTANT_UNAVAILABLE"


def test_ast_09_mismatched_embeddings_are_skipped(
    client: TestClient, model: FakeModel, catalog: FakeCatalog
) -> None:
    upload(client)
    service = client.app.state.assistant_service  # type: ignore[attr-defined]
    service.embedder = HashingEmbedder(dim=256)  # provider changed without reindex
    ask(client, "Is cataract covered?", product_ids=[OPTIMA])
    assert model.calls[-1]["clauses"] == []
    client.post(f"{DOCS}/reindex", headers=ADMIN_H)
    ask(client, "Is cataract covered?", product_ids=[OPTIMA])
    first: ContextClause = model.calls[-1]["clauses"][0]
    assert first.section_ref == "4.2"
