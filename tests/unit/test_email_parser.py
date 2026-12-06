from email import policy
from email.message import EmailMessage
from pathlib import Path

import pytest

from packages.smartpay_core.ingestion.email.email_parser import (
    UnsupportedInvoiceEmailError,
    parse_invoice_email,
)


def test_parse_invoice_email_extracts_pdf_attachment():
    project_root = Path(__file__).resolve().parents[2]
    email_path = (
        project_root / "data" / "synthetic" / "emails" / "invoice-INV-1001.eml"
    )
    pdf_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )

    parsed_email = parse_invoice_email(email_path)

    assert parsed_email.sender == "ap@acme-supplier.example"
    assert parsed_email.subject == "Invoice INV-1001 for PO-450021"
    assert parsed_email.attachment_filename == pdf_path.name
    assert parsed_email.attachment_content == pdf_path.read_bytes()


def test_parse_invoice_email_rejects_unsupported_attachment():
    project_root = Path(__file__).resolve().parents[2]
    email_path = (
        project_root
        / "data"
        / "synthetic"
        / "emails"
        / "unsupported-attachment.eml"
    )

    with pytest.raises(UnsupportedInvoiceEmailError, match="no PDF attachment"):
        parse_invoice_email(email_path)


def test_parse_invoice_email_rejects_multiple_pdf_attachments(tmp_path):
    message = EmailMessage(policy=policy.SMTP)
    message["From"] = "ap@example.test"
    message["To"] = "invoices@example.test"
    message["Subject"] = "Two invoices"
    message.set_content("Synthetic test email.")
    message.add_attachment(
        b"synthetic pdf payload",
        maintype="application",
        subtype="pdf",
        filename="invoice-one.pdf",
    )
    message.add_attachment(
        b"synthetic pdf payload",
        maintype="application",
        subtype="pdf",
        filename="invoice-two.pdf",
    )
    email_path = tmp_path / "multiple-invoices.eml"
    email_path.write_bytes(message.as_bytes())

    with pytest.raises(UnsupportedInvoiceEmailError, match="exactly one PDF"):
        parse_invoice_email(email_path)
