import json
from pathlib import Path

from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationCheckStatus,
    ReconciliationStatus,
)
from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.ingestion.pdf.invoice_pdf_parser import parse_invoice_pdf
from packages.smartpay_core.reconciliation.evaluation.evaluator import (
    apply_reference_overrides,
    calculate_reconciliation_metrics,
    evaluate_reconciliation_cases,
)
from packages.smartpay_core.reconciliation.evaluation.generate_dataset import (
    build_reconciliation_dataset,
)
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)


def test_labeled_reconciliation_cases_match_expected_results():
    project_root = Path(__file__).resolve().parents[2]
    dataset_path = (
        project_root
        / "data"
        / "synthetic"
        / "evaluation"
        / "reconciliation_cases.json"
    )
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert dataset == build_reconciliation_dataset(project_root)
    exception_types = set()
    clean_case_ids = set()

    for case in dataset["cases"]:
        reference_path = project_root / case["reference_file"]
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        base_purchase_order = PurchaseOrder.model_validate(
            reference["purchase_order"]
        )
        base_goods_receipt = GoodsReceipt.model_validate(
            reference["goods_receipt"]
        )
        invoice = parse_invoice_pdf(project_root / case["invoice_file"])
        purchase_order = apply_reference_overrides(
            base_purchase_order,
            case["purchase_order"],
            "line_number",
        )
        goods_receipt = apply_reference_overrides(
            base_goods_receipt,
            case["goods_receipt"],
            "purchase_order_line_number",
        )
        result = reconcile_invoice(invoice, purchase_order, goods_receipt)
        failed_checks = [
            check.name
            for check in result.checks
            if check.status is ReconciliationCheckStatus.FAILED
        ]
        exception_types.add(case["exception_type"])
        if case["exception_type"] == "none":
            clean_case_ids.add(case["case_id"])

        assert result.status is ReconciliationStatus(case["expected_status"]), case[
            "case_id"
        ]
        assert failed_checks == case["expected_failed_checks"], case["case_id"]

    assert exception_types == {
        "none",
        "price_mismatch",
        "quantity_over_received",
        "missing_po",
        "missing_grn",
        "supplier_mismatch",
        "currency_mismatch",
        "purchase_order_reference_mismatch",
        "goods_receipt_reference_mismatch",
    }
    assert clean_case_ids == {
        f"clean-match-INV-{number}" for number in range(1001, 1051)
    }
    assert len({case["invoice_file"] for case in dataset["cases"]}) == 100


def test_evaluation_report_includes_precision_recall_for_each_status():
    project_root = Path(__file__).resolve().parents[2]

    report = evaluate_reconciliation_cases(project_root)

    assert report.total_cases == 100
    assert report.accuracy == 1.0
    assert report.source_invoice_templates == 100
    assert report.source_supplier_templates >= 25
    assert report.metrics_by_status["matched"].precision == 1.0
    assert report.metrics_by_status["matched"].recall == 1.0
    assert report.metrics_by_status["matched"].support == 50
    assert report.metrics_by_status["needs_review"].precision == 1.0
    assert report.metrics_by_status["needs_review"].recall == 1.0
    assert report.metrics_by_status["needs_review"].support == 50
    assert "100 synthetic cases use 100 invoice PDFs" in report.caveat


def test_evaluation_metrics_count_false_positives_and_false_negatives():
    report = calculate_reconciliation_metrics(
        [
            ReconciliationStatus.MATCHED,
            ReconciliationStatus.MATCHED,
            ReconciliationStatus.NEEDS_REVIEW,
            ReconciliationStatus.NEEDS_REVIEW,
        ],
        [
            ReconciliationStatus.MATCHED,
            ReconciliationStatus.NEEDS_REVIEW,
            ReconciliationStatus.NEEDS_REVIEW,
            ReconciliationStatus.MATCHED,
        ],
    )

    assert report.accuracy == 0.5
    assert report.metrics_by_status["matched"].precision == 0.5
    assert report.metrics_by_status["matched"].recall == 0.5
    assert report.metrics_by_status["needs_review"].precision == 0.5
    assert report.metrics_by_status["needs_review"].recall == 0.5
