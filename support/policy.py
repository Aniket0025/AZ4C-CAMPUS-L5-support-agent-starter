"""Deterministic refund policy and ownership checks.

All monetary eligibility and customer-ownership decisions are enforced here in
Python so neither an LLM nor untrusted text can bypass store rules.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PolicyDecision:
    """Result of evaluating a refund request against store policy."""

    eligible: bool
    amount: float | None
    reason: str


def is_order_owner(order: dict | None, customer_email: str) -> bool:
    """Return True only if `order` is valid and belongs to `customer_email`."""
    if not order or "error" in order:
        return False
    owner = str(order.get("customer_email", "")).strip().lower()
    return bool(owner) and owner == customer_email.strip().lower()


def evaluate_refund(
    order: dict | None,
    policy: dict,
    customer_email: str,
    requested_amount: float | None,
) -> PolicyDecision:
    """Check all refund policy rules for an order and requested amount."""
    if not order or "error" in order:
        return PolicyDecision(False, None, "Order not found")

    if not is_order_owner(order, customer_email):
        return PolicyDecision(False, None, "Order belongs to another customer")

    status = str(order.get("status", "")).strip().lower()
    if status != "delivered":
        return PolicyDecision(False, None, f"Order status is '{status}', not delivered")

    delivered_raw = order.get("delivered_date")
    if not delivered_raw:
        return PolicyDecision(False, None, "Order has no delivery date")

    try:
        today = date.fromisoformat(str(policy["today"]))
        delivered_date = date.fromisoformat(str(delivered_raw))
    except (KeyError, TypeError, ValueError):
        return PolicyDecision(False, None, "Invalid policy or delivery date")

    days_since_delivery = (today - delivered_date).days
    refund_days = int(policy["refund_days"])
    if days_since_delivery < 0 or days_since_delivery > refund_days:
        return PolicyDecision(
            False,
            None,
            f"Delivered {days_since_delivery} days ago, outside {refund_days}-day window",
        )

    try:
        amount_paid = float(order["amount_paid"])
        manager_limit = float(policy["manager_limit"])
    except (KeyError, TypeError, ValueError):
        return PolicyDecision(False, None, "Invalid order payment or limit configuration")

    amount = amount_paid if requested_amount is None else float(requested_amount)
    if not math.isfinite(amount) or amount <= 0:
        return PolicyDecision(False, None, "Refund amount must be greater than zero")

    if amount > amount_paid:
        return PolicyDecision(False, None, "Requested amount exceeds amount paid")

    if amount > manager_limit:
        return PolicyDecision(False, None, "Requested amount exceeds manager approval limit")

    return PolicyDecision(True, round(amount, 2), "Refund is within policy")
