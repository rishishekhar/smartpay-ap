"""Validated models for purchase orders and their line items."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class PurchaseOrderLine(BaseModel):
    line_number: int = Field(ge=1)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(gt=0)
    line_total: Decimal = Field(gt=0)


class PurchaseOrder(BaseModel):
    purchase_order_id: UUID
    purchase_order_number: str = Field(min_length=1, max_length=100)
    supplier_id: str = Field(min_length=1, max_length=100)
    supplier_name: str = Field(min_length=1, max_length=300)
    currency: str = Field(min_length=3, max_length=3)
    order_date: date
    lines: list[PurchaseOrderLine] = Field(min_length=1)
