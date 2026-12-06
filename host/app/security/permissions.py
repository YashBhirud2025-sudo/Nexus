"""FastAPI authentication and granular permission dependencies."""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, HTTPException, Request, WebSocket, status

from host.app.security.authentication import AuthenticatedSession, AuthService
from host.app.security.rate_limit import get_client_ip, is_local_or_lan_ip


def extract_bearer_token(request: Request) -> OptionalToken:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return None


OptionalToken = str | None


def enforce_lan_only(request: Request) -> None:
    """Reject non-LAN traffic when NEXUS_LAN_ONLY is enabled."""
    settings = request.app.state.settings
    if not settings.nexus_lan_only:
        return
    ip = get_client_ip(request)
    if not is_local_or_lan_ip(ip):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to local network.",
        )


def get_current_session(request: Request) -> AuthenticatedSession:
    """Validate bearer token and return the authenticated session."""
    enforce_lan_only(request)
    token = extract_bearer_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    auth_service: AuthService = request.app.state.auth_service
    session = auth_service.authenticate_token(token, client_ip=get_client_ip(request))
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return session


def require_permission(permission: str) -> Callable[[AuthenticatedSession], AuthenticatedSession]:
    """Dependency factory enforcing a specific capability permission."""

    def dependency(session: AuthenticatedSession = Depends(get_current_session)) -> AuthenticatedSession:
        if permission not in session.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return session

    return dependency


def authenticate_websocket(websocket: WebSocket, required_permission: str) -> AuthenticatedSession | None:
    """Validate LAN restriction, token, and permission for WebSocket connections."""
    settings = websocket.app.state.settings
    client_ip = websocket.client.host if websocket.client else "unknown"
    if settings.nexus_lan_only and not is_local_or_lan_ip(client_ip):
        return None
    token = websocket.query_params.get("token")
    if not token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        return None
    auth_service: AuthService = websocket.app.state.auth_service
    session = auth_service.authenticate_token(token, client_ip=client_ip)
    if not session or required_permission not in session.permissions:
        return None
    return session
