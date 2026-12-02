"""Read policy documents (PDF, Markdown or plain text) from Azure Blob Storage for indexing.

Each blob is matched to a catalog plan by, in order: ``product_id`` blob metadata, ``product_code``
blob metadata, or a file name equal to a plan code (``HLTH-OPTIMA.md``). Anything else is skipped
with a reason, so the admin sees why a file was not imported."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import PurePosixPath

from azure.core.exceptions import AzureError
from azure.storage.blob import BlobServiceClient
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config import Settings
from suraksha_common.errors import AppError, BusinessRuleError

logger = logging.getLogger(__name__)

PDF_SUFFIX = ".pdf"
TEXT_SUFFIXES = frozenset({".md", ".markdown", ".txt"})
_ID = re.compile(r"[A-Za-z0-9-]{1,36}")
_MD_TITLE = re.compile(r"^\s{0,3}#\s+(.+?)\s*#*\s*$")
CodeResolver = Callable[[str], str | None]


@dataclass(frozen=True)
class BlobPolicyDocument:
    blob_name: str
    product_id: str
    title: str
    content: str
    effective_from: datetime | None


@dataclass(frozen=True)
class SkippedBlob:
    blob_name: str
    reason: str


_PAGE_NUMBER = re.compile(r"^\s*page\s+\d+(?:\s+of\s+\d+)?\s*$", re.IGNORECASE)
_BULLET_ONLY = frozenset({"\u2022", "-", "*", "\u25aa", "\u25cf"})


def clean_pdf_pages(pages: list[str]) -> str:
    """Drop running headers/footers (lines repeated on most pages, "Page N") and join bullets
    that PDF extraction puts on their own line, so clause text is the wording only."""
    page_lines = [[line.rstrip() for line in page.splitlines()] for page in pages]
    repeated: set[str] = set()
    if len(page_lines) >= 2:
        counts: dict[str, int] = {}
        for lines in page_lines:
            for line in {line.strip() for line in lines} - _BULLET_ONLY - {""}:
                counts[line] = counts.get(line, 0) + 1
        repeated = {line for line, n in counts.items() if n > len(page_lines) / 2}
    cleaned: list[str] = []
    for lines in page_lines:
        out: list[str] = []
        for line in lines:
            stripped = line.strip()
            if stripped in repeated or _PAGE_NUMBER.match(stripped):
                continue
            if out and out[-1].strip() in _BULLET_ONLY and stripped:
                out[-1] = f"{out[-1].strip()} {stripped}"
                continue
            out.append(line)
        cleaned.append("\n".join(out).strip())
    return "\n".join(page for page in cleaned if page).strip()


def _extract_pdf_text(data: bytes, blob_name: str) -> str:
    try:
        reader = PdfReader(BytesIO(data), strict=False)
        text = clean_pdf_pages([page.extract_text() or "" for page in reader.pages])
    except (PdfReadError, ValueError, OSError) as exc:
        raise BusinessRuleError(
            "INVALID_POLICY_PDF", f"Could not read policy PDF {blob_name}"
        ) from exc
    if not text:
        raise BusinessRuleError(
            "PDF_HAS_NO_TEXT",
            f"Policy PDF {blob_name} has no extractable text; OCR is not supported",
        )
    return text


def _decode_text(data: bytes, blob_name: str) -> str:
    try:
        text = data.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise BusinessRuleError(
            "INVALID_POLICY_TEXT", f"Policy document {blob_name} is not UTF-8 text"
        ) from exc
    if not text:
        raise BusinessRuleError("POLICY_TEXT_EMPTY", f"Policy document {blob_name} is empty")
    return text


def _markdown_title(text: str) -> str | None:
    for line in text.splitlines()[:5]:
        if match := _MD_TITLE.match(line):
            return match.group(1)
    return None


def _match_product(
    blob_name: str, metadata: dict[str, str], resolve_code: CodeResolver
) -> tuple[str | None, str]:
    """Return (product_id, skip_reason); the reason is only meaningful when the id is None."""
    product_id = metadata.get("product_id", "").strip()
    if product_id:
        if not _ID.fullmatch(product_id):
            raise BusinessRuleError(
                "INVALID_BLOB_METADATA",
                f"Policy document {blob_name} has an invalid product_id value",
            )
        return product_id, ""
    code = metadata.get("product_code", "").strip()
    if code:
        found = resolve_code(code)
        return found, "" if found else f"product_code {code} is not a catalog plan code"
    path = PurePosixPath(blob_name)
    # File name first (HLTH-OPTIMA.md), then the nearest folder named after a plan
    # (policy-wordings/HLTH-OPTIMA/v1.0/wording.pdf).
    for candidate in (path.stem, *reversed(path.parent.parts)):
        found = resolve_code(candidate)
        if found:
            return found, ""
    return None, "no product_id/product_code metadata and no plan code in the file or folder name"


def load_policy_documents(
    settings: Settings, resolve_code: CodeResolver
) -> tuple[list[BlobPolicyDocument], list[SkippedBlob]]:
    connection_string = settings.azure_storage_connection_string
    if connection_string is None or not connection_string.get_secret_value().strip():
        raise AppError(
            503,
            "BLOB_STORAGE_NOT_CONFIGURED",
            "Set AZURE_STORAGE_CONNECTION_STRING in the local environment to sync policy documents",
        )

    documents: list[BlobPolicyDocument] = []
    skipped: list[SkippedBlob] = []
    try:
        with BlobServiceClient.from_connection_string(
            connection_string.get_secret_value()
        ) as service_client:
            container = service_client.get_container_client(settings.azure_storage_container)
            scanned = 0
            for blob in container.list_blobs(include=["metadata"]):
                scanned += 1
                if scanned > settings.max_blob_count:
                    raise BusinessRuleError(
                        "TOO_MANY_BLOBS",
                        f"Container has more than the {settings.max_blob_count}-blob sync limit",
                    )
                blob_name = str(blob.name)
                suffix = PurePosixPath(blob_name).suffix.lower()
                if suffix != PDF_SUFFIX and suffix not in TEXT_SUFFIXES:
                    skipped.append(SkippedBlob(blob_name, "not a PDF, Markdown or text file"))
                    continue

                metadata = {
                    str(key).lower(): str(value) for key, value in (blob.metadata or {}).items()
                }
                product_id, reason = _match_product(blob_name, metadata, resolve_code)
                if product_id is None:
                    skipped.append(SkippedBlob(blob_name, reason))
                    continue
                if blob.size is not None and blob.size > settings.max_blob_bytes:
                    raise BusinessRuleError(
                        "POLICY_PDF_TOO_LARGE",
                        f"Policy PDF {blob_name} exceeds the {settings.max_blob_bytes}-byte limit",
                    )

                chunks: list[bytes] = []
                total_bytes = 0
                for chunk in container.download_blob(blob_name).chunks():
                    total_bytes += len(chunk)
                    if total_bytes > settings.max_blob_bytes:
                        raise BusinessRuleError(
                            "POLICY_PDF_TOO_LARGE",
                            f"Policy PDF {blob_name} exceeds the "
                            f"{settings.max_blob_bytes}-byte limit",
                        )
                    chunks.append(chunk)
                content = b"".join(chunks)
                effective_value = metadata.get("effective_from", "").strip()
                try:
                    effective_from = (
                        datetime.fromisoformat(effective_value.replace("Z", "+00:00"))
                        if effective_value
                        else None
                    )
                except ValueError as exc:
                    raise BusinessRuleError(
                        "INVALID_BLOB_METADATA",
                        f"Policy PDF {blob_name} has an invalid effective_from value",
                    ) from exc

                text = (
                    _extract_pdf_text(content, blob_name)
                    if suffix == PDF_SUFFIX
                    else _decode_text(content, blob_name)
                )
                title = (
                    metadata.get("title", "").strip()
                    or (None if suffix == PDF_SUFFIX else _markdown_title(text))
                    or PurePosixPath(blob_name).stem
                )
                documents.append(
                    BlobPolicyDocument(
                        blob_name=blob_name,
                        product_id=product_id,
                        title=title[:200],
                        content=text,
                        effective_from=effective_from,
                    )
                )
    except AzureError as exc:
        logger.warning(
            "Azure Blob Storage document sync failed",
            extra={
                "container": settings.azure_storage_container,
                "error_type": type(exc).__name__,
            },
        )
        raise AppError(
            502,
            "BLOB_STORAGE_UNAVAILABLE",
            "Could not read policy documents from Azure Blob Storage",
        ) from exc
    except ValueError as exc:
        raise AppError(
            503,
            "BLOB_STORAGE_CONFIGURATION_INVALID",
            "AZURE_STORAGE_CONNECTION_STRING is invalid",
        ) from exc

    return documents, skipped
