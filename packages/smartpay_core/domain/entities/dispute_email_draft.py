"""Validated data model for a vendor dispute-email draft."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class DisputeEmailDraft(BaseModel):
    invoice_id: UUID
    recipient_name: str = Field(min_length=1, max_length=300)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    mode: Literal["mock", "llm"] = "mock"
