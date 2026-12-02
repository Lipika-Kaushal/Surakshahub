from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app import blob_storage
from app.config import Settings
from suraksha_common.errors import AppError
from suraksha_common.testing import settings_kwargs


class FakeContainer:
    def __init__(self) -> None:
        self.blobs = [
            SimpleNamespace(
                name="health/optima.pdf",
                size=10,
                metadata={
                    "product_id": "11111111-1111-1111-1111-111111111111",
                    "title": "Health Optima",
                    "effective_from": "2026-01-01T00:00:00Z",
                },
            ),
            SimpleNamespace(name="architecture/overview.pdf", size=10, metadata={}),
            SimpleNamespace(name="readme.txt", size=10, metadata={}),
        ]

    def list_blobs(self, *, include: list[str]) -> list[SimpleNamespace]:
        assert include == ["metadata"]
        return self.blobs

    def download_blob(self, name: str) -> SimpleNamespace:
        assert name == "health/optima.pdf"
        return SimpleNamespace(chunks=lambda: iter([b"%PDF test"]))


class FakeBlobServiceClient:
    def __init__(self, container: FakeContainer) -> None:
        self.container = container

    def __enter__(self) -> FakeBlobServiceClient:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def get_container_client(self, name: str) -> FakeContainer:
        assert name == "surakshahub-docs"
        return self.container


def test_load_policy_documents_extracts_pdf_and_skips_unmapped_blobs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    container = FakeContainer()

    class BlobServiceFactory:
        @staticmethod
        def from_connection_string(connection_string: str) -> FakeBlobServiceClient:
            assert connection_string == "UseDevelopmentStorage=true"
            return FakeBlobServiceClient(container)

    class FakePdfReader:
        def __init__(self, stream: BytesIO, *, strict: bool) -> None:
            assert strict is False
            assert stream.read() == b"%PDF test"
            self.pages = [SimpleNamespace(extract_text=lambda: "Clause 9.7 Dental implants.")]

    monkeypatch.setattr(blob_storage, "BlobServiceClient", BlobServiceFactory)
    monkeypatch.setattr(blob_storage, "PdfReader", FakePdfReader)
    settings = Settings(
        **settings_kwargs(
            "assistant-service",
            database_url=None,
            azure_storage_connection_string=SecretStr("UseDevelopmentStorage=true"),
        )
    )

    documents, skipped = blob_storage.load_policy_documents(settings, lambda _code: None)

    assert len(documents) == 1
    assert documents[0].product_id == "11111111-1111-1111-1111-111111111111"
    assert documents[0].title == "Health Optima"
    assert documents[0].content == "Clause 9.7 Dental implants."
    assert documents[0].effective_from is not None
    assert [blob.blob_name for blob in skipped] == [
        "architecture/overview.pdf",
        "readme.txt",
    ]


def test_load_policy_documents_requires_connection_string() -> None:
    settings = Settings(**settings_kwargs("assistant-service", database_url=None))

    with pytest.raises(AppError, match="AZURE_STORAGE_CONNECTION_STRING") as error:
        blob_storage.load_policy_documents(settings, lambda _code: None)

    assert error.value.code == "BLOB_STORAGE_NOT_CONFIGURED"


class TextContainer:
    """Container holding Markdown/text wordings identified by file name or product_code tag."""

    def __init__(self, files: dict[str, tuple[bytes, dict[str, str]]]) -> None:
        self.files = files

    def list_blobs(self, *, include: list[str]) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(name=name, size=len(data), metadata=meta)
            for name, (data, meta) in self.files.items()
        ]

    def download_blob(self, name: str) -> SimpleNamespace:
        return SimpleNamespace(chunks=lambda: iter([self.files[name][0]]))


def _load(
    monkeypatch: pytest.MonkeyPatch, container: TextContainer
) -> tuple[list[blob_storage.BlobPolicyDocument], list[blob_storage.SkippedBlob]]:
    class Factory:
        @staticmethod
        def from_connection_string(_: str) -> FakeBlobServiceClient:
            return FakeBlobServiceClient(container)  # type: ignore[arg-type]

    monkeypatch.setattr(blob_storage, "BlobServiceClient", Factory)
    settings = Settings(
        **settings_kwargs(
            "assistant-service",
            database_url=None,
            azure_storage_connection_string=SecretStr("UseDevelopmentStorage=true"),
        )
    )
    codes = {"HLTH-OPTIMA": "id-optima", "TRVL-GLOBAL": "id-travel"}
    return blob_storage.load_policy_documents(settings, lambda c: codes.get(c.upper()))


def test_markdown_and_text_matched_by_file_name_or_product_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    container = TextContainer(
        {
            "wordings/hlth-optima.md": (
                "\ufeff# Health Optima Wording\n\n## 1 Cover\n1.1 Cataract is covered.".encode(),
                {},
            ),
            "travel.txt": (b"1.1 Baggage loss is covered.", {"product_code": "TRVL-GLOBAL"}),
            "blob/knowledge/policy-wordings/TRVL-GLOBAL/v1.0/travel-wording.md": (
                b"1.1 Cover.",
                {},
            ),
            "notes.md": (b"# Meeting notes", {}),
            "old.md": (b"# Old", {"product_code": "GONE-PLAN"}),
            "logo.png": (b"png", {}),
        }
    )
    documents, skipped = _load(monkeypatch, container)

    assert [(d.blob_name, d.product_id, d.title) for d in documents] == [
        ("wordings/hlth-optima.md", "id-optima", "Health Optima Wording"),
        ("travel.txt", "id-travel", "travel"),
        (
            "blob/knowledge/policy-wordings/TRVL-GLOBAL/v1.0/travel-wording.md",
            "id-travel",
            "travel-wording",
        ),
    ]
    assert documents[0].content.startswith("# Health Optima Wording")  # BOM stripped
    assert {s.blob_name: s.reason for s in skipped} == {
        "notes.md": (
            "no product_id/product_code metadata and no plan code in the file or folder name"
        ),
        "old.md": "product_code GONE-PLAN is not a catalog plan code",
        "logo.png": "not a PDF, Markdown or text file",
    }


@pytest.mark.parametrize(
    ("data", "meta", "code"),
    [
        (b"\xff\xfe bad", {}, "INVALID_POLICY_TEXT"),
        (b"   ", {}, "POLICY_TEXT_EMPTY"),
        (b"1.1 Text.", {"product_id": "../etc"}, "INVALID_BLOB_METADATA"),
    ],
)
def test_text_blob_errors(
    monkeypatch: pytest.MonkeyPatch, data: bytes, meta: dict[str, str], code: str
) -> None:
    with pytest.raises(AppError) as error:
        _load(monkeypatch, TextContainer({"HLTH-OPTIMA.md": (data, meta)}))
    assert error.value.code == code


def test_clean_pdf_pages_drops_running_headers_and_joins_bullets() -> None:
    header = "SurakshaHub\nPlan Wording v1.0\n"
    pages = [
        header + "Page 1\nSection 5 Exclusions\n\u2022\nCosmetic treatment.",
        header + "Page 2\n\u2022\nObesity treatment.\nSurakshaHub is mentioned once here",
        header + "Page 3 of 3\n5.2 Final clause.",
    ]
    text = blob_storage.clean_pdf_pages(pages)
    assert text.splitlines() == [
        "Section 5 Exclusions",
        "\u2022 Cosmetic treatment.",
        "\u2022 Obesity treatment.",
        "SurakshaHub is mentioned once here",
        "5.2 Final clause.",
    ]
    assert blob_storage.clean_pdf_pages(["Only page\nPage 1"]) == "Only page"
