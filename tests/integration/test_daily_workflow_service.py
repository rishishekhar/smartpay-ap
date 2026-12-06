from pathlib import Path

from packages.smartpay_core.application.services.daily_workflow_service import (
    SYNTHETIC_DATA,
    process_daily_inbox,
)
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.workflow.agents.workflow_agents import (
    create_mock_workflow_agents,
)


def test_daily_workflow_persists_results_and_routes_duplicate_sources_to_review(
    tmp_path,
):
    database_path = tmp_path / "daily.sqlite3"
    email_path = SYNTHETIC_DATA / "emails" / "invoice-INV-1001.eml"
    pdf_path = SYNTHETIC_DATA / "invoices" / "invoice-INV-1001.pdf"
    progress = []

    result = process_daily_inbox(
        SYNTHETIC_DATA,
        database_path,
        agents=create_mock_workflow_agents(),
        source_paths=[pdf_path, email_path],
        progress_callback=lambda *event: progress.append(event),
    )

    assert result.processed == 2
    assert result.needs_review == 1
    assert [event[3] for event in progress] == [
        "processing",
        "completed",
        "processing",
        "needs_review",
    ]
    repository = SQLiteInvoiceRepository(database_path)
    try:
        runs = repository.get_workflow_runs()
    finally:
        repository.close()
    assert runs[str(email_path.resolve())]["status"] == "completed"
    duplicate_run = runs[str(pdf_path.resolve())]
    assert duplicate_run["status"] == "needs_review"
    assert Path(duplicate_run["state"]["duplicate_of"]) == email_path.resolve()

    repeated = process_daily_inbox(
        SYNTHETIC_DATA,
        database_path,
        agents=create_mock_workflow_agents(),
        source_paths=[pdf_path, email_path],
    )
    assert repeated.processed == 0
    assert repeated.skipped == 2
