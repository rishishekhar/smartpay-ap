"""Plan allowed invoice-workflow steps with Ollama or a mock planner."""

import json
from typing import Literal, Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.workflow.agents.ollama_model import (
    create_ollama_chat_model,
)


WorkflowStep = Literal[
    "match_invoice",
    "draft_dispute_if_review",
    "complete_matched_invoice",
    "human_review_if_needed",
]


class ReconciliationPlan(BaseModel):
    steps: list[WorkflowStep] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=1000)


class PlannerAgent(Protocol):
    def plan_reconciliation(
        self,
        invoice: Invoice | None,
        ingestion_failure_reason: str | None,
    ) -> ReconciliationPlan: ...


class OllamaPlannerAgent:
    def __init__(self, model: str | None = None):
        self._json_model = create_ollama_chat_model(model).bind(format="json")

    def plan_reconciliation(
        self,
        invoice: Invoice | None,
        ingestion_failure_reason: str | None,
    ) -> ReconciliationPlan:
        expected_steps: list[WorkflowStep] = (
            [
                "match_invoice",
                "draft_dispute_if_review",
                "complete_matched_invoice",
                "human_review_if_needed",
            ]
            if invoice is not None
            else ["human_review_if_needed"]
        )
        response = self._json_model.invoke(
            [
                SystemMessage(
                    content=(
                        "You are the planning agent in a controlled accounts "
                        "payable workflow. Return exactly one JSON object with "
                        "a 'steps' array of strings and a 'rationale' string. "
                        "Copy the required steps exactly, in order. Do not make "
                        "step objects, add keys, or omit rationale. Example "
                        'shape: {"steps":["match_invoice"],"rationale":"Check '
                        'the invoice against references."} Do not make payment '
                        "or email-sending decisions."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "invoice_available": invoice is not None,
                            "invoice_number": (
                                invoice.invoice_number if invoice is not None else None
                            ),
                            "ingestion_failure_reason": ingestion_failure_reason,
                            "required_steps": expected_steps,
                        }
                    )
                ),
            ]
        )
        if not isinstance(response.content, str):
            raise TypeError("Ollama planner response must contain JSON text.")
        plan = ReconciliationPlan.model_validate_json(response.content)
        if plan.steps != expected_steps:
            raise ValueError(
                "Ollama planner returned an unsupported reconciliation plan."
            )
        return plan


class MockPlannerAgent:
    def plan_reconciliation(
        self,
        invoice: Invoice | None,
        ingestion_failure_reason: str | None,
    ) -> ReconciliationPlan:
        del ingestion_failure_reason
        if invoice is None:
            return ReconciliationPlan(
                steps=["human_review_if_needed"],
                rationale="The source has no validated invoice to reconcile.",
            )
        return ReconciliationPlan(
            steps=[
                "match_invoice",
                "draft_dispute_if_review",
                "complete_matched_invoice",
                "human_review_if_needed",
            ],
            rationale=(
                "Match the invoice, complete clean matches, and pause for human "
                "review when checks need attention."
            ),
        )
