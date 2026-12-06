"""Module G API: Remote trackpad, keyboard, window switch, screenshot, clipboard (no live streaming)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect, status

from host.app.models.schemas import (
    ClipboardRequest,
    DisplayInfo,
    KeyboardInputRequest,
    MouseButtonStateRequest,
    MouseClickRequest,
    MouseMoveRequest,
    MouseScrollRequest,
    RemoteSessionRequest,
)
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import authenticate_websocket, require_permission
from host.app.security.rate_limit import get_client_ip

router = APIRouter(tags=["desktop"])


@router.get("/api/desktop/session")
def get_remote_session(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    return request.app.state.remote_input_service.get_session_state()


@router.post("/api/desktop/session")
def set_remote_session(
    payload: RemoteSessionRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    state = request.app.state.remote_input_service.set_session(payload.enabled, actor=session.device_name)
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="remote_session_enable" if payload.enabled else "remote_session_disable",
        status="ok",
    )
    return state


@router.post("/api/desktop/mouse/move")
def mouse_move(
    payload: MouseMoveRequest,
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    try:
        request.app.state.remote_input_service.move_mouse(payload.dx, payload.dy)
        return {"ok": True}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/api/desktop/mouse/click")
def mouse_click(
    payload: MouseClickRequest,
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    try:
        request.app.state.remote_input_service.click_mouse(payload.button, payload.double)
        return {"ok": True}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/api/desktop/mouse/scroll")
def mouse_scroll(
    payload: MouseScrollRequest,
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    try:
        request.app.state.remote_input_service.scroll_mouse(payload.dx, payload.dy)
        return {"ok": True}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/api/desktop/mouse/button")
def mouse_button_state(
    payload: MouseButtonStateRequest,
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    try:
        request.app.state.remote_input_service.mouse_button_state(payload.button, payload.state)
        return {"ok": True}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/api/desktop/keyboard")
def keyboard_input(
    payload: KeyboardInputRequest,
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    try:
        request.app.state.remote_input_service.send_keyboard(
            text=payload.text,
            key=payload.key,
            modifiers=payload.modifiers,
            state=payload.state,
        )
        return {"ok": True}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/desktop/displays", response_model=List[DisplayInfo])
def list_displays(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> List[DisplayInfo]:
    return request.app.state.remote_input_service.list_displays()


@router.get("/api/desktop/screenshot")
def capture_screenshot(
    request: Request,
    display_index: Optional[int] = Query(default=None, ge=0, le=16),
    max_width: int = Query(default=1280, ge=320, le=3840),
    session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> Response:
    try:
        data, media_type = request.app.state.remote_input_service.capture_screenshot_bytes(
            display_index=display_index,
            max_width=max_width,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Screenshot capture failed: {exc}") from exc

    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="capture_screenshot",
        target=f"display:{display_index if display_index is not None else 'primary'}",
        status="ok",
    )
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "no-store"})


@router.get("/api/desktop/clipboard")
def get_clipboard(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    return {"text": request.app.state.remote_input_service.get_clipboard()}


@router.post("/api/desktop/clipboard")
def set_clipboard(
    payload: ClipboardRequest,
    request: Request,
    session: AuthenticatedSession = Depends(require_permission("remote_input")),
) -> dict:
    request.app.state.remote_input_service.set_clipboard(payload.text)
    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="set_clipboard",
        status="ok",
        detail=f"{len(payload.text)} chars",
    )
    return {"ok": True, "length": len(payload.text)}


@router.websocket("/ws/input")
async def remote_input_websocket(websocket: WebSocket) -> None:
    session = authenticate_websocket(websocket, "remote_input")
    if not session:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    svc = websocket.app.state.remote_input_service
    try:
        while True:
            msg = await websocket.receive_json()
            if not isinstance(msg, dict):
                continue
            kind = msg.get("type")
            try:
                if kind == "move":
                    svc.move_mouse(float(msg.get("dx", 0)), float(msg.get("dy", 0)))
                elif kind == "click":
                    svc.click_mouse(str(msg.get("button", "left")), bool(msg.get("double", False)))
                elif kind == "mouse_state":
                    svc.mouse_button_state(str(msg.get("button", "left")), str(msg.get("state", "up")))
                elif kind == "scroll":
                    svc.scroll_mouse(int(msg.get("dx", 0)), int(msg.get("dy", 0)))
                elif kind == "key":
                    svc.send_keyboard(
                        text=msg.get("text"),
                        key=msg.get("key"),
                        modifiers=msg.get("modifiers") or [],
                        state=str(msg.get("state", "tap")),
                    )
                elif kind == "release_all":
                    svc.release_all()
                elif kind == "ping":
                    await websocket.send_json({"type": "pong"})
            except (PermissionError, ValueError, KeyError) as exc:
                await websocket.send_json({"type": "error", "detail": str(exc)})
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
    finally:
        svc.release_all()
