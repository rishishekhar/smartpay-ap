# SmartPay AP

SmartPay AP is an interview-case-study prototype for invoice intake,
invoice-to-PO/GRN reconciliation, and human review. It includes a Streamlit
review queue, a controlled LangGraph workflow, synthetic input data, automated
tests, and the D1 architecture deck.

> **Prototype only:** all invoice and ERP reference data is synthetic. Email
> delivery and payment processing are simulated; no real messages are sent and
> no funds are transferred. This project does not connect to SAP or Oracle, run
> on Azure or AWS, or certify GDPR compliance.

## What is implemented

- Parse text-based invoice PDFs and `.eml` files with PDF attachments.
- Reconcile invoice fields against synthetic SQLite PO and goods-receipt (GRN)
  records using deterministic matching rules.
- Run a daily inbox batch with LangGraph planning, reconciliation, and
  mismatch-review steps.
- Review mismatches and duplicate invoice sources in a 10-row paginated
  Streamlit queue.
- Display simulated payment and email records for successful matches. A
  mismatch dispute email can be approved in the prototype, but the invoice
  remains unresolved and unpaid while awaiting the supplier.
- Evaluate the matcher on 100 deterministic synthetic cases.

## Requirements

- Windows with Python 3.11 and the Python launcher (`py`).
- Internet access for the initial pip dependency installation.
- Ollama and a locally available model are optional. The commands below use
  deterministic mock agents and do not require an LLM service.

## Setup

Run these commands from the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The local SQLite database is created automatically at
`data/reviewer.sqlite3`; it is runtime state and is not committed.

## Run the prototype

### 1. Process the synthetic inbox

Run the backend batch once before opening the review queue. This processes the
included PDF and email fixtures, seeds the synthetic PO/GRN references, and
stores workflow outcomes locally:

```powershell
$env:SMARTPAY_LLM_MODE = "mock"
.\.venv\Scripts\python.exe -m packages.smartpay_core.application.services.daily_workflow_service
```

The command is idempotent for previously processed source files. Run it again
after adding new PDFs or `.eml` files to the inbox. To schedule it daily,
configure this same command in Windows Task Scheduler.

### 2. Open the reviewer interface

In a second PowerShell terminal:

```powershell
$env:SMARTPAY_LLM_MODE = "mock"
.\.venv\Scripts\python.exe -m streamlit run apps/reviewer-ui/app.py
```

Streamlit prints the local URL to open in your browser. Use the queue filters
to view completed invoices or invoices awaiting review.

### Optional configuration

| Environment variable | Default | Purpose |
|---|---|---|
| `SMARTPAY_LLM_MODE` | `ollama` | Select `mock` for an offline deterministic demo or `ollama` for local model-backed planning and drafting. |
| `SMARTPAY_INBOX_PATH` | `data/synthetic` | Directory recursively scanned for PDF and `.eml` sources. |
| `SMARTPAY_DATABASE_PATH` | `data/reviewer.sqlite3` | SQLite database path shared by the batch and reviewer UI. |
| `SMARTPAY_OLLAMA_MODEL` | `llama3.1` | Ollama model name when `SMARTPAY_LLM_MODE=ollama`. |

Set the same inbox and database paths for the batch command and the UI. Ollama
mode requires Ollama to be installed, running, and configured with the chosen
model. Mock mode is recommended for the reproducible demo and tests.

## Tests and evaluation

Run the automated test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### D2 reconciliation script

Run the D2 entry point from the repository root:

```powershell
.\.venv\Scripts\python.exe D2_reconciliation_evaluation.py
```

It loads the labeled PDF/reference cases from `data/synthetic`, applies the
shared deterministic matcher, and prints JSON with a confusion matrix and
precision/recall for `matched` and `needs_review`. This is a rule-based
prototype, not a trained model; the dataset is synthetic and the results are
not production-accuracy evidence.

The underlying evaluation module can also be run directly:

```powershell
.\.venv\Scripts\python.exe -m packages.smartpay_core.reconciliation.evaluation.evaluator
```

The evaluation data and results are synthetic regression evidence only, not a
measure of production accuracy. To regenerate the deterministic synthetic
evaluation fixtures:

```powershell
.\.venv\Scripts\python.exe -m packages.smartpay_core.reconciliation.evaluation.generate_dataset
```

## Assumptions and limitations

- No interview-provided AcmeMini dataset was supplied. The included fixtures are
  project-generated synthetic data and are not represented as AcmeMini.
- The prototype supports text-based PDFs and `.eml` files; EDI, OCR for scanned
  documents, and live ERP integrations are out of scope.
- Matching is deterministic, not a trained machine-learning model.
- Payment and email actions are simulations only. No external email or payment
  services are called.
- Cloud deployment, shared MLOps, and GDPR certification are not implemented.
- LangGraph approval checkpoints use in-memory state; SQLite persists workflow
  outcomes, but production-grade durable checkpoints and audit controls remain
  future work.
- RAG and a knowledge graph are future architecture options, not MVP features.

## Repository layout

```text
apps/reviewer-ui/       Streamlit reviewer interface
data/synthetic/         Synthetic PDFs, emails, references, and evaluation cases
docs/                   D1/D4 briefs and their reproducible generators
Langgraph.md            Compiled LangGraph nodes, routing, and review lifecycle
packages/smartpay_core/ Ingestion, matching, persistence, and workflow code
specs/                  Case study, scope, roadmap, and technology notes
tests/                  Unit and integration tests
requirements.txt        Python dependencies
```

See the [use-case and scope notes](specs/usecase.md), [technology
rationale](specs/tech-stack.md), and [compiled LangGraph walkthrough](Langgraph.md).
The case-study decks are [D1 Architecture](docs/D1-smartpay-architecture.pdf)
and [D4 Responsible AI](docs/D4-responsible-ai-brief.pdf).
