"""Reconcile invoice fields against purchase orders and goods receipts."""

from collections.abc import Sequence
from decimal import Decimal
from uuid import uuid4

from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationCheck,
    ReconciliationCheckStatus,
    ReconciliationResult,
    ReconciliationStatus,
)


def reconcile_invoice(
    invoice: Invoice,
    purchase_order: PurchaseOrder | None,
    goods_receipt: GoodsReceipt | Sequence[GoodsReceipt] | None,
) -> ReconciliationResult:
    if goods_receipt is None:
        normalized_goods_receipts = []
    elif isinstance(goods_receipt, GoodsReceipt):
        normalized_goods_receipts = [goods_receipt]
    else:
        normalized_goods_receipts = list(goods_receipt)

    checks: list[ReconciliationCheck] = []
    reasons: list[str] = []

    def add_check(
        name: str,
        status: ReconciliationCheckStatus,
        details: str,
    ) -> None:
        checks.append(
            ReconciliationCheck(name=name, status=status, details=details)
        )
        if status is ReconciliationCheckStatus.FAILED:
            reasons.append(details)

    if purchase_order is None:
        add_check(
            "purchase_order_found",
            ReconciliationCheckStatus.FAILED,
            "Purchase order was not found.",
        )
    else:
        add_check(
            "purchase_order_found",
            ReconciliationCheckStatus.PASSED,
            f"Purchase order {purchase_order.purchase_order_number} was found.",
        )
        if invoice.purchase_order_number == purchase_order.purchase_order_number:
            add_check(
                "purchase_order_reference",
                ReconciliationCheckStatus.PASSED,
                "Invoice purchase order reference matches.",
            )
        else:
            add_check(
                "purchase_order_reference",
                ReconciliationCheckStatus.FAILED,
                "Invoice purchase order reference does not match the purchase order.",
            )

        if invoice.supplier_id == purchase_order.supplier_id:
            add_check(
                "supplier_match",
                ReconciliationCheckStatus.PASSED,
                "Supplier identifiers match.",
            )
        else:
            add_check(
                "supplier_match",
                ReconciliationCheckStatus.FAILED,
                "Invoice supplier does not match the purchase order supplier.",
            )

        if invoice.currency.upper() == purchase_order.currency.upper():
            add_check(
                "currency_match",
                ReconciliationCheckStatus.PASSED,
                "Invoice and purchase order currencies match.",
            )
        else:
            add_check(
                "currency_match",
                ReconciliationCheckStatus.FAILED,
                "Invoice currency does not match the purchase order currency.",
            )

        purchase_order_line_numbers = [
            line.line_number for line in purchase_order.lines
        ]
        if len(set(purchase_order_line_numbers)) != len(purchase_order_line_numbers):
            add_check(
                "line_prices_match",
                ReconciliationCheckStatus.FAILED,
                "Purchase order contains duplicate line numbers.",
            )
        else:
            purchase_order_lines = {
                line.line_number: line for line in purchase_order.lines
            }
            price_mismatches = []
            for invoice_line in invoice.lines:
                purchase_order_line = purchase_order_lines.get(
                    invoice_line.line_number
                )
                if purchase_order_line is None:
                    price_mismatches.append(
                        f"Invoice line {invoice_line.line_number} is missing from the purchase order."
                    )
                elif invoice_line.unit_price != purchase_order_line.unit_price:
                    price_mismatches.append(
                        f"Line {invoice_line.line_number} unit price differs from the purchase order."
                    )

            if price_mismatches:
                add_check(
                    "line_prices_match",
                    ReconciliationCheckStatus.FAILED,
                    " ".join(price_mismatches),
                )
            else:
                add_check(
                    "line_prices_match",
                    ReconciliationCheckStatus.PASSED,
                    "Invoice unit prices match the purchase order for all lines.",
                )

    if not normalized_goods_receipts:
        add_check(
            "goods_receipt_found",
            ReconciliationCheckStatus.FAILED,
            "Goods receipt was not found.",
        )
    elif len(normalized_goods_receipts) == 1:
        add_check(
            "goods_receipt_found",
            ReconciliationCheckStatus.PASSED,
            f"Goods receipt {normalized_goods_receipts[0].goods_receipt_number} was found.",
        )
    else:
        add_check(
            "goods_receipt_found",
            ReconciliationCheckStatus.PASSED,
            f"Found {len(normalized_goods_receipts)} goods receipts.",
        )

    if purchase_order is not None and normalized_goods_receipts:
        if all(
            goods_receipt.purchase_order_number
            == purchase_order.purchase_order_number
            for goods_receipt in normalized_goods_receipts
        ):
            add_check(
                "goods_receipt_reference",
                ReconciliationCheckStatus.PASSED,
                "Goods receipts reference the matched purchase order.",
            )
        else:
            add_check(
                "goods_receipt_reference",
                ReconciliationCheckStatus.FAILED,
                "Goods receipt references a different purchase order.",
            )

        has_duplicate_lines = any(
            len(
                {
                    line.purchase_order_line_number
                    for line in goods_receipt.lines
                }
            )
            != len(goods_receipt.lines)
            for goods_receipt in normalized_goods_receipts
        )
        if has_duplicate_lines:
            add_check(
                "received_quantities_sufficient",
                ReconciliationCheckStatus.FAILED,
                "A goods receipt contains duplicate purchase order line numbers.",
            )
        else:
            received_quantities: dict[int, Decimal] = {}
            # A PO line can be received across several GRNs; compare the total.
            for goods_receipt in normalized_goods_receipts:
                for line in goods_receipt.lines:
                    line_number = line.purchase_order_line_number
                    received_quantities[line_number] = (
                        received_quantities.get(line_number, Decimal("0"))
                        + line.received_quantity
                    )
            quantity_mismatches = []
            for invoice_line in invoice.lines:
                received_quantity = received_quantities.get(
                    invoice_line.line_number
                )
                if received_quantity is None:
                    quantity_mismatches.append(
                        f"Goods receipt has no quantity for invoice line {invoice_line.line_number}."
                    )
                elif invoice_line.quantity > received_quantity:
                    quantity_mismatches.append(
                        f"Invoice line {invoice_line.line_number} quantity exceeds the received quantity."
                    )

            if quantity_mismatches:
                add_check(
                    "received_quantities_sufficient",
                    ReconciliationCheckStatus.FAILED,
                    " ".join(quantity_mismatches),
                )
            else:
                add_check(
                    "received_quantities_sufficient",
                    ReconciliationCheckStatus.PASSED,
                    "Received quantities cover all invoice lines.",
                )
    else:
        add_check(
            "goods_receipt_reference",
            ReconciliationCheckStatus.NOT_CHECKED,
            "Goods receipt references could not be checked without both records.",
        )
        add_check(
            "received_quantities_sufficient",
            ReconciliationCheckStatus.NOT_CHECKED,
            "Received quantities could not be checked without both records.",
        )

    status = (
        ReconciliationStatus.MATCHED
        if all(
            check.status is ReconciliationCheckStatus.PASSED for check in checks
        )
        else ReconciliationStatus.NEEDS_REVIEW
    )
    return ReconciliationResult(
        reconciliation_id=uuid4(),
        invoice_id=invoice.invoice_id,
        purchase_order_id=(
            purchase_order.purchase_order_id if purchase_order is not None else None
        ),
        goods_receipt_ids=[
            goods_receipt.goods_receipt_id
            for goods_receipt in normalized_goods_receipts
        ],
        status=status,
        checks=checks,
        reasons=reasons,
    )
