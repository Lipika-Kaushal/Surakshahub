# Event Catalog

Exchange: `surakshahub.events` (topic, durable). Routing key = `event_type`.
Each consumer service declares a durable queue `<service>.events` bound to the keys it needs.

## Envelope (all events)
```json
{
  "event_id": "uuid",
  "event_type": "payment.completed",
  "occurred_at": "2026-12-01T10:00:00Z",
  "producer": "payment-service",
  "correlation_id": "uuid-or-null",
  "data": { }
}
```
Consumers MUST be idempotent (record `event_id` in `processed_events` or use it as PK).
Delivery today: publish after DB commit, at-most-once on producer crash (outbox **planned**).
Consumers ack after successful handling; handler exceptions → nack without requeue + ERROR log
(dead-letter queue **planned**).

## Events
| Event | Producer | data fields | Consumers |
|---|---|---|---|
| `user.registered` | auth | `user_id, email, full_name, phone, role` | customer, notification, admin |
| `catalog.plan.changed` | catalog | `product_id, code, action` (`CREATED`/`UPDATED`/`DEACTIVATED`) | admin, assistant |
| `policy.created` | policy | `policy_id, user_id, product_id, premium_amount` | admin |
| `policy.issued` | policy | `policy_id, policy_number, user_id, product_name, premium_amount, start_date, end_date` | notification, admin |
| `policy.cancelled` | policy | `policy_id, user_id, cancelled_by` | notification, admin |
| `payment.completed` | payment | `payment_id, policy_id, user_id, amount, method` | policy, notification, admin |
| `payment.failed` | payment | `payment_id, policy_id, user_id, amount, method, reason` | policy, notification, admin |

Money fields in events are decimal strings. Adding an optional field is non-breaking; removing or
renaming a field requires a new event type (e.g. `payment.completed.v2`) and an ADR.
