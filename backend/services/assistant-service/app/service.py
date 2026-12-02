"""Assistant business logic: document ingestion, scoped retrieval, grounded answers."""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.chunking import ParsedClause, split_into_clauses
from app.clients import CatalogClient, PolicyClient, QuoteClient
from app.config import Settings
from app.embeddings import Embedder, cosine, normalise_tokens
from app.llm import (
    AnswerModel,
    ContextClause,
    Draft,
    DraftPart,
    PolicyFacts,
    ProductBrief,
    QuoteRequest,
)
from app.models import Clause, PolicyDocument, ProcessedEvent, ProductRef
from app.schemas import (
    DISCLAIMER,
    SUPPORT_MESSAGE,
    AnswerPart,
    AnswerStatus,
    AskIn,
    AskOut,
    AskScope,
    Citation,
    ClauseOut,
    ConsistencyFinding,
    ConsistencyIn,
    ConsistencyOut,
    DocumentIn,
    DocumentOut,
    DocumentPage,
    QuoteSummary,
    ReindexOut,
)
from suraksha_common.clock import ensure_utc, utcnow
from suraksha_common.errors import BusinessRuleError, ConflictError, NotFoundError
from suraksha_common.events import Event
from suraksha_common.security import Principal, Role

logger = logging.getLogger(__name__)

MAX_STATEMENTS = 30
EXCERPT_CHARS = 300
_QUOTE_FIELDS = {
    "product_id": "which plan",
    "age": "your age",
    "sum_insured": "the sum insured (cover amount)",
    "term_years": "the policy term in years",
    "smoker": "whether you smoke",
}


@dataclass(frozen=True)
class ScopedDocument:
    document: PolicyDocument
    product: ProductBrief


def _brief(ref: ProductRef) -> ProductBrief:
    return ProductBrief(product_id=ref.product_id, name=ref.name, category=ref.category)


_LONG_CLAUSE_TOKENS = 20


def embed_text(parsed: ParsedClause | Clause) -> str:
    # The plan name is deliberately left out: scope already restricts which plans are searched,
    # and plan names would otherwise make every title/preamble clause look relevant.
    # In a long clause the heading is repeated so it is not drowned out by the body: otherwise
    # "What are the exclusions?" scores below RETRIEVAL_MIN_SCORE against a one-word "Exclusions"
    # heading over a long bullet list. Short clauses are left as is, so an inherited heading
    # ("Waiting Periods" over "4.2 Cataract ...") doesn't outweigh their own words.
    header = " ".join(p for p in (parsed.section_ref, parsed.heading) if p)
    long_body = len(normalise_tokens(parsed.text)) > _LONG_CLAUSE_TOKENS
    heading = f"\n{parsed.heading}" if parsed.heading and long_body else ""
    return f"{header}{heading}\n{parsed.text}"


def strip_plan_names(question: str, names: list[str]) -> str:
    stripped = question
    for name in sorted(names, key=len, reverse=True):
        if name:
            stripped = re.sub(re.escape(name), " ", stripped, flags=re.IGNORECASE)
    return stripped if stripped.strip(" ?.!,") else question


def _parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return ensure_utc(value)
    return ensure_utc(datetime.fromisoformat(str(value).replace("Z", "+00:00")))


