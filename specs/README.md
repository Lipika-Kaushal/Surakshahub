# Spec-Driven Development (SDD)

Flow for every change: **requirement (docs/requirements.md) → spec (here) → contract (OpenAPI) → tests → code → verification**.

- A spec is approved when merged. Code must not implement behaviour that isn't in an approved spec.
- Each requirement has an ID (`AUTH-03`) and Given/When/Then acceptance criteria; tests reference the ID in their name or docstring (`test_auth_03_refresh_rotates_token`).
- Status per item: `Implemented` · `Planned` · `Proposed (needs approval)`.
- Start new specs from `_template.spec.md` via `/spec <service> <feature>`.
