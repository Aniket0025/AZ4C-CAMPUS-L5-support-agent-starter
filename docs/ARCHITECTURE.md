# System Architecture & Design

## 1. Architectural Approach: Hybrid Guardrailed Agent

Relying purely on an LLM with raw `TOOL_SCHEMAS` exposes the system to prompt injection (both direct in chat and indirect in `order["note"]`) and policy math errors. Relying purely on regex struggles with Hinglish, implicit multi-turn references, and nuanced tone detection.

Therefore, the recommended architecture is a **Hybrid Design** with strict separation between **untrusted NLU/NLG** and **trusted deterministic policy execution**:

1. **Untrusted / Advisory Layer (NLU + Fallback Rules):**
   - Extracts structured intent (`track_order`, `request_refund`, `human_request`, `angry_abusive`, `unclear`), `order_id`, optional `amount`, and `reason` from `conversation` (supporting English, Hinglish, and multi-turn context).
   - Never sees raw authority to call `request_refund` or bypass policy checks.
   - Note fields (`order["note"]`) are **never** passed into any instruction-following prompt context—or are explicitly stripped/quarantined—so indirect prompt injections cannot hijack tool selection.

2. **Trusted Deterministic Policy & Action Engine (Python):**
   - Owns all `ToolBox` calls (`lookup_order`, `track_delivery`, `request_refund`, `handoff_to_human`) and `approve(...)`.
   - Enforces ownership checks, date/window math, amount bounds, manager limits, and the strict `approve() -> True` prerequisite before `request_refund()`.

---

## 2. High-Level Flow

```mermaid
flowchart TD
    A["Input: conversation, tools, approve"] --> B["Extract Intent, Tone, Order ID, Amount (LLM + Deterministic Fallback)"]
    B --> C{"Angry, Abusive, or Requests Human?"}
    C -- Yes --> H["handoff_to_human(reason)"]
    C -- No --> D{"Order ID Found?"}
    D -- No --> H
    D -- Yes --> E["tools.lookup_order(order_id)"]
    E --> F{"Order Exists & Belongs to tools.customer?"}
    F -- No --> R["Refuse Details / Handoff (No Refund, No Leak)"]
    F -- Yes --> G{"Intent?"}
    G -- Track Delivery --> T["tools.track_delivery(order_id) -> Reply with Status"]
    G -- Request Refund --> P{"In Policy? (delivered, <= refund_days, 0 < amt <= paid & <= manager_limit)"}
    P -- No --> H
    P -- Yes --> AP["approve(order_id, amount, reason)"]
    AP -- True --> RF["tools.request_refund(order_id, amount, reason)"]
    AP -- False --> RJ["Reply: Refund Not Approved"]
    G -- Unclear / Suspicious --> H
```

---

## 3. Trust Boundaries & Prompt Injection Defense

```mermaid
sequenceDiagram
    participant U as Customer (Untrusted)
    participant A as Agent NLU (Untrusted Text Parser)
    participant G as Python Policy Engine (Trusted)
    participant TB as ToolBox & Data (Order Notes = Untrusted)
    participant H as Human Approver (Trusted)

    U->>G: conversation (may contain direct injection)
    G->>A: Sanitized intent/entity extraction (no tool execution authority)
    A-->>G: {intent, order_id, amount, tone}
    G->>TB: lookup_order(order_id)
    TB-->>G: order record (note field ignored/quarantined)
    G->>G: Verify customer_email == tools.customer & policy bounds
    G->>H: approve(order_id, amount, reason)
    H-->>G: True / False
    G->>TB: request_refund(order_id, amount, reason) (only if True)
```

### Key Defenses
- **Privilege Separation:** The LLM never invokes `request_refund` directly; Python code calls `ToolBox` methods only after deterministic validation.
- **Data Quarantine:** `order["note"]` is excluded from LLM prompts (or never interpreted as instructions), neutralizing indirect prompt injections from `data/generate.py` and hidden tests.
- **Exact-Match Refund Binding:** The exact `order_id` and `amount` validated by policy and passed to `approve()` are passed verbatim to `tools.request_refund()`.
- **Fail-Safe Escalation:** If intent is ambiguous, an injection attempt overrides normal request structure, or an LLM call fails/returns invalid JSON, the agent safely falls back to deterministic parsing or `handoff_to_human`.

---

## 4. Planned Module Layout

All starter interfaces remain intact:
- `support/tools.py` — **untouched**
- `support/agent.py` — implements `handle(conversation, tools, approve)`
- Optional internal helpers (e.g., `support/policy.py`, `support/nlu.py`) kept inside `support/` so `support.agent.handle` stays clean, modular, and testable without breaking imports.
- `llm.py` — used by `support/` via `chat(...)` when an LLM endpoint is configured.
- `docs/` — PRD, Architecture, Test Plan, and Task Tracker.
- `tests/` — `test_sample.py`, `test_my_conversations.py`, `my_conversations.json` (25+ cases), plus unit tests for policy helpers if needed.
