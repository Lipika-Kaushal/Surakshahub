# notification-service — Spec
- **Owner DB:** notification_db · **Port:** 8007 · **Prefix:** /api/v1/notifications · **Implements:** REQ-C-09

## Responsibility
Turn domain events into user notifications (in-app + mock email/SMS log line). No outbound provider in v1.

## Requirements
### NOTIF-01 Event → notification — Implemented
For `user.registered`, `policy.issued`, `policy.cancelled`, `payment.completed`, `payment.failed`: create one IN_APP notification for `data.user_id` with a title/body template, and log a mock email at INFO (`channel=EMAIL_MOCK`, no PII beyond user_id). Duplicate event_id → no duplicate.
### NOTIF-02 My notifications — Implemented
GET /notifications/mine → newest first, paginated, `unread` count.
### NOTIF-03 Mark read — Implemented
POST /notifications/{id}/read: owner only (else 404) → is_read=true.
