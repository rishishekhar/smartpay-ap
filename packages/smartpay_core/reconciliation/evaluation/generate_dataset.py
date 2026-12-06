"""Generate reproducible synthetic invoices and controlled mismatch cases."""

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


_INVOICE_NUMBERS = range(1001, 1101)
_FIRST_GENERATED_INVOICE = 1011
_CLEAN_CASE_COUNT = 50
_EXCEPTION_TYPES = (
    "price_mismatch",
    "quantity_over_received",
    "missing_po",
    "missing_grn",
    "supplier_mismatch",
    "currency_mismatch",
    "purchase_order_reference_mismatch",
    "goods_receipt_reference_mismatch",
)
_PRODUCTS = (
    "Industrial fasteners",
    "Protective equipment",
    "Electrical cable",
    "Packaging material",
    "Machine components",
)
_CURRENCIES = ("USD", "EUR", "CAD")


def _make_synthetic_reference(invoice_number: int) -> dict[str, Any]:
    template_index = invoice_number - 1001
    supplier_index = (template_index * 7) % 25 + 1
    supplier_id = f"SUP-GEN-{supplier_index:03d}"
    supplier_name = f"Generated Supplier {supplier_index:03d}"
    purchase_order_number = f"PO-{550000 + template_index}"
    currency = _CURRENCIES[template_index % len(_CURRENCIES)]
    issue_date = date(2026, 1, 1) + timedelta(days=template_index)
    lines = []
    for line_number in range(1, 4):
        quantity = 1 + (template_index * 3 + line_number * 5) % 24
        cents = (template_index * 17 + line_number * 11) % 500
        unit_price = Decimal("3.25") + Decimal(cents) / Decimal("100")
        line_total = (Decimal(quantity) * unit_price).quantize(Decimal("0.01"))
        lines.append(
            {
                "line_number": line_number,
                "description": (
                    f"{_PRODUCTS[(template_index + line_number) % len(_PRODUCTS)]} "
                    f"batch {invoice_number}-{line_number}"
                ),
                "quantity": str(quantity),
                "unit_price": f"{unit_price:.2f}",
                "line_total": f"{line_total:.2f}",
            }
        )

    goods_receipt_number = f"GRN-{550000 + template_index}-01"
    return {
        "case_id": f"clean-match-INV-{invoice_number}",
        "purchase_order": {
            "purchase_order_id": str(
                uuid5(NAMESPACE_URL, f"smartpay-ap:po:{invoice_number}")
            ),
            "purchase_order_number": purchase_order_number,
            "supplier_id": supplier_id,
            "supplier_name": supplier_name,
            "currency": currency,
            "order_date": (issue_date - timedelta(days=2)).isoformat(),
            "lines": lines,
        },
        "goods_receipt": {
            "goods_receipt_id": str(
                uuid5(NAMESPACE_URL, f"smartpay-ap:grn:{invoice_number}")
            ),
            "goods_receipt_number": goods_receipt_number,
            "purchase_order_number": purchase_order_number,
            "receipt_date": (issue_date + timedelta(days=2)).isoformat(),
            "lines": [
                {
                    "purchase_order_line_number": line["line_number"],
                    "received_quantity": line["quantity"],
                }
                for line in lines
            ],
        },
        "invoice": {
            "invoice_number": f"INV-{invoice_number}",
            "supplier_id": supplier_id,
            "supplier_name": supplier_name,
            "purchase_order_number": purchase_order_number,
            "currency": currency,
            "issue_date": issue_date.isoformat(),
            "due_date": (issue_date + timedelta(days=30)).isoformat(),
            "lines": lines,
        },
    }


def _write_invoice_pdf(file_path: Path, reference: dict[str, Any]) -> None:
    invoice = reference["invoice"]
    lines = invoice["lines"]
    total_quantity = sum(int(line["quantity"]) for line in lines)
    total_amount = sum(
        (Decimal(line["line_total"]) for line in lines),
        start=Decimal("0"),
    )
    pdf = Canvas(str(file_path), pagesize=letter, invariant=1)
    pdf.setTitle(invoice["invoice_number"])
    text_lines = [
        "SmartPay AP Synthetic Invoice",
        f"Invoice Number: {invoice['invoice_number']}",
        f"Supplier ID: {invoice['supplier_id']}",
        f"Supplier Name: {invoice['supplier_name']}",
        f"PO Number: {invoice['purchase_order_number']}",
        f"Currency: {invoice['currency']}",
        f"Issue Date: {invoice['issue_date']}",
        f"Due Date: {invoice['due_date']}",
        "Line Description Quantity Unit Price Line Total",
    ]
    text_lines.extend(
        f"{line['line_number']} {line['description']} {line['quantity']} "
        f"{line['unit_price']} {line['line_total']}"
        for line in lines
    )
    text_lines.extend(
        [
            f"Total Quantity: {total_quantity}",
            f"Invoice Total: {total_amount:.2f}",
            "Demo Signature: Synthetic AP Evaluation",
        ]
    )

    text = pdf.beginText(54, 744)
    text.setFont("Helvetica", 10)
    text.setLeading(17)
    for line in text_lines:
        text.textLine(line)
    pdf.drawText(text)
    pdf.save()


