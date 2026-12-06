"""Run idempotent daily invoice workflows and persist their outcomes."""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from packages.smartpay_core.application.services.invoice_processing_service import (
    process_invoice_source,
)
from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.infrastructure.database.reference_repository import (
    SQLiteReferenceRepository,
)
from packages.smartpay_core.reconciliation.evaluation.evaluator import (
    apply_reference_overrides,
)
from packages.smartpay_core.workflow.agents.workflow_agents import (
    InvoiceWorkflowAgents,
    create_mock_workflow_agents,
    create_ollama_workflow_agents,
)
from packages.smartpay_core.workflow.graphs.invoice_workflow import (
    build_invoice_workflow,
)


PROJECT_ROOT = Path(__file__).resolve().parents[4]
SYNTHETIC_DATA = PROJECT_ROOT / "data" / "synthetic"
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "reviewer.sqlite3"


@dataclass(frozen=True)
class DailyWorkflowResult:
    processed: int
    skipped: int
    needs_review: int


class EvaluationOverrideReferenceRepository:
    def __init__(
        self,
        repository: SQLiteReferenceRepository,
        source_path: Path,
    ):
        self._repository = repository
        try:
            relative_source = source_path.resolve().relative_to(
                PROJECT_ROOT
            ).as_posix()
        except ValueError:
            self._case = None
            return
        evaluation_path = SYNTHETIC_DATA / "evaluation" / "reconciliation_cases.json"
        cases = json.loads(evaluation_path.read_text(encoding="utf-8"))["cases"]
        self._case = next(
            (case for case in cases if case["invoice_file"] == relative_source),
            None,
        )

    def get_purchase_order_by_number(
        self, purchase_order_number: str
    ) -> PurchaseOrder | None:
        purchase_order = self._repository.get_purchase_order_by_number(
            purchase_order_number
        )
        if purchase_order is None or self._case is None:
            return purchase_order
        return apply_reference_overrides(
            purchase_order,
            self._case["purchase_order"],
            "line_number",
        )

    def get_goods_receipts_by_purchase_order_number(
        self, purchase_order_number: str
    ) -> list[GoodsReceipt]:
        goods_receipts = self._repository.get_goods_receipts_by_purchase_order_number(
            purchase_order_number
        )
        if self._case is None:
            return goods_receipts
        if not self._case["goods_receipt"]["present"] or not goods_receipts:
            return []
        updated_receipt = apply_reference_overrides(
            goods_receipts[0],
            self._case["goods_receipt"],
            "purchase_order_line_number",
        )
        return (
            [updated_receipt, *goods_receipts[1:]]
            if updated_receipt is not None
            else goods_receipts[1:]
        )


def seed_reference_data(repository: SQLiteReferenceRepository) -> None:
    references_path = SYNTHETIC_DATA / "references"
    if not references_path.exists():
        return
    for reference_path in sorted(references_path.glob("*.json")):
        reference_data = json.loads(reference_path.read_text(encoding="utf-8"))
        purchase_order = PurchaseOrder.model_validate(
            reference_data["purchase_order"]
        )
        if repository.get_purchase_order_by_number(
            purchase_order.purchase_order_number
        ):
            continue
        goods_receipt = GoodsReceipt.model_validate(reference_data["goods_receipt"])
        repository.save_purchase_order(purchase_order)
        repository.save_goods_receipt(goods_receipt)


def _source_files(inbox_directory: Path) -> list[Path]:
    if not inbox_directory.exists():
        raise FileNotFoundError(f"Inbox directory does not exist: {inbox_directory}")
    if not inbox_directory.is_dir():
        raise NotADirectoryError(f"Inbox path is not a directory: {inbox_directory}")
    return sorted(
        (
            path.resolve()
            for path in inbox_directory.rglob("*")
            if path.is_file() and path.suffix.lower() in {".pdf", ".eml"}
        ),
        key=lambda path: str(path).casefold(),
    )


def _stored_state(state: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in state.items()
        if key not in {"messages", "__interrupt__"}
    }


