"""Source-document identity, type, and ingestion lifecycle models."""

from enum import Enum
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, Field


class SourceDocumentType(str, Enum):
    PDF = "pdf"
    EMAIL = "email"
    OTHER = "other"


class SourceDocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSED = "processed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class SourceDocument(BaseModel):
    document_id: UUID
    source_type: SourceDocumentType
    file_path: Path
    status: SourceDocumentStatus = SourceDocumentStatus.PENDING
    failure_reason: str | None = Field(default=None, max_length=1000)
