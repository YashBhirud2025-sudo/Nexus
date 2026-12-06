"""Tests for remote trackpad/keyboard session gating, Win32 input generation, displays, and clipboard."""

from __future__ import annotations

from host.app.services.remote_input import RemoteInputService
from host.tests.conftest import issue_token


def test_remote_input_requires_active_session_and_generates_events(nexus_env):
    app, client, _ = nexus_env
    captured_inputs = []
    app.state.remote_input_service = RemoteInputService(
        send_input_fn=lambda inputs: (captured_inputs.extend(inputs) or len(inputs))
    )

    token, _ = issue_token(app, permissions=["remote_input"])
    hdr = {"Authorization": f"Bearer {token}"}

    # Disabled by default -> input MUST be rejected with 403
    assert client.post("/api/desktop/mouse/move", json={"dx": 10, "dy": -5}, headers=hdr).status_code == 403
    assert client.post("/api/desktop/mouse/click", json={"button": "left"}, headers=hdr).status_code == 403
    assert client.post("/api/desktop/keyboard", json={"text": "hi"}, headers=hdr).status_code == 403

    # Enable control session
    en = client.post("/api/desktop/session", json={"enabled": True}, headers=hdr)
    assert en.status_code == 200
    assert en.json()["active"] is True

    assert client.post("/api/desktop/mouse/move", json={"dx": 12, "dy": 8}, headers=hdr).status_code == 200
    assert client.post("/api/desktop/mouse/click", json={"button": "right"}, headers=hdr).status_code == 200
    assert client.post("/api/desktop/mouse/scroll", json={"dx": 0, "dy": 120}, headers=hdr).status_code == 200
    assert client.post("/api/desktop/keyboard", json={"key": "tab", "modifiers": ["alt"]}, headers=hdr).status_code == 200
    assert client.post("/api/desktop/keyboard", json={"text": "hi\n"}, headers=hdr).status_code == 200
    # Gamepad holdable key down/up and mouse button state
    assert client.post("/api/desktop/keyboard", json={"key": "w", "state": "down"}, headers=hdr).status_code == 200
    assert client.post("/api/desktop/mouse/button", json={"button": "left", "state": "down"}, headers=hdr).status_code == 200
    assert len(captured_inputs) >= 15

    # Disable control session -> automatically releases held game inputs and rejects new ones
    dis = client.post("/api/desktop/session", json={"enabled": False}, headers=hdr)
    assert dis.status_code == 200
    assert dis.json()["active"] is False
    assert len(captured_inputs) >= 17
    assert client.post("/api/desktop/mouse/move", json={"dx": 5, "dy": 5}, headers=hdr).status_code == 403


def test_displays_listing_and_ws_input(nexus_env):
    app, client, _ = nexus_env
    captured = []
    app.state.remote_input_service = RemoteInputService(
        send_input_fn=lambda inputs: (captured.extend(inputs) or len(inputs))
    )
    token, _ = issue_token(app, permissions=["remote_input"])
    hdr = {"Authorization": f"Bearer {token}"}

    displays = client.get("/api/desktop/displays", headers=hdr)
    assert displays.status_code == 200
    assert len(displays.json()) >= 1

    with client.websocket_connect(f"/ws/input?token={token}") as ws:
        ws.send_json({"type": "move", "dx": 5, "dy": 5})
        err = ws.receive_json()
        assert err["type"] == "error"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"
