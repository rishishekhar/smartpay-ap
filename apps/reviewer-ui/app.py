"""Streamlit invoice-review queue for workflow outcomes and human decisions."""

import os
from html import escape
from pathlib import Path
from uuid import uuid4

import streamlit as st
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from packages.smartpay_core.application.services.daily_workflow_service import (
    DEFAULT_DATABASE_PATH,
    EvaluationOverrideReferenceRepository,
    SYNTHETIC_DATA,
    seed_reference_data,
)
from packages.smartpay_core.application.services.invoice_ingestion_service import (
    ingest_invoice_source,
)
from packages.smartpay_core.infrastructure.database.invoice_repository import (
    SQLiteInvoiceRepository,
)
from packages.smartpay_core.infrastructure.database.reference_repository import (
    SQLiteReferenceRepository,
)
from packages.smartpay_core.workflow.agents.workflow_agents import (
    create_mock_workflow_agents,
    create_ollama_workflow_agents,
)
from packages.smartpay_core.workflow.graphs.invoice_workflow import (
    build_invoice_workflow,
)


def _create_workflow_agents():
    mode = os.environ.get("SMARTPAY_LLM_MODE", "ollama").strip().lower()
    if mode == "ollama":
        return create_ollama_workflow_agents()
    if mode == "mock":
        return create_mock_workflow_agents()
    raise ValueError("SMARTPAY_LLM_MODE must be 'ollama' or 'mock'.")


@st.cache_data(show_spinner=False)
def _load_source_preview(source_path: str, modified_ns: int) -> dict:
    del modified_ns
    result = ingest_invoice_source(source_path)
    if result.invoice is None:
        return {
            "invoice": None,
            "status": "Needs review",
            "failure_reason": result.failure_reason,
        }
    return {
        "invoice": result.invoice.model_dump(mode="json"),
        "status": "Ready",
        "failure_reason": None,
    }


def _invoke_workflow(
    source_path: Path,
    thread_id: str,
    resume: dict[str, str | None] | None = None,
) -> dict:
    database_path = Path(
        os.environ.get("SMARTPAY_DATABASE_PATH", str(DEFAULT_DATABASE_PATH))
    ).expanduser()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    invoice_repository = SQLiteInvoiceRepository(database_path)
    reference_repository = SQLiteReferenceRepository(database_path)
    try:
        seed_reference_data(reference_repository)
        workflow = build_invoice_workflow(
            invoice_repository,
            EvaluationOverrideReferenceRepository(
                reference_repository,
                source_path,
            ),
            agents=_create_workflow_agents(),
            checkpointer=st.session_state["workflow_checkpointer"],
        )
        config = {"configurable": {"thread_id": thread_id}}
        if resume is None:
            state = workflow.invoke({"source_path": str(source_path)}, config=config)
        else:
            state = workflow.invoke(Command(resume=resume), config=config)
        _persist_workflow_state(source_path, state)
        return state
    finally:
        reference_repository.close()
        invoice_repository.close()


def _review_payload(state: dict) -> dict:
    if "__interrupt__" in state:
        return state["__interrupt__"][0].value
    return state


def _persist_workflow_state(source_path: Path, state: dict) -> None:
    if "__interrupt__" in state:
        status = "needs_review"
    else:
        status = {
            "done": "completed",
            "dispute_sent": "dispute_sent",
            "hold": "on_hold",
            "reject": "rejected",
        }.get(state.get("workflow_status"), "failed")
    stored_state = {
        key: value
        for key, value in state.items()
        if key not in {"messages", "__interrupt__"}
    }
    database_path = Path(
        os.environ.get("SMARTPAY_DATABASE_PATH", str(DEFAULT_DATABASE_PATH))
    ).expanduser()
    repository = SQLiteInvoiceRepository(database_path)
    try:
        repository.save_workflow_run(source_path, status, stored_state)
    finally:
        repository.close()


def _queue_status(
    state: dict | None,
    workflow_run: dict | None,
) -> str:
    displayed_state = state or (workflow_run or {}).get("state") or {}
    workflow_status = displayed_state.get("workflow_status")
    if displayed_state.get("dispute_email_delivery"):
        return "Dispute sent"
    if workflow_status == "dispute_sent":
        return "Dispute sent"
    if workflow_status == "done":
        return "Done"
    if workflow_status == "hold":
        return "On hold"
    if workflow_status == "reject":
        return "Rejected"
    if workflow_run is None:
        return "Queued"
    return {
        "completed": "Done",
        "needs_review": "Needs review",
        "dispute_sent": "Dispute sent",
        "on_hold": "On hold",
        "rejected": "Rejected",
        "failed": "Failed",
    }.get(workflow_run["status"], "Queued")


