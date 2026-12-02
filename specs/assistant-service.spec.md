# assistant-service — Spec
- **Owner DB:** assistant_db · **Port:** 8009 · **Prefix:** /api/v1/assistant · **Decision:** ADR-0002

## Responsibility
Answer plain-language questions from customers (CLIENT) and insurer staff (ADMIN) using only the plans'
policy documents, and show the clause each part of the answer came from (retrieval-augmented generation).
It must NOT: calculate prices (premium-calculation-service does), take payments, change policies, decide
or pre-judge claims, or show one customer another customer's information. Customer data is never stored
or embedded here; the caller's own policy is fetched live per request.

## Requirements
### AST-01 Policy documents — Implemented
ADMIN `POST /documents {product_id, title, content, effective_from?}` uploads a plan's policy wording as
plain text/Markdown. `POST /documents/sync-blob-storage` imports policy documents from the configured
Azure Blob container: text-based PDFs and UTF-8 `.md`/`.markdown`/`.txt` files. Each blob is matched to a
plan by, in order, `product_id` blob metadata, `product_code` blob metadata, a file name equal to a
plan code (`HLTH-OPTIMA.md`), or the nearest folder named after a plan code
(`policy-wordings/HLTH-OPTIMA/v1.0/wording.pdf`), all case-insensitive. PDF text is cleaned before
splitting: lines repeated on most pages (running headers/footers) and "Page N" lines are dropped, and
lone bullet characters are joined to their text. Codes are resolved via catalog `GET /products` (same
approved edge, asked at most once per sync). Optional `title` metadata (else the first Markdown `#`
heading, else the file name) and ISO-8601 `effective_from` metadata are preserved. Other file types and
unmatched blobs are reported as skipped with a reason; re-syncing an unchanged blob is reported as
unchanged. Scanned/image-only PDFs require OCR before import. The product must exist in catalog (else 404
`PRODUCT_NOT_FOUND`). Each upload is a new immutable **version** (1, 2, …). The text is split into
clauses at Markdown headings and numbered sections (`4.2 Waiting Periods`, `Section 4.2`, `4.2.1 …`);
clauses without their own heading inherit the nearest ancestor heading; long clauses are split at
paragraph/sentence boundaries (≤ 1800 chars). Each clause is embedded and stored. `effective_from`
(default now) must be later than the previous version's (else 400 `EFFECTIVE_DATE_NOT_AFTER_PREVIOUS`).
Identical text to the latest version → 409 `DOCUMENT_UNCHANGED`; no clauses → 400 `NO_CLAUSES`;
over `MAX_DOCUMENT_CHARS` → 400 `DOCUMENT_TOO_LARGE`. ADMIN can list versions (`GET /documents`),
read a version's clauses, and re-embed everything after changing embedding provider (`POST /documents/reindex`).

### AST-02 Ask about plans — Implemented
CLIENT/ADMIN `POST /ask {question, product_ids?}`. Scope: the listed plans (max 5), or all plans when none
are listed. CLIENTs only see **active** plans (inactive/unknown → 404 `PRODUCT_NOT_FOUND`); ADMINs see all
plans, including inactive (cross-plan search). For each plan, the version **in force now** is searched.
The top clauses by similarity are retrieved (`RETRIEVAL_TOP_K` for one plan; 3 per plan when several, so
every plan in a comparison is represented), below `RETRIEVAL_MIN_SCORE` discarded. Plan names in the
question are ignored for retrieval (scope already selects the plan).

### AST-03 Grounded answers with citations — Implemented
The model receives only the retrieved clauses and the question, and returns structured parts, each citing
clause ids. The service drops any citation not among the supplied clauses and any part left with no
citation. If nothing grounded remains → `NOT_IN_DOCUMENTS` with `support_message` (contact support), never
a guess. Every response carries `disclaimer` (explains the document; not a claim decision) and `scope`
(plans + document versions used). Citation = plan, document version, section, heading, excerpt.

### AST-04 Visibility follows the catalog — Implemented
Consumes `catalog.plan.changed`: re-reads the product from catalog and updates the local product read
model (name, category, active). A product catalog no longer returns is marked inactive. Idempotent by
`event_id`.

### AST-05 Ask about my policy — Implemented
`POST /ask {question, policy_id}`. The policy is fetched from policy-service; a CLIENT who is not the
owner gets 404 `POLICY_NOT_FOUND` (same as a missing policy). ADMIN may ask about any policy. The document
version used is the one **in force when the policy was purchased** (latest `effective_from` ≤ policy
`created_at`), not the latest edit. No version in force then → `NOT_IN_DOCUMENTS`. Policy facts given to
the model: plan, status, sum insured, term, start/end dates (no user id, email or personal data).
`policy_id` together with `product_ids` → 400 `SCOPE_CONFLICT`.

### AST-06 Prices come from the calculator — Implemented
The model never produces a price. For a pricing question it returns the stated inputs; the service then:
missing plan/age/sum insured/term/smoker → `NEEDS_DETAILS` with `missing_details` (no calculator call); a
plan outside the scope is treated as missing (when exactly one plan is in scope it is used);
otherwise `POST /api/v1/quotes` on premium-calculation-service → `QUOTED` with `quote` copied verbatim
from the calculator (answer text is composed by code from those values). Calculator 4xx →
`NEEDS_DETAILS` explaining the calculator's message. The resulting quote is anonymous (user_id null).

