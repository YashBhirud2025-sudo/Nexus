"""Main FastAPI application factory and uvicorn launcher for NEXUS."""

from __future__ import annotations

import logging
import signal
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from host.app import __version__
from host.app.api import auth, desktop, files, health, media, processes, system, telemetry
from host.app.config import PROJECT_ROOT, Settings, configure_logging, get_settings
from host.app.security.audit import AuditService
from host.app.security.authentication import AuthService
from host.app.security.database import Database
from host.app.security.pairing import PairingService
from host.app.security.rate_limit import SlidingWindowRateLimiter
from host.app.security.tls import ensure_self_signed_cert
from host.app.services.cpu_ram import SystemTelemetryService
from host.app.services.file_service import FileService
from host.app.services.gpu import GpuTelemetryService
from host.app.services.history import TelemetryHistoryService
from host.app.services.media import MediaService
from host.app.services.network import NetworkTelemetryService
from host.app.services.processes import ProcessService
from host.app.services.remote_input import RemoteInputService
from host.app.services.sensors import SensorService
from host.app.services.system_controls import SystemControlService
from host.app.services.windows import WindowService
from host.app.tray import _HAS_PYSTRAY, run_tray_icon

PHONE_UI_DIR = PROJECT_ROOT / "phone-ui"


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    """Create and wire the NEXUS FastAPI application."""
    settings = custom_settings or get_settings()
    logger = configure_logging(settings)

    db = Database(settings.db_path)
    auth_service = AuthService(db, session_ttl_hours=settings.nexus_session_ttl_hours)
    pairing_service = PairingService(
        db,
        ttl_seconds=settings.nexus_pairing_ttl_seconds,
        max_attempts=settings.nexus_pairing_max_attempts,
        lockout_seconds=settings.nexus_pairing_lockout_seconds,
    )
    audit_service = AuditService(db)
    rate_limiter = SlidingWindowRateLimiter()

    system_telemetry = SystemTelemetryService()
    gpu_service = GpuTelemetryService()
    sensor_service = SensorService()
    network_service = NetworkTelemetryService()
    history_service = TelemetryHistoryService(
        db,
        max_memory_points=settings.nexus_history_memory_max_points,
        max_db_rows=settings.nexus_history_db_max_rows,
        persist=settings.nexus_history_persist,
    )
    process_service = ProcessService()
    window_service = WindowService(settings.approved_apps_map)
    media_service = MediaService()
    remote_input_service = RemoteInputService()
    system_control_service = SystemControlService(media_service)
    file_service = FileService(
        allowed_roots=settings.allowed_roots_paths,
        max_upload_mb=settings.nexus_max_upload_mb,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        ips = network_service.get_local_ips()
        proto = "https" if settings.nexus_tls_enabled else "http"
        logger.info("NEXUS Host v%s starting on %s:%s (%s)", __version__, settings.nexus_host, settings.nexus_port, proto)
        for ip in ips:
            logger.info("Phone dashboard URL: %s://%s:%s/", proto, ip, settings.nexus_port)
        if auth_service.active_device_count() == 0:
            code, _ = pairing_service.generate_code()
            print(f"\n[NEXUS] Initial Pairing PIN: {code} (valid {settings.nexus_pairing_ttl_seconds}s)\n")
        yield
        logger.info("NEXUS Host shutting down.")

    app = FastAPI(
        title="NEXUS Host Agent",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.logger = logger
    app.state.db = db
    app.state.auth_service = auth_service
    app.state.pairing_service = pairing_service
    app.state.audit_service = audit_service
    app.state.rate_limiter = rate_limiter
    app.state.system_telemetry = system_telemetry
    app.state.gpu_service = gpu_service
    app.state.sensor_service = sensor_service
    app.state.network_service = network_service
    app.state.history_service = history_service
    app.state.process_service = process_service
    app.state.window_service = window_service
    app.state.media_service = media_service
    app.state.remote_input_service = remote_input_service
    app.state.system_control_service = system_control_service
    app.state.file_service = file_service

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(telemetry.router)
    app.include_router(processes.router)
    app.include_router(media.router)
    app.include_router(desktop.router)
    app.include_router(system.router)
    app.include_router(files.router)

    if PHONE_UI_DIR.exists():
        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(
                str(PHONE_UI_DIR / "index.html"),
                headers={"Cache-Control": "no-store"},
            )

        app.mount("/", StaticFiles(directory=str(PHONE_UI_DIR), html=True), name="phone-ui")

    return app


app = create_app()


def run() -> None:
    """CLI entrypoint for starting the NEXUS host server and Windows system tray icon."""
    settings = get_settings()
    ips = NetworkTelemetryService().get_local_ips()
    ssl_kwargs = {}
    if settings.nexus_tls_enabled:
        cert_path, key_path = ensure_self_signed_cert(settings.tls_cert_path, settings.tls_key_path, ips)
        ssl_kwargs = {"ssl_certfile": str(cert_path), "ssl_keyfile": str(key_path)}

    config = uvicorn.Config(
        app,
        host=settings.nexus_host,
        port=settings.nexus_port,
        log_level=settings.nexus_log_level.lower(),
        **ssl_kwargs,
    )
    server = uvicorn.Server(config)

    if not _HAS_PYSTRAY:
        server.run()
        return

    proto = "https" if settings.nexus_tls_enabled else "http"
    primary_ip = ips[0] if ips else "127.0.0.1"
    local_url = f"{proto}://127.0.0.1:{settings.nexus_port}/"
    lan_url = f"{proto}://{primary_ip}:{settings.nexus_port}/"

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    tray_ref: list = []

    def stop_server() -> None:
        server.should_exit = True
        if tray_ref:
            try:
                tray_ref[0].stop()
            except Exception:
                pass

    def generate_pin() -> str:
        code, _ = app.state.pairing_service.generate_code()
        return code

    signal.signal(signal.SIGINT, lambda *_args: stop_server())
    run_tray_icon(
        local_url=local_url,
        lan_url=lan_url,
        on_new_pin=generate_pin,
        on_quit=stop_server,
        tray_ref=tray_ref,
    )
    server.should_exit = True
    server_thread.join(timeout=3.0)


if __name__ == "__main__":
    run()
