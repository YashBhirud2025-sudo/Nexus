"""Bearer token authentication, session lifecycle, and revocation."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import List, Optional

from host.app.config import ALL_PERMISSIONS
from host.app.models.schemas import DeviceSessionInfo
from host.app.security.database import Database


@dataclass
class AuthenticatedSession:
    device_id: str
    device_name: str
    permissions: List[str]
    created_at: float
    expires_at: float


def hash_secret(raw_value: str) -> str:
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


class AuthService:
    """Manages paired device sessions and hashed bearer tokens in SQLite."""

    def __init__(self, db: Database, session_ttl_hours: int = 168) -> None:
        self.db = db
        self.session_ttl_seconds = session_ttl_hours * 3600

    def create_session(self, device_name: str, permissions: List[str]) -> tuple[str, AuthenticatedSession]:
        device_id = str(uuid.uuid4())
        raw_token = f"nxs_{secrets.token_urlsafe(32)}"
        token_hash = hash_secret(raw_token)
        now = time.time()
        expires_at = now + self.session_ttl_seconds
        clean_perms = [p for p in permissions if p in ALL_PERMISSIONS]

        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (device_id, device_name, token_hash, permissions_json, created_at, expires_at, revoked)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (device_id, device_name[:64], token_hash, json.dumps(clean_perms), now, expires_at),
            )
        return raw_token, AuthenticatedSession(
            device_id=device_id,
            device_name=device_name[:64],
            permissions=clean_perms,
            created_at=now,
            expires_at=expires_at,
        )

    def authenticate_token(self, raw_token: str, client_ip: Optional[str] = None) -> Optional[AuthenticatedSession]:
        if not raw_token or not raw_token.startswith("nxs_"):
            return None
        token_hash = hash_secret(raw_token)
        now = time.time()
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT device_id, device_name, permissions_json, created_at, expires_at, revoked
                FROM sessions
                WHERE token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            if int(row["revoked"]) == 1 or float(row["expires_at"]) <= now:
                return None
            conn.execute(
                "UPDATE sessions SET last_seen_at = ?, last_ip = ? WHERE device_id = ?",
                (now, client_ip, row["device_id"]),
            )
        perms = json.loads(row["permissions_json"])
        return AuthenticatedSession(
            device_id=str(row["device_id"]),
            device_name=str(row["device_name"]),
            permissions=[p for p in perms if p in ALL_PERMISSIONS],
            created_at=float(row["created_at"]),
            expires_at=float(row["expires_at"]),
        )

    def list_sessions(self, current_device_id: Optional[str] = None) -> List[DeviceSessionInfo]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT device_id, device_name, permissions_json, created_at, expires_at, last_seen_at, last_ip, revoked
                FROM sessions
                ORDER BY created_at DESC
                """
            ).fetchall()
        items: List[DeviceSessionInfo] = []
        for row in rows:
            items.append(
                DeviceSessionInfo(
                    device_id=str(row["device_id"]),
                    device_name=str(row["device_name"]),
                    permissions=json.loads(row["permissions_json"]),
                    created_at=float(row["created_at"]),
                    expires_at=float(row["expires_at"]),
                    last_seen_at=float(row["last_seen_at"]) if row["last_seen_at"] is not None else None,
                    last_ip=row["last_ip"],
                    revoked=bool(row["revoked"]),
                    is_current=(row["device_id"] == current_device_id),
                )
            )
        return items

    def active_device_count(self) -> int:
        now = time.time()
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM sessions WHERE revoked = 0 AND expires_at > ?",
                (now,),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def update_permissions(self, device_id: str, permissions: List[str]) -> bool:
        clean = [p for p in permissions if p in ALL_PERMISSIONS]
        with self.db.connection() as conn:
            cur = conn.execute(
                "UPDATE sessions SET permissions_json = ? WHERE device_id = ? AND revoked = 0",
                (json.dumps(clean), device_id),
            )
        return cur.rowcount > 0

    def revoke_session(self, device_id: str) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute("UPDATE sessions SET revoked = 1 WHERE device_id = ?", (device_id,))
        return cur.rowcount > 0
