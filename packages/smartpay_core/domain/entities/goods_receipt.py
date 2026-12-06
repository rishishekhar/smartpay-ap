"""Validated models for goods receipts and their received-quantity lines."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class GoodsReceiptLine(BaseModel):
    purchase_order_line_number: int = Field(ge=1)
    received_quantity: Decimal = Field(ge=0)


class GoodsReceipt(BaseModel):
    goods_receipt_id: UUID
    goods_receipt_number: str = Field(min_length=1, max_length=100)
    purchase_order_number: str = Field(min_length=1, max_length=100)
    receipt_date: date
    lines: list[GoodsReceiptLine] = Field(min_length=1)