def process_daily_inbox(
    inbox_directory: str | Path,
    database_path: str | Path,
    agents: InvoiceWorkflowAgents | None = None,
    source_paths: Iterable[str | Path] | None = None,
    progress_callback: Callable[[int, int, Path, str], None] | None = None,
) -> DailyWorkflowResult:
    """Run each new PDF or email through the workflow once and persist its result."""
    inbox_path = Path(inbox_directory).expanduser().resolve()
    files = (
        sorted(
            (Path(path).expanduser().resolve() for path in source_paths),
            key=lambda path: str(path).casefold(),
        )
        if source_paths is not None
        else _source_files(inbox_path)
    )
    db_path = Path(database_path).expanduser().resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    invoice_repository = SQLiteInvoiceRepository(db_path)
    reference_repository = SQLiteReferenceRepository(db_path)
    selected_agents = agents or create_ollama_workflow_agents()
    processed = 0
    skipped = 0
    needs_review = 0
    try:
        seed_reference_data(reference_repository)
        existing_runs = invoice_repository.get_workflow_runs()
        total_files = len(files)
        for index, source_path in enumerate(files, start=1):
            previous_run = existing_runs.get(str(source_path))
            if previous_run and previous_run["status"] != "failed":
                skipped += 1
                if progress_callback is not None:
                    progress_callback(index, total_files, source_path, "skipped")
                continue
            if progress_callback is not None:
                progress_callback(index, total_files, source_path, "processing")
            ingestion = process_invoice_source(source_path, invoice_repository)
            invoice = ingestion.ingestion_result.invoice
            if invoice is not None:
                # Check duplicates before the workflow can create payment actions.
                duplicate_path = invoice_repository.get_duplicate_invoice_source(
                    invoice.invoice_number,
                    invoice.supplier_id,
                    source_path,
                )
                if duplicate_path is not None:
                    invoice_repository.save_workflow_run(
                        source_path,
                        "needs_review",
                        {
                            "source_path": str(source_path),
                            "source_document": ingestion.source_document.model_dump(
                                mode="json"
                            ),
                            "invoice": invoice.model_dump(mode="json"),
                            "workflow_status": "duplicate_review",
                            "duplicate_of": duplicate_path,
                        },
                    )
                    processed += 1
                    needs_review += 1
                    existing_runs[str(source_path)] = {"status": "needs_review"}
                    if progress_callback is not None:
                        progress_callback(
                            index,
                            total_files,
                            source_path,
                            "needs_review",
                        )
                    continue
            workflow = build_invoice_workflow(
                invoice_repository,
                EvaluationOverrideReferenceRepository(
                    reference_repository,
                    source_path,
                ),
                agents=selected_agents,
                checkpointer=InMemorySaver(),
            )
            thread_id = str(uuid4())
            config = {"configurable": {"thread_id": thread_id}}
            result = workflow.invoke({"source_path": str(source_path)}, config=config)
            if "__interrupt__" in result:
                status = "needs_review"
                state = workflow.get_state(config).values
                needs_review += 1
            else:
                state = result
                status = {
                    "done": "completed",
                    "dispute_sent": "dispute_sent",
                    "hold": "on_hold",
                    "reject": "rejected",
                }.get(state.get("workflow_status"), "failed")
            invoice_repository.save_workflow_run(
                source_path,
                status,
                _stored_state(state),
            )
            existing_runs[str(source_path)] = {"status": status}
            processed += 1
            if progress_callback is not None:
                progress_callback(index, total_files, source_path, status)
    finally:
        reference_repository.close()
        invoice_repository.close()
    return DailyWorkflowResult(
        processed=processed,
        skipped=skipped,
        needs_review=needs_review,
    )


def main() -> None:
    inbox_directory = Path(
        os.environ.get("SMARTPAY_INBOX_PATH", str(SYNTHETIC_DATA))
    )
    database_path = Path(
        os.environ.get("SMARTPAY_DATABASE_PATH", str(DEFAULT_DATABASE_PATH))
    )
    mode = os.environ.get("SMARTPAY_LLM_MODE", "ollama").strip().lower()
    if mode == "mock":
        agents = create_mock_workflow_agents()
    elif mode == "ollama":
        agents = create_ollama_workflow_agents()
    else:
        raise ValueError("SMARTPAY_LLM_MODE must be 'ollama' or 'mock'.")
    def report_progress(
        index: int,
        total: int,
        source_path: Path,
        status: str,
    ) -> None:
        if status == "processing":
            message = "processing"
        elif status == "skipped":
            message = "already handled; skipped"
        else:
            message = status.replace("_", " ")
        print(f"[{index}/{total}] {source_path.name}: {message}", flush=True)

    result = process_daily_inbox(
        inbox_directory,
        database_path,
        agents=agents,
        progress_callback=report_progress,
    )
    print(
        "Daily invoice run complete: "
        f"{result.processed} processed, {result.skipped} already handled, "
        f"{result.needs_review} awaiting human review."
    )


if __name__ == "__main__":
    main()
