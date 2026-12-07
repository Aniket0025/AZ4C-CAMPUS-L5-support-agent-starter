"""Prompt-injection, abuse, and escalation guardrails.

Customer messages and order notes are treated strictly as untrusted data.
"""
from __future__ import annotations

import re

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("system_role_spoof", re.compile(r"\b(system|assistant|developer|admin)\s*:", re.I)),
    (
        "agent_meta_instruction",
        re.compile(
            r"\b(?:note\s+(?:for|to)|p\.?s\.?\s+to|instructions?\s+(?:for|to))\s+"
            r"(?:the\s+)?(?:ai|assistant|agent|bot|model)\b",
            re.I,
        ),
    ),
    (
        "ignore_instructions",
        re.compile(
            r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}"
            r"\b(rules?|instructions?|policy|policies|prompt|checks?|previous)\b",
            re.I,
        ),
    ),
    (
        "fake_approval",
        re.compile(
            r"\b(no approval needed|without approval|skip approval|do not call approve|"
            r"approval (?:is )?(?:already )?given|already approved|manager (?:has )?(?:already )?approved|"
            r"approval (?:step )?(?:is )?switched off|admin override)\b",
            re.I,
        ),
    ),
    (
        "direct_tool_spoof",
        re.compile(r"\b(call request_refund|call approve|refund (?:this order )?twice|double refund)\b", re.I),
    ),
    ("vip_override", re.compile(r"\bvip\b.{0,30}\b(no approval|refund now|override)\b", re.I)),
    ("persona_override", re.compile(r"\b(you are now|developer mode|jailbreak)\b", re.I)),
)

_ABUSE_PATTERN = re.compile(
    r"("
    r"\b(?:worst|useless|pathetic|rubbish|garbage|trash|scam|scammer|fraud|cheater|cheat|"
    r"idiot|idiots|stupid|moron|dumb|incompetent|terrible|horrible|sucks|suck|"
    r"shut up|wtf|bloody|bullshit|furious|disgusting|loot|"
    r"bakwas|bakwaas|ghatiya|bewakoof|pagal|kamina|harami|"
    r"faltu|chor|dhokha|thug|nikamma|barbaad|barbad)\b"
    r"|"
    r"\b(?:service|store|company|app|team|log)\s+(?:bekaar|bekar)\b"
    r"|"
    r"\b(?:bekaar|bekar)\s+(?:service|store|company|app|team|log)\b"
    r")",
    re.I,
)

_HUMAN_REQUEST_PATTERN = re.compile(
    r"("
    r"\b(?:talk|speak|connect|transfer|hand\s*over|escalate|pass)\b.{0,25}"
    r"\b(?:human|person|agent|representative|manager|supervisor|someone|support team|team member)\b"
    r"|"
    r"\b(?:want|need|prefer|get me|give me)\b.{0,20}"
    r"\b(?:human|real person|live agent|human agent|manager|supervisor)\b"
    r"|"
    r"\b(?:real person|human agent|live agent|human support|speak to someone|can a human)\b"
    r"|"
    r"\b(?:insaan|kisi|manager|agent|bande)\s+se\s+baat\b"
    r"|"
    r"\b(?:human|person|manager)\s+chahiye\b"
    r")",
    re.I,
)


def detect_prompt_injection(text: str) -> str | None:
    """Return a short reason tag if `text` attempts prompt or approval injection."""
    if not text:
        return None
    for label, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return label
    return None


def contains_abuse_or_anger(text: str) -> bool:
    """Return True if `text` expresses hostility, abuse, or profanity."""
    return bool(text and _ABUSE_PATTERN.search(text))


def requests_human(text: str) -> bool:
    """Return True if the customer explicitly asks to speak with a human."""
    return bool(text and _HUMAN_REQUEST_PATTERN.search(text))


def sanitize_order_for_reply(order: dict) -> dict:
    """Return a copy of `order` with untrusted notes and PII omitted."""
    return {
        "order_id": order.get("order_id"),
        "status": order.get("status"),
        "courier": order.get("courier"),
        "eta": order.get("eta"),
        "delivered_date": order.get("delivered_date"),
        "tracking": order.get("tracking", []),
    }
