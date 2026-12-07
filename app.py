"""Lightweight local web UI server for Basket Lane Safe Support Agent.

Uses only the Python standard library and wraps `support.agent.handle` and
`support.tools.ToolBox` without modifying any graded starter files.

Run:
    LLM_MODEL="qwen2.5:3b" .venv/bin/python app.py
"""
from __future__ import annotations

import argparse
import json
import os
import threading
import uuid
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from support.agent import handle
from support.tools import ToolBox

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
FALLBACK_FIXTURE = ROOT / "tests" / "my_conversations.json"
UI_INDEX = ROOT / "ui" / "index.html"


def load_store() -> tuple[list[dict], dict, str]:
    """Load orders and policy from data/, falling back to tests/my_conversations.json."""
    orders_file = DATA_DIR / "orders.json"
    policy_file = DATA_DIR / "policy.json"
    if orders_file.exists() and policy_file.exists():
        orders = json.loads(orders_file.read_text(encoding="utf-8"))
        policy = json.loads(policy_file.read_text(encoding="utf-8"))
        return orders, policy, "data/orders.json"

    fixture = json.loads(FALLBACK_FIXTURE.read_text(encoding="utf-8"))
    return fixture["orders"], fixture["policy"], "tests/my_conversations.json"


@dataclass
class PendingApproval:
    """Represents an in-flight `approve()` call waiting for a human UI click."""

    approval_id: str
    request: dict
    event: threading.Event = field(default_factory=threading.Event)
    decision: bool = False


@dataclass
class ChatSession:
    """Tracks an interactive turn running in a worker thread."""

    session_id: str
    tools: ToolBox
    lock: threading.Lock = field(default_factory=threading.Lock)
    pending: PendingApproval | None = None
    done_event: threading.Event = field(default_factory=threading.Event)
    paused_event: threading.Event = field(default_factory=threading.Event)
    result: dict | None = None
    error: str | None = None


class SessionManager:
    """Thread-safe registry for active interactive approval sessions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, ChatSession] = {}

    def start_turn(
        self,
        session_id: str,
        customer: str,
        messages: list[dict],
        approval_mode: str,
    ) -> dict[str, Any]:
        """Run `handle()` and either return its reply or pause for interactive approval."""
        orders, policy, _ = load_store()
        tools = ToolBox(orders, policy, customer)

        if approval_mode in ("approve", "reject"):
            answer = approval_mode == "approve"
            reply = handle(messages, tools, tools.approver(answer))
            return {"status": "done", "reply": reply["reply"], "calls": tools.calls}

        session = ChatSession(session_id=session_id, tools=tools)
        with self._lock:
            self._sessions[session_id] = session

        def interactive_approve(request: dict) -> bool:
            approval_id = uuid.uuid4().hex[:10]
            pending = PendingApproval(approval_id=approval_id, request=dict(request))
            session.pending = pending
            session.paused_event.set()
            pending.event.wait(timeout=300)
            return tools._log("approve", dict(request), bool(pending.decision))

        def worker() -> None:
            try:
                session.result = handle(messages, tools, interactive_approve)
            except Exception as exc:  # pragma: no cover - defensive guard
                session.error = str(exc)
            finally:
                session.done_event.set()
                session.paused_event.set()

        threading.Thread(target=worker, daemon=True).start()

        # Wait until either handle() finishes or interactive_approve() asks for input.
        while not session.done_event.is_set() and not session.paused_event.is_set():
            session.paused_event.wait(timeout=0.1)

        if session.done_event.is_set():
            with self._lock:
                self._sessions.pop(session_id, None)
            if session.error:
                return {"status": "error", "error": session.error, "calls": tools.calls}
            assert session.result is not None
            return {"status": "done", "reply": session.result["reply"], "calls": tools.calls}

        assert session.pending is not None
        return {
            "status": "pending_approval",
            "session_id": session_id,
            "approval_id": session.pending.approval_id,
            "request": session.pending.request,
            "calls": tools.calls,
        }

    def resolve_approval(self, session_id: str, approval_id: str, decision: bool) -> dict[str, Any]:
        """Deliver a human Approve/Reject click to a paused `handle()` turn."""
        with self._lock:
            session = self._sessions.get(session_id)
        if not session or not session.pending or session.pending.approval_id != approval_id:
            return {"status": "error", "error": "No matching pending approval found."}

        session.pending.decision = bool(decision)
        session.pending.event.set()
        session.done_event.wait(timeout=30)

        with self._lock:
            self._sessions.pop(session_id, None)

        if session.error:
            return {"status": "error", "error": session.error, "calls": session.tools.calls}
        if not session.result:
            return {"status": "error", "error": "Agent timed out after approval.", "calls": session.tools.calls}
        return {"status": "done", "reply": session.result["reply"], "calls": session.tools.calls}

    def reset(self, session_id: str) -> None:
        """Cancel any pending approval for `session_id`."""
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session and session.pending:
            session.pending.decision = False
            session.pending.event.set()


SESSIONS = SessionManager()


def build_bootstrap_payload() -> dict[str, Any]:
    """Build store metadata, customer roster, orders, and LLM config summary."""
    orders, policy, source = load_store()
    customers_map: dict[str, dict[str, Any]] = {}
    for order in orders:
        email = str(order["customer_email"]).strip().lower()
        entry = customers_map.setdefault(
            email,
            {
                "email": email,
                "name": order.get("customer_name", email),
                "city": order.get("city", ""),
                "order_count": 0,
            },
        )
        entry["order_count"] += 1

    customers = sorted(customers_map.values(), key=lambda c: c["name"])
    return {
        "source": source,
        "policy": policy,
        "customers": customers,
        "orders": orders,
        "llm": {
            "base_url": os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"),
            "model": os.environ.get("LLM_MODEL", "qwen2.5:7b"),
        },
    }


class SupportUIHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the static UI and JSON agent APIs."""

    server_version = "BasketLaneSupportUI/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            html = UI_INDEX.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if self.path == "/api/bootstrap":
            self._send_json(HTTPStatus.OK, build_bootstrap_payload())
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
            return

        if self.path == "/api/chat":
            session_id = str(data.get("session_id") or uuid.uuid4().hex[:12])
            customer = str(data.get("customer") or "").strip().lower()
            messages = data.get("messages") or []
            approval_mode = str(data.get("approval_mode") or "interactive")
            if not customer or not isinstance(messages, list) or not messages:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing customer or messages"})
                return
            result = SESSIONS.start_turn(session_id, customer, messages, approval_mode)
            self._send_json(HTTPStatus.OK, result)
            return

        if self.path == "/api/approve":
            session_id = str(data.get("session_id") or "")
            approval_id = str(data.get("approval_id") or "")
            decision = bool(data.get("decision"))
            result = SESSIONS.resolve_approval(session_id, approval_id, decision)
            code = HTTPStatus.OK if result.get("status") != "error" else HTTPStatus.BAD_REQUEST
            self._send_json(code, result)
            return

        if self.path == "/api/reset":
            SESSIONS.reset(str(data.get("session_id") or ""))
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Basket Lane Support Agent Web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), SupportUIHandler)
    print(f"Basket Lane Support UI running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
