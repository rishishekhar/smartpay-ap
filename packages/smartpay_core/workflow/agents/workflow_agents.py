"""Bundle specialist workflow agents and provide their mock/Ollama factories."""

from dataclasses import dataclass

from packages.smartpay_core.workflow.agents.dispute_drafting_agent import (
    DisputeDraftingAgent,
    MockDisputeDraftingAgent,
    OllamaDisputeDraftingAgent,
)
from packages.smartpay_core.workflow.agents.email_sending_agent import (
    EmailSendingAgent,
    SimulatedEmailSendingAgent,
)
from packages.smartpay_core.workflow.agents.planner_agent import (
    MockPlannerAgent,
    OllamaPlannerAgent,
    PlannerAgent,
)
from packages.smartpay_core.workflow.agents.payment_email_drafting_agent import (
    MockPaymentEmailDraftingAgent,
    OllamaPaymentEmailDraftingAgent,
    PaymentEmailDraftingAgent,
)
from packages.smartpay_core.workflow.agents.payment_processing_agent import (
    PaymentProcessingAgent,
    SimulatedPaymentProcessingAgent,
)
from packages.smartpay_core.workflow.agents.reconciliation_agent import (
    MockReconciliationAgent,
    OllamaReconciliationAgent,
    ReconciliationAgent,
)


@dataclass(frozen=True)
class InvoiceWorkflowAgents:
    planner: PlannerAgent
    reconciliation: ReconciliationAgent
    dispute_drafter: DisputeDraftingAgent
    payment_email_drafter: PaymentEmailDraftingAgent
    email_sender: EmailSendingAgent
    payment_processor: PaymentProcessingAgent


def create_ollama_workflow_agents(
    model: str | None = None,
) -> InvoiceWorkflowAgents:
    return InvoiceWorkflowAgents(
        planner=OllamaPlannerAgent(model),
        reconciliation=OllamaReconciliationAgent(model),
        dispute_drafter=OllamaDisputeDraftingAgent(model),
        payment_email_drafter=OllamaPaymentEmailDraftingAgent(model),
        email_sender=SimulatedEmailSendingAgent(),
        payment_processor=SimulatedPaymentProcessingAgent(),
    )


def create_mock_workflow_agents() -> InvoiceWorkflowAgents:
    return InvoiceWorkflowAgents(
        planner=MockPlannerAgent(),
        reconciliation=MockReconciliationAgent(),
        dispute_drafter=MockDisputeDraftingAgent(),
        payment_email_drafter=MockPaymentEmailDraftingAgent(),
        email_sender=SimulatedEmailSendingAgent(),
        payment_processor=SimulatedPaymentProcessingAgent(),
    )
