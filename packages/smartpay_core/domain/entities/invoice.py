"""Validated models for invoices and invoice line items."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class InvoiceLine(BaseModel):
    line_number: int = Field(ge=1)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(gt=0)
    line_total: Decimal = Field(gt=0)


class Invoice(BaseModel):
    invoice_id: UUID
    invoice_number: str = Field(min_length=1, max_length=100)
    supplier_id: str = Field(min_length=1, max_length=100)
    supplier_name: str = Field(min_length=1, max_length=300)
    purchase_order_number: str | None = Field(default=None, max_length=100)
    currency: str = Field(min_length=3, max_length=3)
    issue_date: date
    due_date: date | None = None
    total_amount: Decimal = Field(gt=0)
    lines: list[InvoiceLine] = Field(min_length=1)
