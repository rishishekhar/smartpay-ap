import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest

from packages.smartpay_core.application.services.invoice_ingestion_service import (
    InvoiceIngestionResult,
    ingest_invoice_source,
)
from packages.smartpay_core.domain.entities.source_document import (
    SourceDocument,
    SourceDocumentStatus,
    SourceDocumentType,
)
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)


def test_repository_round_trips_processed_invoice_and_source_document(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    source_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    result = ingest_invoice_source(source_path)
    source_document = SourceDocument(
        document_id=uuid4(),
        source_type=SourceDocumentType.PDF,
        file_path=source_path,
    )
    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        repository.save_ingestion_result(source_document, result)

        saved_document = repository.get_source_document(source_document.document_id)
        saved_document_by_path = repository.get_source_document_by_path(source_path)
        saved_invoice = repository.get_invoice_for_source_document(
            source_document.document_id
        )
    finally:
        repository.close()

    assert saved_document is not None
    assert saved_document.file_path == source_path
    assert saved_document.status is SourceDocumentStatus.PROCESSED
    assert saved_document.failure_reason is None
    assert saved_document_by_path == saved_document
    assert saved_invoice == result.invoice
    assert saved_invoice is not None
    assert saved_invoice.total_amount.as_tuple() == result.invoice.total_amount.as_tuple()
    assert saved_invoice.lines == result.invoice.lines


def test_repository_round_trips_needs_review_source_without_invoice(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    source_path = (
        project_root
        / "data"
        / "synthetic"
        / "emails"
        / "unsupported-attachment.eml"
    )
    result = ingest_invoice_source(source_path)
    source_document = SourceDocument(
        document_id=uuid4(),
        source_type=SourceDocumentType.EMAIL,
        file_path=source_path,
    )
    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        repository.save_ingestion_result(source_document, result)

        saved_document = repository.get_source_document(source_document.document_id)
        saved_invoice = repository.get_invoice_for_source_document(
            source_document.document_id
        )
    finally:
        repository.close()

    assert saved_document is not None
    assert saved_document.status is SourceDocumentStatus.NEEDS_REVIEW
    assert saved_document.failure_reason == result.failure_reason
    assert saved_invoice is None


def test_repository_rolls_back_source_when_invoice_insert_fails(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    source_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    result = ingest_invoice_source(source_path)
    assert result.invoice is not None
    source_document = SourceDocument(
        document_id=uuid4(),
        source_type=SourceDocumentType.PDF,
        file_path=source_path,
    )
    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        repository.save_ingestion_result(source_document, result)
        duplicate_invoice_result = InvoiceIngestionResult(
            status=SourceDocumentStatus.PROCESSED,
            invoice=result.invoice,
        )
        duplicate_source = SourceDocument(
            document_id=uuid4(),
            source_type=SourceDocumentType.PDF,
            file_path=source_path,
        )

        with pytest.raises(sqlite3.IntegrityError):
            repository.save_ingestion_result(duplicate_source, duplicate_invoice_result)

        assert repository.get_source_document(duplicate_source.document_id) is None
    finally:
        repository.close()
