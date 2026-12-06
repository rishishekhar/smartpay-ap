"""Coordinate invoice parsing, persistence, and optional reference lookup."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from packages.smartpay_core.application.services.invoice_ingestion_service import (
    InvoiceIngestionResult,
    ingest_invoice_source,
)
from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.domain.entities.reconciliation import ReconciliationResult
from packages.smartpay_core.domain.entities.source_document import (
    SourceDocument,
    SourceDocumentType,
)
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)


class InvoiceIngestionResultRepository(Protocol):
    def save_ingestion_result(
        self,
        source_document: SourceDocument,
        result: InvoiceIngestionResult,
    ) -> None: ...

    def get_source_document_by_path(
        self, file_path: str | Path
    ) -> SourceDocument | None: ...

    def get_invoice_for_source_document(
        self, document_id: UUID
    ) -> Invoice | None: ...


class InvoiceReferenceRepository(Protocol):
    def get_purchase_order_by_number(
        self, purchase_order_number: str
    ) -> PurchaseOrder | None: ...

    def get_goods_receipts_by_purchase_order_number(
        self, purchase_order_number: str
    ) -> list[GoodsReceipt]: ...


@dataclass(frozen=True)
class InvoiceProcessingResult:
    source_document: SourceDocument
    ingestion_result: InvoiceIngestionResult
    reconciliation_result: ReconciliationResult | None = None


def process_invoice_source(
    file_path: str | Path,
    repository: InvoiceIngestionResultRepository,
    reference_repository: InvoiceReferenceRepository | None = None,
) -> InvoiceProcessingResult:
    """Ingest a source and optionally reconcile its invoice against ERP references."""
    source_path = Path(file_path).expanduser().resolve()
    persisted_document = repository.get_source_document_by_path(source_path)
    if persisted_document is not None:
        persisted_invoice = repository.get_invoice_for_source_document(
            persisted_document.document_id
        )
        ingestion_result = InvoiceIngestionResult(
            status=persisted_document.status,
            invoice=persisted_invoice,
            failure_reason=persisted_document.failure_reason,
        )
        source_document = persisted_document
    else:
        ingestion_result = ingest_invoice_source(source_path)
        source_type = {
            ".pdf": SourceDocumentType.PDF,
            ".eml": SourceDocumentType.EMAIL,
        }.get(source_path.suffix.lower(), SourceDocumentType.OTHER)
        source_document = SourceDocument(
            document_id=uuid4(),
            source_type=source_type,
            file_path=source_path,
            status=ingestion_result.status,
            failure_reason=ingestion_result.failure_reason,
        )
        repository.save_ingestion_result(source_document, ingestion_result)
    reconciliation_result = None
    if reference_repository is not None and ingestion_result.invoice is not None:
        invoice = ingestion_result.invoice
        purchase_order_number = invoice.purchase_order_number
        purchase_order = (
            reference_repository.get_purchase_order_by_number(purchase_order_number)
            if purchase_order_number is not None
            else None
        )
        goods_receipts = (
            reference_repository.get_goods_receipts_by_purchase_order_number(
                purchase_order_number
            )
            if purchase_order_number is not None
            else []
        )
        reconciliation_result = reconcile_invoice(
            invoice,
            purchase_order,
            goods_receipts,
        )

    return InvoiceProcessingResult(
        source_document=source_document,
        ingestion_result=ingestion_result,
        reconciliation_result=reconciliation_result,
    )
