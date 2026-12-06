"""Compile the controlled invoice-matching and human-review graph."""

import json
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, Literal, NotRequired, TypedDict

from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph, add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import InjectedState
from langgraph.types import interrupt
from pydantic import BaseModel

from packages.smartpay_core.application.services.invoice_processing_service import (
    InvoiceIngestionResultRepository,
    InvoiceReferenceRepository,
    process_invoice_source,
)
from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationResult,
    ReconciliationStatus,
)
from packages.smartpay_core.reconciliation.matching.invoice_matcher import (
    reconcile_invoice,
)
from packages.smartpay_core.workflow.agents.workflow_agents import (
    InvoiceWorkflowAgents,
    create_ollama_workflow_agents,
)


class HumanReviewAction(str, Enum):
    APPROVE = "approve"
    APPROVE_DRAFT = "approve_draft"
    HOLD = "hold"
    REJECT = "reject"


class HumanReviewDecision(BaseModel):
    action: HumanReviewAction
    note: str | None = None


class InvoiceWorkflowState(TypedDict):
    source_path: str
    source_document: NotRequired[dict[str, Any]]
    ingestion_status: NotRequired[str]
    ingestion_failure_reason: NotRequired[str | None]
    invoice: NotRequired[dict[str, Any] | None]
    plan: NotRequired[dict[str, Any]]
    messages: NotRequired[Annotated[list[AnyMessage], add_messages]]
    reconciliation_result: NotRequired[dict[str, Any] | None]
    email_draft: NotRequired[dict[str, Any]]
    payment_details: NotRequired[dict[str, Any]]
    payment_email_draft: NotRequired[dict[str, Any]]
    payment_email: NotRequired[dict[str, Any]]
    dispute_email_delivery: NotRequired[dict[str, Any]]
    allowed_actions: NotRequired[list[str]]
    review_decision: NotRequired[str]
    review_note: NotRequired[str | None]
    workflow_status: NotRequired[str]


def _build_reconciliation_tool(
    reference_repository: InvoiceReferenceRepository,
) -> BaseTool:
    @tool
    def reconcile_current_invoice(
        invoice_data: Annotated[dict[str, Any], InjectedState("invoice")],
    ) -> str:
        """Match the current invoice against its PO and goods receipts."""
        if not invoice_data:
            raise ValueError("A parsed invoice is required for reconciliation.")
        invoice = Invoice.model_validate(invoice_data)
        purchase_order_number = invoice.purchase_order_number
        purchase_order = (
            reference_repository.get_purchase_order_by_number(purchase_order_number)
            if purchase_order_number is not None
            else None
        )
        goods_receipts = (
            reference_repository.get_goods_receipts_by_purchase_order_number(
                purchase_order_number
            )
            if purchase_order_number is not None
            else []
        )
        result = reconcile_invoice(invoice, purchase_order, goods_receipts)
        return result.model_dump_json()

    return reconcile_current_invoice


