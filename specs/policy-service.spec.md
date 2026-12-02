# policy-service — Spec
- **Owner DB:** policy_db · **Port:** 8005 · **Prefix:** /api/v1/policies · **Implements:** REQ-C-05, REQ-C-07, REQ-C-08, REQ-C-11, REQ-A-03, REQ-A-06

## Responsibility
Lifecycle of purchased policies: `PENDING_PAYMENT → ACTIVE → CANCELLED` (also `PENDING_PAYMENT → CANCELLED`).

## Requirements
### POL-01 Purchase from quote — Implemented
POST /policies {quote_id} (CLIENT). Fetch quote (calc) and product (catalog). Quote must be owned by caller or anonymous, and not expired (400 `QUOTE_EXPIRED`); a quote can back only one policy (409 `QUOTE_ALREADY_USED`). Creates policy with premium_amount = quote.total_payable, status PENDING_PAYMENT. Publishes `policy.created`. ADMIN → 403.
### POL-02 My policies / detail — Implemented
GET /policies/mine (CLIENT). GET /policies/{id}: owner, ADMIN, SERVICE; others 404.
### POL-03 Activate on payment — Implemented
Consume `payment.completed`: if policy PENDING_PAYMENT and amount equals premium_amount → ACTIVE, policy_number `SH-<YYYY>-<8 hex upper>`, start_date today, end_date = start + term_years years − 1 day; publish `policy.issued`. Amount mismatch → log ERROR, no change. Duplicate event → no-op.
### POL-04 Payment failed — Implemented
Consume `payment.failed`: no state change (stays PENDING_PAYMENT); idempotent.
### POL-05 Cancel — Implemented
POST /policies/{id}/cancel: owner or ADMIN; ACTIVE or PENDING_PAYMENT → CANCELLED, publishes `policy.cancelled`; already CANCELLED → 409 `INVALID_STATE`.
### POL-06 Admin list — Implemented
GET /policies?status= (ADMIN) paginated.

## Dependencies
Sync: calc `GET /api/v1/quotes/{id}`, catalog `GET /api/v1/catalog/products/{id}`. Events in/out per event catalog.
