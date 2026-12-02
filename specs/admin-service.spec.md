# admin-service — Spec
- **Owner DB:** admin_db · **Port:** 8008 · **Prefix:** /api/v1/admin · **Implements:** REQ-A-04, REQ-A-05

## Responsibility
ADMIN-only read model built from events: KPIs and audit log. Does NOT call other services synchronously.

## Requirements
### ADM-01 Record events — Implemented
Every consumed event is stored in `audit_events` keyed by event_id (duplicates ignored).
### ADM-02 Dashboard — Implemented
GET /admin/dashboard (ADMIN) → {users_registered, policies_created, policies_issued, policies_cancelled, payments_completed, payments_failed, premium_collected (sum of payment.completed amounts, Decimal string), last_event_at}. CLIENT → 403, anonymous → 401.
### ADM-03 Audit log — Implemented
GET /admin/audit-events?event_type=&limit=&offset= (ADMIN), newest first.
