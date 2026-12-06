"""Process invoice files from an inbox through the ingestion service."""

from pathlib import Path

from packages.smartpay_core.application.services.invoice_processing_service import (
    InvoiceIngestionResultRepository,
    InvoiceReferenceRepository,
    InvoiceProcessingResult,
    process_invoice_source,
)


def process_inbox_directory(
    inbox_directory: str | Path,
    repository: InvoiceIngestionResultRepository,
    reference_repository: InvoiceReferenceRepository | None = None,
) -> list[InvoiceProcessingResult]:
    """Process each file in an inbox once per invocation, in filename order."""
    inbox_path = Path(inbox_directory).expanduser().resolve()
    if not inbox_path.exists():
        raise FileNotFoundError(f"Inbox directory does not exist: {inbox_path}")
    if not inbox_path.is_dir():
        raise NotADirectoryError(f"Inbox path is not a directory: {inbox_path}")

    source_files = sorted(
        (path for path in inbox_path.iterdir() if path.is_file()),
        key=lambda path: path.name.casefold(),
    )
    return [
        process_invoice_source(source_path, repository, reference_repository)
        for source_path in source_files
    ]
