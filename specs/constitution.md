# SmartPay AP Constitution

## Purpose

SmartPay AP is a responsible, human-controlled prototype for reconciling supplier invoices against purchase orders and goods receipts.

## Principles

1. **Human control**
   - The system may extract, recommend, explain, and draft.
   - Consequential actions require authorized human approval.
   - The prototype must never send real email or transfer/release funds.
   - Demo-only email and payment records must be clearly labeled as simulated.

2. **Traceable decisions**
   - Reconciliation outcomes must reference source documents and the checks performed.
   - Missing or uncertain information must be marked for review.
   - The system must not guess values or hide uncertainty.

3. **Privacy by design**
   - Use synthetic data for demonstrations and evaluation.
   - Store only the data needed to demonstrate the workflow.
   - Keep source documents separate from database records.

4. **Safe failure**
   - Unsupported inputs, extraction failures, missing records, and ambiguous matches go to review.
   - A review status is safer than a successful-match status.
   - Processing failures must be visible and explainable.

5. **Honest claims**
   - Clearly distinguish implemented behavior from simulated integrations.
   - SAP and Oracle behavior is simulated in the prototype.
   - Synthetic performance results must not be presented as real-world validation.

## MVP Boundaries

The prototype will demonstrate:

- Synthetic PDF and `.eml` invoice intake
- Invoice extraction and Pydantic validation
- Simulated PO and GRN reconciliation
- Mismatch explanations
- Dispute-email drafting
- A human approval step
- Clearly labeled simulated payment and email outcomes for clean matches

The prototype will not:

- Connect to live ERP systems
- Send emails
- Release or approve payments
- Process live supplier data
- Claim production OCR or layout coverage
