"""Tests for process enumeration, protected process guardrails, windows, and allowlisted apps."""

from __future__ import annotations

import os

from host.tests.conftest import issue_token


def test_processes_list_and_protected_guardrails(nexus_env):
    app, client, _ = nexus_env
    token, _ = issue_token(app, permissions=["processes_read", "processes_control"])
    hdr = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/processes?sort_by=memory&limit=20", headers=hdr)
    assert res.status_code == 200
    procs = res.json()
    assert len(procs) >= 1

    # Terminating without confirm=true fails
    own_pid = os.getpid()
    no_conf = client.post(f"/api/processes/{own_pid}/terminate", json={"confirm": False}, headers=hdr)
    assert no_conf.status_code == 400

    # Terminating own host process or System PID 4 is refused even with confirm=true
    refused_self = client.post(f"/api/processes/{own_pid}/terminate", json={"confirm": True}, headers=hdr)
    assert refused_self.status_code == 400
    assert "protected" in refused_self.json()["detail"].lower()

    refused_sys = client.post("/api/processes/4/terminate", json={"confirm": True}, headers=hdr)
    assert refused_sys.status_code == 400


def test_windows_and_allowlisted_apps(nexus_env):
    app, client, _ = nexus_env
    token, _ = issue_token(app, permissions=["processes_read", "processes_control"])
    hdr = {"Authorization": f"Bearer {token}"}

    wins = client.get("/api/windows", headers=hdr)
    assert wins.status_code == 200
    assert isinstance(wins.json(), list)

    apps = client.get("/api/apps?search=note", headers=hdr)
    assert apps.status_code == 200
    assert any(a["key"] == "notepad" for a in apps.json()["apps"])

    # Unapproved arbitrary command/app launch must be rejected
    bad_launch = client.post("/api/apps/launch", json={"app_key": "cmd.exe /c calc"}, headers=hdr)
    assert bad_launch.status_code == 400
    assert "allowlist" in bad_launch.json()["detail"].lower()
