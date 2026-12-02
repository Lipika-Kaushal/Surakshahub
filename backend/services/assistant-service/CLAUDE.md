# assistant-service — agent notes

- **Responsibility:** Insurance assistant (RAG): indexes plan policy documents into clauses, answers
  CLIENT/ADMIN questions only from those clauses with citations, hands pricing to the calculator.
- **Port:** 8009 · **Database:** assistant_db (this service only)
- **Dependencies:** sync → catalog (product), policy (caller's policy), premium-calculation (POST quote);
  consumes `catalog.plan.changed`; external Anthropic API (LLM), optionally Voyage AI (embeddings), and
  optional Azure Blob Storage policy-PDF ingestion
- **Spec (source of truth):** `specs/assistant-service.spec.md` · **Contract:** `contracts/openapi/assistant-service.json`
- **Decision record:** `docs/decisions/ADR-0002-assistant-service.md`

Invariants (do not weaken without a human):
- The model never produces money. Prices only via `HttpQuoteClient` → premium-calculation-service.
- Every answer part must cite supplied clauses; invented citations are dropped (`_grounded_parts`).
- A CLIENT only reaches their own policy (ownership re-checked here, not trusted from the gateway).
- No customer data in `assistant_db` or embeddings; never log question/answer text.
- Policy questions use the document version in force at purchase (`document_at`).

Layout: `chunking.py` (clause splitter) · `embeddings.py` (hashing / Voyage) · `llm.py` (Claude adapter,
extractive fallback, prompts + JSON schemas) · `service.py` (scope, retrieval, grounding, quotes).
Tests inject fakes for catalog/policy/calc and the model (`tests/conftest.py`); no network in tests.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py assistant-service` and update
`frontend/src/shared/api/types.ts`.
