# payment-service — Spec
- **Owner DB:** payment_db · **Port:** 8006 · **Prefix:** /api/v1/payments · **Implements:** REQ-C-06, REQ-A-03

## Responsibility
Charge the premium for a pending policy via a mock gateway. Never stores card/UPI secrets.

## Requirements
### PAY-01 Pay — Implemented
POST /payments {policy_id, method UPI|CARD|NETBANKING, simulate_failure=false} with header `Idempotency-Key` (8–64 chars, else 400 `IDEMPOTENCY_KEY_REQUIRED`), CLIENT only. Fetch policy (policy-service). Not owner → 404; status ≠ PENDING_PAYMENT → 409 `INVALID_STATE`; a SUCCESS payment already exists for the policy → 409 `ALREADY_PAID` (guards the window before the policy is activated by the event). Amount = policy.premium_amount. Mock gateway → SUCCESS (or FAILED when `simulate_failure` and `PAYMENT_ALLOW_SIMULATED_FAILURE=true`). Publishes `payment.completed` / `payment.failed`. Returns 201 `PaymentOut`.
### PAY-02 Idempotency — Implemented
Same user + same Idempotency-Key → returns the original payment (200) without charging or publishing again.
### PAY-03 Lists — Implemented
GET /payments/mine (CLIENT); GET /payments (ADMIN).
### PAY-04 Policy service down — Implemented
→ 503 `UPSTREAM_UNAVAILABLE`, nothing persisted.
