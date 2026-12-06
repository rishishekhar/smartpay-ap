"""Parse and validate a PDF or email invoice source into domain models."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.domain.entities.source_document import SourceDocumentStatus
from packages.smartpay_core.ingestion.email.email_parser import (
    EmailParseError,
    UnsupportedInvoiceEmailError,
    parse_invoice_email,
)
from packages.smartpay_core.ingestion.pdf.invoice_pdf_parser import (
    InvoicePdfParseError,
    parse_invoice_pdf,
    parse_invoice_pdf_bytes,
)


@dataclass(frozen=True)
class InvoiceIngestionResult:
    status: SourceDocumentStatus
    invoice: Invoice | None = None
    failure_reason: str | None = None


def ingest_invoice_source(file_path: str | Path) -> InvoiceIngestionResult:
    """Ingest a supported PDF or .eml invoice source without persisting it."""
    source_path = Path(file_path)
    extension = source_path.suffix.lower()

    try:
        if extension == ".pdf":
            invoice = parse_invoice_pdf(source_path)
        elif extension == ".eml":
            parsed_email = parse_invoice_email(source_path)
            invoice = parse_invoice_pdf_bytes(parsed_email.attachment_content)
        else:
            return InvoiceIngestionResult(
                status=SourceDocumentStatus.NEEDS_REVIEW,
                failure_reason=f"Unsupported source file type: {extension or 'unknown'}",
            )
    except (
        EmailParseError,
        InvoicePdfParseError,
        UnsupportedInvoiceEmailError,
        ValidationError,
    ) as exc:
        return InvoiceIngestionResult(
            status=SourceDocumentStatus.NEEDS_REVIEW,
            failure_reason=str(exc),
        )

    return InvoiceIngestionResult(
        status=SourceDocumentStatus.PROCESSED,
        invoice=invoice,
    )