def build_invoice_workflow(
    invoice_repository: InvoiceIngestionResultRepository,
    reference_repository: InvoiceReferenceRepository,
    agents: InvoiceWorkflowAgents | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Build the planning, tool-calling, drafting, and human-review graph."""
    workflow_agents = agents or create_ollama_workflow_agents()
    saver = checkpointer if checkpointer is not None else InMemorySaver()
    reconciliation_tool = _build_reconciliation_tool(reference_repository)

    def process_source(state: InvoiceWorkflowState) -> dict[str, Any]:
        source_path = state.get("source_path")
        if not source_path:
            raise ValueError("Workflow input must include a source path.")
        processing_result = process_invoice_source(
            Path(source_path),
            invoice_repository,
        )
        invoice = processing_result.ingestion_result.invoice
        return {
            "source_document": processing_result.source_document.model_dump(
                mode="json"
            ),
            "ingestion_status": processing_result.ingestion_result.status.value,
            "ingestion_failure_reason": (
                processing_result.ingestion_result.failure_reason
            ),
            "invoice": invoice.model_dump(mode="json") if invoice is not None else None,
        }

    def plan_reconciliation(state: InvoiceWorkflowState) -> dict[str, Any]:
        invoice_data = state.get("invoice")
        invoice = Invoice.model_validate(invoice_data) if invoice_data else None
        plan = workflow_agents.planner.plan_reconciliation(
            invoice,
            state.get("ingestion_failure_reason"),
        )
        return {"plan": plan.model_dump(mode="json")}

    def route_after_plan(
        state: InvoiceWorkflowState,
    ) -> Literal["match", "review"]:
        plan = state.get("plan")
        if plan is None or "human_review_if_needed" not in plan["steps"]:
            raise ValueError("Workflow plan must include human review when needed.")
        if "match_invoice" in plan["steps"]:
            if state.get("invoice") is None:
                raise ValueError("Workflow plan requests matching without an invoice.")
            if "complete_matched_invoice" not in plan["steps"]:
                raise ValueError(
                    "Workflow plan must include automatic completion for a match."
                )
            return "match"
        return "review"

    def call_matching_agent(state: InvoiceWorkflowState) -> dict[str, Any]:
        invoice_data = state.get("invoice")
        plan = state.get("plan")
        if invoice_data is None or plan is None:
            raise ValueError("Matching requires a parsed invoice and workflow plan.")
        response = workflow_agents.reconciliation.bind_tools(
            [reconciliation_tool]
        ).invoke(
            [
                SystemMessage(
                    content=(
                        "You are the reconciliation agent. Call the "
                        "reconcile_current_invoice tool exactly once. Do not "
                        "perform matching yourself and do not approve, reject, "
                        "or release payment."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "plan": plan,
                            "invoice": invoice_data,
                        }
                    )
                ),
            ]
        )
        if not isinstance(response, AIMessage):
            raise TypeError("The matching agent must return an AI message.")
        return {"messages": [response]}

    def route_after_matching_agent(
        state: InvoiceWorkflowState,
    ) -> Literal["execute"]:
        messages = state.get("messages", [])
        if not messages or not isinstance(messages[-1], AIMessage):
            raise ValueError("The matching agent did not return a tool call.")
        tool_calls = messages[-1].tool_calls
        if (
            len(tool_calls) != 1
            or tool_calls[0].get("name") != reconciliation_tool.name
        ):
            raise ValueError(
                "The matching agent must call only the reconciliation tool."
            )
        return "execute"

    def execute_matching_tool(state: InvoiceWorkflowState) -> dict[str, Any]:
        messages = state.get("messages", [])
        invoice_data = state.get("invoice")
        if (
            not messages
            or not isinstance(messages[-1], AIMessage)
            or invoice_data is None
        ):
            raise ValueError("The reconciliation tool call is missing its input.")
        tool_call = messages[-1].tool_calls[0]
        tool_arguments = tool_call.get("args")
        if not isinstance(tool_arguments, dict):
            raise ValueError("The reconciliation tool call has invalid arguments.")
        # Use the graph's invoice, not model-supplied data, as the tool input.
        tool_response = reconciliation_tool.invoke(
            {
                **tool_call,
                "args": {**tool_arguments, "invoice_data": invoice_data},
            }
        )
        if not isinstance(tool_response, ToolMessage):
            raise TypeError("The reconciliation tool must return a tool message.")
        return {"messages": [tool_response]}

    def capture_reconciliation(state: InvoiceWorkflowState) -> dict[str, Any]:
        messages = state.get("messages", [])
        if not messages or not isinstance(messages[-1], ToolMessage):
            raise ValueError("The reconciliation tool did not return a result.")
        content = messages[-1].content
        if not isinstance(content, str):
            raise TypeError("The reconciliation tool must return JSON text.")
        result = ReconciliationResult.model_validate_json(content)
        return {"reconciliation_result": result.model_dump(mode="json")}

    def route_after_reconciliation(
        state: InvoiceWorkflowState,
    ) -> Literal["complete", "draft", "review"]:
        result_data = state.get("reconciliation_result")
        plan = state.get("plan")
        if result_data is None or plan is None:
            raise ValueError("Reconciliation result or workflow plan is missing.")
        result = ReconciliationResult.model_validate(result_data)
        if result.status is ReconciliationStatus.MATCHED:
            if "complete_matched_invoice" not in plan["steps"]:
                raise ValueError(
                    "Workflow plan omits automatic completion for a matched invoice."
                )
            return "complete"
        if "draft_dispute_if_review" in plan["steps"]:
            return "draft"
        return "review"

    def process_matched_payment(state: InvoiceWorkflowState) -> dict[str, Any]:
        invoice_data = state.get("invoice")
        if invoice_data is None:
            raise ValueError("Payment simulation requires a parsed invoice.")
        invoice = Invoice.model_validate(invoice_data)
        return {
            "payment_details": workflow_agents.payment_processor.process_payment(
                invoice
            )
        }

    def draft_payment_email(state: InvoiceWorkflowState) -> dict[str, Any]:
        invoice_data = state.get("invoice")
        payment_details = state.get("payment_details")
        if invoice_data is None or payment_details is None:
            raise ValueError("Payment notification requires invoice and payment data.")
        invoice = Invoice.model_validate(invoice_data)
        draft = workflow_agents.payment_email_drafter.create_draft(
            invoice,
            payment_details,
        )
        return {"payment_email_draft": draft.model_dump(mode="json")}

    def send_payment_email(state: InvoiceWorkflowState) -> dict[str, Any]:
        draft = state.get("payment_email_draft")
        if draft is None:
            raise ValueError("Payment email must be drafted before it is sent.")
        delivery = workflow_agents.email_sender.send_email(
            draft["to"],
            draft["subject"],
            draft["body"],
        )
        return {"payment_email": delivery, "workflow_status": "done"}

    def prepare_dispute_draft(state: InvoiceWorkflowState) -> dict[str, Any]:
        invoice_data = state.get("invoice")
        reconciliation_data = state.get("reconciliation_result")
        if invoice_data is None or reconciliation_data is None:
            raise ValueError("A dispute draft requires an invoice and reconciliation.")
        invoice = Invoice.model_validate(invoice_data)
        reconciliation_result = ReconciliationResult.model_validate(
            reconciliation_data
        )
        draft = workflow_agents.dispute_drafter.create_draft(
            invoice, reconciliation_result
        )
        return {"email_draft": draft.model_dump(mode="json")}

    def human_review(state: InvoiceWorkflowState) -> dict[str, Any]:
        source_document = state.get("source_document")
        if source_document is None:
            raise ValueError("Invoice processing must complete before human review.")
        reconciliation_data = state.get("reconciliation_result")
        draft = state.get("email_draft")
        if reconciliation_data is None:
            allowed_actions = ["hold", "reject"]
        else:
            result = ReconciliationResult.model_validate(reconciliation_data)
            if result.status is ReconciliationStatus.MATCHED:
                raise ValueError(
                    "Matched invoices must complete automatically without review."
                )
            if draft is not None:
                allowed_actions = ["approve_draft", "hold", "reject"]
            else:
                raise ValueError(
                    "A review draft must be created before requesting approval."
                )

        response = interrupt(
            {
                "type": "invoice_review",
                "source_document": source_document,
                "invoice": state.get("invoice"),
                "plan": state.get("plan"),
                "reconciliation_result": reconciliation_data,
                "email_draft": draft,
                "allowed_actions": allowed_actions,
            }
        )
        decision = HumanReviewDecision.model_validate(response)
        if decision.action.value not in allowed_actions:
            raise ValueError(
                f"Review action '{decision.action.value}' is not allowed "
                "for this invoice."
            )
        if (
            decision.action in {HumanReviewAction.HOLD, HumanReviewAction.REJECT}
            and not (decision.note and decision.note.strip())
        ):
            raise ValueError(
                f"A review comment is required when the action is "
                f"'{decision.action.value}'."
            )
        workflow_status = (
            "sending_dispute_email"
            if decision.action is HumanReviewAction.APPROVE_DRAFT
            else decision.action.value
        )
        return {
            "review_decision": decision.action.value,
            "review_note": decision.note,
            "workflow_status": workflow_status,
        }

    def route_after_human_review(
        state: InvoiceWorkflowState,
    ) -> Literal["send_dispute_email", "end"]:
        if state.get("review_decision") == HumanReviewAction.APPROVE_DRAFT.value:
            return "send_dispute_email"
        return "end"

    def send_approved_dispute_email(state: InvoiceWorkflowState) -> dict[str, Any]:
        invoice_data = state.get("invoice")
        draft = state.get("email_draft")
        if invoice_data is None or draft is None:
            raise ValueError("Approved dispute email is missing its invoice or draft.")
        invoice = Invoice.model_validate(invoice_data)
        delivery = workflow_agents.email_sender.send_email(
            f"{invoice.supplier_id.lower()}@suppliers.example",
            draft["subject"],
            draft["body"],
        )
        return {
            "dispute_email_delivery": delivery,
            "workflow_status": "dispute_sent",
        }

    builder = StateGraph(InvoiceWorkflowState)
    builder.add_node("process_source", process_source)
    builder.add_node("plan_reconciliation", plan_reconciliation)
    builder.add_node("matching_agent", call_matching_agent)
    builder.add_node("execute_matching_tool", execute_matching_tool)
    builder.add_node("capture_reconciliation", capture_reconciliation)
    builder.add_node("process_matched_payment", process_matched_payment)
    builder.add_node("draft_payment_email", draft_payment_email)
    builder.add_node("send_payment_email", send_payment_email)
    builder.add_node("prepare_dispute_draft", prepare_dispute_draft)
    builder.add_node("human_review", human_review)
    builder.add_node("send_approved_dispute_email", send_approved_dispute_email)
    builder.add_edge(START, "process_source")
    builder.add_edge("process_source", "plan_reconciliation")
    builder.add_conditional_edges(
        "plan_reconciliation",
        route_after_plan,
        {"match": "matching_agent", "review": "human_review"},
    )
    builder.add_conditional_edges(
        "matching_agent",
        route_after_matching_agent,
        {"execute": "execute_matching_tool"},
    )
    builder.add_edge("execute_matching_tool", "capture_reconciliation")
    builder.add_conditional_edges(
        "capture_reconciliation",
        route_after_reconciliation,
        {
            "complete": "process_matched_payment",
            "draft": "prepare_dispute_draft",
            "review": "human_review",
        },
    )
    builder.add_edge("process_matched_payment", "draft_payment_email")
    builder.add_edge("draft_payment_email", "send_payment_email")
    builder.add_edge("send_payment_email", END)
    builder.add_edge("prepare_dispute_draft", "human_review")
    builder.add_conditional_edges(
        "human_review",
        route_after_human_review,
        {
            "send_dispute_email": "send_approved_dispute_email",
            "end": END,
        },
    )
    builder.add_edge("send_approved_dispute_email", END)
    return builder.compile(checkpointer=saver)
