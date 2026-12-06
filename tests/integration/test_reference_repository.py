import json
import sqlite3
from pathlib import Path

import pytest

from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.infrastructure.database.reference_repository import (
    SQLiteReferenceRepository,
)


def test_reference_repository_round_trips_inv_1001_po_and_grn(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    reference_path = (
        project_root
        / "data"
        / "synthetic"
        / "references"
        / "clean-match-INV-1001.json"
    )
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    purchase_order = PurchaseOrder.model_validate(reference["purchase_order"])
    goods_receipt = GoodsReceipt.model_validate(reference["goods_receipt"])
    repository = SQLiteReferenceRepository(tmp_path / "smartpay.sqlite3")
    try:
        repository.save_purchase_order(purchase_order)
        repository.save_goods_receipt(goods_receipt)

        saved_purchase_order = repository.get_purchase_order_by_number(
            purchase_order.purchase_order_number
        )
        saved_goods_receipts = repository.get_goods_receipts_by_purchase_order_number(
            purchase_order.purchase_order_number
        )
    finally:
        repository.close()

    assert saved_purchase_order == purchase_order
    assert saved_goods_receipts == [goods_receipt]


def test_reference_repository_rejects_receipt_without_purchase_order(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    reference_path = (
        project_root
        / "data"
        / "synthetic"
        / "references"
        / "clean-match-INV-1001.json"
    )
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    goods_receipt = GoodsReceipt.model_validate(reference["goods_receipt"])
    repository = SQLiteReferenceRepository(tmp_path / "smartpay.sqlite3")
    try:
        with pytest.raises(sqlite3.IntegrityError):
            repository.save_goods_receipt(goods_receipt)
    finally:
        repository.close()
