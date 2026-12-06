"""Authentication, pairing, session management, permissions, and audit API."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from host.app.config import ALL_PERMISSIONS
from host.app.models.schemas import (
    AuditEvent,
    DeviceSessionInfo,
    PairingRequest,
    PairingResponse,
    UpdatePermissionsRequest,
)
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import enforce_lan_only, get_current_session, require_permission
from host.app.security.rate_limit import get_client_ip, is_loopback_ip

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/pairing-code", dependencies=[Depends(enforce_lan_only)])
def get_localhost_pairing_code(request: Request, refresh: bool = Query(default=False)) -> dict:
    """Expose active pairing PIN ONLY to requests originating on the Windows host itself."""
    ip = get_client_ip(request)
    if not is_loopback_ip(ip):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Pairing PIN can only be viewed locally on the Windows host.",
        )
    pairing = request.app.state.pairing_service
    if refresh:
        code, expires_at = pairing.generate_code()
        return {"code": code, "expires_at": expires_at, "seconds_remaining": int(expires_at - __import__("time").time())}
    info = pairing.get_active_code_for_localhost()
    if not info:
        code, expires_at = pairing.generate_code()
        return {"code": code, "expires_at": expires_at, "seconds_remaining": int(expires_at - __import__("time").time())}
    return info


@router.post("/pair", response_model=PairingResponse, dependencies=[Depends(enforce_lan_only)])
def pair_device(payload: PairingRequest, request: Request) -> PairingResponse:
    ip = get_client_ip(request)
    request.app.state.rate_limiter.check(f"pair:{ip}", limit=12, window_seconds=60)

    ok, msg = request.app.state.pairing_service.verify_and_consume(payload.code)
    if not ok:
        request.app.state.audit_service.record(
            actor=payload.device_name,
            ip_address=ip,
            action="pair_attempt",
            status="denied",
            detail=msg,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)

    perms = request.app.state.settings.default_permissions_list
    raw_token, session = request.app.state.auth_service.create_session(payload.device_name, perms)
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=ip,
        action="pair_success",
        target=session.device_id,
        status="ok",
    )
    return PairingResponse(
        device_id=session.device_id,
        device_name=session.device_name,
        token=raw_token,
        expires_at=session.expires_at,
        permissions=session.permissions,
    )


@router.get("/me")
def get_me(session: AuthenticatedSession = Depends(get_current_session)) -> dict:
    return {
        "device_id": session.device_id,
        "device_name": session.device_name,
        "permissions": session.permissions,
        "all_permissions": list(ALL_PERMISSIONS),
        "created_at": session.created_at,
        "expires_at": session.expires_at,
    }


@router.get("/sessions", response_model=List[DeviceSessionInfo])
def list_sessions(
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("admin")),
) -> List[DeviceSessionInfo]:
    return request.app.state.auth_service.list_sessions(current_device_id=session.device_id)


@router.put("/sessions/{device_id}/permissions")
def update_session_permissions(
    device_id: str,
    payload: UpdatePermissionsRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("admin")),
) -> dict:
    invalid = [p for p in payload.permissions if p not in ALL_PERMISSIONS]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Invalid permissions: {invalid}")
    updated = request.app.state.auth_service.update_permissions(device_id, payload.permissions)
    if not updated:
        raise HTTPException(status_code=404, detail="Active session not found.")
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="update_permissions",
        target=device_id,
        status="ok",
        detail=",".join(payload.permissions),
    )
    return {"ok": True, "device_id": device_id, "permissions": payload.permissions}


@router.post("/sessions/{device_id}/revoke")
def revoke_session(
    device_id: str,
    request: Request,
    session: AuthenticatedSession = Depends(get_current_session),
) -> dict:
    if device_id != session.device_id and "admin" not in session.permissions:
        raise HTTPException(status_code=403, detail="Admin permission required to revoke another device.")
    ok = request.app.state.auth_service.revoke_session(device_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Device session not found.")
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="revoke_session",
        target=device_id,
        status="ok",
    )
    return {"ok": True, "device_id": device_id}


@router.get("/audit", response_model=List[AuditEvent])
def get_audit_logs(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    _session: AuthenticatedSession = Depends(require_permission("admin")),
) -> List[AuditEvent]:
    return request.app.state.audit_service.list_recent(limit=limit)
