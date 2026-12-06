import json
from pathlib import Path

import pytest
from langgraph.types import Command

from packages.smartpay_core.domain.entities.goods_receipt import GoodsReceipt
from packages.smartpay_core.domain.entities.purchase_order import PurchaseOrder
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.infrastructure.database.reference_repository import (
    SQLiteReferenceRepository,
)
from packages.smartpay_core.workflow.agents.workflow_agents import (
    create_mock_workflow_agents,
)
from packages.smartpay_core.workflow.graphs.invoice_workflow import (
    build_invoice_workflow,
)


@pytest.fixture
def workflow_repositories(tmp_path):
    project_root = Path(__file__).resolve().parents[2]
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
    database_path = tmp_path / "workflow.sqlite3"
    invoice_repository = SQLiteInvoiceRepository(database_path)
    reference_repository = SQLiteReferenceRepository(database_path)
    reference_repository.save_purchase_order(purchase_order)
    reference_repository.save_goods_receipt(goods_receipt)
    try:
        yield project_root, invoice_repository, reference_repository
    finally:
        reference_repository.close()
        invoice_repository.close()


def _seed_supplier_mismatch(project_root, reference_repository, invoice_number):
    reference_path = (
        project_root
        / "data"
        / "synthetic"
        / "references"
        / f"clean-match-{invoice_number}.json"
    )
    reference_data = json.loads(reference_path.read_text(encoding="utf-8"))
    purchase_order = PurchaseOrder.model_validate(reference_data["purchase_order"])
    goods_receipt = GoodsReceipt.model_validate(reference_data["goods_receipt"])
    reference_repository.save_purchase_order(
        purchase_order.model_copy(update={"supplier_id": "SUP-OTHER"})
    )
    reference_repository.save_goods_receipt(goods_receipt)
    return (
        project_root
        / "data"
        / "synthetic"
        / "invoices"
        / f"invoice-{invoice_number}.pdf"
    )


def _build_mock_workflow(invoice_repository, reference_repository):
    return build_invoice_workflow(
        invoice_repository,
        reference_repository,
        agents=create_mock_workflow_agents(),
    )


def test_workflow_auto_completes_matched_invoice_with_simulated_payment_and_email(
    workflow_repositories,
):
    project_root, invoice_repository, reference_repository = workflow_repositories
    workflow = _build_mock_workflow(invoice_repository, reference_repository)
    invoice_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    config = {"configurable": {"thread_id": "matched-invoice-approval"}}

    completed = workflow.invoke({"source_path": str(invoice_path)}, config=config)

    assert "__interrupt__" not in completed
    assert completed["plan"]["steps"] == [
        "match_invoice",
        "draft_dispute_if_review",
        "complete_matched_invoice",
        "human_review_if_needed",
    ]
    assert completed["reconciliation_result"]["status"] == "matched"
    assert completed["messages"][-2].tool_calls[0]["name"] == "reconcile_current_invoice"
    assert completed["messages"][-1].name == "reconcile_current_invoice"
    assert completed["workflow_status"] == "done"
    assert completed["payment_details"]["status"].startswith("Completed (simulated")
    assert completed["payment_details"]["transaction_number"].startswith("DEMO-TXN-")
    assert completed["payment_details"]["bank"] == "Acme Demo Bank"
    assert completed["payment_email"]["status"].startswith("Sent (simulated")
    assert "no email was delivered" in completed["payment_email"]["body"].lower()
    assert "no funds were transferred" in completed["payment_email"]["body"].lower()
    assert completed["payment_email_draft"]["mode"] == "mock"
    assert "email_draft" not in completed