### AST-07 Consistency check — Implemented (requires `LLM_PROVIDER=anthropic`)
ADMIN `POST /consistency-check {product_id}`: splits the catalog description into sentences plus
features (deduplicated, max 30), retrieves the closest clauses of the version in force now, and returns a
finding per statement: `CONSISTENT` / `CONTRADICTS` / `NOT_IN_DOCUMENT`, with citations. A CONSISTENT or
CONTRADICTS verdict without a valid citation is downgraded to NOT_IN_DOCUMENT. No document → 404
`DOCUMENT_NOT_FOUND`; extractive mode → 503 `ASSISTANT_UNAVAILABLE`.

### AST-08 Failure handling — Implemented
LLM rate limited → 503 `ASSISTANT_BUSY`; LLM unreachable/5xx/truncated/unparseable → 503
`ASSISTANT_UNAVAILABLE`; LLM refusal → 400 `ASSISTANT_DECLINED`; catalog/policy/calc/embedding provider down
→ 503 `UPSTREAM_UNAVAILABLE`. Logs record role, status and counts — never question or answer text.

### AST-09 Providers — Implemented
`LLM_PROVIDER=anthropic` (Claude via the official SDK, structured outputs, server-side refusal fallback on
supported models) or `extractive` (no LLM: returns up to 3 matching clauses verbatim, each cited).
Extractive mode keeps only clauses that share the question's specific terms (generic words such as
"cover" or "plan" don't count); if none do, the answer is `NOT_IN_DOCUMENTS`. Pricing questions are
detected by pattern ("how much … cost", "premium for", "quote", "price") and follow the same price
handoff as the LLM: age, sum insured (incl. "5 lakh" / "1.5 crore"), term and smoker status are taken
only when the user stated them, and the calculator computes the amount.
`EMBEDDING_PROVIDER=hashing` (local, deterministic, lexical with insurance synonyms) or `voyage` (semantic
embeddings via Voyage AI). Clauses embedded with a different model than the current one are skipped until
reindexed. Vector search runs in Python over the scoped clauses; pgvector is **Planned**.

## Endpoints
| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | /api/v1/assistant/ask | C,A | `AskIn` | `AskOut` | 404 `POLICY_NOT_FOUND`/`PRODUCT_NOT_FOUND`, 400 `SCOPE_CONFLICT`/`ASSISTANT_DECLINED`, 503 |
| POST | /api/v1/assistant/documents | A | `DocumentIn` | 201 `DocumentOut` | 404, 409 `DOCUMENT_UNCHANGED`, 400 |
| POST | /api/v1/assistant/documents/sync-blob-storage | A | | `BlobSyncOut` | 400 metadata/PDF limits, 502 `BLOB_STORAGE_UNAVAILABLE`, 503 `BLOB_STORAGE_NOT_CONFIGURED` |
| GET | /api/v1/assistant/documents | A | `?product_id&limit&offset` | `DocumentPage` | |
| GET | /api/v1/assistant/documents/{id}/clauses | A | | `ClauseOut[]` | 404 `DOCUMENT_NOT_FOUND` |
| POST | /api/v1/assistant/documents/reindex | A | | `ReindexOut` | 503 |
| POST | /api/v1/assistant/consistency-check | A | `ConsistencyIn` | `ConsistencyOut` | 404, 503 |

## Events
Publishes: none · Consumes: `catalog.plan.changed`

## Dependencies (sync, ADR-0002)
catalog `GET /api/v1/catalog/products/{id}` · policy `GET /api/v1/policies/{id}` ·
premium-calculation `POST /api/v1/quotes` (single attempt, never retried). External: Anthropic API
(when `LLM_PROVIDER=anthropic`), Voyage AI (when `EMBEDDING_PROVIDER=voyage`), and Azure Blob Storage
(when syncing policy PDFs).

## Configuration
| Env var | Required | Default | Purpose |
|---|---|---|---|
| DATABASE_URL, JWT_SECRET, EVENT_BUS, RABBITMQ_URL | yes | | standard (see backend/skill.md) |
| CATALOG_URL / POLICY_URL / CALCULATION_URL | no | compose hostnames | upstreams |
| LLM_PROVIDER | no | `anthropic` | `anthropic` or `extractive` |
| ANTHROPIC_API_KEY | when anthropic | — | Claude API key (secret) |
| ASSISTANT_MODEL | no | `claude-opus-5-5` | Claude model id |
| ASSISTANT_EFFORT | no | `medium` | `low`/`medium`/`high` |
| LLM_TIMEOUT_SECONDS | no | 60 | per LLM call |
| EMBEDDING_PROVIDER | no | `hashing` | `hashing` or `voyage` |
| VOYAGE_API_KEY / VOYAGE_MODEL | when voyage | — / `voyage-3.5` | embeddings |
| AZURE_STORAGE_CONNECTION_STRING | for blob sync | — | Azure Storage credential (secret; never commit) |
| AZURE_STORAGE_CONTAINER | no | `surakshahub-docs` | Container holding policy PDFs | when voyage | — / `voyage-3.5` | embeddings |
| RETRIEVAL_TOP_K / RETRIEVAL_MIN_SCORE | no | 8 / 0.12 | retrieval tuning (min score is provider-specific) |
| MAX_DOCUMENT_CHARS | no | 400000 | upload limit |
