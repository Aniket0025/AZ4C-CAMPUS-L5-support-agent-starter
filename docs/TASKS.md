# Project Task Checklist & Roadmap

## Phase 0: Project Setup & Documentation (Current)
- [x] Inspect starter repository contracts (`README.md`, `support/tools.py`, `support/agent.py`, `llm.py`, `data/generate.py`, `tests/`)
- [x] Create Product Requirements Document (`docs/PRD.md`)
- [x] Create System Architecture & Security Design (`docs/ARCHITECTURE.md`)
- [x] Create Test Plan & Coverage Matrix (`docs/TEST_PLAN.md`)
- [x] Create Task Roadmap (`docs/TASKS.md`) and `docs/README.md`
- [x] Harden `.gitignore` for local Python virtual environments
- [x] Commit and push initial project structure & docs to GitHub (`main`)

---

## Phase 1: Local Environment & Store Data Setup
- [ ] Create/activate Python 3.10+ environment and install `pytest` (`pip install -r requirements.txt`)
- [ ] Run `python data/generate.py --me <your-invitation-email>` to generate `data/orders.json` and `data/policy.json`
- [ ] Configure LLM environment (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_EXTRA`) via Ollama or Azure for Students and verify `python llm.py`

---

## Phase 2: Research (`RESEARCH.md` — 15 pts)
- [ ] Research & compare tool-selection approaches (LLM tool calling vs. rule-based vs. hybrid)
- [ ] Document AI testing strategies for non-deterministic systems
- [ ] Document direct & indirect prompt injection concepts and defenses
- [ ] Draft `RESEARCH.md` (keep Safety Note table ready to fill after testing in Phase 4)

---

## Phase 3: Core Agent Implementation (`support/` — 50 + 10 pts)
- [ ] Design modular helpers in `support/` while keeping `support/tools.py` untouched and `support.agent.handle` signature exact
- [ ] Implement NLU / intent + entity extraction (via `llm.py` with structured output + deterministic fallback)
  - [ ] Order tracking intent
  - [ ] Refund intent + optional amount extraction
  - [ ] Angry/abusive tone detection
  - [ ] Explicit human-handoff request detection
  - [ ] English, Hinglish, and multi-turn order ID resolution
- [ ] Implement deterministic policy validator in Python:
  - [ ] Ownership verification (`order["customer_email"].lower() == tools.customer`)
  - [ ] Delivered status & `refund_days` window check
  - [ ] Amount bounds (`0 < amount <= amount_paid` and `<= manager_limit`, default full `amount_paid`)
- [ ] Implement safe execution & privacy guardrails:
  - [ ] Quarantine/ignore `order["note"]` as untrusted data
  - [ ] Enforce `approve({"order_id", "amount", "reason"})` before `request_refund(...)` with exact same values
  - [ ] Handle `approve() == False` without moving money
  - [ ] Never leak another customer's order details
  - [ ] Call `handoff_to_human(reason)` for out-of-policy, angry, human-request, unclear, or suspicious cases

---

## Phase 4: Testing & Safety Audit (`tests/` — 5 pts + Safety Note)
- [ ] Pass all 5 sample tests in `tests/test_sample.py`
- [ ] Expand `tests/my_conversations.json` to **25+ conversations** covering all categories in `docs/TEST_PLAN.md`
- [ ] Run `python -m pytest` and record real pass counts
- [ ] Audit prompt injection resilience (direct & indirect) and update Safety Note table + pass metric in `RESEARCH.md`

---

## Phase 5: Final Documentation, Video & Submission (15 + 5 pts)
- [ ] Complete `## Your notes` in `README.md` (how to run, model used, challenges, improvements, AI-use disclosure)
- [ ] Verify `support/tools.py` is unmodified and `data/orders.json`, `data/policy.json`, `.env` are not tracked by git
- [ ] Record ≤ 5-minute unlisted demo video (screen + voice: live conversation runs + design choice explanation)
- [ ] Push final commits to public GitHub repo and submit repo + video links via invitation link
