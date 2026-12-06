# SmartPay AP Mission

## Mission Statement

SmartPay AP reconciles supplier invoices against purchase orders and goods receipts, explains exceptions, and supports human-approved resolution while keeping payment controls with the ERP and authorized staff.

## Users

- Accounts payable reviewers
- Finance operations staff
- Controllers and audit stakeholders
- Demonstration evaluators

## Prototype Goals

The prototype will demonstrate that a controlled agentic workflow can:

1. Intake invoice PDFs and `.eml` messages.
2. Extract and validate invoice header and line-item data.
3. Match invoice records to synthetic purchase orders and goods receipts.
4. Identify and explain price, quantity, missing-record, and currency exceptions.
5. Preserve a traceable review state for every processed invoice.
6. Draft dispute communication without sending it.
7. Require human approval before an invoice can advance in the demo workflow.

## Success Criteria

- A generated PDF or `.eml` containing that PDF produces a validated invoice record in SQLite.
- Unsupported attachments and extraction or validation failures are visibly marked as needing review.
- Reconciliation uses supplier, currency, price, and received quantity checks.
- Every non-match has a human-readable reason.
- The reviewer can approve a dispute draft (which records a simulated send), hold, or reject.
- Clean matches display simulated payment and notification records. No real email is sent and no payment is released.

## Scope Limitations

- PDF extraction targets generated text-based PDFs.
- Scanned-document OCR is out of scope.
- ERP integrations are simulated.
- The prototype does not perform real payments.
- Results are synthetic and are not evidence of production accuracy.
