from pathlib import Path

from packages.smartpay_core.application.services.invoice_ingestion_service import (
    ingest_invoice_source,
)
from packages.smartpay_core.domain.entities.source_document import SourceDocumentStatus


def test_pdf_and_email_sources_produce_equivalent_invoice_data():
    project_root = Path(__file__).resolve().parents[2]
    data_dir = project_root / "data" / "synthetic"
    pdf_result = ingest_invoice_source(
        data_dir / "invoices" / "invoice-INV-1001.pdf"
    )
    email_result = ingest_invoice_source(
        data_dir / "emails" / "invoice-INV-1001.eml"
    )

    assert pdf_result.status is SourceDocumentStatus.PROCESSED
    assert email_result.status is SourceDocumentStatus.PROCESSED
    assert pdf_result.invoice is not None
    assert email_result.invoice is not None
    assert pdf_result.invoice.invoice_number == email_result.invoice.invoice_number
    assert pdf_result.invoice.supplier_id == email_result.invoice.supplier_id
    assert pdf_result.invoice.total_amount == email_result.invoice.total_amount
    assert pdf_result.invoice.lines == email_result.invoice.lines


def test_unsupported_email_attachment_is_marked_for_review():
    project_root = Path(__file__).resolve().parents[2]
    email_path = (
        project_root
        / "data"
        / "synthetic"
        / "emails"
        / "unsupported-attachment.eml"
    )

    result = ingest_invoice_source(email_path)

    assert result.status is SourceDocumentStatus.NEEDS_REVIEW
    assert result.invoice is None
    assert result.failure_reason == "Email has no PDF attachment."


def test_unsupported_source_type_is_marked_for_review(tmp_path):
    source_path = tmp_path / "invoice.txt"
    source_path.write_text("Synthetic unsupported source.")

    result = ingest_invoice_source(source_path)

    assert result.status is SourceDocumentStatus.NEEDS_REVIEW
    assert result.invoice is None
    assert result.failure_reason == "Unsupported source file type: .txt"


def test_unreadable_pdf_is_marked_for_review(tmp_path):
    source_path = tmp_path / "corrupt.pdf"
    source_path.write_bytes(b"not a PDF")

    result = ingest_invoice_source(source_path)

    assert result.status is SourceDocumentStatus.NEEDS_REVIEW
    assert result.invoice is None
    assert result.failure_reason.startswith("Unable to read invoice PDF:")
