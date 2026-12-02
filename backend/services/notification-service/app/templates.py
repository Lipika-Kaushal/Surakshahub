"""Notification text per event type (NOTIF-01). Only fields listed in docs/event-catalog.md."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

Template = Callable[[dict[str, Any]], tuple[str, str]]

TEMPLATES: dict[str, Template] = {
    "user.registered": lambda d: (
        "Welcome to SurakshaHub",
        f"Hi {d.get('full_name', 'there')}, your account is ready. Compare plans and get covered.",
    ),
    "policy.issued": lambda d: (
        "Your policy is active",
        f"{d['product_name']} policy {d['policy_number']} is active from {d['start_date']} "
        f"to {d['end_date']}. Premium paid: INR {d['premium_amount']}.",
    ),
    "policy.cancelled": lambda d: (
        "Policy cancelled",
        f"Your policy {d['policy_id'][:8]} has been cancelled.",
    ),
    "payment.completed": lambda d: (
        "Payment received",
        f"We received INR {d['amount']} via {d['method']}. Your policy will be issued shortly.",
    ),
    "payment.failed": lambda d: (
        "Payment failed",
        f"Your payment of INR {d['amount']} via {d['method']} failed. Please try again.",
    ),
}
