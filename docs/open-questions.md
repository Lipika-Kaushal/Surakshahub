# Open Questions & Assumptions

Missing or conflicting information found while establishing context. Agents must not resolve
these by guessing; items marked **ASSUMED** are working defaults chosen for v1 that a human should confirm.

| # | Topic | Gap / conflict | v1 position |
|---|---|---|---|
| Q1 | Premium rating rules | No actuarial tables were provided. | **ASSUMED** simple rule-based engine (see `specs/premium-calculation-service.spec.md`). Replace with insurer-approved tables before go-live. |
| Q2 | Payment gateway | No real provider chosen. | **ASSUMED** mock gateway inside payment-service. Real integration needs an ADR. |
| Q3 | Email/SMS provider | Not specified. | **ASSUMED** logged mock + in-app inbox. |
| Q4 | Hosting target | "Production" not defined (K8s? ECS? VM?). | CI deploy jobs are placeholders gated by GitHub environments; no real deployment performed. |
| Q5 | Admin onboarding | Who creates admins? | **ASSUMED** bootstrap admin from env; further admin creation out of scope v1. |
| Q6 | "premiumpolicies" (from brief) | Ambiguous: premium plans vs purchased policies. | Mapped to policy-service (purchased policies) + premium-calculation-service (quotes). |
| Q7 | "insurance" vs "policies" services (from brief) | Overlap. | catalog-service = insurance products; policy-service = customer policies. |
| Q8 | Refunds on cancellation | Not specified. | No refund flow in v1; cancellation is a status change only. |
| Q9 | Migrations | No tool specified. | `create_all` at startup for v1; Alembic **planned** (ADR needed). |
| Q10 | Data residency / IRDAI compliance | Not specified. | Out of scope for this codebase; flag before production. |
| Q12 | Assistant: third-party LLM processing | Customer questions and policy facts go to Anthropic. | Needs DPA/residency sign-off before production (ADR-0002). Compose defaults to extractive mode. |
| Q13 | Assistant: embedding provider | Local hashing is lexical; Voyage AI is semantic but a new vendor. | **ASSUMED** hashing by default; Voyage opt-in. |
| Q14 | Assistant: rate limit | `/assistant/ask` is costlier than other routes. | Global gateway limit applies; dedicated limit needs approval. |
| Q11 | Harness brief says "request approval before creating config files" vs user asked to start implementing now | Conflict in instructions. | The user's direct instruction to implement took precedence; all harness files are proposals open to review. |
