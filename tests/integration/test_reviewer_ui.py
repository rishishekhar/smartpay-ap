from pathlib import Path

from streamlit.testing.v1 import AppTest

from packages.smartpay_core.application.services.daily_workflow_service import (
    SYNTHETIC_DATA,
    process_daily_inbox,
)
from packages.smartpay_core.application.services.invoice_processing_service import (
    process_invoice_source,
)
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.workflow.agents.workflow_agents import (
    create_mock_workflow_agents,
)


def test_reviewer_ui_handles_source_ingested_before_workflow_state_exists(
    tmp_path,
    monkeypatch,
):
    project_root = Path(__file__).resolve().parents[2]
    app_path = project_root / "apps" / "reviewer-ui" / "app.py"
    database_path = tmp_path / "previous-session.sqlite3"
    source_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    repository = SQLiteInvoiceRepository(database_path)
    try:
        process_invoice_source(source_path, repository)
    finally:
        repository.close()
    monkeypatch.setenv("SMARTPAY_DATABASE_PATH", str(database_path))
    monkeypatch.setenv("SMARTPAY_LLM_MODE", "mock")

    app = AppTest.from_file(str(app_path), default_timeout=30).run()

    assert not app.exception
    assert not app.error
    queued_button = app.button(key=f"review-{source_path.resolve()}")
    assert queued_button.label == "Queued"
    assert queued_button.disabled


def test_reviewer_ui_processes_and_approves_a_sample_invoice(tmp_path, monkeypatch):
    project_root = Path(__file__).resolve().parents[2]
    app_path = project_root / "apps" / "reviewer-ui" / "app.py"
    monkeypatch.setenv(
        "SMARTPAY_DATABASE_PATH",
        str(tmp_path / "reviewer.sqlite3"),
    )
    monkeypatch.setenv("SMARTPAY_LLM_MODE", "mock")
    invoice_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1001.pdf"
    )
    first_run = process_daily_inbox(
        SYNTHETIC_DATA,
        tmp_path / "reviewer.sqlite3",
        agents=create_mock_workflow_agents(),
        source_paths=[invoice_path],
    )
    repeated_run = process_daily_inbox(
        SYNTHETIC_DATA,
        tmp_path / "reviewer.sqlite3",
        agents=create_mock_workflow_agents(),
        source_paths=[invoice_path],
    )
    assert first_run.processed == 1
    assert repeated_run.skipped == 1

    app = AppTest.from_file(str(app_path), default_timeout=30).run()
    assert not app.exception
    assert not any(button.label == "Review" for button in app.button)
    assert any(button.label == "Completed" for button in app.button)
    assert any("Page **1** of **11**" in item.value for item in app.markdown)
    queue_text = "\n".join(item.value for item in app.markdown)
    assert "Acme Industrial Supplies" in queue_text
    assert "PO-450021" in queue_text
    assert "USD 312.50" in queue_text

    app.button(key=f"review-{invoice_path.resolve()}").click().run()
    assert not app.exception
    assert any("Reconciliation: matched" in metric.value for metric in app.markdown)
    assert any("Completed:" in item.value for item in app.success)
    assert any("Simulated payment" in item.value for item in app.markdown)
    assert any("Simulated sent payment email" in item.value for item in app.markdown)


def test_reviewer_ui_requires_comment_before_holding_a_mismatch(tmp_path, monkeypatch):
    project_root = Path(__file__).resolve().parents[2]
    app_path = project_root / "apps" / "reviewer-ui" / "app.py"
    monkeypatch.setenv(
        "SMARTPAY_DATABASE_PATH",
        str(tmp_path / "reviewer-mismatch.sqlite3"),
    )
    monkeypatch.setenv("SMARTPAY_LLM_MODE", "mock")

    mismatch_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1055.pdf"
    )
    processing_result = process_daily_inbox(
        SYNTHETIC_DATA,
        tmp_path / "reviewer-mismatch.sqlite3",
        agents=create_mock_workflow_agents(),
        source_paths=[mismatch_path],
    )
    assert processing_result.needs_review == 1

    app = AppTest.from_file(str(app_path), default_timeout=30).run()
    assert not app.exception
    app.radio[0].set_value("Under review").run()
    assert any("Page **1** of **1**" in item.value for item in app.markdown)
    assert sum(button.label == "Review" for button in app.button) == 1

    app.button(key=f"review-{mismatch_path.resolve()}").click().run()
    assert not app.exception
    assert any("Reconciliation: needs_review" in item.value for item in app.markdown)
    assert any(
        button.label == "Approve draft & send (simulated)" for button in app.button
    )

    next(button for button in app.button if button.label == "Hold").click().run()
    assert any("Enter a review comment" in item.value for item in app.error)

    next(
        item
        for item in app.text_area
        if item.label == "Review comment (required for Hold or Reject)"
    ).set_value("Waiting for supplier clarification.").run()
    next(button for button in app.button if button.label == "Hold").click().run()
    assert not app.exception
    assert any("Review outcome: hold" in item.value for item in app.info)


def test_approved_dispute_stays_unprocessed_and_under_review(tmp_path, monkeypatch):
    project_root = Path(__file__).resolve().parents[2]
    app_path = project_root / "apps" / "reviewer-ui" / "app.py"
    database_path = tmp_path / "reviewer-dispute.sqlite3"
    monkeypatch.setenv("SMARTPAY_DATABASE_PATH", str(database_path))
    monkeypatch.setenv("SMARTPAY_LLM_MODE", "mock")
    mismatch_path = (
        project_root / "data" / "synthetic" / "invoices" / "invoice-INV-1055.pdf"
    )
    process_daily_inbox(
        SYNTHETIC_DATA,
        database_path,
        agents=create_mock_workflow_agents(),
        source_paths=[mismatch_path],
    )

    app = AppTest.from_file(str(app_path), default_timeout=30).run()
    app.radio[0].set_value("Under review").run()
    app.button(key=f"review-{mismatch_path.resolve()}").click().run()
    next(
        button
        for button in app.button
        if button.label == "Approve draft & send (simulated)"
    ).click().run()

    assert not app.exception
    assert any("Not processed for payment" in item.value for item in app.warning)
    assert any("Simulated sent dispute email" in item.value for item in app.markdown)
    assert any(button.label == "Details" for button in app.button)
    assert not any("Simulated payment" in item.value for item in app.markdown)
