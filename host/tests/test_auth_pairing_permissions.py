"""Security tests for pairing, authentication, revocation, permissions, LAN guard, and TLS."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from host.app.security.tls import ensure_self_signed_cert
from host.tests.conftest import issue_token


def test_pairing_flow_and_brute_force_lockout(nexus_env):
    app, client, _ = nexus_env
    code, _ = app.state.pairing_service.generate_code()

    # Non-loopback client cannot read pairing code over HTTP
    assert client.get("/api/auth/pairing-code").status_code == 403

    # Loopback client CAN read pairing code locally
    local_client = TestClient(app, client=("127.0.0.1", 51234))
    local_res = local_client.get("/api/auth/pairing-code")
    assert local_res.status_code == 200
    assert local_res.json()["code"] == code

    # Valid pairing returns bearer token
    pair_res = client.post("/api/auth/pair", json={"code": code, "device_name": "J7 Prime"})
    assert pair_res.status_code == 200
    token = pair_res.json()["token"]
    assert token.startswith("nxs_")

    # Reusing consumed code fails
    reuse_res = client.post("/api/auth/pair", json={"code": code, "device_name": "Attacker"})
    assert reuse_res.status_code == 401

    # Brute-force lockout after max attempts
    app.state.pairing_service.generate_code()
    for _ in range(app.state.settings.nexus_pairing_max_attempts):
        bad = client.post("/api/auth/pair", json={"code": "999999", "device_name": "Brute"})
        assert bad.status_code == 401
    locked = client.post("/api/auth/pair", json={"code": "999999", "device_name": "Brute"})
    assert locked.status_code == 401
    assert "locked" in locked.json()["detail"].lower()


def test_session_revocation_and_readonly_permissions(nexus_env):
    app, client, _ = nexus_env
    ro_token, ro_id = issue_token(app, "ReadOnlyPhone", permissions=["telemetry", "processes_read", "files_read"])
    admin_token, _ = issue_token(app, "AdminPhone", permissions=["admin", "telemetry"])

    ro_hdr = {"Authorization": f"Bearer {ro_token}"}
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Read-only succeeds on allowed read endpoints
    assert client.get("/api/telemetry", headers=ro_hdr).status_code == 200
    assert client.get("/api/processes", headers=ro_hdr).status_code == 200
    assert client.get("/api/files/roots", headers=ro_hdr).status_code == 200

    # Read-only is blocked on privileged control endpoints
    assert client.post("/api/system/action", json={"action": "lock"}, headers=ro_hdr).status_code == 403
    assert client.post("/api/desktop/session", json={"enabled": True}, headers=ro_hdr).status_code == 403
    assert client.post("/api/media/action", json={"action": "toggle_mute"}, headers=ro_hdr).status_code == 403
    assert client.get("/api/auth/sessions", headers=ro_hdr).status_code == 403

    # Revoking read-only session takes immediate effect
    rev = client.post(f"/api/auth/sessions/{ro_id}/revoke", headers=admin_hdr)
    assert rev.status_code == 200
    assert client.get("/api/telemetry", headers=ro_hdr).status_code == 401


def test_lan_only_blocks_public_ip(nexus_env):
    app, _client, _ = nexus_env
    pub_client = TestClient(app, client=("8.8.8.8", 44321))
    res = pub_client.get("/api/health")
    assert res.status_code == 403


def test_self_signed_tls_generation(tmp_path: Path):
    cert_path, key_path = ensure_self_signed_cert(
        tmp_path / "cert.pem",
        tmp_path / "key.pem",
        ["192.168.1.50"],
    )
    assert cert_path.exists() and cert_path.stat().st_size > 100
    assert key_path.exists() and key_path.stat().st_size > 100
