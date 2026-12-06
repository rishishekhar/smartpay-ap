"""SQLite persistence for purchase-order and goods-receipt reference data."""

import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from packages.smartpay_core.domain.entities.goods_receipt import (
    GoodsReceipt,
    GoodsReceiptLine,
)
from packages.smartpay_core.domain.entities.purchase_order import (
    PurchaseOrder,
    PurchaseOrderLine,
)


_REFERENCE_SCHEMA = """
CREATE TABLE IF NOT EXISTS purchase_orders (
    purchase_order_id TEXT PRIMARY KEY,
    purchase_order_number TEXT NOT NULL UNIQUE,
    supplier_id TEXT NOT NULL,
    supplier_name TEXT NOT NULL,
    currency TEXT NOT NULL,
    order_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS purchase_order_lines (
    purchase_order_id TEXT NOT NULL
        REFERENCES purchase_orders(purchase_order_id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL CHECK (line_number > 0),
    description TEXT NOT NULL,
    quantity TEXT NOT NULL,
    unit_price TEXT NOT NULL,
    line_total TEXT NOT NULL,
    PRIMARY KEY (purchase_order_id, line_number)
);

CREATE TABLE IF NOT EXISTS goods_receipts (
    goods_receipt_id TEXT PRIMARY KEY,
    goods_receipt_number TEXT NOT NULL UNIQUE,
    purchase_order_number TEXT NOT NULL
        REFERENCES purchase_orders(purchase_order_number),
    receipt_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS goods_receipt_lines (
    goods_receipt_id TEXT NOT NULL
        REFERENCES goods_receipts(goods_receipt_id) ON DELETE CASCADE,
    purchase_order_line_number INTEGER NOT NULL
        CHECK (purchase_order_line_number > 0),
    received_quantity TEXT NOT NULL,
    PRIMARY KEY (goods_receipt_id, purchase_order_line_number)
);
"""


class SQLiteReferenceRepository:
    def __init__(self, database_path: str | Path):
        self._connection = sqlite3.connect(str(database_path))
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(_REFERENCE_SCHEMA)

    def close(self) -> None:
        self._connection.close()

    def save_purchase_order(self, purchase_order: PurchaseOrder) -> None:
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO purchase_orders (
                    purchase_order_id, purchase_order_number, supplier_id,
                    supplier_name, currency, order_date
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(purchase_order.purchase_order_id),
                    purchase_order.purchase_order_number,
                    purchase_order.supplier_id,
                    purchase_order.supplier_name,
                    purchase_order.currency,
                    purchase_order.order_date.isoformat(),
                ),
            )
            self._connection.executemany(
                """
                INSERT INTO purchase_order_lines (
                    purchase_order_id, line_number, description, quantity,
                    unit_price, line_total
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        str(purchase_order.purchase_order_id),
                        line.line_number,
                        line.description,
                        str(line.quantity),
                        str(line.unit_price),
                        str(line.line_total),
                    )
                    for line in purchase_order.lines
                ],
            )

    def save_goods_receipt(self, goods_receipt: GoodsReceipt) -> None:
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO goods_receipts (
                    goods_receipt_id, goods_receipt_number,
                    purchase_order_number, receipt_date
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    str(goods_receipt.goods_receipt_id),
                    goods_receipt.goods_receipt_number,
                    goods_receipt.purchase_order_number,
                    goods_receipt.receipt_date.isoformat(),
                ),
            )
            self._connection.executemany(
                """
                INSERT INTO goods_receipt_lines (
                    goods_receipt_id, purchase_order_line_number, received_quantity
                ) VALUES (?, ?, ?)
                """,
                [
                    (
                        str(goods_receipt.goods_receipt_id),
                        line.purchase_order_line_number,
                        str(line.received_quantity),
                    )
                    for line in goods_receipt.lines
                ],
            )

    def get_purchase_order_by_number(
        self, purchase_order_number: str
    ) -> PurchaseOrder | None:
        row = self._connection.execute(
            "SELECT * FROM purchase_orders WHERE purchase_order_number = ?",
            (purchase_order_number,),
        ).fetchone()
        if row is None:
            return None

        line_rows = self._connection.execute(
            """
            SELECT line_number, description, quantity, unit_price, line_total
            FROM purchase_order_lines
            WHERE purchase_order_id = ?
            ORDER BY line_number
            """,
            (row["purchase_order_id"],),
        ).fetchall()
        return PurchaseOrder(
            purchase_order_id=UUID(row["purchase_order_id"]),
            purchase_order_number=row["purchase_order_number"],
            supplier_id=row["supplier_id"],
            supplier_name=row["supplier_name"],
            currency=row["currency"],
            order_date=date.fromisoformat(row["order_date"]),
            lines=[
                PurchaseOrderLine(
                    line_number=line["line_number"],
                    description=line["description"],
                    quantity=Decimal(line["quantity"]),
                    unit_price=Decimal(line["unit_price"]),
                    line_total=Decimal(line["line_total"]),
                )
                for line in line_rows
            ],
        )

    def get_goods_receipts_by_purchase_order_number(
        self, purchase_order_number: str
    ) -> list[GoodsReceipt]:
        receipt_rows = self._connection.execute(
            """
            SELECT *
            FROM goods_receipts
            WHERE purchase_order_number = ?
            ORDER BY receipt_date, goods_receipt_number
            """,
            (purchase_order_number,),
        ).fetchall()
        goods_receipts = []
        for row in receipt_rows:
            line_rows = self._connection.execute(
                """
                SELECT purchase_order_line_number, received_quantity
                FROM goods_receipt_lines
                WHERE goods_receipt_id = ?
                ORDER BY purchase_order_line_number
                """,
                (row["goods_receipt_id"],),
            ).fetchall()
            goods_receipts.append(
                GoodsReceipt(
                    goods_receipt_id=UUID(row["goods_receipt_id"]),
                    goods_receipt_number=row["goods_receipt_number"],
                    purchase_order_number=row["purchase_order_number"],
                    receipt_date=date.fromisoformat(row["receipt_date"]),
                    lines=[
                        GoodsReceiptLine(
                            purchase_order_line_number=line[
                                "purchase_order_line_number"
                            ],
                            received_quantity=Decimal(line["received_quantity"]),
                        )
                        for line in line_rows
                    ],
                )
            )
        return goods_receipts
