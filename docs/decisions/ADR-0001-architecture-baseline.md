# ADR-0001: Architecture baseline

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
SurakshaHub needs CLIENT and ADMIN capabilities for an insurance marketplace, built as ≥7 microservices,
developed largely by AI coding agents that need an unambiguous, stable structure.

## Decision
- 8 domain services + 1 API gateway as listed in `architecture/skill.md` §2.
- Python/FastAPI for every backend service (one stack keeps agent context small and conventions uniform).
- Database-per-service on PostgreSQL; RabbitMQ topic exchange for domain events.
- Exactly four synchronous edges (calc→catalog, policy→calc, policy→catalog, payment→policy).
- Single React SPA with role-routed CLIENT and ADMIN modules behind one gateway.
- Shared code limited to `suraksha-common` (config, auth, errors, logging, events, http client, health).

## Consequences
- + Independent deployability, clear ownership, small per-task context for agents.
- − Eventual consistency between policy and payment; dashboard numbers lag events slightly.
- − Changes to `suraksha-common` ripple to all services → must run all service test suites.

## Alternatives considered
Monolith (rejected: requirement NFR-01). Polyglot services (rejected: more context, more tooling).
Kafka (rejected: heavier than needed for event volume).
