from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ID_PATTERN = r"^[A-Za-z0-9-]{1,36}$"
EntityId = Annotated[str, StringConstraints(pattern=ID_PATTERN)]

AnswerStatus = Literal["ANSWERED", "NOT_IN_DOCUMENTS", "NEEDS_DETAILS", "QUOTED"]
Verdict = Literal["CONSISTENT", "CONTRADICTS", "NOT_IN_DOCUMENT"]

DISCLAIMER = (
    "This explains what the policy document says. It is not a claim decision; claims are "
    "assessed by the insurer under the full policy terms."
)
SUPPORT_MESSAGE = (
    "I couldn't find this in the policy documents. Please contact SurakshaHub support so a "
    "specialist can help."
)


# ---------- documents (ADMIN) ----------
class DocumentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(pattern=ID_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=20, description="Policy wording as plain text or Markdown")
    effective_from: datetime | None = Field(
        default=None,
        description="When these terms take effect (default: now). Policies purchased at or "
        "after this instant are answered from this version.",
    )


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    product_id: str
    version: int
    title: str
    clause_count: int
    effective_from: datetime
    uploaded_by: str
    created_at: datetime


class DocumentPage(BaseModel):
    items: list[DocumentOut]
    total: int


class SkippedBlobOut(BaseModel):
    blob_name: str
    reason: str


class BlobSyncOut(BaseModel):
    imported: list[DocumentOut]
    unchanged_blobs: list[str]
    skipped_blobs: list[SkippedBlobOut]


class ClauseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ordinal: int
    section_ref: str
    heading: str
    text: str


class ReindexOut(BaseModel):
    embedding_model: str
    clauses_reindexed: int


# ---------- ask ----------
class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=3, max_length=1000)
    product_ids: list[EntityId] = Field(default_factory=list, max_length=5)
    policy_id: EntityId | None = None

    @field_validator("product_ids")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("product_ids must be unique")
        return value


class Citation(BaseModel):
    clause_id: str
    product_id: str
    product_name: str
    document_version: int
    section_ref: str
    heading: str
    label: str
    excerpt: str


class AnswerPart(BaseModel):
    text: str
    citations: list[Citation]


class QuoteSummary(BaseModel):
    """Copied verbatim from premium-calculation-service. The assistant never computes money."""

    quote_id: str
    product_id: str
    product_name: str
    age: int
    sum_insured: Decimal
    term_years: int
    smoker: bool
    annual_premium: Decimal
    gst: Decimal
    total_payable: Decimal
    valid_until: datetime


class AskScope(BaseModel):
    policy_id: str | None
    product_ids: list[str]
    document_versions: dict[str, int]


class AskOut(BaseModel):
    status: AnswerStatus
    answer: str
    parts: list[AnswerPart]
    missing_details: list[str]
    quote: QuoteSummary | None
    support_message: str | None
    disclaimer: str
    scope: AskScope


# ---------- consistency check (ADMIN) ----------
class ConsistencyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(pattern=ID_PATTERN)


class ConsistencyFinding(BaseModel):
    statement: str
    verdict: Verdict
    explanation: str
    citations: list[Citation]


class ConsistencyOut(BaseModel):
    product_id: str
    product_name: str
    document_version: int
    findings: list[ConsistencyFinding]
    contradictions: int
