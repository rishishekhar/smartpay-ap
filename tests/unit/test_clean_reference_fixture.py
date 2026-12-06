import json
from pathlib import Path

import pytest

from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.ingestion.pdf.invoice_pdf_parser import parse_invoice_pdf
from packages.smartpay_core.domain.entities.reconciliation import ReconciliationStatus
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)


@pytest.mark.parametrize(
    "invoice_number", [f"INV-{number}" for number in range(1001, 1011)]
)
def test_clean_reference_fixture_matches_invoice(invoice_number):
    project_root = Path(__file__).resolve().parents[2]
    reference_path = (
        project_root
        / "data"
        / "synthetic"
        / "references"
        / f"clean-match-{invoice_number}.json"
    )
    invoice_path = (
        project_root
        / "data"
        / "synthetic"
        / "invoices"
        / f"invoice-{invoice_number}.pdf"
    )
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    purchase_order = PurchaseOrder.model_validate(reference["purchase_order"])
    goods_receipt = GoodsReceipt.model_validate(reference["goods_receipt"])
    invoice = parse_invoice_pdf(invoice_path)

    assert purchase_order.purchase_order_number == invoice.purchase_order_number
    assert purchase_order.supplier_id == invoice.supplier_id
    assert purchase_order.currency == invoice.currency
    assert [
        (
            line.line_number,
            line.description,
            line.quantity,
            line.unit_price,
            line.line_total,
        )
        for line in purchase_order.lines
    ] == [
        (
            line.line_number,
            line.description,
            line.quantity,
            line.unit_price,
            line.line_total,
        )
        for line in invoice.lines
    ]
    assert goods_receipt.purchase_order_number == purchase_order.purchase_order_number
    assert [
        line.received_quantity for line in goods_receipt.lines
    ] == [line.quantity for line in invoice.lines]
    result = reconcile_invoice(invoice, purchase_order, goods_receipt)
    assert result.status is ReconciliationStatus.MATCHED
