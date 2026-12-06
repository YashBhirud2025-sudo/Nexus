"""Allowlisted Windows system controls API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from host.app.models.schemas import SystemActionRequest, SystemCapabilitiesResponse
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import require_permission
from host.app.security.rate_limit import get_client_ip

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/capabilities", response_model=SystemCapabilitiesResponse)
async def get_system_capabilities(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("system_controls")),
) -> SystemCapabilitiesResponse:
    return await request.app.state.system_control_service.get_capabilities()


@router.post("/action")
async def run_system_action(
    payload: SystemActionRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("system_controls")),
) -> dict:
    ip = get_client_ip(request)
    request.app.state.rate_limiter.check(f"system:{session.device_id}", limit=30, window_seconds=60)

    ok, msg = await request.app.state.system_control_service.execute_action(
        payload.action,
        confirm=payload.confirm,
        value=payload.value,
    )
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=ip,
        action=f"system_{payload.action}",
        target=str(payload.value) if payload.value is not None else None,
        status="ok" if ok else "denied",
        detail=msg,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}
