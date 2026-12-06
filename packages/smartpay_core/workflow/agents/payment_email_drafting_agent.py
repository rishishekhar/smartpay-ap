"""Draft payment notifications with Ollama or deterministic mock agents."""

import json
from typing import Literal, Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from packages.smartpay_core.domain.entities.invoice import Invoice
from packages.smartpay_core.workflow.agents.ollama_model import (
    create_ollama_chat_model,
)


class PaymentEmailDraft(BaseModel):
    to: str
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=3000)
    mode: Literal["llm", "mock"]


class PaymentEmailDraftContent(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=3000)


class PaymentEmailDraftingAgent(Protocol):
    def create_draft(
        self,
        invoice: Invoice,
        payment_details: dict[str, str],
    ) -> PaymentEmailDraft: ...


class OllamaPaymentEmailDraftingAgent:
    def __init__(self, model: str | None = None):
        self._json_model = create_ollama_chat_model(model).bind(format="json")

    def create_draft(
        self,
        invoice: Invoice,
        payment_details: dict[str, str],
    ) -> PaymentEmailDraft:
        response = self._json_model.invoke(
            [
                SystemMessage(
                    content=(
                        "Draft a concise supplier payment notification using only "
                        "the supplied invoice and payment facts. This is a demo "
                        "simulation: explicitly state that no real email was "
                        "delivered and no funds were transferred. Do not invent "
                        "details. Return JSON with only 'subject' and 'body'."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "invoice_number": invoice.invoice_number,
                            "supplier_name": invoice.supplier_name,
                            "amount": payment_details["amount"],
                            "currency": payment_details["currency"],
                            "transaction_number": payment_details[
                                "transaction_number"
                            ],
                        }
                    )
                ),
            ]
        )
        if not isinstance(response.content, str):
            raise TypeError("Ollama payment email response must contain JSON text.")
        content = PaymentEmailDraftContent.model_validate_json(response.content)
        return PaymentEmailDraft(
            to=f"{invoice.supplier_id.lower()}@suppliers.example",
            subject=content.subject,
            body=(
                content.body.rstrip()
                + "\n\nPrototype simulation only: no email was delivered and "
                "no funds were transferred."
            ),
            mode="llm",
        )


class MockPaymentEmailDraftingAgent:
    def create_draft(
        self,
        invoice: Invoice,
        payment_details: dict[str, str],
    ) -> PaymentEmailDraft:
        return PaymentEmailDraft(
            to=f"{invoice.supplier_id.lower()}@suppliers.example",
            subject=f"Payment notification for invoice {invoice.invoice_number}",
            body=(
                f"Hello {invoice.supplier_name},\n\n"
                f"The prototype recorded payment for invoice "
                f"{invoice.invoice_number} in the amount of "
                f"{payment_details['currency']} {payment_details['amount']}.\n"
                f"Demo transaction number: "
                f"{payment_details['transaction_number']}.\n\n"
                "This is a simulation only. No email was delivered and no funds "
                "were transferred."
            ),
            mode="mock",
        )
