from datetime import date
from decimal import Decimal
from pathlib import Path

from packages.smartpay_core.ingestion.pdf.invoice_pdf_parser import parse_invoice_pdf


def test_parse_synthetic_invoice_pdf():
    project_root = Path(__file__).resolve().parents[2]
    invoice = parse_invoice_pdf(
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )

    assert invoice.invoice_number == "INV-1001"
    assert invoice.supplier_id == "SUP-ACME-001"
    assert invoice.supplier_name == "Acme Industrial Supplies"
    assert invoice.purchase_order_number == "PO-450021"
    assert invoice.currency == "USD"
    assert invoice.issue_date == date(2026, 1, 15)
    assert invoice.due_date == date(2026, 2, 14)
    assert invoice.total_amount == Decimal("312.50")
    assert [(line.line_number, line.description) for line in invoice.lines] == [
        (1, "Industrial fasteners"),
        (2, "Steel washers"),
        (3, "Safety gloves"),
    ]
    assert [line.quantity for line in invoice.lines] == [
        Decimal("5"),
        Decimal("20"),
        Decimal("3"),
    ]
    assert [line.unit_price for line in invoice.lines] == [
        Decimal("50.00"),
        Decimal("1.25"),
        Decimal("12.50"),
    ]
    assert [line.line_total for line in invoice.lines] == [
        Decimal("250.00"),
        Decimal("25.00"),
        Decimal("37.50"),
    ]


def test_all_synthetic_invoice_pdfs_match_the_supported_layout():
    project_root = Path(__file__).resolve().parents[2]
    pdf_paths = sorted(
        (project_root / "data" / "synthetic" / "invoices").glob("invoice-INV-*.pdf")
    )

    assert len(pdf_paths) == 100
    invoice_numbers = set()
    for pdf_path in pdf_paths:
        invoice = parse_invoice_pdf(pdf_path)
        invoice_numbers.add(invoice.invoice_number)
        assert invoice.invoice_number == pdf_path.stem.replace("invoice-", "")
        assert len(invoice.lines) == 3
    assert len(invoice_numbers) == 100
