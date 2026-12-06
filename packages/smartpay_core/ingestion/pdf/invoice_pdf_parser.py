"""Extract and validate invoice fields from supported text-based PDFs."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pdfplumber
from pdfplumber.utils.exceptions import PdfminerException

from packages.smartpay_core.domain.entities.invoice import Invoice, InvoiceLine


class InvoicePdfParseError(ValueError):
    """Raised when a PDF does not match the supported invoice layout."""


_LINE_ITEM_PATTERN = re.compile(
    r"^\s*(\d+)\s+(.+?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d{1,2})?)\s+"
    r"(\d+(?:\.\d{1,2})?)\s*$"
)


def _find_field(text: str, label: str) -> str | None:
    pattern = re.compile(rf"^{re.escape(label)}:[ \t]*(.+?)[ \t]*$", re.MULTILINE)
    match = pattern.search(text)
    return match.group(1) if match is not None else None


def _extract_field(text: str, label: str) -> str:
    value = _find_field(text, label)
    if value is None:
        raise InvoicePdfParseError(f"Required invoice field is missing: {label}")
    return value


def _parse_date(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise InvoicePdfParseError(f"Invalid {label}: {value}") from exc


def _parse_decimal(value: str, label: str) -> Decimal:
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise InvoicePdfParseError(f"Invalid {label}: {value}") from exc


def parse_invoice_pdf(file_path: str | Path) -> Invoice:
    """Parse a text-based invoice PDF in the supported synthetic layout."""
    return _parse_invoice_text(_extract_pdf_text(file_path))


def parse_invoice_pdf_bytes(content: bytes) -> Invoice:
    """Parse invoice PDF content held in memory."""
    return _parse_invoice_text(_extract_pdf_text(BytesIO(content)))


def _extract_pdf_text(source: str | Path | BytesIO) -> str:
    try:
        with pdfplumber.open(source) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    except PdfminerException as exc:
        raise InvoicePdfParseError(f"Unable to read invoice PDF: {exc}") from exc


def _parse_invoice_text(text: str) -> Invoice:
    if not text.strip():
        raise InvoicePdfParseError("The PDF contains no extractable text.")

    invoice_number = _extract_field(text, "Invoice Number")
    supplier_id = _extract_field(text, "Supplier ID")
    supplier_name = _extract_field(text, "Supplier Name")
    purchase_order_number = _extract_field(text, "PO Number")
    currency = _extract_field(text, "Currency")
    issue_date = _extract_field(text, "Issue Date")
    due_date = _find_field(text, "Due Date")
    total_quantity = _extract_field(text, "Total Quantity")
    total_amount = _extract_field(text, "Invoice Total")

    line_items: list[InvoiceLine] = []
    for line in text.splitlines():
        match = _LINE_ITEM_PATTERN.fullmatch(line)
        if match is None:
            continue

        line_number, description, quantity, unit_price, line_total = match.groups()
        parsed_line_number = int(line_number)
        expected_line_number = len(line_items) + 1
        if parsed_line_number != expected_line_number:
            raise InvoicePdfParseError(
                "Invoice line numbers must be sequential starting at 1."
            )

        line_items.append(
            InvoiceLine(
                line_number=parsed_line_number,
                description=description.strip(),
                quantity=_parse_decimal(quantity, "line quantity"),
                unit_price=_parse_decimal(unit_price, "unit price"),
                line_total=_parse_decimal(line_total, "line total"),
            )
        )

    if not line_items:
        raise InvoicePdfParseError("No invoice line items were found.")

    parsed_total_quantity = _parse_decimal(total_quantity, "total quantity")
    actual_total_quantity = sum(
        (line.quantity for line in line_items), start=Decimal("0")
    )
    if parsed_total_quantity != actual_total_quantity:
        raise InvoicePdfParseError(
            "Printed total quantity does not match the invoice line quantities."
        )

    parsed_total_amount = _parse_decimal(total_amount, "invoice total")
    actual_total_amount = sum(
        (line.line_total for line in line_items), start=Decimal("0")
    )
    if parsed_total_amount != actual_total_amount:
        raise InvoicePdfParseError(
            "Printed invoice total does not match the sum of line totals."
        )

    return Invoice(
        invoice_id=uuid4(),
        invoice_number=invoice_number,
        supplier_id=supplier_id,
        supplier_name=supplier_name,
        purchase_order_number=purchase_order_number,
        currency=currency.upper(),
        issue_date=_parse_date(issue_date, "issue date"),
        due_date=_parse_date(due_date, "due date") if due_date else None,
        total_amount=parsed_total_amount,
        lines=line_items,
    )
