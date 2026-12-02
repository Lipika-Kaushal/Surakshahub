# SurakshaHub — Business Requirements

> Source of truth for *what* the product must do. Architecture lives in `architecture/skill.md`;
> per-service behaviour lives in `specs/<service>.spec.md`. Requirement IDs (e.g. `REQ-C-04`) are
> referenced from specs and tests.

## 1. Product summary
SurakshaHub is an online insurance marketplace (similar in spirit to an aggregator like PolicyBazaar).
Customers compare insurance products, calculate premiums, buy a policy, pay for it and manage their
policies. Insurer staff manage the product catalogue and oversee customers, policies and payments.

## 2. Actors and modules
| Actor | Role claim | Frontend module | Notes |
|---|---|---|---|
| Visitor | none | CLIENT (public pages) | Can browse products and use the calculator |
| Customer | `CLIENT` | CLIENT | Self-registers |
| Insurer staff | `ADMIN` | ADMIN | Never self-registers; bootstrapped by config |
| Internal service | `SERVICE` | — | Service-to-service calls only |

## 3. Functional requirements — CLIENT module
| ID | Requirement |
|---|---|
| REQ-C-01 | A visitor can register with email, password, full name and phone. Registered users always get role `CLIENT`. |
| REQ-C-02 | A user can log in and receives a short-lived access token and a rotating refresh token. |
| REQ-C-03 | A visitor can browse active insurance products, filtered by category (HEALTH, LIFE, MOTOR, TRAVEL). |
| REQ-C-04 | A visitor can calculate a premium for a product (age, sum insured, term, smoker, riders) and receive an itemised breakdown including 18% GST. |
| REQ-C-05 | A logged-in customer can purchase a policy from a valid, unexpired quote. The premium charged is the one computed by the calculation service — never a client-supplied amount. |
| REQ-C-06 | A customer can pay the premium (mock payment gateway: UPI / CARD / NETBANKING). Repeated submissions with the same Idempotency-Key never charge twice. |
| REQ-C-07 | On successful payment the policy becomes `ACTIVE` with a policy number and start/end dates. |
| REQ-C-08 | A customer can list and view only their own policies and payments. |
| REQ-C-09 | A customer receives in-app notifications for registration, policy issuance, payment success/failure and cancellation. |
| REQ-C-10 | A customer can view/update their profile and manage nominees. |
| REQ-C-11 | A customer can cancel their own policy. |
| REQ-C-12 | A logged-in customer can complete a guided application for a valid quote, review the proposal, and continue to payment. |
| REQ-C-13 | A customer can view and print a clearly identified, non-contractual policy specimen for a policy record. |

## 4. Functional requirements — ADMIN module
| ID | Requirement |
|---|---|
| REQ-A-01 | An admin logs in with the same login endpoint; the UI routes by role. |
| REQ-A-02 | An admin can create, update and deactivate insurance products. Products are never hard-deleted. |
| REQ-A-03 | An admin can list all customers, all policies (filter by status) and all payments. |
| REQ-A-04 | An admin can see a dashboard: users registered, policies issued, policies cancelled, payments completed/failed, total premium collected. |
| REQ-A-05 | An admin can view an audit log of all domain events. |
| REQ-A-06 | An admin can cancel any policy. |

## 5. Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-01 | Microservice architecture, minimum 7 services, database-per-service. |
| NFR-02 | All external traffic enters through the API gateway. |
| NFR-03 | Passwords hashed with bcrypt; JWT access token TTL 15 min; refresh token TTL 7 days with rotation. |
| NFR-04 | Role-based authorization enforced in every service (gateway checks are defence in depth only). |
| NFR-05 | No secrets in source code; configuration via environment variables. |
| NFR-06 | Every service exposes `GET /health` and `GET /ready`. |
| NFR-07 | Structured JSON logs with `X-Correlation-ID` propagated across services and events. |
| NFR-08 | Money is handled as `Decimal` with 2 decimal places, ROUND_HALF_UP, currency INR. |
| NFR-09 | Each service passes lint, type check, unit tests, contract tests and Snyk scans before merge. |
| NFR-10 | Separate dev, test and prod environments; prod deploy requires manual approval. |

## 6. Out of scope (do not build without approval)
Claims processing, real payment gateway integration, real email/SMS providers, KYC document upload,
insurer-side underwriting, multi-currency, mobile apps.