def _generate_additional_templates(project_root: Path) -> None:
    invoice_directory = project_root / "data" / "synthetic" / "invoices"
    reference_directory = project_root / "data" / "synthetic" / "references"
    for invoice_number in range(_FIRST_GENERATED_INVOICE, 1101):
        reference = _make_synthetic_reference(invoice_number)
        reference_path = (
            reference_directory / f"clean-match-INV-{invoice_number}.json"
        )
        reference_path.write_text(
            json.dumps(
                {
                    "case_id": reference["case_id"],
                    "purchase_order": reference["purchase_order"],
                    "goods_receipt": reference["goods_receipt"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        invoice_path = invoice_directory / f"invoice-INV-{invoice_number}.pdf"
        _write_invoice_pdf(invoice_path, reference)


def _build_case(
    invoice_number: int,
    reference: dict[str, Any],
    exception_type: str | None,
) -> dict[str, Any]:
    invoice_id = f"INV-{invoice_number}"
    purchase_order: dict[str, Any] = {"present": True}
    goods_receipt: dict[str, Any] = {"present": True}
    failed_checks: list[str] = []

    if exception_type == "price_mismatch":
        line_number = (invoice_number % 3) + 1
        unit_price = Decimal(
            reference["purchase_order"]["lines"][line_number - 1]["unit_price"]
        )
        purchase_order["line_updates"] = [
            {
                "line_number": line_number,
                "unit_price": f"{unit_price + Decimal('0.01'):.2f}",
            }
        ]
        failed_checks.append("line_prices_match")
    elif exception_type == "quantity_over_received":
        line_number = (invoice_number % 3) + 1
        quantity = Decimal(
            reference["goods_receipt"]["lines"][line_number - 1][
                "received_quantity"
            ]
        )
        goods_receipt["line_updates"] = [
            {
                "purchase_order_line_number": line_number,
                "received_quantity": str(quantity - Decimal("1")),
            }
        ]
        failed_checks.append("received_quantities_sufficient")
    elif exception_type == "missing_po":
        purchase_order["present"] = False
        failed_checks.append("purchase_order_found")
    elif exception_type == "missing_grn":
        goods_receipt["present"] = False
        failed_checks.append("goods_receipt_found")
    elif exception_type == "supplier_mismatch":
        purchase_order["supplier_id"] = f"SUP-OTHER-{invoice_number}"
        failed_checks.append("supplier_match")
    elif exception_type == "currency_mismatch":
        current_currency = reference["purchase_order"]["currency"]
        purchase_order["currency"] = "EUR" if current_currency != "EUR" else "USD"
        failed_checks.append("currency_match")
    elif exception_type == "purchase_order_reference_mismatch":
        alternate_po_number = (
            f"{reference['purchase_order']['purchase_order_number']}-ALT"
        )
        purchase_order["purchase_order_number"] = alternate_po_number
        goods_receipt["purchase_order_number"] = alternate_po_number
        failed_checks.append("purchase_order_reference")
    elif exception_type == "goods_receipt_reference_mismatch":
        goods_receipt["purchase_order_number"] = (
            f"{reference['purchase_order']['purchase_order_number']}-ALT"
        )
        failed_checks.append("goods_receipt_reference")
    elif exception_type is not None:
        raise ValueError(f"Unsupported exception type: {exception_type}")

    case_prefix = (
        f"clean-match-{invoice_id}"
        if exception_type is None
        else f"{exception_type.replace('_', '-')}-{invoice_id}"
    )
    return {
        "case_id": case_prefix,
        "invoice_file": f"data/synthetic/invoices/invoice-{invoice_id}.pdf",
        "reference_file": f"data/synthetic/references/clean-match-{invoice_id}.json",
        "exception_type": exception_type or "none",
        "expected_status": "matched" if exception_type is None else "needs_review",
        "expected_failed_checks": failed_checks,
        "purchase_order": purchase_order,
        "goods_receipt": goods_receipt,
    }


def build_reconciliation_dataset(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root).expanduser().resolve()
    cases = []
    for invoice_number in _INVOICE_NUMBERS:
        reference_path = (
            root
            / "data"
            / "synthetic"
            / "references"
            / f"clean-match-INV-{invoice_number}.json"
        )
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        if invoice_number <= 1000 + _CLEAN_CASE_COUNT:
            exception_type = None
        else:
            exception_index = (
                invoice_number - (1001 + _CLEAN_CASE_COUNT)
            ) % len(_EXCEPTION_TYPES)
            exception_type = _EXCEPTION_TYPES[exception_index]
        cases.append(_build_case(invoice_number, reference, exception_type))

    if len(cases) != 100:
        raise ValueError(f"Expected 100 cases but generated {len(cases)}.")
    if len({case["case_id"] for case in cases}) != len(cases):
        raise ValueError("Generated evaluation case IDs are not unique.")
    if len({case["invoice_file"] for case in cases}) != len(cases):
        raise ValueError("Each evaluation case must use a distinct invoice PDF.")

    return {
        "schema_version": 1,
        "description": (
            "100 deterministic synthetic invoice cases, each with a distinct "
            "invoice PDF, PO, and GRN reference. Half are clean and half contain "
            "one controlled reconciliation exception."
        ),
        "cases": cases,
    }


def generate_reconciliation_dataset(project_root: str | Path) -> Path:
    root = Path(project_root).expanduser().resolve()
    _generate_additional_templates(root)
    dataset = build_reconciliation_dataset(root)
    output_path = (
        root / "data" / "synthetic" / "evaluation" / "reconciliation_cases.json"
    )
    output_path.write_text(
        json.dumps(dataset, indent=2) + "\n",
        encoding="utf-8",
    )
    return output_path


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[4]
    print(generate_reconciliation_dataset(project_root))
