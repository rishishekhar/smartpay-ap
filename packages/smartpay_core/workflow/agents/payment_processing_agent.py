"""Define payment processing with a simulation-only implementation."""

from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4

from packages.smartpay_core.domain.entities.invoice import Invoice


class PaymentProcessingAgent(Protocol):
    def process_payment(self, invoice: Invoice) -> dict[str, str]: ...


class SimulatedPaymentProcessingAgent:
    def process_payment(self, invoice: Invoice) -> dict[str, str]:
        return {
            "status": "Completed (simulated; no funds transferred)",
            "transaction_number": f"DEMO-TXN-{uuid4().hex[:10].upper()}",
            "bank": "Acme Demo Bank",
            "account": "Business checking ****4821",
            "method": "ACH (simulated)",
            "amount": str(invoice.total_amount),
            "currency": invoice.currency,
            "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
