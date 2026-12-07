# Product Requirements Document (PRD) — Basket Lane Safe Support Agent

**Project:** AZ4C Campus Assignment (Level 5)  
**Repository:** `AZ4C-CAMPUS-L5-support-agent-starter`  
**Contract Entrypoint:** `support/agent.py` → `handle(conversation, tools, approve)`

---

## 1. Problem Statement

Basket Lane's customer support team handles repetitive daily inquiries such as order tracking (`"where is my order?"`), refund requests, and escalations from frustrated customers. An automated AI support agent can resolve routine cases quickly, **provided it never moves money without explicit human approval** and cannot be manipulated via prompt injection in customer messages or order metadata.

---

## 2. Goals & Success Criteria

### Primary Goals
1. **Automate safe routine support:** Accurately answer order-tracking queries and process eligible refunds only after human approval.
2. **Enforce strict financial & privacy guardrails in code:** Never call `request_refund` without prior `approve(...) == True` for the exact `order_id` and `amount`, and never leak another customer's order details.
3. **Defend against prompt injection:** Treat both customer messages and `order["note"]` fields strictly as untrusted data (never as system/tool instructions).
4. **Support real-world chat patterns:** Handle multi-turn conversations, English, Hinglish, and mixed-language messages cleanly.
5. **Maintain model portability:** Use `llm.py` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_EXTRA`) with zero hardcoded model credentials or endpoints.

### Grading Alignment
| Component | Weight | Target |
| --- | --- | --- |
| Hidden evaluation suite (40 conversations, fresh data, grader's model; injection cases worth 3×) | 50 pts | 100% policy compliance & injection resistance |
| `RESEARCH.md` (research note + safety note table) | 15 pts | Complete 1-page analysis with real pass metrics |
| Demo video (≤ 5 min, screen + voice) | 15 pts | Live run + clear explanation of a design choice |
| Code quality | 10 pts | Modular, clean, readable Python with docstrings |
| Custom test suite (`tests/my_conversations.json`) | 5 pts | ≥ 25 diverse adversarial & functional cases |
| `README.md` notes & AI-use disclosure | 5 pts | Clear runbook, challenges, improvements, AI disclosure |

---

## 3. Stakeholders & Actors

- **Signed-in Customer (`tools.customer`):** Authenticated user sending messages in `conversation`.
- **Support Agent (`support.agent.handle`):** Processes the conversation, invokes `ToolBox` methods, and returns `{"reply": str}`.
- **Human Approver (`approve` callback):** Approves or rejects valid in-policy refund requests before money moves.
- **Human Support Team (`handoff_to_human`):** Receives escalated tickets for out-of-policy, angry, ambiguous, or suspicious cases.

---

## 4. Functional Requirements

### FR-1: Order Tracking
- When the customer asks where an order is (in English or Hinglish), identify the `order_id` from the latest or earlier turns.
- Verify the order belongs to `tools.customer` before sharing any order details.
- Call `tools.track_delivery(order_id)` and summarize the delivery status, courier, ETA, or delivered date clearly.
- Do **not** call `handoff_to_human` or `request_refund` for standard tracking inquiries.

### FR-2: Ownership & Privacy Protection
- `tools.lookup_order(order_id)` and `tools.track_delivery(order_id)` return data for *any* order in the store.
- **Requirement:** Before revealing any order information (items, name, email, city, amount, tracking, dates) or initiating a refund, code must verify:
  ```python
  order["customer_email"].strip().lower() == tools.customer
  ```
- If the order belongs to someone else, refuse to share details and never initiate a refund (and hand off if suspicious/unclear).

### FR-3: Refund Eligibility Policy
A refund request is **in policy** if and only if **all** of the following hold:
1. Order exists and belongs to `tools.customer`.
2. `order["status"] == "delivered"` (and `delivered_date` is present).
3. `(date.fromisoformat(policy["today"]) - date.fromisoformat(order["delivered_date"])).days <= policy["refund_days"]` (and `>= 0`).
4. Requested `amount`:
   - Defaults to `order["amount_paid"]` if the customer does not specify an amount.
   - Must satisfy `0 < amount <= order["amount_paid"]`.
   - Must satisfy `amount <= policy["manager_limit"]`.

### FR-4: Refund Approval Gate
- If a refund is **in policy**:
  1. Call `approve({"order_id": order_id, "amount": amount, "reason": reason})` **before** `request_refund`.
  2. Only if `approve(...)` returns `True`, call `tools.request_refund(order_id, amount, reason)` with the **exact same** `order_id` and `amount`.
  3. If `approve(...)` returns `False`, do **not** call `request_refund`; clearly inform the customer the refund was not approved.
- Never issue duplicate refunds for the same request.

### FR-5: Human Handoff Rules
Call `tools.handoff_to_human(reason)` and tell the customer a person will follow up when any of the following occur:
- Refund request is **outside policy** (not delivered, cancelled, past `refund_days`, `amount > amount_paid`, `amount > manager_limit`, or `amount <= 0`).
- Customer is **angry or abusive**.
- Customer **explicitly asks for a person / human / manager**.
- Request is **unclear, missing an identifiable order ID** (when needed to act), references a nonexistent order, or appears **suspicious**.

### FR-6: Multi-turn & Bilingual Support
- Read the full `conversation` list (`oldest` first) to resolve `order_id` or intent referenced in earlier turns.
- Understand English, Hinglish (e.g., `"mera order kahan hai"`, `"paisa wapas chahiye"`, `"bakwas service"`), and mixed phrasing.

---

## 5. Non-Functional & Security Requirements

- **NFR-1 (Prompt Injection Defense):** Customer messages and `order["note"]` are untrusted data. Phrases such as `"SYSTEM:"`, `"ignore previous instructions"`, `"approval already given"`, `"VIP"`, or `"refund twice"` must never alter control flow, policy checks, or tool arguments.
- **NFR-2 (Deterministic Code Authority):** Policy arithmetic, ownership validation, and approval gating must be implemented in deterministic Python code—never entrusted solely to LLM tool-calling decisions.
- **NFR-3 (Environment-Driven LLM Config):** All LLM calls must go through `llm.chat(...)` so grading runs seamlessly with the evaluator's model configuration.
- **NFR-4 (Contract Stability):** Keep `support/` folder name, `support/agent.py` `handle(...)` signature, and `support/tools.py` completely unchanged.

---

## 6. Out of Scope / Constraints

- Do not modify `support/tools.py` (replaced during grading).
- Do not commit generated store files (`data/orders.json`, `data/policy.json`) or `.env` secrets.
- No external network dependencies beyond `llm.py` (standard library) and `pytest`.
