from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request
from sqlalchemy.orm import Session

from app.blob_storage import load_policy_documents
from app.schemas import (
    ID_PATTERN,
    AskIn,
    AskOut,
    BlobSyncOut,
    ClauseOut,
    ConsistencyIn,
    ConsistencyOut,
    DocumentIn,
    DocumentOut,
    DocumentPage,
    ReindexOut,
)
from app.service import AssistantService
from suraksha_common.db import get_session
from suraksha_common.errors import ConflictError
from suraksha_common.security import Principal, Role, require_roles

router = APIRouter(prefix="/api/v1/assistant", tags=["assistant"])
admin_only = require_roles(Role.ADMIN)


def get_service(request: Request) -> AssistantService:
    service: AssistantService = request.app.state.assistant_service
    return service


@router.post("/ask", response_model=AskOut)
def ask(
    body: AskIn,
    principal: Principal = Depends(require_roles(Role.CLIENT, Role.ADMIN)),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> AskOut:
    return svc.ask(session, principal, body)


@router.post("/documents", response_model=DocumentOut, status_code=201)
def upload_document(
    body: DocumentIn,
    principal: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> DocumentOut:
    return svc.upload(session, principal, body)


@router.post("/documents/sync-blob-storage", response_model=BlobSyncOut)
def sync_blob_storage(
    request: Request,
    principal: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> BlobSyncOut:
    settings = request.app.state.settings
    sources, skipped = load_policy_documents(settings, svc.product_code_resolver())
    imported: list[DocumentOut] = []
    unchanged_blobs: list[str] = []
    for source in sources:
        body = DocumentIn(
            product_id=source.product_id,
            title=source.title,
            content=source.content,
            effective_from=source.effective_from,
        )
        try:
            imported.append(svc.upload(session, principal, body))
        except ConflictError as exc:
            if exc.code != "DOCUMENT_UNCHANGED":
                raise
            unchanged_blobs.append(source.blob_name)
    return BlobSyncOut(
        imported=imported,
        unchanged_blobs=unchanged_blobs,
        skipped_blobs=[{"blob_name": blob.blob_name, "reason": blob.reason} for blob in skipped],
    )


@router.get("/documents", response_model=DocumentPage)
def list_documents(
    product_id: str | None = Query(None, pattern=ID_PATTERN),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> DocumentPage:
    return svc.list_documents(session, product_id, limit, offset)


@router.get("/documents/{document_id}/clauses", response_model=list[ClauseOut])
def document_clauses(
    document_id: str = Path(pattern=ID_PATTERN),
    _: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> list[ClauseOut]:
    return svc.clauses_of(session, document_id)


@router.post("/documents/reindex", response_model=ReindexOut)
def reindex(
    _: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> ReindexOut:
    return svc.reindex(session)


@router.post("/consistency-check", response_model=ConsistencyOut)
def consistency_check(
    body: ConsistencyIn,
    _: Principal = Depends(admin_only),
    session: Session = Depends(get_session),
    svc: AssistantService = Depends(get_service),
) -> ConsistencyOut:
    return svc.consistency(session, body)
