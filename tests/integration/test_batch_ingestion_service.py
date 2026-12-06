import json
from collections import Counter
from pathlib import Path
from shutil import copy2
from uuid import uuid4

import pytest

from packages.smartpay_core.application.services.batch_ingestion_service import (
    process_inbox_directory,
)
from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.domain.entities.reconciliation import ReconciliationStatus
from packages.smartpay_core.domain.entities.source_document import SourceDocumentStatus
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.infrastructure.database.reference_repository import (
    SQLiteReferenceRepository,
)


def test_batch_processes_and_persists_supported_and_review_files(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    synthetic_root = project_root / "data" / "synthetic"
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    invoice_paths = [
        synthetic_root / "invoices" / f"invoice-INV-{invoice_number}.pdf"
        for invoice_number in range(1001, 1011)
    ]
    for source_path in invoice_paths + list((synthetic_root / "emails").glob("*.eml")):
        copy2(source_path, inbox / source_path.name)
    (inbox / "corrupt.pdf").write_bytes(b"not a PDF")
    (inbox / "notes.txt").write_text(
        "Synthetic unsupported source.",
        encoding="utf-8",
    )

    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        results = process_inbox_directory(inbox, repository)
        status_counts = Counter(
            result.ingestion_result.status for result in results
        )

        assert len(results) == 14
        assert status_counts == {
            SourceDocumentStatus.PROCESSED: 11,
            SourceDocumentStatus.NEEDS_REVIEW: 3,
        }
        for result in results:
            document_id = result.source_document.document_id
            assert (
                repository.get_source_document(document_id) == result.source_document
            )
            saved_invoice = repository.get_invoice_for_source_document(document_id)
            if result.ingestion_result.status is SourceDocumentStatus.PROCESSED:
                assert saved_invoice == result.ingestion_result.invoice
            else:
                assert saved_invoice is None
    finally:
        repository.close()


def test_batch_reconciles_ingested_invoices_against_erp_references(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    invoice_directory = project_root / "data" / "synthetic" / "invoices"
    copy2(invoice_directory / "invoice-INV-1001.pdf", inbox)
    copy2(invoice_directory / "invoice-INV-1002.pdf", inbox)

    reference_path = (
        project_root
        / "data"
        / "synthetic"
        / "references"
        / "clean-match-INV-1001.json"
    )
    reference_data = json.loads(reference_path.read_text(encoding="utf-8"))
    purchase_order = PurchaseOrder.model_validate(reference_data["purchase_order"])
    goods_receipt = GoodsReceipt.model_validate(reference_data["goods_receipt"])
    split_lines = [
        line.model_copy(update={"received_quantity": line.received_quantity / 2})
        for line in goods_receipt.lines
    ]
    first_receipt = goods_receipt.model_copy(
        update={
            "goods_receipt_id": uuid4(),
            "goods_receipt_number": "GRN-450021-01A",
            "lines": split_lines,
        }
    )
    second_receipt = goods_receipt.model_copy(
        update={
            "goods_receipt_id": uuid4(),
            "goods_receipt_number": "GRN-450021-01B",
            "lines": split_lines,
        }
    )

    database_path = tmp_path / "smartpay.sqlite3"
    invoice_repository = SQLiteInvoiceRepository(database_path)
    reference_repository = SQLiteReferenceRepository(database_path)
    try:
        reference_repository.save_purchase_order(purchase_order)
        reference_repository.save_goods_receipt(first_receipt)
        reference_repository.save_goods_receipt(second_receipt)
        results = process_inbox_directory(
            inbox,
            invoice_repository,
            reference_repository,
        )
    finally:
        reference_repository.close()
        invoice_repository.close()

    results_by_invoice_number = {
        result.ingestion_result.invoice.invoice_number: result
        for result in results
        if result.ingestion_result.invoice is not None
    }
    matched_result = results_by_invoice_number["INV-1001"]
    missing_reference_result = results_by_invoice_number["INV-1002"]

    assert matched_result.reconciliation_result is not None
    assert matched_result.reconciliation_result.status is ReconciliationStatus.MATCHED
    assert matched_result.reconciliation_result.goods_receipt_ids == [
        first_receipt.goods_receipt_id,
        second_receipt.goods_receipt_id,
    ]
    assert missing_reference_result.reconciliation_result is not None
    assert (
        missing_reference_result.reconciliation_result.status
        is ReconciliationStatus.NEEDS_REVIEW
    )


def test_batch_returns_empty_list_for_empty_inbox(tmp_path):
    inbox = tmp_path / "empty-inbox"
    inbox.mkdir()
    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        assert process_inbox_directory(inbox, repository) == []
    finally:
        repository.close()


@pytest.mark.parametrize(
    ("path_kind", "expected_error"),
    [
        ("missing", FileNotFoundError),
        ("file", NotADirectoryError),
    ],
)
def test_batch_rejects_invalid_inbox_path(tmp_path, path_kind, expected_error):
    if path_kind == "missing":
        inbox = tmp_path / "does-not-exist"
    else:
        inbox = tmp_path / "not-a-directory.txt"
        inbox.write_text("not a directory", encoding="utf-8")

    repository = SQLiteInvoiceRepository(tmp_path / "smartpay.sqlite3")
    try:
        with pytest.raises(expected_error):
            process_inbox_directory(inbox, repository)
    finally:
        repository.close()
