"""Tests for media status and allowlisted Windows system controls."""

from __future__ import annotations

import subprocess

from host.app.services.system_controls import SystemControlService
from host.tests.conftest import issue_token


def test_media_status_endpoint(nexus_env):
    app, client, _ = nexus_env
    token, _ = issue_token(app, permissions=["media"])
    res = client.get("/api/media", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert "supported" in body
    assert "has_session" in body


def test_system_controls_confirmation_and_allowlist(nexus_env):
    app, client, _ = nexus_env
    recorded_cmds = []
    locked = []

    def fake_run(cmd):
        recorded_cmds.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    def fake_lock():
        locked.append(True)
        return True

    app.state.system_control_service = SystemControlService(
        app.state.media_service,
        lock_fn=fake_lock,
        run_cmd_fn=fake_run,
        startfile_fn=lambda _uri: None,
    )

    token, _ = issue_token(app, permissions=["system_controls"])
    hdr = {"Authorization": f"Bearer {token}"}

    # Restart/shutdown/sleep MUST require confirm=true
    for sensitive in ("sleep", "restart", "shutdown"):
        r = client.post("/api/system/action", json={"action": sensitive, "confirm": False}, headers=hdr)
        assert r.status_code == 400
        assert "confirm" in r.json()["detail"].lower()

    assert recorded_cmds == []

    # With confirm=true, restart runs allowlisted shutdown command
    ok_restart = client.post("/api/system/action", json={"action": "restart", "confirm": True}, headers=hdr)
    assert ok_restart.status_code == 200
    assert recorded_cmds[-1] == ["shutdown", "/r", "/t", "5"]

    # Lock works directly when authenticated
    ok_lock = client.post("/api/system/action", json={"action": "lock"}, headers=hdr)
    assert ok_lock.status_code == 200
    assert locked == [True]

    # Disallowed settings page rejected
    bad_settings = client.post("/api/system/action", json={"action": "open_settings", "value": "arbitrary_cmd"}, headers=hdr)
    assert bad_settings.status_code == 400
