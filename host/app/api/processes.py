"""Process manager, open window control, and allowlisted app launching API."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from host.app.models.schemas import (
    LaunchAppRequest,
    ProcessInfo,
    TerminateProcessRequest,
    WindowActionRequest,
    WindowInfo,
)
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import require_permission
from host.app.security.rate_limit import get_client_ip

router = APIRouter(prefix="/api", tags=["processes"])


@router.get("/processes", response_model=List[ProcessInfo])
def list_processes(
    request: Request,
    search: str = Query(default="", max_length=80),
    sort_by: str = Query(default="cpu", pattern="^(cpu|memory|name|pid)$"),
    limit: int = Query(default=80, ge=1, le=300),
    _session: AuthenticatedSession = Depends(require_permission("processes_read")),
) -> List[ProcessInfo]:
    titles_by_pid = request.app.state.window_service.window_titles_by_pid()
    return request.app.state.process_service.list_processes(
        search=search,
        sort_by=sort_by,
        limit=limit,
        window_titles_by_pid=titles_by_pid,
    )


@router.post("/processes/{pid}/terminate")
def terminate_process(
    pid: int,
    payload: TerminateProcessRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("processes_control")),
) -> dict:
    ip = get_client_ip(request)
    ok, msg = request.app.state.process_service.terminate_process(pid, payload.confirm)
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=ip,
        action="terminate_process",
        target=f"pid:{pid}",
        status="ok" if ok else "denied",
        detail=msg,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.get("/windows", response_model=List[WindowInfo])
def list_windows(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("processes_read")),
) -> List[WindowInfo]:
    return request.app.state.window_service.list_windows()


@router.post("/windows/{hwnd}/action")
def window_action(
    hwnd: int,
    payload: WindowActionRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("processes_control")),
) -> dict:
    ok, msg = request.app.state.window_service.perform_action(hwnd, payload.action, confirm=payload.confirm)
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action=f"window_{payload.action}",
        target=f"hwnd:{hwnd}",
        status="ok" if ok else "failed",
        detail=msg,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.get("/apps")
def list_approved_apps(
    request: Request,
    search: str = Query(default="", max_length=64),
    _session: AuthenticatedSession = Depends(require_permission("processes_read")),
) -> dict:
    return {"apps": request.app.state.window_service.list_approved_apps(search=search)}


@router.post("/apps/launch")
def launch_approved_app(
    payload: LaunchAppRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("processes_control")),
) -> dict:
    ok, msg = request.app.state.window_service.launch_approved_app(payload.app_key)
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="launch_app",
        target=payload.app_key,
        status="ok" if ok else "denied",
        detail=msg,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}
