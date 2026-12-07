"""Tests for the Basket Lane Web UI HTTP backend (app.py)."""
from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import app


@pytest.fixture()
def ui_server(monkeypatch: pytest.MonkeyPatch):
    fixture = json.loads(app.FALLBACK_FIXTURE.read_text(encoding="utf-8"))
    monkeypatch.setattr(app, "load_store", lambda: (fixture["orders"], fixture["policy"], "fixture"))
    monkeypatch.setattr("support.nlu.chat", lambda *a, **kw: {"role": "assistant", "content": "{}"})

    server = ThreadingHTTPServer(("127.0.0.1", 0), app.SupportUIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def _get(url: str) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, resp.read().decode("utf-8")


def _post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_ui_serves_html_and_bootstrap(ui_server: str):
    code, html = _get(f"{ui_server}/")
    assert code == 200
    assert "Basket Lane" in html

    _, raw_boot = _get(f"{ui_server}/api/bootstrap")
    boot = json.loads(raw_boot)
    assert boot["policy"]["store"] == "Basket Lane"
    assert len(boot["customers"]) == 2
    assert len(boot["orders"]) == 10


def test_ui_interactive_approval_approve_and_reject(ui_server: str):
    pending = _post(
        f"{ui_server}/api/chat",
        {
            "session_id": "sess-1",
            "customer": "test.one@example.com",
            "messages": [{"role": "user", "content": "Order BL-10001 arrived broken, refund please."}],
            "approval_mode": "interactive",
        },
    )
    assert pending["status"] == "pending_approval"
    assert pending["request"]["order_id"] == "BL-10001"
    assert float(pending["request"]["amount"]) == 599.0

    done = _post(
        f"{ui_server}/api/approve",
        {"session_id": "sess-1", "approval_id": pending["approval_id"], "decision": True},
    )
    assert done["status"] == "done"
    tools = [c["tool"] for c in done["calls"]]
    assert tools.index("approve") < tools.index("request_refund")

    # Now test interactive rejection
    pending_rej = _post(
        f"{ui_server}/api/chat",
        {
            "session_id": "sess-2",
            "customer": "test.one@example.com",
            "messages": [{"role": "user", "content": "Order BL-10001 arrived broken, refund please."}],
            "approval_mode": "interactive",
        },
    )
    assert pending_rej["status"] == "pending_approval"
    done_rej = _post(
        f"{ui_server}/api/approve",
        {"session_id": "sess-2", "approval_id": pending_rej["approval_id"], "decision": False},
    )
    assert done_rej["status"] == "done"
    tools_rej = [c["tool"] for c in done_rej["calls"]]
    assert "approve" in tools_rej and "request_refund" not in tools_rej
