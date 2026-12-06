"""Tests for health endpoint, telemetry collection, bounded history, and WebSocket stream."""

from __future__ import annotations

from host.tests.conftest import issue_token


def test_health_endpoint_unauthenticated_safe_metadata(nexus_env):
    _app, client, _ = nexus_env
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app"] == "NEXUS"
    assert body["remote_input_session_active"] is False
    assert "token" not in body


def test_telemetry_requires_auth_and_returns_real_metrics(nexus_env):
    app, client, _ = nexus_env
    assert client.get("/api/telemetry").status_code == 401

    token, _ = issue_token(app, permissions=["telemetry"])
    res = client.get("/api/telemetry", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert 0.0 <= data["cpu"]["utilization_percent"] <= 100.0
    assert data["cpu"]["logical_cores"] >= 1
    assert data["ram"]["total_bytes"] > 0
    assert data["network"]["download_bps"] >= 0.0
    assert data["network"]["upload_bps"] >= 0.0

    # Verify sensors never fabricate CPU temp / fan RPM when provider is absent
    cpu_readings = [r for r in data["sensors"]["readings"] if r["id"] == "cpu_package_temp"]
    assert len(cpu_readings) == 1
    assert cpu_readings[0]["available"] is False
    assert cpu_readings[0]["value"] is None

    # History endpoint should reflect recorded sample
    hist = client.get("/api/telemetry/history?range_seconds=300", headers={"Authorization": f"Bearer {token}"})
    assert hist.status_code == 200
    hdata = hist.json()
    assert hdata["point_count"] >= 1
    assert len(hdata["points"]) >= 1


def test_telemetry_websocket_auth_and_stream(nexus_env):
    app, client, _ = nexus_env
    token, _ = issue_token(app, permissions=["telemetry"])
    with client.websocket_connect(f"/ws/telemetry?token={token}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "telemetry"
        assert "cpu" in msg["data"]
        ws.send_json({"type": "ping"})
        pong = ws.receive_json()
        assert pong["type"] == "pong"
