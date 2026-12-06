from pathlib import Path

import pytest

from packages.smartpay_core.domain.entities.source_document import (
    SourceDocumentStatus,
    SourceDocumentType,
)
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.application.services.invoice_processing_service import (
    process_invoice_source,
)


@pytest.mark.parametrize(
    ("relative_path", "source_type", "status", "has_invoice"),
    [
        (
            Path("invoices") / "invoice-INV-1001.pdf",
            SourceDocumentType.PDF,
            SourceDocumentStatus.PROCESSED,
            True,
        ),
        (
            Path("emails") / "invoice-INV-1001.eml",
            SourceDocumentType.EMAIL,
            SourceDocumentStatus.PROCESSED,
            True,
        ),
        (
            Path("emails") / "unsupported-attachment.eml",
            SourceDocumentType.EMAIL,
            SourceDocumentStatus.NEEDS_REVIEW,
            False,
        ),
    ],
)
def test_process_invoice_source_persists_ingestion_outcome(
    tmp_path, relative_path, source_type, status, has_invoice
):
    project_root = Path(__file__).resolve().parents[2]
    source_path = project_root / "data" / "synthetic" / relative_path
    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        result = process_invoice_source(source_path, repository)

        saved_document = repository.get_source_document(
            result.source_document.document_id
        )
        saved_invoice = repository.get_invoice_for_source_document(
            result.source_document.document_id
        )
    finally:
        repository.close()

    assert result.source_document.source_type is source_type
    assert result.source_document.status is status
    assert saved_document == result.source_document
    assert (saved_invoice is not None) is has_invoice
    if has_invoice:
        assert saved_invoice == result.ingestion_result.invoice
    else:
        assert saved_document is not None
        assert saved_document.failure_reason


def test_process_unsupported_file_persists_as_other_needs_review(tmp_path):
    source_path = tmp_path / "unsupported.txt"
    source_path.write_text("Synthetic unsupported source.")
    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        result = process_invoice_source(source_path, repository)
        saved_document = repository.get_source_document(
            result.source_document.document_id
        )
    finally:
        repository.close()

    assert result.source_document.source_type is SourceDocumentType.OTHER
    assert result.source_document.status is SourceDocumentStatus.NEEDS_REVIEW
    assert saved_document == result.source_document
    assert result.ingestion_result.invoice is None
