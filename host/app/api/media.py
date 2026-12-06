"""Windows SMTC media and volume control API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from host.app.models.schemas import MediaActionRequest, MediaStatusResponse
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import require_permission
from host.app.security.rate_limit import get_client_ip

router = APIRouter(prefix="/api/media", tags=["media"])


@router.get("", response_model=MediaStatusResponse)
async def get_media_status(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("media")),
) -> MediaStatusResponse:
    return await request.app.state.media_service.get_status()


@router.post("/action")
async def media_action(
    payload: MediaActionRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("media")),
) -> dict:
    ok, msg = await request.app.state.media_service.perform_action(
        payload.action,
        volume_percent=payload.volume_percent,
    )
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action=f"media_{payload.action}",
        status="ok" if ok else "failed",
        detail=msg,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}
