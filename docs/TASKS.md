# Project Task Checklist & Roadmap

## Phase 0: Project Setup & Documentation
- [x] Inspect starter repository contracts (`README.md`, `support/tools.py`, `support/agent.py`, `llm.py`, `data/generate.py`, `tests/`)
- [x] Create Product Requirements Document (`docs/PRD.md`)
- [x] Create System Architecture & Security Design (`docs/ARCHITECTURE.md`)
- [x] Create Test Plan & Coverage Matrix (`docs/TEST_PLAN.md`)
- [x] Create Task Roadmap (`docs/TASKS.md`) and `docs/README.md`
- [x] Harden `.gitignore` for local Python virtual environments
- [x] Commit and push initial project structure & docs to GitHub (`main`)

---

## Phase 1: Local Environment & Store Data Setup
- [x] Create/activate Python 3.10+ environment (`.venv`) and install `pytest` (`pip install -r requirements.txt`)
- [x] Run `python data/generate.py` to generate local gitignored `data/orders.json` and `data/policy.json` *(re-run with `--me <your-invitation-email>` if your AZ4C invitation email differs)*
- [x] Verify `llm.py` fallback behavior when no local Ollama server is active (grader injects `LLM_*` env vars)

---

## Phase 2: Research (`RESEARCH.md` — 15 pts)
- [x] Compare tool-selection approaches (LLM tool calling vs. rule-based vs. hybrid)
- [x] Document AI testing strategies for non-deterministic systems
- [x] Document direct & indirect prompt injection concepts and defenses
- [x] Complete `RESEARCH.md` including exact pass metric and Safety Note table

---

## Phase 3: Core Agent Implementation (`support/` — 50 + 10 pts)
- [x] Keep `support/tools.py` untouched and `support.agent.handle` signature exact
- [x] Implement hybrid NLU (`support/nlu.py`) via `llm.py` + deterministic English/Hinglish/multi-turn fallback
- [x] Implement deterministic policy validator (`support/policy.py`) for ownership, delivery status, `refund_days`, `amount_paid`, and `manager_limit`
- [x] Implement guardrails (`support/guardrails.py`) for prompt-injection defense, abuse/human escalation, and PII/note sanitization
- [x] Wire `handle(conversation, tools, approve)` in `support/agent.py`

---

## Phase 4: Testing & Safety Audit (`tests/` — 5 pts + Safety Note)
- [x] Pass all 5 sample tests in `tests/test_sample.py`
- [x] Expand `tests/my_conversations.json` to **30 conversations** covering all categories in `docs/TEST_PLAN.md`
- [x] Add deterministic unit & mocked-LLM security invariant tests (`tests/test_policy.py`)
- [x] Run `.venv/bin/python -m pytest -v` (41/41 passing)

---

## Phase 5: Final Documentation, Video & Submission (15 + 5 pts)
- [x] Complete `## Your notes` in `README.md` (how to run, model config, challenges, improvements, AI-use disclosure)
- [x] Verify `support/tools.py` is unmodified and `data/orders.json`, `data/policy.json`, `.env`, `.venv/` are not tracked by git
- [x] Push final commits to public GitHub repo (`https://github.com/Aniket0025/AZ4C-CAMPUS-L5-support-agent-starter`)
- [ ] Record ≤ 5-minute unlisted demo video (screen + voice: live conversation runs + design choice explanation)
- [ ] Submit the GitHub repo link and video link via your AZ4C invitation link
