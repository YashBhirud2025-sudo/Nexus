"""Health endpoint for host discovery and connectivity status."""

from __future__ import annotations

import platform
import socket
import sys

from fastapi import APIRouter, Depends, Request

from host.app import __version__
from host.app.models.schemas import HealthResponse
from host.app.security.permissions import enforce_lan_only

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse, dependencies=[Depends(enforce_lan_only)])
def get_health(request: Request) -> HealthResponse:
    state = request.app.state
    return HealthResponse(
        status="ok",
        app="NEXUS",
        version=__version__,
        hostname=socket.gethostname(),
        os=f"{platform.system()} {platform.release()}",
        python_version=sys.version.split()[0],
        uptime_seconds=state.system_telemetry.get_uptime_seconds(),
        local_ips=state.network_service.get_local_ips(),
        tls_enabled=state.settings.nexus_tls_enabled,
        remote_input_session_active=state.remote_input_service.get_session_state()["active"],
        paired_devices_count=state.auth_service.active_device_count(),
    )
