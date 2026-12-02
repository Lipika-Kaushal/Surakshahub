# Database Design & Ownership

**Rule:** one PostgreSQL database per service; only the owning service holds credentials for it.
Cross-service references are stored as plain UUID strings (no foreign keys across databases) and
resolved through the owning service's API or via events.

Schema is created by SQLAlchemy metadata at startup (`Base.metadata.create_all`).
**Planned:** Alembic migrations before first production release (ADR required).

## auth_db (auth-service)
| Table | Columns |
|---|---|
| users | id PK, email UNIQUE (lower-cased), password_hash, full_name, phone, role (`CLIENT`/`ADMIN`), is_active, created_at |
| refresh_tokens | id PK, user_id FK→users, token_hash UNIQUE (SHA-256), expires_at, revoked_at NULL, created_at |

## customer_db (customer-service)
| profiles | user_id PK (from auth), email, full_name, phone, date_of_birth NULL, city NULL, smoker bool, created_at, updated_at |
|---|---|
| nominees | id PK, user_id FK→profiles, name, relationship, share_percent (1–100); max 5 per user, total ≤ 100 |

## catalog_db (catalog-service)
| products | id PK, code UNIQUE, name, category (`HEALTH`/`LIFE`/`MOTOR`/`TRAVEL`), insurer_name, description, base_rate_per_thousand NUMERIC(10,4), min_sum_insured NUMERIC(14,2), max_sum_insured NUMERIC(14,2), min_age, max_age, allowed_terms JSON[int], features JSON[str], is_active, created_at, updated_at |
|---|---|

## calc_db (premium-calculation-service)
| quotes | id PK, product_id, product_name, category (snapshots), user_id NULL, age, sum_insured, term_years, smoker, riders JSON, base_premium, age_loading, smoker_loading, rider_premium, annual_premium, gst, total_payable (all NUMERIC(14,2)), created_at, valid_until |
|---|---|

## policy_db (policy-service)
| policies | id PK, policy_number UNIQUE NULL (set on issue), user_id, quote_id UNIQUE, product_id, product_name, category, sum_insured, term_years, premium_amount NUMERIC(14,2), status (`PENDING_PAYMENT`/`ACTIVE`/`CANCELLED`), start_date NULL, end_date NULL, created_at, updated_at |
|---|---|
| processed_events | event_id PK, processed_at (consumer idempotency) |

## payment_db (payment-service)
| payments | id PK, policy_id, user_id, amount NUMERIC(14,2), method (`UPI`/`CARD`/`NETBANKING`), status (`SUCCESS`/`FAILED`), failure_reason NULL, gateway_reference, idempotency_key, created_at; UNIQUE(user_id, idempotency_key) |
|---|---|

## notification_db (notification-service)
| notifications | id PK, user_id, event_type, title, body, channel (`IN_APP`), is_read, created_at |
|---|---|
| processed_events | event_id PK, processed_at |

## admin_db (admin-service)
| audit_events | event_id PK, event_type, producer, occurred_at, correlation_id, payload JSON, received_at |
|---|---|

## assistant_db (assistant-service, ADR-0002)
| product_refs | product_id PK, code, name, category, is_active, updated_at (read model of catalog) |
|---|---|
| policy_documents | id PK, product_id, version (UNIQUE with product_id), title, content, content_sha256, clause_count, effective_from, uploaded_by, created_at — immutable |
| clauses | id PK, document_id FK, product_id, version, ordinal, section_ref, heading, text, embedding_model, embedding JSON |
| processed_events | event_id PK, processed_at |

No customer data is stored in assistant_db.

## Data rules
- Never store full card numbers, CVV or UPI PINs. Payment stores only method + gateway reference.
- Emails are normalised to lower case before storage and lookup.
- Money columns are `NUMERIC`, mapped to Python `Decimal`. Never `float`.
- Soft delete for products. Policies are never deleted (status `CANCELLED`).