def split_statements(description: str, features: list[str]) -> list[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", description or "")]
    statements = [s for s in sentences if len(s) >= 8] + [f.strip() for f in features if f.strip()]
    seen: set[str] = set()
    unique = []
    for statement in statements:
        if statement.lower() not in seen:
            seen.add(statement.lower())
            unique.append(statement)
    return unique[:MAX_STATEMENTS]


class AssistantService:
    def __init__(
        self,
        settings: Settings,
        catalog: CatalogClient,
        policies: PolicyClient,
        quotes: QuoteClient,
        embedder: Embedder,
        model: AnswerModel,
    ) -> None:
        self.settings = settings
        self.catalog = catalog
        self.policies = policies
        self.quotes = quotes
        self.embedder = embedder
        self.model = model

    # ------------------------------------------------------------------ product read model
    def _upsert_product(self, session: Session, product: dict[str, Any]) -> ProductRef:
        ref = session.get(ProductRef, product["id"])
        if ref is None:
            ref = ProductRef(product_id=product["id"])
            session.add(ref)
        ref.code = str(product.get("code", ""))[:20]
        ref.name = str(product.get("name", ""))[:120]
        ref.category = str(product.get("category", ""))[:10]
        ref.is_active = bool(product.get("is_active", False))
        session.flush()
        return ref

    def product_code_resolver(self) -> Callable[[str], str | None]:
        """Map a plan code (case-insensitive) to its product id. The catalog is asked at most
        once per resolver, and only when a document actually needs a code looked up."""
        codes: dict[str, str] | None = None

        def resolve(code: str) -> str | None:
            nonlocal codes
            if codes is None:
                codes = {
                    str(p.get("code", "")).strip().upper(): str(p["id"])
                    for p in self.catalog.list_products()
                    if p.get("id")
                }
            return codes.get(code.strip().upper())

        return resolve

    def refresh_product(self, session: Session, product_id: str) -> ProductRef | None:
        product = self.catalog.get_product(product_id)
        if product is None:
            ref = session.get(ProductRef, product_id)
            if ref is not None:
                ref.is_active = False
            return None
        return self._upsert_product(session, product)

    def on_plan_changed(self, event: Event, session: Session) -> None:
        if session.get(ProcessedEvent, event.event_id) is not None:
            return
        session.add(ProcessedEvent(event_id=event.event_id))
        product_id = event.data.get("product_id")
        if isinstance(product_id, str) and product_id:
            self.refresh_product(session, product_id)

    # ------------------------------------------------------------------ documents
    def upload(
        self,
        session: Session,
        principal: Principal,
        body: DocumentIn,
    ) -> DocumentOut:
        effective_from = body.effective_from
        if len(body.content) > self.settings.max_document_chars:
            raise BusinessRuleError(
                "DOCUMENT_TOO_LARGE",
                f"Document exceeds {self.settings.max_document_chars} characters",
            )
        product = self.refresh_product(session, body.product_id)
        if product is None:
            raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
        parsed = split_into_clauses(body.content)
        if not parsed:
            raise BusinessRuleError("NO_CLAUSES", "No clauses could be read from the document")

        sha = hashlib.sha256(body.content.encode()).hexdigest()
        latest = session.scalars(
            select(PolicyDocument)
            .where(PolicyDocument.product_id == body.product_id)
            .order_by(PolicyDocument.version.desc())
            .limit(1)
        ).first()
        if latest is not None and latest.content_sha256 == sha:
            raise ConflictError("DOCUMENT_UNCHANGED", "This document is identical to the latest")
        effective = ensure_utc(effective_from) if effective_from else utcnow()
        if latest is not None and effective <= ensure_utc(latest.effective_from):
            raise BusinessRuleError(
                "EFFECTIVE_DATE_NOT_AFTER_PREVIOUS",
                "effective_from must be later than the previous version's effective_from",
            )

        vectors = self.embedder.embed_documents([embed_text(c) for c in parsed])
        document = PolicyDocument(
            product_id=body.product_id,
            version=(latest.version + 1) if latest else 1,
            title=body.title,
            content=body.content,
            content_sha256=sha,
            clause_count=len(parsed),
            effective_from=effective,
            uploaded_by=principal.user_id,
        )
        session.add(document)
        session.flush()
        for clause, vector in zip(parsed, vectors, strict=True):
            session.add(
                Clause(
                    document_id=document.id,
                    product_id=body.product_id,
                    version=document.version,
                    ordinal=clause.ordinal,
                    section_ref=clause.section_ref,
                    heading=clause.heading,
                    text=clause.text,
                    embedding_model=self.embedder.model_name,
                    embedding=vector,
                )
            )
        session.commit()
        logger.info(
            "document indexed",
            extra={
                "product_id": body.product_id,
                "version": document.version,
                "clauses": len(parsed),
            },
        )
        return DocumentOut.model_validate(document)

    def list_documents(
        self, session: Session, product_id: str | None, limit: int, offset: int
    ) -> DocumentPage:
        query = select(PolicyDocument)
        if product_id:
            query = query.where(PolicyDocument.product_id == product_id)
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = session.scalars(
            query.order_by(PolicyDocument.product_id, PolicyDocument.version.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return DocumentPage(items=[DocumentOut.model_validate(d) for d in rows], total=total)

    def clauses_of(self, session: Session, document_id: str) -> list[ClauseOut]:
        if session.get(PolicyDocument, document_id) is None:
            raise NotFoundError("Document not found", code="DOCUMENT_NOT_FOUND")
        rows = session.scalars(
            select(Clause).where(Clause.document_id == document_id).order_by(Clause.ordinal)
        ).all()
        return [ClauseOut.model_validate(c) for c in rows]

    def reindex(self, session: Session) -> ReindexOut:
        clauses = list(session.scalars(select(Clause)).all())
        for start in range(0, len(clauses), 64):
            batch = clauses[start : start + 64]
            texts = [embed_text(c) for c in batch]
            for clause, vector in zip(batch, self.embedder.embed_documents(texts), strict=True):
                clause.embedding = vector
                clause.embedding_model = self.embedder.model_name
        session.commit()
        return ReindexOut(embedding_model=self.embedder.model_name, clauses_reindexed=len(clauses))

    # ------------------------------------------------------------------ scope
    def document_at(
        self, session: Session, product_id: str, instant: datetime
    ) -> PolicyDocument | None:
        """The version of the terms in force at ``instant`` (latest effective_from <= instant)."""
        rows = session.scalars(
            select(PolicyDocument)
            .where(PolicyDocument.product_id == product_id)
            .order_by(PolicyDocument.version.desc())
        ).all()
        target = ensure_utc(instant)
        return next((d for d in rows if ensure_utc(d.effective_from) <= target), None)

    def _product_ref(self, session: Session, product_id: str) -> ProductRef | None:
        return session.get(ProductRef, product_id) or self.refresh_product(session, product_id)

    def _scope(
        self, session: Session, principal: Principal, body: AskIn
    ) -> tuple[list[ScopedDocument], list[ProductBrief], PolicyFacts | None]:
        now = utcnow()
        if body.policy_id:
            if body.product_ids:
                raise BusinessRuleError(
                    "SCOPE_CONFLICT", "Ask about either a policy or plans, not both"
                )
            policy = self.policies.get_policy(body.policy_id)
            # A customer only ever gets answers about their own policies.
            if policy is None or (
                principal.role == Role.CLIENT and policy.get("user_id") != principal.user_id
            ):
                raise NotFoundError("Policy not found", code="POLICY_NOT_FOUND")
            product_id = str(policy["product_id"])
            ref = self._product_ref(session, product_id)
            brief = ProductBrief(
                product_id=product_id,
                name=str(policy.get("product_name") or (ref.name if ref else "")),
                category=str(policy.get("category") or (ref.category if ref else "")),
            )
            facts = PolicyFacts(
                product_name=brief.name,
                status=str(policy.get("status", "")),
                sum_insured=str(policy.get("sum_insured", "")),
                term_years=int(policy.get("term_years", 0)),
                start_date=policy.get("start_date"),
                end_date=policy.get("end_date"),
            )
            # Exact version of the terms the customer bought, not the latest edit.
            document = self.document_at(session, product_id, _parse_datetime(policy["created_at"]))
            docs = [ScopedDocument(document, brief)] if document else []
            return docs, [brief], facts

        if body.product_ids:
            refs = []
            for product_id in body.product_ids:
                ref = self._product_ref(session, product_id)
                if ref is None or (principal.role == Role.CLIENT and not ref.is_active):
                    raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
                refs.append(ref)
        else:
            query = select(ProductRef).order_by(ProductRef.name)
            if principal.role == Role.CLIENT:
                query = query.where(ProductRef.is_active.is_(True))
            refs = list(session.scalars(query).all())
        briefs = [_brief(r) for r in refs]
        docs = []
        for brief in briefs:
            document = self.document_at(session, brief.product_id, now)
            if document is not None:
                docs.append(ScopedDocument(document, brief))
        return docs, briefs, None

    # ------------------------------------------------------------------ retrieval
    def retrieve(
        self, session: Session, docs: list[ScopedDocument], query: str, top_k: int
    ) -> list[ContextClause]:
        if not docs:
            return []
        vector = self.embedder.embed_query(strip_plan_names(query, [d.product.name for d in docs]))
        per_doc = top_k if len(docs) == 1 else 3
        cap = max(top_k, 3 * min(len(docs), 8))
        scored: list[tuple[float, Clause, ScopedDocument]] = []
        for scoped in docs:
            rows = session.scalars(
                select(Clause).where(Clause.document_id == scoped.document.id)
            ).all()
            usable = [c for c in rows if c.embedding_model == self.embedder.model_name]
            if len(usable) < len(rows):
                logger.warning("clauses need reindex", extra={"document_id": scoped.document.id})
            ranked = sorted(
                ((cosine(vector, c.embedding), c) for c in usable),
                key=lambda pair: pair[0],
                reverse=True,
            )
            scored += [
                (score, clause, scoped)
                for score, clause in ranked[:per_doc]
                if score >= self.settings.retrieval_min_score
            ]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            ContextClause(
                key=f"C{i + 1}",
                clause_id=clause.id,
                product_id=clause.product_id,
                product_name=scoped.product.name,
                version=clause.version,
                section_ref=clause.section_ref,
                heading=clause.heading,
                label=ParsedClause(
                    clause.ordinal, clause.section_ref, clause.heading, clause.text
                ).label,
                text=clause.text,
            )
            for i, (_, clause, scoped) in enumerate(scored[:cap])
        ]

    # ------------------------------------------------------------------ ask
    @staticmethod
    def _citations(keys: list[str], by_key: dict[str, ContextClause]) -> list[Citation]:
        citations, seen = [], set()
        for key in keys:
            clause = by_key.get(key)
            if clause is None or key in seen:
                continue  # never surface a citation the model invented
            seen.add(key)
            excerpt = clause.text
            if len(excerpt) > EXCERPT_CHARS:
                excerpt = excerpt[: EXCERPT_CHARS - 3].rstrip() + "..."
            citations.append(
                Citation(
                    clause_id=clause.clause_id,
                    product_id=clause.product_id,
                    product_name=clause.product_name,
                    document_version=clause.version,
                    section_ref=clause.section_ref,
                    heading=clause.heading,
                    label=clause.label,
                    excerpt=excerpt,
                )
            )
        return citations

    def _grounded_parts(
        self, parts: list[DraftPart], by_key: dict[str, ContextClause]
    ) -> list[AnswerPart]:
        grounded = []
        for part in parts:
            citations = self._citations(part.clause_keys, by_key)
            if citations:  # every statement must be traceable to a clause
                grounded.append(AnswerPart(text=part.text, citations=citations))
        return grounded

    def _quote(
        self, request: QuoteRequest | None, products: list[ProductBrief]
    ) -> tuple[AnswerStatus, str, list[str], QuoteSummary | None]:
        request = request or QuoteRequest()
        in_scope = {p.product_id: p for p in products}
        product_id = request.product_id if request.product_id in in_scope else None
        if product_id is None and len(products) == 1:
            product_id = products[0].product_id
        sum_insured: Decimal | None = None
        if request.sum_insured is not None:
            try:
                sum_insured = Decimal(str(request.sum_insured).replace(",", ""))
            except InvalidOperation:
                sum_insured = None
        values: dict[str, Any] = {
            "product_id": product_id,
            "age": request.age,
            "sum_insured": sum_insured,
            "term_years": request.term_years,
            "smoker": request.smoker,
        }
        missing = [field for field, value in values.items() if value is None]
        if missing:
            needed = ", ".join(_QUOTE_FIELDS[f] for f in missing)
            text = (
                f"I can get you a price from the SurakshaHub premium calculator. I need {needed}."
            )
            return "NEEDS_DETAILS", text, missing, None

        status_code, body = self.quotes.create_quote(
            {
                "product_id": product_id,
                "age": values["age"],
                "sum_insured": str(sum_insured),
                "term_years": values["term_years"],
                "smoker": values["smoker"],
                "riders": [],
            }
        )
        if status_code != 201:
            raw_error = body.get("error")
            error: dict[str, Any] = raw_error if isinstance(raw_error, dict) else {}
            reason = str(error.get("message") or "those details are outside the plan's limits")
            text = f"The premium calculator couldn't price this: {reason}."
            return "NEEDS_DETAILS", text, [], None

        quote = QuoteSummary(
            quote_id=body["id"],
            product_id=body["product_id"],
            product_name=body["product_name"],
            age=body["age"],
            sum_insured=Decimal(str(body["sum_insured"])),
            term_years=body["term_years"],
            smoker=body["smoker"],
            annual_premium=Decimal(str(body["annual_premium"])),
            gst=Decimal(str(body["gst"])),
            total_payable=Decimal(str(body["total_payable"])),
            valid_until=_parse_datetime(body["valid_until"]),
        )
        # Every figure below is copied from premium-calculation-service, never generated.
        text = (
            f"Quote from the SurakshaHub premium calculator for {quote.product_name} "
            f"(age {quote.age}, sum insured ₹{quote.sum_insured}, {quote.term_years}-year term, "
            f"{'smoker' if quote.smoker else 'non-smoker'}): annual premium "
            f"₹{quote.annual_premium} + GST ₹{quote.gst} = ₹{quote.total_payable}. "
            f"Valid until {quote.valid_until.date().isoformat()}."
        )
        return "QUOTED", text, [], quote

    def ask(self, session: Session, principal: Principal, body: AskIn) -> AskOut:
        docs, products, facts = self._scope(session, principal, body)
        clauses = self.retrieve(session, docs, body.question, self.settings.retrieval_top_k)
        scope = AskScope(
            policy_id=body.policy_id,
            product_ids=[p.product_id for p in products],
            document_versions={d.product.product_id: d.document.version for d in docs},
        )
        draft = (
            self.model.answer(body.question, clauses, products, facts)
            if clauses or products
            else Draft(status="NOT_IN_DOCUMENTS")
        )
        by_key = {c.key: c for c in clauses}
        parts = self._grounded_parts(draft.parts, by_key)

        status: AnswerStatus
        quote: QuoteSummary | None = None
        missing: list[str] = []
        lead: str | None = None
        if draft.status == "PRICE_REQUEST":
            status, lead, missing, quote = self._quote(draft.quote, products)
        elif draft.status == "ANSWERED" and parts:
            status = "ANSWERED"
        else:
            status, parts = "NOT_IN_DOCUMENTS", []

        texts = ([lead] if lead else []) + [p.text for p in parts]
        support = SUPPORT_MESSAGE if status == "NOT_IN_DOCUMENTS" else None
        logger.info(
            "assistant answered",
            extra={
                "role": principal.role.value,
                "status": status,
                "documents": len(docs),
                "clauses_retrieved": len(clauses),
                "clauses_cited": sum(len(p.citations) for p in parts),
            },
        )
        return AskOut(
            status=status,
            answer="\n\n".join(texts) if texts else SUPPORT_MESSAGE,
            parts=parts,
            missing_details=missing,
            quote=quote,
            support_message=support,
            disclaimer=DISCLAIMER,
            scope=scope,
        )

    # ------------------------------------------------------------------ consistency (ADMIN)
    def consistency(self, session: Session, body: ConsistencyIn) -> ConsistencyOut:
        product = self.catalog.get_product(body.product_id)
        if product is None:
            raise NotFoundError("Product not found", code="PRODUCT_NOT_FOUND")
        ref = self._upsert_product(session, product)
        document = self.document_at(session, body.product_id, utcnow())
        session.commit()
        if document is None:
            raise NotFoundError("No policy document for this plan", code="DOCUMENT_NOT_FOUND")
        brief = _brief(ref)
        statements = split_statements(
            str(product.get("description", "")), list(product.get("features", []))
        )
        if not statements:
            return ConsistencyOut(
                product_id=brief.product_id,
                product_name=brief.name,
                document_version=document.version,
                findings=[],
                contradictions=0,
            )
        scoped = [ScopedDocument(document, brief)]
        pool: dict[str, ContextClause] = {}
        for statement in statements:
            for clause in self.retrieve(session, scoped, statement, 3):
                pool.setdefault(clause.clause_id, clause)
        context = [
            ContextClause(
                key=f"C{i + 1}",
                clause_id=c.clause_id,
                product_id=c.product_id,
                product_name=c.product_name,
                version=c.version,
                section_ref=c.section_ref,
                heading=c.heading,
                label=c.label,
                text=c.text,
            )
            for i, c in enumerate(list(pool.values())[:MAX_STATEMENTS])
        ]
        by_key = {c.key: c for c in context}
        findings = []
        for draft in self.model.check_consistency(brief, statements, context):
            citations = self._citations(draft.clause_keys, by_key)
            verdict = draft.verdict
            if verdict != "NOT_IN_DOCUMENT" and not citations:
                verdict = "NOT_IN_DOCUMENT"  # an unsupported verdict is not shown as fact
            findings.append(
                ConsistencyFinding(
                    statement=draft.statement,
                    verdict=verdict,
                    explanation=draft.explanation,
                    citations=citations if verdict != "NOT_IN_DOCUMENT" else [],
                )
            )
        return ConsistencyOut(
            product_id=brief.product_id,
            product_name=brief.name,
            document_version=document.version,
            findings=findings,
            contradictions=sum(1 for f in findings if f.verdict == "CONTRADICTS"),
        )
