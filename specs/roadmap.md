# SmartPay AP Roadmap

Status key: ✅ done, ⬜ not done.

## 1. Specify and Build Synthetic Ingestion — DONE

- ✅ Generate one consistent synthetic invoice layout.
- ✅ Generate synthetic `.eml` fixtures containing invoice PDF attachments.
- ✅ Extract text with `pdfplumber`.
- ✅ Parse email headers and attachments with the Python `email` package.
- ✅ Validate invoice headers and lines with Pydantic.
- ✅ Store source metadata and processing status in SQLite.
- ✅ Mark unsupported inputs and extraction or validation failures as needing review.
- ✅ Process inbox files in deterministic filename order.

## 2. Implement Reconciliation — DONE

- ✅ Create synthetic PO and GRN records.
- ✅ Persist and retrieve PO/GRN reference records in SQLite.
- ✅ Reconcile successfully ingested invoices against reference records by PO number.
- ✅ Match supplier and currency.
- ✅ Require strict price matching.
- ✅ Ensure invoice quantity does not exceed received quantity, aggregating across multiple GRNs.
- ✅ Mark missing PO or GRN records for review.
- ✅ Produce human-readable mismatch explanations.

## 3. Evaluate Reconciliation — IN PROGRESS

- ✅ Generate 100 deterministic labeled cases, each with a distinct invoice PDF, PO, and GRN.
- ✅ Include price, quantity, missing PO/GRN, supplier, currency, and reference mismatches.
- ✅ Calculate and report per-status precision and recall on the 100-case synthetic set.
- ✅ Add the D2 runnable entry point `D2_reconciliation_evaluation.py` using the shared deterministic matcher.
- ✅ Add 100 distinct invoice records and 25 additional generated supplier identities.
- ✅ Add hand-authored regression cases for 1-, 2-, and 5-line invoices, fractional quantities, partial receipts across multiple GRNs, supplier/currency mismatches, and receipt-reference errors.
- ⬜ Validate on anonymized real invoices or independently adjudicated data before interpreting metrics beyond synthetic regression coverage.
- ✅ Disclose that the data and results are synthetic.

## 4. Build the Controlled Agent Workflow — IN PROGRESS

- ✅ Use six specialist roles coordinated by LangGraph: planning, reconciliation tool-calling, dispute drafting, payment-email drafting, simulated email sending, and simulated payment processing.
- ✅ Pause the workflow for human review and resume using a thread ID.
- ✅ Generate an LLM dispute draft before pausing for human approval.
- ✅ Keep deterministic mock versions of all six agent roles for offline tests.
- ✅ Test action allowlists, interrupt/resume, and unsupported-source restrictions.
- ✅ Keep real email sending and payment operations unavailable; matched cases display demo-only email/payment records, and approving a dispute draft records a simulated email send while leaving the mismatched invoice unresolved and unpaid.
- ⬜ Add durable checkpointing for pending human approvals.

## 5. Build the Review Interface — IN PROGRESS

- ✅ Add an idempotent daily backend batch command with per-source progress output.
- ✅ Display invoice sources in a 10-row paginated queue; show Completed for clean matches and Review only for mismatches or duplicate sources.
- ✅ Filter all, completed, and under-review records; show dispute-sent invoices as unresolved rather than completed.
- ✅ Show invoice details, reconciliation checks, and mismatch reasons.
- ✅ Show selected invoice details below the queue.
- ✅ Automatically mark clean matches done and display simulated payment and email details.
- ✅ For mismatches, allow dispute-draft approval and simulated email send, hold, or rejection; require a comment for hold/reject.
- ✅ Persist workflow outcomes and reviewer decisions to SQLite; reconstruct pending reviews after a server restart.
- ⬜ Replace in-memory LangGraph approval checkpoints with durable checkpoint storage.

## 6. Package the Submission — IN PROGRESS

- ✅ Create the 12-slide D1 architecture presentation at `docs/D1-smartpay-architecture.pdf`; distinguish implemented MVP capabilities from future RAG and knowledge-graph extensions and explain why neither is required for the current prototype.
- ✅ Create the 2-slide Responsible-AI brief at `docs/D4-responsible-ai-brief.pdf`, with a reproducible ReportLab generator and explicit prototype/production boundaries.
- ✅ Add a runnable README with setup, assumptions, and run instructions.
- ✅ Add a dependency specification.
- ✅ Add automated tests and a synthetic demo dataset.
- ✅ Document implemented, simulated, and out-of-scope capabilities.

### Future Architecture Roadmap (for D1)

- ⬜ Add RAG over approved supplier contracts and AP policies to ground mismatch explanations and dispute drafts in cited evidence. It is not needed for the current prototype because matching uses structured invoice, PO, and GRN fields with deterministic rules, and the prototype has no policy or contract corpus to retrieve from.
- ⬜ Add a knowledge graph to connect suppliers, legal entities, contracts, invoices, POs, and GRNs across ERP and country boundaries. It is not needed for the current prototype because each reconciliation follows explicit invoice-to-PO-to-GRN references in the relational data; cross-system relationship discovery is not implemented.
- ⬜ Present both as proposed extensions, not implemented capabilities, and include privacy, data-residency, access-control, and audit requirements in the future design.

## Deliverable Note

The agreed roadmap numbering skips D5 and treats that as a numbering gap unless the case-study instructions define a D5 later.
