"""Parse invoice emails and extract supported PDF attachments."""

from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from pathlib import Path


class EmailParseError(ValueError):
    """Raised when an email attachment cannot be read."""


class UnsupportedInvoiceEmailError(ValueError):
    """Raised when an email has no single supported PDF invoice attachment."""


@dataclass(frozen=True)
class ParsedInvoiceEmail:
    sender: str | None
    subject: str | None
    date_header: str | None
    attachment_filename: str
    attachment_content: bytes


def parse_invoice_email(file_path: str | Path) -> ParsedInvoiceEmail:
    """Extract the single PDF attachment and basic headers from an .eml file."""
    message = BytesParser(policy=policy.default).parsebytes(Path(file_path).read_bytes())
    pdf_attachments = [
        part
        for part in message.iter_attachments()
        if part.get_content_type().lower() == "application/pdf"
    ]

    if not pdf_attachments:
        raise UnsupportedInvoiceEmailError("Email has no PDF attachment.")
    if len(pdf_attachments) != 1:
        raise UnsupportedInvoiceEmailError(
            "Email must contain exactly one PDF attachment."
        )

    attachment = pdf_attachments[0]
    filename = attachment.get_filename()
    if not filename or Path(filename).suffix.lower() != ".pdf":
        raise UnsupportedInvoiceEmailError(
            "PDF attachment must have a .pdf filename."
        )

    content = attachment.get_payload(decode=True)
    if not isinstance(content, bytes):
        raise EmailParseError("PDF attachment has no decodable content.")

    sender = message.get("From")
    subject = message.get("Subject")
    date_header = message.get("Date")
    return ParsedInvoiceEmail(
        sender=str(sender) if sender is not None else None,
        subject=str(subject) if subject is not None else None,
        date_header=str(date_header) if date_header is not None else None,
        attachment_filename=filename,
        attachment_content=content,
    )
