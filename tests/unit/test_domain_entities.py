from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from packages.smartpay_core.domain.entities import (
    GoodsReceipt,
    GoodsReceiptLine,
    Invoice,
    InvoiceLine,
    PurchaseOrder,
    PurchaseOrderLine,
    ReconciliationCheck,
    ReconciliationCheckStatus,
    ReconciliationResult,
    ReconciliationStatus,
    SourceDocument,
    SourceDocumentStatus,
    SourceDocumentType,
)


def test_source_document_defaults_to_pending():
    document = SourceDocument(
        document_id=uuid4(),
        source_type=SourceDocumentType.PDF,
        file_path="data/synthetic/invoice.pdf",
    )

    assert document.status is SourceDocumentStatus.PENDING


def test_valid_invoice_purchase_order_and_goods_receipt_are_created():
    invoice = Invoice(
        invoice_id=uuid4(),
        invoice_number="INV-100",
        supplier_id="SUP-1",
        supplier_name="Example Supplier",
        currency="USD",
        issue_date=date(2026, 1, 15),
        total_amount=Decimal("20.00"),
        lines=[
            InvoiceLine(
                line_number=1,
                description="Widget",
                quantity=Decimal("2"),
                unit_price=Decimal("10.00"),
                line_total=Decimal("20.00"),
            )
        ],
    )
    purchase_order = PurchaseOrder(
        purchase_order_id=uuid4(),
        purchase_order_number="PO-100",
        supplier_id="SUP-1",
        supplier_name="Example Supplier",
        currency="USD",
        order_date=date(2026, 1, 10),
        lines=[
            PurchaseOrderLine(
                line_number=1,
                description="Widget",
                quantity=Decimal("2"),
                unit_price=Decimal("10.00"),
                line_total=Decimal("20.00"),
            )
        ],
    )
    goods_receipt = GoodsReceipt(
        goods_receipt_id=uuid4(),
        goods_receipt_number="GRN-100",
        purchase_order_number="PO-100",
        receipt_date=date(2026, 1, 12),
        lines=[
            GoodsReceiptLine(
                purchase_order_line_number=1,
                received_quantity=Decimal("2"),
            )
        ],
    )

    assert invoice.lines[0].line_total == Decimal("20.00")
    assert purchase_order.lines[0].quantity == Decimal("2")
    assert goods_receipt.lines[0].received_quantity == Decimal("2")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("quantity", Decimal("0")),
        ("quantity", Decimal("-1")),
        ("unit_price", Decimal("0")),
        ("line_total", Decimal("-1")),
    ],
)
def test_invoice_line_rejects_non_positive_amounts(field, value):
    line_data = {
        "line_number": 1,
        "description": "Widget",
        "quantity": Decimal("1"),
        "unit_price": Decimal("10.00"),
        "line_total": Decimal("10.00"),
    }
    line_data[field] = value

    with pytest.raises(ValidationError):
        InvoiceLine(**line_data)


def test_invoice_requires_at_least_one_line():
    with pytest.raises(ValidationError):
        Invoice(
            invoice_id=uuid4(),
            invoice_number="INV-100",
            supplier_id="SUP-1",
            supplier_name="Example Supplier",
            currency="USD",
            issue_date=date(2026, 1, 15),
            total_amount=Decimal("20.00"),
            lines=[],
        )


def test_reconciliation_result_preserves_checks_and_reasons():
    check = ReconciliationCheck(
        name="supplier",
        status=ReconciliationCheckStatus.PASSED,
        details="Supplier identifiers match.",
    )
    result = ReconciliationResult(
        reconciliation_id=uuid4(),
        invoice_id=uuid4(),
        status=ReconciliationStatus.NEEDS_REVIEW,
        checks=[check],
        reasons=["Goods receipt record is missing."],
    )

    assert result.checks == [check]
    assert result.reasons == ["Goods receipt record is missing."]
