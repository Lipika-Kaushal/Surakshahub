# customer-service — Spec
- **Owner DB:** customer_db · **Port:** 8002 · **Prefix:** /api/v1/customers · **Implements:** REQ-C-10, REQ-A-03

## Responsibility
Customer profile data and nominees. Does NOT handle credentials.

## Requirements
### CUST-01 Profile from registration event — Implemented
When `user.registered` with role CLIENT is consumed, a profile (user_id, email, full_name, phone) is created. Duplicate event → no change.
### CUST-02 Get my profile — Implemented
GET /me (CLIENT) → profile; if missing (event not yet processed) create an empty one from token claims.
### CUST-03 Update my profile — Implemented
PUT /me with full_name (2–120), phone (10–15 digits, optional leading +), date_of_birth (past, age 18–100), city, smoker → updated profile. Invalid → 422.
### CUST-04 Nominees — Implemented
POST /me/nominees {name, relationship (SPOUSE|CHILD|PARENT|SIBLING|OTHER), share_percent 1–100}. Sum of shares > 100 → 400 `NOMINEE_SHARE_EXCEEDED`. Max 5 nominees → 400 `NOMINEE_LIMIT`. DELETE another user's nominee → 404.
### CUST-05 Admin list — Implemented
GET /customers (ADMIN) paginated. CLIENT → 403.

## Events
Consumes `user.registered`.
