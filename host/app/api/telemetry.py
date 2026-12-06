"""Telemetry REST and WebSocket streaming endpoints."""

from __future__ import annotations

import asyncio
import socket
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect, status

from host.app.models.schemas import TelemetryHistoryResponse, TelemetrySnapshot
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import authenticate_websocket, require_permission

router = APIRouter(tags=["telemetry"])


def collect_snapshot(app_state) -> TelemetrySnapshot:
    now = time.time()
    gpu = app_state.gpu_service.get_gpu_metrics()
    sensors = app_state.sensor_service.get_snapshot(gpu)
    snapshot = TelemetrySnapshot(
        timestamp=now,
        iso_time=datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
        hostname=socket.gethostname(),
        uptime_seconds=app_state.system_telemetry.get_uptime_seconds(),
        cpu=app_state.system_telemetry.get_cpu(),
        ram=app_state.system_telemetry.get_ram(),
        disks=app_state.system_telemetry.get_disks(),
        disk_io=app_state.system_telemetry.get_disk_io(),
        battery=app_state.system_telemetry.get_battery(),
        gpu=gpu,
        sensors=sensors,
        network=app_state.network_service.get_snapshot(),
    )
    app_state.history_service.record(snapshot)
    return snapshot


@router.get("/api/telemetry", response_model=TelemetrySnapshot)
async def get_telemetry(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("telemetry")),
) -> TelemetrySnapshot:
    return await asyncio.to_thread(collect_snapshot, request.app.state)


@router.get("/api/telemetry/history", response_model=TelemetryHistoryResponse)
def get_telemetry_history(
    request: Request,
    range_seconds: int = Query(default=300, ge=30, le=86400),
    _session: AuthenticatedSession = Depends(require_permission("telemetry")),
) -> TelemetryHistoryResponse:
    return request.app.state.history_service.query(range_seconds=range_seconds)


@router.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket) -> None:
    session = authenticate_websocket(websocket, "telemetry")
    if not session:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    interval_sec = max(0.5, websocket.app.state.settings.nexus_default_refresh_ms / 1000.0)

    try:
        while True:
            snapshot = await asyncio.to_thread(collect_snapshot, websocket.app.state)
            await websocket.send_json({"type": "telemetry", "data": snapshot.model_dump()})

            try:
                msg = await asyncio.wait_for(websocket.receive_json(), timeout=interval_sec)
                if isinstance(msg, dict) and msg.get("type") == "set_interval":
                    ms = int(msg.get("interval_ms", 2000))
                    interval_sec = max(0.5, min(30.0, ms / 1000.0))
                elif isinstance(msg, dict) and msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong", "ts": time.time()})
            except asyncio.TimeoutError:
                continue
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
