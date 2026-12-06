"""D2 submission entry point for synthetic invoice reconciliation evaluation."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from packages.smartpay_core.reconciliation.evaluation.evaluator import (
    evaluate_reconciliation_cases,
)


_MODEL_DESCRIPTION: dict[str, Any] = {
    "type": "deterministic rule-based reconciliation baseline",
    "trained": False,
    "checks": [
        "purchase order exists and its number matches the invoice",
        "supplier identifiers and currencies match",
        "invoice line prices match purchase-order lines",
        "goods receipts reference the purchase order",
        "received quantities cover invoiced quantities",
    ],
}


def main() -> None:
    project_root = Path(__file__).resolve().parent
    report = evaluate_reconciliation_cases(project_root)
    print(
        json.dumps(
            {
                "deliverable": "D2",
                "model": _MODEL_DESCRIPTION,
                "evaluation": asdict(report),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
