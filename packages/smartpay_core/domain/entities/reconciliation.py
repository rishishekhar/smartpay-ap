"""Statuses, checks, and results produced by invoice reconciliation."""

from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class ReconciliationStatus(str, Enum):
    MATCHED = "matched"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class ReconciliationCheckStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    NOT_CHECKED = "not_checked"


class ReconciliationCheck(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    status: ReconciliationCheckStatus
    details: str = Field(min_length=1, max_length=1000)


class ReconciliationResult(BaseModel):
    reconciliation_id: UUID
    invoice_id: UUID
    purchase_order_id: UUID | None = None
    goods_receipt_ids: list[UUID] = Field(default_factory=list)
    status: ReconciliationStatus
    checks: list[ReconciliationCheck] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
