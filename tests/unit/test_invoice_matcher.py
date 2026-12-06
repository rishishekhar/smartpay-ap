import json
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from packages.smartpay_core.domain.entities.goods_receipt import (
    GoodsReceipt,
    GoodsReceiptLine,
)
from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.domain.entities.purchase_order import (
    PurchaseOrder,
    PurchaseOrderLine,
)
from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationCheckStatus,
    ReconciliationStatus,
)
from packages.smartpay_core.ingestion.pdf.invoice_pdf_parser import parse_invoice_pdf
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)


@pytest.fixture
def clean_match_case():
    project_root = Path(__file__).resolve().parents[2]
    reference_path = (
        project_root
        / "data"
        / "synthetic"
        / "references"
        / "clean-match-INV-1001.json"
    )
    invoice_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    return (
        parse_invoice_pdf(invoice_path),
        PurchaseOrder.model_validate(reference["purchase_order"]),
        GoodsReceipt.model_validate(reference["goods_receipt"]),
    )


def test_clean_invoice_po_and_grn_are_matched(clean_match_case):
    invoice, purchase_order, goods_receipt = clean_match_case

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.MATCHED
    assert result.reasons == []
    assert all(
        check.status is ReconciliationCheckStatus.PASSED for check in result.checks
    )


@pytest.mark.parametrize(
    ("field", "value", "expected_reason"),
    [
        (
            "supplier_id",
            "SUP-OTHER",
            "Invoice supplier does not match the purchase order supplier.",
        ),
        (
            "currency",
            "EUR",
            "Invoice currency does not match the purchase order currency.",
        ),
    ],
)
def test_supplier_or_currency_mismatch_needs_review(
    clean_match_case, field, value, expected_reason
):
    invoice, purchase_order, goods_receipt = clean_match_case
    invoice = invoice.model_copy(update={field: value})

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert expected_reason in result.reasons


def test_unit_price_mismatch_needs_review(clean_match_case):
    invoice, purchase_order, goods_receipt = clean_match_case
    changed_lines = list(purchase_order.lines)
    changed_lines[1] = changed_lines[1].model_copy(
        update={"unit_price": Decimal("1.26")}
    )
    purchase_order = purchase_order.model_copy(update={"lines": changed_lines})

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Line 2 unit price differs from the purchase order." in result.reasons[0]


def test_invoice_quantity_over_received_quantity_needs_review(clean_match_case):
    invoice, purchase_order, goods_receipt = clean_match_case
    changed_lines = list(goods_receipt.lines)
    changed_lines[2] = GoodsReceiptLine(
        purchase_order_line_number=3,
        received_quantity=Decimal("2"),
    )
    goods_receipt = goods_receipt.model_copy(update={"lines": changed_lines})

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Invoice line 3 quantity exceeds the received quantity." in result.reasons[0]


def test_multiple_goods_receipts_aggregate_received_quantities(clean_match_case):
    invoice, purchase_order, goods_receipt = clean_match_case
    split_lines = [
        line.model_copy(update={"received_quantity": line.received_quantity / 2})
        for line in goods_receipt.lines
    ]
    first_receipt = goods_receipt.model_copy(
        update={
            "goods_receipt_id": uuid4(),
            "goods_receipt_number": "GRN-450021-01A",
            "lines": split_lines,
        }
    )
    second_receipt = goods_receipt.model_copy(
        update={
            "goods_receipt_id": uuid4(),
            "goods_receipt_number": "GRN-450021-01B",
            "lines": split_lines,
        }
    )

    result = reconcile_invoice(
        invoice,
        purchase_order,
        [first_receipt, second_receipt],
    )

    assert result.status is ReconciliationStatus.MATCHED
    assert result.goods_receipt_ids == [
        first_receipt.goods_receipt_id,
        second_receipt.goods_receipt_id,
    ]


@pytest.mark.parametrize(
    ("has_purchase_order", "has_goods_receipt", "expected_reason"),
    [
        (False, False, "Purchase order was not found."),
        (False, True, "Purchase order was not found."),
        (True, False, "Goods receipt was not found."),
    ],
)
def test_missing_po_or_grn_needs_review(
    clean_match_case, has_purchase_order, has_goods_receipt, expected_reason
):
    invoice, existing_purchase_order, existing_goods_receipt = clean_match_case
    purchase_order = existing_purchase_order if has_purchase_order else None
    goods_receipt = existing_goods_receipt if has_goods_receipt else None

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert expected_reason in result.reasons


def test_invoice_po_reference_mismatch_needs_review(clean_match_case):
    invoice, purchase_order, goods_receipt = clean_match_case
    invoice = invoice.model_copy(update={"purchase_order_number": "PO-OTHER"})

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Invoice purchase order reference does not match the purchase order." in (
        result.reasons
    )


def test_grn_po_reference_mismatch_needs_review(clean_match_case):
    invoice, purchase_order, goods_receipt = clean_match_case
    goods_receipt = goods_receipt.model_copy(
        update={"purchase_order_number": "PO-OTHER"}
    )

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Goods receipt references a different purchase order." in result.reasons
