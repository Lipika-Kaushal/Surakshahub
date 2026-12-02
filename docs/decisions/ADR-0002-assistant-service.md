# ADR-0002: assistant-service (retrieval-augmented insurance assistant)

- **Status:** Accepted — implementation requested by the product owner on 2026-12-02. Items under
  "Needs human confirmation" stay open until signed off.
- **Date:** 2026-12-02

## Context
Customers and staff need answers from long policy wordings ("Does Health Optima cover cataract
surgery?", "Is physiotherapy covered under my policy?", "Which plans exclude pre-existing conditions for
less than 4 years?") with the clause each answer came from. The approved architecture (ADR-0001) has no
store of policy wording and no LLM.

## Decision
- New service **assistant-service** (port 8009, `assistant_db`, gateway prefix `/api/v1/assistant`).
- It owns versioned policy documents and their clauses + embeddings. Catalog stays the owner of products;
  assistant keeps a small product read model updated from `catalog.plan.changed` (new consumer).
- New **sync edges**: assistant → catalog `GET product`; assistant → policy `GET policy` (ownership
  re-checked in assistant); assistant → premium-calculation `POST /quotes` (single attempt).
  `suraksha_common.http.ServiceClient` gains `post_json` (never retried).
- New **dependency/technology**: `anthropic` Python SDK (Claude, default `claude-opus-5-5`, structured
  outputs, server-side refusal fallback). Optional Voyage AI embeddings over HTTPS (httpx, no SDK).
  Default embedder is local feature hashing so the service runs without any external call.
- Vectors are stored as JSON on `clauses` and scored in Python over the scoped documents (one plan ≈ tens
  to hundreds of clauses). pgvector is **Planned** when cross-plan corpora grow.
- `LLM_PROVIDER=extractive` mode returns cited clauses without an LLM (dev, CI, outage fallback).

## Guardrails
- Money never comes from the model: pricing questions are converted to calculator requests.
- Answers are grounded: citations are validated against the clauses actually supplied; ungrounded parts
  are dropped and the user is pointed to support.
- Policy answers use the document version in force at purchase (immutable versions + `effective_from`).
- Clause text and user questions are escaped and wrapped as data in the prompt (prompt-injection hygiene).
- No customer PII is embedded or stored; logs exclude question/answer text.

## Consequences
- + Self-serve answers before and after purchase; every answer is checkable against a clause.
- − Third-party processing: questions and clause text are sent to Anthropic (and Voyage if enabled).
- − LLM cost and latency per question; extractive fallback keeps the feature usable without a key.
- − Lexical default embedder is weaker than semantic embeddings for paraphrases.

## Needs human confirmation
1. Sending customer questions + policy facts (plan, sum insured, dates) to Anthropic: data-processing
   agreement / data residency (relates to open question Q10). Update `docs/security-guidelines.md` once approved.
2. Embedding provider: keep local hashing, or approve Voyage AI (new vendor) for semantic search.
3. A dedicated, stricter gateway rate limit for `/api/v1/assistant/ask` (today the global limit applies).
4. Whether ADMIN-uploaded documents need a review/approval step before customers see them.

## Alternatives considered
Put RAG inside catalog-service (rejected: mixes product CRUD with LLM concerns and new external deps).
Long-context "whole document in the prompt" without retrieval (works for one plan, not for cross-plan
search, and costs more per question). Frontend-only price handoff (rejected: spec requires the assistant
to fetch the calculator's price).