def _show_queue_styles() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stAppViewContainer"] {
            background: #f5f8fc;
        }
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Review"]),
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Completed"]),
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Details"]),
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Queued"]) {
            align-items: center;
            background: #ffffff;
            border: 1px solid #dbe5f0;
            border-left: 4px solid #3b82f6;
            border-radius: 9px;
            margin-bottom: 5px;
            padding: 5px 10px;
            transition: border-color 120ms ease, box-shadow 120ms ease;
        }
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Review"]):hover,
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Completed"]):hover,
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Details"]):hover,
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Queued"]):hover {
            border-color: #93c5fd;
            box-shadow: 0 2px 8px rgba(37, 99, 235, 0.08);
        }
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Review"]) p,
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Completed"]) p,
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Details"]) p,
        [data-testid="stHorizontalBlock"]:has(button[aria-label="Queued"]) p {
            margin: 0;
        }
        button[kind="primary"] {
            background: #2563eb;
            border-color: #2563eb;
            color: #ffffff;
        }
        button[kind="primary"]:hover {
            background: #1d4ed8;
            border-color: #1d4ed8;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _show_status_badge(status: str) -> None:
    colors = {
        "Done": ("#dcfce7", "#166534"),
        "Dispute sent": ("#ffedd5", "#9a3412"),
        "Needs review": ("#fef3c7", "#92400e"),
        "On hold": ("#dbeafe", "#1e40af"),
        "Rejected": ("#fee2e2", "#991b1b"),
        "Ready": ("#e0f2fe", "#075985"),
        "Processing": ("#ede9fe", "#5b21b6"),
        "Queued": ("#e2e8f0", "#475569"),
        "Failed": ("#fee2e2", "#991b1b"),
    }
    background, foreground = colors.get(status, ("#e2e8f0", "#334155"))
    st.markdown(
        f'<span style="background:{background};color:{foreground};'
        f'border-radius:999px;padding:4px 10px;font-size:0.82rem;'
        f'font-weight:600;white-space:nowrap">{escape(status)}</span>',
        unsafe_allow_html=True,
    )


def _show_email_delivery(delivery: dict, heading: str) -> None:
    st.markdown(f"#### {heading}")
    st.caption(
        "Simulated send only; no email was delivered. Replace this simulation "
        "with an approved email integration before production."
    )
    st.write(f"**Delivery status:** {delivery['status']}")
    st.write(f"**Demo message ID:** {delivery['message_id']}")
    st.text_input("From", value=delivery["from"], disabled=True)
    st.text_input("To", value=delivery["to"], disabled=True)
    st.text_input("Subject", value=delivery["subject"], disabled=True)
    st.text_area("Email body", value=delivery["body"], disabled=True)


def _show_payment_confirmation(state: dict) -> None:
    payment = state.get("payment_details")
    email_delivery = state.get("payment_email")
    if payment is None:
        return
    st.markdown("#### Simulated payment")
    st.caption(
        "Prototype only: no funds were transferred. Replace this simulation with "
        "an approved payment-gateway integration before production."
    )
    st.json(payment)
    if email_delivery is not None:
        _show_email_delivery(email_delivery, "Simulated sent payment email")


def _show_review_state(state: dict, session: dict) -> None:
    review = _review_payload(state)
    source_document = review.get("source_document", {})
    source_path = source_document.get("file_path", session["source_path"])
    st.subheader(Path(source_path).name)
    if session.get("error"):
        st.error(f"Daily processing failed: {session['error']}")
    if state.get("duplicate_of"):
        st.warning(
            "This invoice number and supplier were already received from "
            f"{Path(state['duplicate_of']).name}. No payment was initiated; "
            "confirm which source is authoritative."
        )

    invoice = review.get("invoice")
    if invoice:
        st.markdown(
            f"**Invoice:** {invoice['invoice_number']}  \n"
            f"**Supplier:** {invoice['supplier_name']} ({invoice['supplier_id']})  \n"
            f"**PO:** {invoice.get('purchase_order_number') or 'Not provided'}  \n"
            f"**Total:** {invoice['currency']} {invoice['total_amount']}"
        )
        st.dataframe(invoice["lines"], use_container_width=True, hide_index=True)
    else:
        st.warning(
            source_document.get(
                "failure_reason",
                state.get(
                    "ingestion_failure_reason",
                    "Invoice data unavailable.",
                ),
            )
        )

    reconciliation = review.get("reconciliation_result")
    if reconciliation:
        st.markdown(f"**Reconciliation: {reconciliation['status']}**")
        if reconciliation["checks"]:
            st.dataframe(
                reconciliation["checks"],
                use_container_width=True,
                hide_index=True,
            )
        for reason in reconciliation["reasons"]:
            st.write(f"- {reason}")

    draft = state.get("email_draft") or review.get("email_draft")
    if draft:
        st.markdown("#### Dispute email draft")
        st.caption(
            "The email agent will record a simulated send only after you approve "
            "the draft. No email will be delivered and no payment will be initiated."
        )
        st.text_input("Draft recipient", value=draft["recipient_name"], disabled=True)
        st.text_input("Draft subject", value=draft["subject"], disabled=True)
        st.text_area("Draft body", value=draft["body"], disabled=True)

    if "__interrupt__" in state:
        allowed_actions = review["allowed_actions"]
        st.text_area(
            "Review comment (required for Hold or Reject)",
            key=f"review-comment-{session['thread_id']}",
            height=90,
        )
        action_labels = {
            "approve_draft": "Approve draft & send (simulated)",
            "hold": "Hold",
            "reject": "Reject",
        }
        action_columns = st.columns(len(allowed_actions))
        for column, action in zip(action_columns, allowed_actions, strict=True):
            if not column.button(
                action_labels[action],
                key=f"{action}-{session['thread_id']}",
                use_container_width=True,
            ):
                continue
            note = st.session_state.get(
                f"review-comment-{session['thread_id']}", ""
            ).strip()
            if action in {"hold", "reject"} and not note:
                st.error("Enter a review comment before holding or rejecting.")
                continue
            try:
                updated_state = _invoke_workflow(
                    Path(session["source_path"]),
                    session["thread_id"],
                    {"action": action, "note": note or None},
                )
            except ValueError as exc:
                st.error(str(exc))
            else:
                session["state"] = updated_state
                st.rerun()
    elif state.get("dispute_email_delivery") or (
        state.get("workflow_status") == "dispute_sent"
    ):
        st.warning(
            "Not processed for payment: reconciliation found a mismatch. The dispute "
            "email was sent in the prototype; the invoice remains unresolved pending "
            "the supplier's response."
        )
        if state.get("dispute_email_delivery"):
            _show_email_delivery(
                state["dispute_email_delivery"],
                "Simulated sent dispute email",
            )
    elif state.get("workflow_status") == "done":
        if state.get("payment_details"):
            st.success(
                "Completed: all reconciliation checks passed. The prototype generated "
                "simulated payment and email records."
            )
            _show_payment_confirmation(state)
        else:
            st.success("Completed.")
    elif state.get("workflow_status"):
        st.info(f"Review outcome: {state['workflow_status']}")


def main() -> None:
    st.set_page_config(page_title="SmartPay AP Review", layout="wide")
    _show_queue_styles()
    st.title("SmartPay AP — Invoice Review")
    st.caption(
        "The daily backend job automatically completes clean matches and sends "
        "mismatches to human review. Email and payment actions are simulated only."
    )

    if "workflow_checkpointer" not in st.session_state:
        st.session_state["workflow_checkpointer"] = InMemorySaver()
    if "review_sessions" not in st.session_state:
        st.session_state["review_sessions"] = {}
    if "queue_page" not in st.session_state:
        st.session_state["queue_page"] = 0

    inbox_directory = Path(
        os.environ.get("SMARTPAY_INBOX_PATH", str(SYNTHETIC_DATA))
    ).expanduser()
    sources = sorted(
        (
            source.resolve()
            for source in inbox_directory.rglob("*")
            if source.is_file() and source.suffix.lower() in {".pdf", ".eml"}
        ),
        key=lambda source: str(source).casefold(),
    )
    if not sources:
        st.error(f"No PDF or EML invoice sources found under {inbox_directory}.")
        return

    database_path = Path(
        os.environ.get("SMARTPAY_DATABASE_PATH", str(DEFAULT_DATABASE_PATH))
    ).expanduser()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    invoice_repository = SQLiteInvoiceRepository(database_path)
    try:
        workflow_runs = invoice_repository.get_workflow_runs()
    finally:
        invoice_repository.close()

    sessions = st.session_state["review_sessions"]
    page_size = 10
    st.subheader("Invoice queue")
    status_filter = st.radio(
        "Filter invoices",
        ["All", "Under review", "Completed"],
        horizontal=True,
        label_visibility="collapsed",
    )
    filtered_sources = []
    for source in sources:
        source_key = str(source.resolve())
        session = sessions.get(source_key)
        status = _queue_status(
            session["state"] if session else None,
            workflow_runs.get(source_key),
        )
        if status_filter == "Under review" and status not in {
            "Needs review",
            "Dispute sent",
        }:
            continue
        if status_filter == "Completed" and status != "Done":
            continue
        filtered_sources.append(source)

    page_count = max(1, (len(filtered_sources) + page_size - 1) // page_size)
    st.session_state["queue_page"] = min(
        st.session_state["queue_page"], page_count - 1
    )
    page_start = st.session_state["queue_page"] * page_size
    page_sources = filtered_sources[page_start : page_start + page_size]

    column_widths = [2.0, 1.8, 1.0, 1.1, 0.9, 1.35]
    header = st.columns(column_widths)
    for column, label in zip(
        header,
        ["Invoice / source", "Supplier", "PO", "Amount", "Status", "Action"],
        strict=True,
    ):
        column.markdown(
            f'<span style="color:#475569;font-size:0.78rem;'
            f'font-weight:700;letter-spacing:0.04em;text-transform:uppercase">'
            f"{escape(label)}</span>",
            unsafe_allow_html=True,
        )

    for source in page_sources:
        session_key = str(source.resolve())
        session = sessions.get(session_key)
        state = session["state"] if session else None
        workflow_run = workflow_runs.get(session_key)
        preview = _load_source_preview(
            str(source),
            source.stat().st_mtime_ns,
        )
        review = _review_payload(state) if state else {}
        saved_state = workflow_run.get("state") if workflow_run else None
        saved_state = saved_state or {}
        invoice = (
            review.get("invoice")
            or saved_state.get("invoice")
            or preview.get("invoice")
            or {}
        )
        status = _queue_status(state, workflow_run)
        row = st.columns(column_widths)
        row[0].write(
            f"{invoice.get('invoice_number', source.stem)} · "
            f"{source.suffix.lstrip('.').upper()}"
        )
        row[1].write(invoice.get("supplier_name") or "—")
        row[2].write(invoice.get("purchase_order_number") or "—")
        row[3].write(
            f"{invoice['currency']} {invoice['total_amount']}"
            if invoice.get("currency") and invoice.get("total_amount") is not None
            else "—"
        )
        with row[4]:
            _show_status_badge(status)
        action_label = {
            "Done": "Completed",
            "Dispute sent": "Details",
            "Needs review": "Review",
            "Queued": "Queued",
            "On hold": "Details",
            "Rejected": "Details",
            "Failed": "Details",
        }.get(status, "Details")
        if row[5].button(
            action_label,
            key=f"review-{session_key}",
            use_container_width=True,
            type="primary" if status == "Needs review" else "secondary",
            disabled=status == "Queued",
        ):
            if session is None:
                thread_id = str(uuid4())
                if status == "Needs review" and not saved_state.get("duplicate_of"):
                    try:
                        state = _invoke_workflow(source, thread_id)
                    except (ValueError, OSError) as exc:
                        st.error(str(exc))
                        continue
                else:
                    state = saved_state
                sessions[session_key] = {
                    "source_path": str(source),
                    "thread_id": thread_id,
                    "state": state,
                    "error": (
                        workflow_run.get("error")
                        if workflow_run is not None
                        else None
                    ),
                }
            st.session_state["active_review_key"] = session_key
            st.rerun()

    previous, page_label, next_page = st.columns([1, 2, 1])
    if previous.button(
        "Previous",
        disabled=st.session_state["queue_page"] == 0,
        use_container_width=True,
    ):
        st.session_state["queue_page"] -= 1
        st.rerun()
    page_label.markdown(
        f"Page **{st.session_state['queue_page'] + 1}** of **{page_count}**"
    )
    if next_page.button(
        "Next",
        disabled=st.session_state["queue_page"] >= page_count - 1,
        use_container_width=True,
    ):
        st.session_state["queue_page"] += 1
        st.rerun()

    active_review_key = st.session_state.get("active_review_key")
    if active_review_key in sessions:
        st.divider()
        st.subheader("Selected invoice details")
        _show_review_state(
            sessions[active_review_key]["state"],
            sessions[active_review_key],
        )


if __name__ == "__main__":
    main()
