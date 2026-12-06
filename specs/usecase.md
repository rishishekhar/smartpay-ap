# Acme Manufacturing — SmartPay AP Case Study

This document records the case study supplied for the interview exercise. It is
the reference for the requested scenario and deliverables.

## Case Study Scenario

Acme Manufacturing operates in 25 countries and processes approximately 1
million supplier invoices per month. The CFO wants a next-generation Agentic AI
platform that:

1. Extracts invoice and purchase-order (PO) data from PDFs, emails, and EDI feeds.
2. Matches and reconciles invoices against POs and goods receipts (GRNs) in SAP
   and Oracle ERPs.
3. Explains mismatches, automatically drafts vendor-dispute emails, and triggers
   payment workflows.
4. Runs on multiple clouds (Azure and AWS), with a common MLOps layer, and
   complies with GDPR.

The assignment is to design, prototype, and defend a minimal viable solution
that demonstrates how these goals can be met and aligns with the skills in the
job description.

## Deliverables

| ID | Deliverable | Format / length |
|---|---|---|
| D1 | Architecture deck with diagrams and rationale covering data, ML, Gen-AI, agent layers, security, and cost. | PDF or PowerPoint, no more than 12 slides |
| D2 | Working notebook or script that loads the AcmeMini dataset, develops a lightweight matching model, and evaluates precision and recall on mismatches. | Runnable Jupyter notebook or Python script |
| D3 | Agentic workflow sketch using LangGraph, AutoGen, or CrewAI. It plans reconciliation steps, calls the D2 matching model as a tool, generates a dispute-email draft with an LLM, and stops for human approval. | Markdown and code snippets |
| D4 | Responsible-AI brief covering bias, data privacy, audit trail, model-operations monitoring, and other essential considerations. | PDF or PowerPoint, no more than 2 slides |
| D6 | README with setup instructions, assumptions, and instructions for running the code. | Markdown |

## Submission Instructions

1. Commit code, diagrams, and documentation in clearly named folders (for
   example, `/src` and `/docs`) to a GitHub repository, and share the repository
   link or a ZIP of the repository.
2. Include all pip dependencies in `requirements.txt` or `pyproject.toml`.

## Tips for Success

- Diagram clarity may matter more than the choice of tools; a PNG exported from
  draw.io is acceptable.
- Explain trade-offs, such as why LangGraph was chosen over AutoGen.
- Include at least one guardrail against agent tool misuse.
- Cite the repository and license when reusing open-source code.

## Dataset Note in the Brief

The brief describes the AcmeMini dataset as provided and synthetically
generated, and allows adding additional data points. The interview contact
confirmed that no dataset was supplied. Accordingly, the project uses its own
synthetic dataset; it should be identified as a substitute, not represented as
the AcmeMini dataset.

## Project-Specific Scope Clarifications

These decisions supplement the supplied case study and distinguish the current
prototype from the target enterprise platform:

- The prototype ingests text-based PDFs and `.eml` files with PDF attachments.
  EDI feeds, scanned-document OCR, and live SAP or Oracle integrations are not
  implemented; PO and GRN records are synthetic and stored in SQLite.
- The reconciliation matcher uses deterministic rules. It is not a trained
  machine-learning model, and its reported metrics are based on synthetic
  evaluation data rather than AcmeMini or production data.
- A daily backend batch processes new invoice sources. Clean matches complete
  with simulated email and payment records. Mismatches and duplicate invoice
  sources are routed for human attention. Approving a dispute draft records a
  simulated email send, but the invoice remains unresolved and unpaid pending
  the supplier's response.
- No real email is sent, no funds are transferred, and the prototype does not
  implement Azure/AWS deployment, shared MLOps, or certify GDPR compliance.
- RAG over contracts and policies, and a knowledge graph across suppliers and
  ERP records, are future architecture options for D1. They are not required
  for the MVP's structured invoice-to-PO-to-GRN reconciliation; see the
  [technology-stack rationale](./tech-stack.md#future-rag-and-knowledge-graph-roadmap).

## Deliverable Numbering

The supplied brief lists D1, D2, D3, D4, and D6. It does not define a D5.