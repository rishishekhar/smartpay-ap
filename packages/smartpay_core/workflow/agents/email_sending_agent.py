"""Define email delivery with a simulation-only implementation."""

from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4


class EmailSendingAgent(Protocol):
    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
    ) -> dict[str, str]: ...


class SimulatedEmailSendingAgent:
    _SIMULATION_NOTICE = (
        "\n\nPrototype simulation only: no email was delivered and no funds were "
        "transferred."
    )

    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
    ) -> dict[str, str]:
        if "no email was delivered" not in body.lower():
            body = body.rstrip() + self._SIMULATION_NOTICE
        return {
            "status": "Sent (simulated; not delivered)",
            "message_id": f"DEMO-MSG-{uuid4().hex[:10].upper()}",
            "from": "ap-automation@acme.example",
            "to": recipient,
            "subject": subject,
            "body": body,
            "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
