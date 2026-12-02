# catalog-service — Spec
- **Owner DB:** catalog_db · **Port:** 8003 · **Prefix:** /api/v1/catalog · **Implements:** REQ-C-03, REQ-A-02

## Responsibility
Insurance products ("plans") and their rating parameters. Does NOT compute premiums.

## Requirements
### CAT-01 Browse — Implemented
GET /products (public) → active products, optional `category` filter. `include_inactive=true` honoured only for ADMIN.
### CAT-02 Detail — Implemented
GET /products/{id} (public/SERVICE) → product; unknown or (for non-ADMIN) inactive → 404.
### CAT-03 Create — Implemented
POST /products (ADMIN). Validation: code `^[A-Z0-9-]{3,20}$` unique (409 `PRODUCT_CODE_TAKEN`), base_rate_per_thousand > 0, 0 < min_sum_insured ≤ max_sum_insured, 0 ≤ min_age ≤ max_age ≤ 100, allowed_terms non-empty ints 1–40. Publishes `catalog.plan.changed` (CREATED).
### CAT-04 Update — Implemented
PUT /products/{id} (ADMIN), partial update with same validation; publishes UPDATED.
### CAT-05 Deactivate — Implemented
DELETE /products/{id} (ADMIN) → 204, `is_active=false`, publishes DEACTIVATED. CLIENT → 403.
### CAT-06 Seed data — Implemented
If `SEED_DEMO_PRODUCTS=true` and table empty, insert 4 demo products (one per category).
