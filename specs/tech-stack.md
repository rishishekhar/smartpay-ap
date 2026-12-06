# SmartPay AP Technology Stack

## MVP

- Python 3.11
- Pydantic for extracted and reconciled data models
- `pdfplumber` for text-based PDF extraction
- ReportLab for reproducible synthetic PDF generation
- Python standard-library `email` package for `.eml` parsing
- SQLite through `sqlite3`
- A deterministic rule-based matcher and Python-based evaluation; pandas and scikit-learn are not used by the current prototype
- LangChain Core for message and tool interfaces
- LangGraph for the controlled agent workflow
- pytest for automated tests
- Streamlit for the reviewer interface

## Processing Design

1. Generate or receive a synthetic source document.
2. Register source-document metadata and processing status in SQLite.
3. Parse the PDF or `.eml` attachment.
4. Map extracted fields into Pydantic models.
5. Reject invalid or incomplete records and mark them for review.
6. Ask the planner agent to produce the allowed reconciliation steps.
7. Let the reconciliation agent invoke the deterministic D2 matcher as a tool against the invoice, PO, and all related GRNs.
8. Use the dispute-drafting agent to create an LLM draft for review cases.
9. Pause at a human review step using a LangGraph interrupt before approval of the invoice or draft.
10. In the prototype, represent payment and email actions with clearly labeled simulated records only; never send email or transfer funds. A mismatch dispute draft is sent only through the simulator after human approval.

## Reviewer Interface

- Implemented in `apps/reviewer-ui/app.py` with Streamlit. It lists sources in a 10-row paginated queue, filters all/completed/under-review records, and displays the selected record's invoice, reconciliation, email, and payment details. Clean matches show Completed and open as read-only details. Mismatches and duplicate invoice sources require human review; approving a dispute draft records a separate Dispute sent status and leaves the invoice unresolved and unpaid while awaiting the supplier.
- Create and populate the local environment with `py -3.11 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Launch locally with `.\.venv\Scripts\python.exe -m streamlit run apps/reviewer-ui/app.py`; the VS Code task uses this workspace environment.
- The default SQLite file is `data/reviewer.sqlite3`; set `SMARTPAY_DATABASE_PATH` to use another local file.
- Run the backend daily batch with `.\.venv\Scripts\python.exe -m packages.smartpay_core.application.services.daily_workflow_service`. Set `SMARTPAY_INBOX_PATH` to the inbox directory, `SMARTPAY_DATABASE_PATH` to the shared database, and `SMARTPAY_LLM_MODE` to `mock` for a deterministic demo or `ollama` for local model use. In the interview prototype, schedule this command daily with Windows Task Scheduler; the UI itself does not run the scheduler.
- Source ingestion and workflow outcomes are persisted in SQLite. Reprocessing an existing path reuses its saved ingestion, completed records and simulated payment/email details survive UI restarts, and a duplicate supplier/invoice number is routed to review rather than processed for payment twice. Pending review state is reconstructed when a reviewer opens the item.

## Data Storage

- **Implemented:** Store source-document metadata, invoice data, PO/GRN reference records, and serialized workflow outcomes in SQLite. The daily job processes each source path once and persists reconciliation, review, payment, and email results for the UI.
- **Prototype limitation:** Active LangGraph approval checkpoints use an in-memory checkpointer; a pending workflow is recomputed up to the review boundary when opened after a server restart. Production should use a durable checkpoint store and an auditable approval/event log.
- Keep synthetic PDF and `.eml` files on disk rather than embedding them in the database.
- Use Pydantic models at ingestion and reconciliation boundaries.

## AI and LLM Usage

- Six specialist roles are coordinated by LangGraph: Ollama planning, reconciliation-tool selection, dispute drafting, and payment-email drafting, plus simulated email sending and simulated payment processing. The Ollama agents may share the same model. Set `SMARTPAY_OLLAMA_MODEL` to override the default `llama3.1`; `SMARTPAY_LLM_MODE=mock` selects deterministic mock drafting/planning agents for offline tests. The sender and payment processor never call external services.
- Do not use an LLM as the primary invoice extractor or payment decision-maker.
- Use mock mode for deterministic tests.
- Store no credentials or secrets in source code or configuration examples.

## Test Strategy

- Unit-test Pydantic models and extraction mappings.
- Test direct PDF ingestion and PDF ingestion through `.eml`.
- Test supported and unsupported attachments.
- Test clean matches and price, quantity, missing-record, supplier, and currency mismatches.
- Test the LangGraph approval boundary and required hold/reject comments.
- Test that email and payment agents only create clearly labeled simulation records and never call external services.

## Reconciliation Evaluation

- Run `python -m packages.smartpay_core.reconciliation.evaluation.generate_dataset` to regenerate the labeled cases.
- Run `python -m packages.smartpay_core.reconciliation.evaluation.evaluator` to print JSON metrics.
- The report includes accuracy, a confusion matrix, and precision/recall per status.
- The 100 current cases each use a distinct synthetic invoice PDF and PO/GRN reference; generated records cover 25 additional supplier identities.
- Hand-authored matcher regression tests add line-count, fractional-quantity, partial-GRN, supplier, currency, price, and reference variations; these tests are separate from the 100-case metrics report.
- Metrics are deterministic synthetic regression results, not evidence of production accuracy.

## Production Architecture

The SQLite PO/GRN records simulate Oracle/SAP reference data for the MVP; they are not a live ERP connection. Production hosting and integration options may be represented in architecture materials only. The MVP should not claim or implement live Azure/AWS hosting, ERP connectivity, shared MLOps, email delivery, or payment execution. Clean matches show demo-only email and payment records; these do not contact an email service or payment gateway and transfer no funds.

### Future RAG and Knowledge-Graph Roadmap

- **RAG (planned, not implemented):** Retrieve relevant clauses from approved supplier contracts and AP policies to ground mismatch explanations and dispute drafts, with citations. It is not needed for the current prototype because its reconciliation decisions use structured invoice, PO, and GRN fields with deterministic matching rules, and it has no policy or contract corpus to retrieve from.
- **Knowledge graph (planned, not implemented):** Model relationships among suppliers, legal entities, contracts, invoices, POs, and GRNs across countries and ERP systems. It is not needed for the current prototype because each reconciliation follows explicit invoice-to-PO-to-GRN references in relational data; cross-system relationship discovery is outside the MVP.
- Treat both as future architecture options in D1, not as current capabilities. Any production design must define authorization, auditability, data minimization, retention, and country-level data-residency controls.
