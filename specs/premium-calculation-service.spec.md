# premium-calculation-service — Spec
- **Owner DB:** calc_db · **Port:** 8004 · **Prefix:** /api/v1/quotes · **Implements:** REQ-C-04, REQ-C-05 (authoritative premium)

## Responsibility
The ONLY place premiums are computed. Stores quotes. Does NOT sell policies.

## Rating rules (v1, **ASSUMED** — see docs/open-questions.md Q1)
All amounts Decimal, each component quantised to 2 dp ROUND_HALF_UP.
```
base_premium   = sum_insured / 1000 × product.base_rate_per_thousand
age_loading    = base_premium × band(age)   band: <30 → 0 · 30–44 → 0.20 · 45–59 → 0.50 · ≥60 → 1.00
smoker_loading = base_premium × 0.25 if smoker and category ∈ {HEALTH, LIFE} else 0
rider_premium  = base_premium × Σ rider_rate  CRITICAL_ILLNESS 0.15 · ACCIDENTAL_DEATH 0.08 (HEALTH/LIFE only)
annual_premium = base + age_loading + smoker_loading + rider_premium
gst            = annual_premium × 0.18
total_payable  = annual_premium + gst
```
Worked example (rate 2.5, SI 500000, age 35, smoker, CRITICAL_ILLNESS):
base 1250.00 · age 250.00 · smoker 312.50 · rider 187.50 · annual 2000.00 · gst 360.00 · total 2360.00.

## Requirements
### CALC-01 Create quote — Implemented
POST /quotes {product_id, age 0–100, sum_insured > 0, term_years, smoker=false, riders=[]} public (user_id stored if a valid token is sent). Fetches product from catalog. Returns `QuoteOut` with breakdown, valid_until = now + 30 days.
### CALC-02 Validation against product — Implemented
Inactive/unknown product → 404 `PRODUCT_NOT_FOUND`; age outside product range → 400 `AGE_OUT_OF_RANGE`; sum outside range → 400 `SUM_INSURED_OUT_OF_RANGE`; term not allowed → 400 `TERM_NOT_ALLOWED`; rider on MOTOR/TRAVEL → 400 `RIDER_NOT_ALLOWED`; duplicate riders → 422.
### CALC-03 Get quote — Implemented
GET /quotes/{id}: SERVICE and ADMIN any; CLIENT only own quotes or anonymous quotes; else 404.
### CALC-04 Catalog unavailable — Implemented
Catalog timeout/5xx → 503 `UPSTREAM_UNAVAILABLE`.

## Dependencies
Sync: catalog `GET /api/v1/catalog/products/{id}`.
