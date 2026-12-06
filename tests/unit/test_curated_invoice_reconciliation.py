from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from packages.smartpay_core.domain.entities.goods_receipt import (
    GoodsReceipt,
    GoodsReceiptLine,
)
from packages.smartpay_core.domain.entities.invoice import Invoice, InvoiceLine
from packages.smartpay_core.domain.entities.purchase_order import (
    PurchaseOrder,
    PurchaseOrderLine,
)
from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationStatus,
)
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)


_UNIT_PRICES = (
    Decimal("1.20"),
    Decimal("2.50"),
    Decimal("4.75"),
    Decimal("9.10"),
    Decimal("13.40"),
)
_DESCRIPTIONS = (
    "Fasteners",
    "Protective gloves",
    "Copper cable",
    "Packing cartons",
    "Pump assembly",
)


def _build_invoice_and_po(
    quantities: list[int | Decimal],
    currency: str,
    supplier_id: str,
) -> tuple[Invoice, PurchaseOrder]:
    invoice_lines = []
    purchase_order_lines = []
    for line_number, quantity in enumerate(quantities, start=1):
        unit_price = _UNIT_PRICES[line_number - 1]
        line_total = Decimal(quantity) * unit_price
        invoice_lines.append(
            InvoiceLine(
                line_number=line_number,
                description=_DESCRIPTIONS[line_number - 1],
                quantity=Decimal(quantity),
                unit_price=unit_price,
                line_total=line_total,
            )
        )
        purchase_order_lines.append(
            PurchaseOrderLine(
                line_number=line_number,
                description=_DESCRIPTIONS[line_number - 1],
                quantity=Decimal(quantity),
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    purchase_order_number = f"PO-CURATED-{uuid4().hex[:8]}"
    supplier_name = f"Curated Supplier {supplier_id}"
    invoice = Invoice(
        invoice_id=uuid4(),
        invoice_number=f"INV-CURATED-{uuid4().hex[:8]}",
        supplier_id=supplier_id,
        supplier_name=supplier_name,
        purchase_order_number=purchase_order_number,
        currency=currency,
        issue_date=date(2026, 2, 1),
        total_amount=sum(
            (line.line_total for line in invoice_lines),
            start=Decimal("0"),
        ),
        lines=invoice_lines,
    )
    purchase_order = PurchaseOrder(
        purchase_order_id=uuid4(),
        purchase_order_number=purchase_order_number,
        supplier_id=supplier_id,
        supplier_name=supplier_name,
        currency=currency,
        order_date=date(2026, 1, 25),
        lines=purchase_order_lines,
    )
    return invoice, purchase_order


def _make_receipt(
    purchase_order: PurchaseOrder,
    received_quantities: list[int | Decimal],
    receipt_suffix: str,
) -> GoodsReceipt:
    return GoodsReceipt(
        goods_receipt_id=uuid4(),
        goods_receipt_number=f"GRN-{receipt_suffix}",
        purchase_order_number=purchase_order.purchase_order_number,
        receipt_date=date(2026, 2, 2),
        lines=[
            GoodsReceiptLine(
                purchase_order_line_number=line_number,
                received_quantity=Decimal(quantity),
            )
            for line_number, quantity in enumerate(received_quantities, start=1)
        ],
    )


@pytest.mark.parametrize(
    ("quantities", "currency", "supplier_id"),
    [
        ([7], "USD", "SUP-CURATED-01"),
        ([Decimal("1.5"), Decimal("4.25")], "EUR", "SUP-CURATED-02"),
        ([2, 3, 1, 5, 4], "CAD", "SUP-CURATED-03"),
    ],
)
def test_hand_authored_clean_cases_cover_line_counts_and_suppliers(
    quantities, currency, supplier_id
):
    invoice, purchase_order = _build_invoice_and_po(
        quantities,
        currency,
        supplier_id,
    )
    goods_receipt = _make_receipt(
        purchase_order,
        quantities,
        "CURATED-CLEAN",
    )

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.MATCHED
    assert result.reasons == []


def test_hand_authored_partial_receipts_aggregate_across_five_lines():
    quantities = [2, 3, 5, 1, 4]
    invoice, purchase_order = _build_invoice_and_po(
        quantities,
        "USD",
        "SUP-CURATED-PARTIAL",
    )
    first_receipt = _make_receipt(
        purchase_order,
        [1, 1, 2, 0, 2],
        "CURATED-PARTIAL-01",
    )
    second_receipt = _make_receipt(
        purchase_order,
        [1, 2, 3, 1, 2],
        "CURATED-PARTIAL-02",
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


def test_hand_authored_partial_receipts_below_invoice_quantity_need_review():
    invoice, purchase_order = _build_invoice_and_po(
        [5, 2],
        "USD",
        "SUP-CURATED-SHORT",
    )
    first_receipt = _make_receipt(
        purchase_order,
        [1, 1],
        "CURATED-SHORT-01",
    )
    second_receipt = _make_receipt(
        purchase_order,
        [2, 1],
        "CURATED-SHORT-02",
    )

    result = reconcile_invoice(
        invoice,
        purchase_order,
        [first_receipt, second_receipt],
    )

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert (
        "Invoice line 1 quantity exceeds the received quantity."
        in result.reasons
    )


def test_hand_authored_supplier_and_currency_mismatches_are_both_reported():
    invoice, purchase_order = _build_invoice_and_po(
        [3, 6, 2],
        "CAD",
        "SUP-CURATED-MISMATCH",
    )
    mismatched_purchase_order = purchase_order.model_copy(
        update={"supplier_id": "SUP-CURATED-OTHER", "currency": "EUR"}
    )
    goods_receipt = _make_receipt(
        mismatched_purchase_order,
        [3, 6, 2],
        "CURATED-MISMATCH",
    )

    result = reconcile_invoice(invoice, mismatched_purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Invoice supplier does not match the purchase order supplier." in (
        result.reasons
    )
    assert "Invoice currency does not match the purchase order currency." in (
        result.reasons
    )


def test_hand_authored_wrong_receipt_reference_needs_review():
    invoice, purchase_order = _build_invoice_and_po(
        [2, 4],
        "EUR",
        "SUP-CURATED-REFERENCE",
    )
    goods_receipt = _make_receipt(
        purchase_order,
        [2, 4],
        "CURATED-WRONG-PO",
    ).model_copy(update={"purchase_order_number": "PO-CURATED-OTHER"})

    result = reconcile_invoice(invoice, purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Goods receipt references a different purchase order." in result.reasons


def test_hand_authored_last_line_price_mismatch_needs_review():
    quantities = [2, 3, 1, 5, 4]
    invoice, purchase_order = _build_invoice_and_po(
        quantities,
        "USD",
        "SUP-CURATED-PRICE",
    )
    changed_lines = list(purchase_order.lines)
    last_line = changed_lines[-1]
    changed_lines[-1] = last_line.model_copy(
        update={"unit_price": last_line.unit_price + Decimal("0.01")}
    )
    mismatched_purchase_order = purchase_order.model_copy(
        update={"lines": changed_lines}
    )
    goods_receipt = _make_receipt(
        purchase_order,
        quantities,
        "CURATED-PRICE",
    )

    result = reconcile_invoice(invoice, mismatched_purchase_order, goods_receipt)

    assert result.status is ReconciliationStatus.NEEDS_REVIEW
    assert "Line 5 unit price differs from the purchase order." in result.reasons
