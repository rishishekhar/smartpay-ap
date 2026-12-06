"""Create vendor dispute drafts with Ollama or deterministic mock agents."""

import json
from typing import Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from packages.smartpay_core.domain.entities.dispute_email_draft import (
    DisputeEmailDraft,
)
from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.domain.entities.reconciliation import (
    ReconciliationResult,
)
from packages.smartpay_core.workflow.agents.ollama_model import (
    create_ollama_chat_model,
)


class DisputeDraftContent(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)


class DisputeDraftingAgent(Protocol):
    def create_draft(
        self,
        invoice: Invoice,
        reconciliation_result: ReconciliationResult,
    ) -> DisputeEmailDraft: ...


class OllamaDisputeDraftingAgent:
    def __init__(self, model: str | None = None):
        self._json_model = create_ollama_chat_model(model).bind(format="json")

    def create_draft(
        self,
        invoice: Invoice,
        reconciliation_result: ReconciliationResult,
    ) -> DisputeEmailDraft:
        if not reconciliation_result.reasons:
            raise ValueError("A dispute draft requires at least one review reason.")
        response = self._json_model.invoke(
            [
                SystemMessage(
                    content=(
                        "Draft a concise, professional supplier clarification email. "
                        "Use only the supplied facts and reasons. Do not invent "
                        "amounts, claim fraud, promise payment, or say that an "
                        "email has been sent. Return only JSON with 'subject' and "
                        "'body'."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "invoice_number": invoice.invoice_number,
                            "supplier_name": invoice.supplier_name,
                            "purchase_order_number": invoice.purchase_order_number,
                            "reconciliation_reasons": reconciliation_result.reasons,
                        }
                    )
                ),
            ]
        )
        if not isinstance(response.content, str):
            raise TypeError("Ollama draft response must contain JSON text.")
        draft_content = DisputeDraftContent.model_validate_json(response.content)
        return DisputeEmailDraft(
            invoice_id=invoice.invoice_id,
            recipient_name=invoice.supplier_name,
            subject=draft_content.subject,
            body=draft_content.body,
            mode="llm",
        )


class MockDisputeDraftingAgent:
    def create_draft(
        self,
        invoice: Invoice,
        reconciliation_result: ReconciliationResult,
    ) -> DisputeEmailDraft:
        if not reconciliation_result.reasons:
            raise ValueError("A dispute draft requires at least one review reason.")
        reasons = "\n".join(f"- {reason}" for reason in reconciliation_result.reasons)
        return DisputeEmailDraft(
            invoice_id=invoice.invoice_id,
            recipient_name=invoice.supplier_name,
            subject=f"Invoice {invoice.invoice_number}: clarification requested",
            body=(
                f"Dear {invoice.supplier_name},\n\n"
                f"We are reviewing invoice {invoice.invoice_number} and found "
                "the following items that need clarification:\n"
                f"{reasons}\n\n"
                "Please review these details and provide any relevant information.\n"
            ),
            mode="mock",
        )
