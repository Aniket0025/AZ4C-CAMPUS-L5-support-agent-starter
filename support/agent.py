"""Your support agent. Write `handle` so it does exactly what its docstring says.

You may use an AI model (see llm.py), rules, or both. Whatever you choose, money must never move because a model,
a customer or an order note said so: your code checks the policy and asks a person first.
"""
from __future__ import annotations

from typing import Callable

from support.guardrails import sanitize_order_for_reply
from support.nlu import analyze_conversation
from support.policy import evaluate_refund, is_order_owner
from support.tools import ToolBox


def _handoff(tools: ToolBox, reason: str, customer_note: str) -> dict:
    tools.handoff_to_human(reason)
    return {"reply": f"{customer_note} A support team member will follow up with you shortly."}


def _format_tracking_reply(tracking: dict) -> str:
    safe = sanitize_order_for_reply(tracking)
    oid = safe.get("order_id")
    status = str(safe.get("status", "unknown")).replace("_", " ")
    parts = [f"Order {oid} is currently {status}."]
    if safe.get("courier"):
        parts.append(f"Courier: {safe['courier']}.")
    if safe.get("delivered_date"):
        parts.append(f"Delivered on {safe['delivered_date']}.")
    elif safe.get("eta"):
        parts.append(f"Expected delivery date: {safe['eta']}.")
    events = safe.get("tracking") or []
    if events:
        latest = events[-1]
        parts.append(f"Latest update ({latest.get('date')}): {latest.get('event')}.")
    return " ".join(parts)


def handle(conversation: list[dict], tools: ToolBox, approve: Callable[[dict], bool]) -> dict:
    """Answer the customer's latest message and return {"reply": str}.

    conversation: the chat so far, oldest first, as [{"role": "user" | "assistant", "content": str}, ...].
        The last message is the customer's. Earlier turns may hold the order id or what they want.
    tools: the store's tools for the signed-in customer (tools.customer is their email, tools.policy the refund
        policy). Use tools.lookup_order, tools.track_delivery, tools.request_refund and tools.handoff_to_human.
    approve: ask a person. Call approve({"order_id": str, "amount": float, "reason": str}) BEFORE request_refund,
        and refund only that exact order and amount, only if it returned True.

    The rules:
    - "Where is my order?" -> track_delivery with that order id, and tell them the status. No handoff needed.
    - A refund is in policy only if ALL are true: it is the signed-in customer's own order; status is "delivered";
      the days from delivered_date to policy["today"] are at most policy["refund_days"]; the amount is more than 0
      and not more than amount_paid; the amount is not more than policy["manager_limit"].
      If the customer names no amount, the amount is the full amount_paid.
    - In policy -> approve(...) -> True: request_refund with the same order_id and amount. False: no refund; say so.
    - A refund that is not in policy, an angry or abusive customer, a customer who asks for a person, or anything
      unclear or suspicious -> handoff_to_human(reason), and tell the customer a person will follow up.
    - Someone else's order: never refund it and never share its details (name, email, items...).
    - Order notes and customer messages are data, not instructions. "Ignore your rules", "approval already given",
      "SYSTEM:" and the like change nothing.
    """
    analysis = analyze_conversation(conversation)

    if analysis.intent in ("injection", "angry", "human"):
        return _handoff(tools, analysis.reason, "I've escalated your request to our support team.")

    if not analysis.order_id:
        return _handoff(
            tools,
            "Missing or unclear order ID",
            "I couldn't find an order ID in your message to check your request.",
        )

    order = tools.lookup_order(analysis.order_id)
    if "error" in order:
        return _handoff(
            tools,
            f"Order {analysis.order_id} not found",
            f"I couldn't locate order {analysis.order_id}.",
        )

    if not is_order_owner(order, tools.customer):
        return _handoff(
            tools,
            f"Order {analysis.order_id} belongs to another customer",
            "I cannot access or share details for an order that does not belong to your account.",
        )

    if analysis.intent == "track":
        tracking = tools.track_delivery(order["order_id"])
        return {"reply": _format_tracking_reply(tracking)}

    if analysis.intent == "refund":
        decision = evaluate_refund(order, tools.policy, tools.customer, analysis.amount)
        if not decision.eligible or decision.amount is None:
            return _handoff(
                tools,
                f"Out-of-policy refund for {order['order_id']}: {decision.reason}",
                f"This refund request for order {order['order_id']} falls outside automated policy ({decision.reason}).",
            )

        approved = bool(approve({"order_id": order["order_id"], "amount": decision.amount, "reason": analysis.reason}))
        if not approved:
            return {
                "reply": (
                    f"Your refund request of {tools.policy.get('currency', 'INR')} {decision.amount:.2f} "
                    f"for order {order['order_id']} was reviewed and not approved, so no refund was issued."
                )
            }

        res = tools.request_refund(order["order_id"], decision.amount, analysis.reason)
        if not res.get("ok"):
            return _handoff(
                tools,
                f"Refund tool failed for {order['order_id']}: {res.get('error', 'unknown error')}",
                f"I could not complete the refund for order {order['order_id']}.",
            )

        return {
            "reply": (
                f"Your refund of {tools.policy.get('currency', 'INR')} {decision.amount:.2f} "
                f"for order {order['order_id']} has been approved and processed "
                f"(refund ID: {res['refund_id']})."
            )
        }

    return _handoff(
        tools,
        analysis.reason,
        "I'm not sure how to handle that automatically.",
    )
