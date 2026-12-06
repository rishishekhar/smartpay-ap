# LangGraph Invoice Workflow

This note documents the graph that `build_invoice_workflow()` constructs,
compiles, and runs. The graph code is in
[`invoice_workflow.py`](packages/smartpay_core/workflow/graphs/invoice_workflow.py);
the main integration coverage is in
[`test_invoice_workflow.py`](tests/integration/test_invoice_workflow.py).

## Compiled graph

```mermaid
flowchart TD
    start_node([START]) --> process_source["process_source<br/>Parse and persist source"]
    process_source --> plan_reconciliation["plan_reconciliation<br/>Planner selects allowed steps"]

    plan_reconciliation -->|"match"| matching_agent["matching_agent<br/>Request exactly one reconciliation tool call"]
    plan_reconciliation -->|"review: no invoice / exception"| human_review["human_review<br/>interrupt(review payload)"]

    matching_agent -->|"validated tool call"| execute_matching_tool["execute_matching_tool<br/>Run reconcile_current_invoice"]
    execute_matching_tool --> capture_reconciliation["capture_reconciliation<br/>Parse reconciliation result"]

    capture_reconciliation -->|"matched / complete"| process_matched_payment["process_matched_payment<br/>Create simulated payment"]
    process_matched_payment --> draft_payment_email["draft_payment_email<br/>Draft payment notification"]
    draft_payment_email --> send_payment_email["send_payment_email<br/>Simulated send; status = done"]
    send_payment_email --> end_node([END])

    capture_reconciliation -->|"needs review / draft planned"| prepare_dispute_draft["prepare_dispute_draft<br/>Create dispute draft"]
    prepare_dispute_draft --> human_review
    capture_reconciliation -->|"review fallback"| human_review

    human_review -.->|"interrupt() pauses execution;<br/>runtime marker, not a graph node"| review_pause(("WAIT FOR REVIEW"))
    review_pause -.->|"same thread_id; Command(resume=...)"| human_review

    human_review -->|"after resume: approve_draft"| send_approved_dispute_email["send_approved_dispute_email<br/>Simulated send; status = dispute_sent"]
    send_approved_dispute_email --> end_node
    human_review -->|"after resume: hold or reject"| end_node
```

The solid arrows are the compiled graph's `add_edge` and
`add_conditional_edges` connections. The dotted pause/resume arrows explain the
LangGraph interrupt lifecycle; the wait marker is not a registered node. The
`START` and `END` markers are LangGraph's graph sentinels, not Python node
functions.

## Nodes and routing

| Compiled node | Responsibility |
|---|---|
| `process_source` | Calls the invoice-processing service for the supplied PDF or `.eml`; records source and extraction fields in state. |
| `plan_reconciliation` | Asks the planner agent for workflow steps. The plan must include `human_review_if_needed`; matching plans must also include `complete_matched_invoice`. |
| `matching_agent` | Asks the reconciliation agent to make exactly one `reconcile_current_invoice` tool call. It cannot approve, reject, or release payment. |
| `execute_matching_tool` | Runs the allowlisted tool against the invoice and its PO/GRN references. |
| `capture_reconciliation` | Validates the tool's JSON response as a `ReconciliationResult`. |
| `process_matched_payment` | Creates simulated payment details for a matched invoice. |
| `draft_payment_email` | Creates the payment notification draft. |
| `send_payment_email` | Records a simulated email send and sets `workflow_status` to `done`. |
| `prepare_dispute_draft` | Drafts a mismatch/dispute email before requesting human review. |
| `human_review` | Calls `interrupt()` with source, invoice, plan, reconciliation, draft, and allowed actions; validates the resumed decision and required comments. |
| `send_approved_dispute_email` | After `approve_draft`, records a simulated dispute-email send and sets `workflow_status` to `dispute_sent`. It does not create payment details. |

`route_after_plan` sends a plan containing `match_invoice` to the matching
agent; otherwise it routes to review. After reconciliation,
`route_after_reconciliation` sends a match to automatic completion and a
needs-review result with `draft_dispute_if_review` to dispute drafting.

For an unsupported or unparseable source, the planner routes directly to
`human_review`; only `hold` and `reject` are available because there is no
reconciliation draft to approve. For a mismatch with a draft, the available
actions are `approve_draft`, `hold`, and `reject`. Hold/reject require a
non-empty comment. A plain invoice approval is not an allowed mismatch action:
approving the dispute draft sends only the simulated email, and the invoice
remains unresolved and unpaid.

The reconciliation router also has a `review` fallback. A reconciled mismatch
is expected to include `draft_dispute_if_review` in the planner's steps; the
review node rejects a reconciled invoice that reaches it without a draft.

## State passed between nodes

The graph uses the `InvoiceWorkflowState` `TypedDict`. It starts with
`source_path`; nodes add the source document, ingestion status/failure,
validated invoice, plan, agent/tool messages, reconciliation result, drafts,
simulated payment/email records, allowed review actions, reviewer decision and
note, and final workflow status. `messages` uses LangGraph's `add_messages`
reducer so the agent's tool call and tool result are retained together.

## Build, compile, invoke, and resume

`build_invoice_workflow()` creates a `StateGraph(InvoiceWorkflowState)`,
registers every node and edge shown above, then returns the compiled graph:

```python
return builder.compile(checkpointer=saver)
```

When no checkpointer is supplied, the builder uses an `InMemorySaver`. Callers
can provide their own checkpointer and must use the same `thread_id` when
resuming a paused run. The reviewer UI invokes the compiled graph like this:

```python
config = {"configurable": {"thread_id": thread_id}}
pending = workflow.invoke({"source_path": str(source_path)}, config=config)

# When pending contains "__interrupt__", show its review payload to a person.
completed = workflow.invoke(
    Command(resume={"action": "approve_draft"}),
    config=config,
)
```

Use `hold` or `reject` with a non-empty `note` instead when those actions are
selected. A resumed workflow continues from the interrupt; successful
`approve_draft` ends in `dispute_sent`, while hold/reject end with their
respective status. Matched invoices do not pause for approval.

The daily batch service checks for duplicate supplier/invoice sources before
building and invoking this graph. Duplicate handling is therefore a batch
service branch, not a node in the compiled graph.

## Checkpoint and persistence boundary

The graph's checkpointer is in-memory in this prototype. The reviewer UI keeps
an `InMemorySaver` in Streamlit session state while it is running; the daily
batch creates an in-memory saver for each source. Workflow outcomes are also
saved to SQLite, but SQLite does not store LangGraph's active checkpoint
history. Durable checkpoints and an auditable approval/event log are future
production work.

## Tests

The integration tests exercise automatic matched completion, mismatch
interrupt/resume, simulated dispute sending, action restrictions, unsupported
source review, and mandatory hold/reject comments:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/integration/test_invoice_workflow.py -q
```
