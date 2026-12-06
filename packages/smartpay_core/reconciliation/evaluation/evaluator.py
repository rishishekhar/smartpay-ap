"""Evaluate the deterministic matcher against labeled synthetic cases."""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Protocol, Self, TypeVar

from pydantic import BaseModel

from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationStatus,
)
from packages.smartpay_core.ingestion.pdf.invoice_pdf_parser import parse_invoice_pdf
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)


_EVALUATED_STATUSES = (
    ReconciliationStatus.MATCHED,
    ReconciliationStatus.NEEDS_REVIEW,
)


class _RecordWithLines(Protocol):
    lines: Sequence[BaseModel]

    def model_dump(self) -> dict[str, Any]: ...

    @classmethod
    def model_validate(cls, value: Any) -> Self: ...


_RecordT = TypeVar("_RecordT", bound=_RecordWithLines)


@dataclass(frozen=True)
class StatusMetrics:
    precision: float
    recall: float
    support: int


@dataclass(frozen=True)
class ReconciliationEvaluationReport:
    total_cases: int
    accuracy: float
    confusion_matrix: dict[str, dict[str, int]]
    metrics_by_status: dict[str, StatusMetrics]
    caveat: str
    source_invoice_templates: int | None = None
    source_supplier_templates: int | None = None


def apply_reference_overrides(
    base_record: _RecordT,
    configuration: dict[str, Any],
    line_reference_field: str,
) -> _RecordT | None:
    if not configuration["present"]:
        return None

    record_data = base_record.model_dump()
    scalar_overrides = {
        key: value
        for key, value in configuration.items()
        if key not in {"present", "line_updates"}
    }
    record_data.update(scalar_overrides)

    line_updates = {
        update[line_reference_field]: {
            key: value for key, value in update.items() if key != line_reference_field
        }
        for update in configuration.get("line_updates", [])
    }
    if line_updates:
        updated_lines = []
        for line in base_record.lines:
            line_data = line.model_dump()
            line_data.update(line_updates.get(getattr(line, line_reference_field), {}))
            updated_lines.append(type(line).model_validate(line_data))
        record_data["lines"] = updated_lines

    return type(base_record).model_validate(record_data)


def calculate_reconciliation_metrics(
    expected_statuses: Sequence[ReconciliationStatus],
    predicted_statuses: Sequence[ReconciliationStatus],
) -> ReconciliationEvaluationReport:
    if len(expected_statuses) != len(predicted_statuses):
        raise ValueError("Expected and predicted status counts must be equal.")
    if not expected_statuses:
        raise ValueError("At least one labeled evaluation case is required.")
    if any(
        status not in _EVALUATED_STATUSES
        for status in (*expected_statuses, *predicted_statuses)
    ):
        raise ValueError("Evaluation supports matched and needs_review statuses only.")

    labels = [status.value for status in _EVALUATED_STATUSES]
    confusion_matrix = {
        expected: {predicted: 0 for predicted in labels} for expected in labels
    }
    correct = 0
    for expected, predicted in zip(expected_statuses, predicted_statuses, strict=True):
        confusion_matrix[expected.value][predicted.value] += 1
        if expected is predicted:
            correct += 1

    metrics_by_status = {}
    for label in labels:
        true_positive = confusion_matrix[label][label]
        support = sum(confusion_matrix[label].values())
        predicted_positive = sum(
            confusion_matrix[expected][label] for expected in labels
        )
        metrics_by_status[label] = StatusMetrics(
            precision=(
                true_positive / predicted_positive if predicted_positive else 0.0
            ),
            recall=true_positive / support if support else 0.0,
            support=support,
        )

    return ReconciliationEvaluationReport(
        total_cases=len(expected_statuses),
        accuracy=correct / len(expected_statuses),
        confusion_matrix=confusion_matrix,
        metrics_by_status=metrics_by_status,
        caveat=(
            "Synthetic evaluation cases only; these metrics are not evidence "
            "of production accuracy."
        ),
    )


def evaluate_reconciliation_cases(
    project_root: str | Path,
) -> ReconciliationEvaluationReport:
    root = Path(project_root).expanduser().resolve()
    dataset_path = (
        root / "data" / "synthetic" / "evaluation" / "reconciliation_cases.json"
    )
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    cases = dataset["cases"]
    if not cases:
        raise ValueError(f"Evaluation dataset contains no cases: {dataset_path}")

    expected_statuses = []
    predicted_statuses = []
    supplier_ids = set()
    for case in cases:
        reference = json.loads(
            (root / case["reference_file"]).read_text(encoding="utf-8")
        )
        supplier_ids.add(reference["purchase_order"]["supplier_id"])
        base_purchase_order = PurchaseOrder.model_validate(
            reference["purchase_order"]
        )
        base_goods_receipt = GoodsReceipt.model_validate(reference["goods_receipt"])
        invoice = parse_invoice_pdf(root / case["invoice_file"])
        purchase_order = apply_reference_overrides(
            base_purchase_order,
            case["purchase_order"],
            "line_number",
        )
        # Overlay controlled case faults on otherwise clean reference templates.
        goods_receipt = apply_reference_overrides(
            base_goods_receipt,
            case["goods_receipt"],
            "purchase_order_line_number",
        )
        result = reconcile_invoice(invoice, purchase_order, goods_receipt)
        expected_statuses.append(ReconciliationStatus(case["expected_status"]))
        predicted_statuses.append(result.status)

    report = calculate_reconciliation_metrics(expected_statuses, predicted_statuses)
    source_invoice_templates = len({case["invoice_file"] for case in cases})
    return replace(
        report,
        source_invoice_templates=source_invoice_templates,
        source_supplier_templates=len(supplier_ids),
        caveat=(
            f"{len(cases)} synthetic cases use {source_invoice_templates} invoice "
            f"PDFs and {len(supplier_ids)} supplier templates; not evidence of "
            "production accuracy."
        ),
    )


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[4]
    report = evaluate_reconciliation_cases(project_root)
    print(json.dumps(asdict(report), indent=2))