def test_workflow_generates_a_mock_dispute_draft_before_human_review(
    workflow_repositories,
):
    project_root, invoice_repository, reference_repository = workflow_repositories
    invoice_path = _seed_supplier_mismatch(
        project_root, reference_repository, "INV-1002"
    )
    workflow = _build_mock_workflow(invoice_repository, reference_repository)
    config = {"configurable": {"thread_id": "mismatch-dispute-draft"}}

    pending = workflow.invoke({"source_path": str(invoice_path)}, config=config)

    assert "__interrupt__" in pending
    review = pending["__interrupt__"][0].value
    assert review["reconciliation_result"]["status"] == "needs_review"
    assert review["email_draft"]["mode"] == "mock"
    assert review["allowed_actions"] == ["approve_draft", "hold", "reject"]

    completed = workflow.invoke(
        Command(resume={"action": "approve_draft"}),
        config=config,
    )

    draft = pending["email_draft"]
    assert completed["workflow_status"] == "dispute_sent"
    assert draft["subject"] == "Invoice INV-1002: clarification requested"
    assert "Invoice supplier does not match the purchase order supplier." in (
        draft["body"]
    )
    assert completed["dispute_email_delivery"]["status"].startswith(
        "Sent (simulated"
    )
    assert "no email was delivered" in completed["dispute_email_delivery"]["body"]
    assert "payment_details" not in completed


def test_workflow_does_not_allow_approval_when_reconciliation_needs_review(
    workflow_repositories,
):
    project_root, invoice_repository, reference_repository = workflow_repositories
    invoice_path = _seed_supplier_mismatch(
        project_root, reference_repository, "INV-1003"
    )
    workflow = _build_mock_workflow(invoice_repository, reference_repository)
    config = {"configurable": {"thread_id": "mismatch-no-approval"}}
    workflow.invoke({"source_path": str(invoice_path)}, config=config)

    with pytest.raises(ValueError, match="not allowed for this invoice"):
        workflow.invoke(
            Command(resume={"action": "approve"}),
            config=config,
        )


def test_workflow_does_not_request_approval_for_a_matched_invoice(
    workflow_repositories,
):
    project_root, invoice_repository, reference_repository = workflow_repositories
    workflow = _build_mock_workflow(invoice_repository, reference_repository)
    invoice_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    config = {"configurable": {"thread_id": "matched-invoice-no-dispute"}}
    completed = workflow.invoke({"source_path": str(invoice_path)}, config=config)

    assert "__interrupt__" not in completed
    assert completed["workflow_status"] == "done"


@pytest.mark.parametrize("action", ["hold", "reject"])
def test_workflow_limits_unsupported_sources_to_hold_or_reject(
    workflow_repositories,
    tmp_path,
    action,
):
    _, invoice_repository, reference_repository = workflow_repositories
    unsupported_source = tmp_path / "unsupported.txt"
    unsupported_source.write_text("not an invoice format", encoding="utf-8")
    workflow = _build_mock_workflow(invoice_repository, reference_repository)
    config = {"configurable": {"thread_id": f"unsupported-{action}"}}

    pending = workflow.invoke(
        {"source_path": str(unsupported_source)},
        config=config,
    )

    review = pending["__interrupt__"][0].value
    assert review["source_document"]["status"] == "needs_review"
    assert review["invoice"] is None
    assert review["allowed_actions"] == ["hold", "reject"]

    completed = workflow.invoke(
        Command(resume={"action": action, "note": "Reviewed unsupported source."}),
        config=config,
    )

    assert completed["workflow_status"] == action
    assert "email_draft" not in completed


@pytest.mark.parametrize("action", ["hold", "reject"])
def test_workflow_requires_a_comment_for_hold_or_reject(
    workflow_repositories,
    action,
):
    project_root, invoice_repository, reference_repository = workflow_repositories
    invoice_path = _seed_supplier_mismatch(
        project_root, reference_repository, f"INV-10{10 if action == 'hold' else 11}"
    )
    workflow = _build_mock_workflow(invoice_repository, reference_repository)
    config = {"configurable": {"thread_id": f"missing-comment-{action}"}}
    workflow.invoke({"source_path": str(invoice_path)}, config=config)

    with pytest.raises(ValueError, match="review comment is required"):
        workflow.invoke(
            Command(resume={"action": action, "note": "   "}),
            config=config,
        )
