"""SQLite persistence for source invoices and workflow outcomes."""

import json
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from packages.smartpay_core.application.services.invoice_ingestion_service import (
    InvoiceIngestionResult,
)
from packages.smartpay_core.domain.entities.invoice import Invoice, InvoiceLine
from packages.smartpay_core.domain.entities.source_document import (
    SourceDocument,
    SourceDocumentStatus,
)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS source_documents (
    document_id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL CHECK (source_type IN ('pdf', 'email', 'other')),
    file_path TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'processed', 'needs_review', 'failed')
    ),
    failure_reason TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id TEXT PRIMARY KEY,
    source_document_id TEXT NOT NULL UNIQUE
        REFERENCES source_documents(document_id) ON DELETE CASCADE,
    invoice_number TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    supplier_name TEXT NOT NULL,
    purchase_order_number TEXT,
    currency TEXT NOT NULL,
    issue_date TEXT NOT NULL,
    due_date TEXT,
    total_amount TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS invoice_lines (
    invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL CHECK (line_number > 0),
    description TEXT NOT NULL,
    quantity TEXT NOT NULL,
    unit_price TEXT NOT NULL,
    line_total TEXT NOT NULL,
    PRIMARY KEY (invoice_id, line_number)
);

CREATE TABLE IF NOT EXISTS workflow_runs (
    file_path TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    state_json TEXT,
    error TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class SQLiteInvoiceRepository:
    def __init__(self, database_path: str | Path):
        self._connection = sqlite3.connect(str(database_path))
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(_SCHEMA)

    def close(self) -> None:
        self._connection.close()

    def save_ingestion_result(
        self,
        source_document: SourceDocument,
        result: InvoiceIngestionResult,
    ) -> None:
        self._validate_result(result)
        persisted_document = SourceDocument(
            document_id=source_document.document_id,
            source_type=source_document.source_type,
            file_path=source_document.file_path,
            status=result.status,
            failure_reason=result.failure_reason,
        )

        with self._connection:
            self._connection.execute(
                """
                INSERT INTO source_documents (
                    document_id, source_type, file_path, status, failure_reason
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(persisted_document.document_id),
                    persisted_document.source_type.value,
                    str(persisted_document.file_path),
                    persisted_document.status.value,
                    persisted_document.failure_reason,
                ),
            )

            if result.invoice is not None:
                self._insert_invoice(persisted_document.document_id, result.invoice)

    def get_source_document(self, document_id: UUID) -> SourceDocument | None:
        row = self._connection.execute(
            "SELECT * FROM source_documents WHERE document_id = ?",
            (str(document_id),),
        ).fetchone()
        if row is None:
            return None

        return SourceDocument(
            document_id=UUID(row["document_id"]),
            source_type=row["source_type"],
            file_path=Path(row["file_path"]),
            status=SourceDocumentStatus(row["status"]),
            failure_reason=row["failure_reason"],
        )

    def get_source_document_by_path(
        self, file_path: str | Path
    ) -> SourceDocument | None:
        normalized_path = str(Path(file_path).expanduser().resolve())
        row = self._connection.execute(
            """
            SELECT * FROM source_documents
            WHERE file_path = ?
            ORDER BY created_at DESC, document_id DESC
            LIMIT 1
            """,
            (normalized_path,),
        ).fetchone()
        if row is None:
            return None

        return SourceDocument(
            document_id=UUID(row["document_id"]),
            source_type=row["source_type"],
            file_path=Path(row["file_path"]),
            status=SourceDocumentStatus(row["status"]),
            failure_reason=row["failure_reason"],
        )

    def save_workflow_run(
        self,
        file_path: str | Path,
        status: str,
        state: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        normalized_path = str(Path(file_path).expanduser().resolve())
        state_json = json.dumps(state, ensure_ascii=True) if state is not None else None
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO workflow_runs (file_path, status, state_json, error)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(file_path) DO UPDATE SET
                    status = excluded.status,
                    state_json = excluded.state_json,
                    error = excluded.error,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (normalized_path, status, state_json, error),
            )

    def get_workflow_runs(self) -> dict[str, dict[str, Any]]:
        rows = self._connection.execute(
            "SELECT file_path, status, state_json, error FROM workflow_runs"
        ).fetchall()
        return {
            row["file_path"]: {
                "status": row["status"],
                "state": json.loads(row["state_json"]) if row["state_json"] else None,
                "error": row["error"],
            }
            for row in rows
        }

    def get_invoice_for_source_document(
        self, document_id: UUID
    ) -> Invoice | None:
        row = self._connection.execute(
            "SELECT * FROM invoices WHERE source_document_id = ?",
            (str(document_id),),
        ).fetchone()
        if row is None:
            return None

        line_rows = self._connection.execute(
            """
            SELECT line_number, description, quantity, unit_price, line_total
            FROM invoice_lines
            WHERE invoice_id = ?
            ORDER BY line_number
            """,
            (row["invoice_id"],),
        ).fetchall()
        return Invoice(
            invoice_id=UUID(row["invoice_id"]),
            invoice_number=row["invoice_number"],
            supplier_id=row["supplier_id"],
            supplier_name=row["supplier_name"],
            purchase_order_number=row["purchase_order_number"],
            currency=row["currency"],
            issue_date=date.fromisoformat(row["issue_date"]),
            due_date=(
                date.fromisoformat(row["due_date"]) if row["due_date"] else None
            ),
            total_amount=Decimal(row["total_amount"]),
            lines=[
                InvoiceLine(
                    line_number=line["line_number"],
                    description=line["description"],
                    quantity=Decimal(line["quantity"]),
                    unit_price=Decimal(line["unit_price"]),
                    line_total=Decimal(line["line_total"]),
                )
                for line in line_rows
            ],
        )

    def get_duplicate_invoice_source(
        self,
        invoice_number: str,
        supplier_id: str,
        excluding_path: str | Path,
    ) -> str | None:
        normalized_path = str(Path(excluding_path).expanduser().resolve())
        row = self._connection.execute(
            """
            SELECT source_documents.file_path
            FROM invoices
            JOIN source_documents
                ON source_documents.document_id = invoices.source_document_id
            WHERE invoices.invoice_number = ?
                AND invoices.supplier_id = ?
                AND source_documents.file_path != ?
            ORDER BY source_documents.created_at, source_documents.document_id
            LIMIT 1
            """,
            (invoice_number, supplier_id, normalized_path),
        ).fetchone()
        return row["file_path"] if row is not None else None

    def _insert_invoice(self, document_id: UUID, invoice: Invoice) -> None:
        self._connection.execute(
            """
            INSERT INTO invoices (
                invoice_id, source_document_id, invoice_number, supplier_id,
                supplier_name, purchase_order_number, currency, issue_date,
                due_date, total_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(invoice.invoice_id),
                str(document_id),
                invoice.invoice_number,
                invoice.supplier_id,
                invoice.supplier_name,
                invoice.purchase_order_number,
                invoice.currency,
                invoice.issue_date.isoformat(),
                invoice.due_date.isoformat() if invoice.due_date else None,
                str(invoice.total_amount),
            ),
        )
        self._connection.executemany(
            """
            INSERT INTO invoice_lines (
                invoice_id, line_number, description, quantity, unit_price, line_total
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    str(invoice.invoice_id),
                    line.line_number,
                    line.description,
                    str(line.quantity),
                    str(line.unit_price),
                    str(line.line_total),
                )
                for line in invoice.lines
            ],
        )

    @staticmethod
    def _validate_result(result: InvoiceIngestionResult) -> None:
        if result.status is SourceDocumentStatus.PENDING:
            raise ValueError("Pending ingestion results cannot be persisted.")

        if result.status is SourceDocumentStatus.PROCESSED:
            if result.invoice is None or result.failure_reason is not None:
                raise ValueError(
                    "Processed ingestion results must contain an invoice and no failure reason."
                )
            return

        if result.invoice is not None:
            raise ValueError("Non-processed ingestion results cannot contain an invoice.")
        if result.status in {
            SourceDocumentStatus.NEEDS_REVIEW,
            SourceDocumentStatus.FAILED,
        } and not result.failure_reason:
            raise ValueError(
                "Review or failed ingestion results must include a failure reason."
            )
