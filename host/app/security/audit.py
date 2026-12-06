"""Audit logging service (persisted to SQLite + application log, never storing secrets)."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import List, Optional

from host.app.models.schemas import AuditEvent
from host.app.security.database import Database

logger = logging.getLogger("nexus.audit")


class AuditService:
    """Records security-relevant and privileged control actions."""

    def __init__(self, db: Database, max_rows: int = 5000) -> None:
        self.db = db
        self.max_rows = max_rows

    def record(
        self,
        *,
        actor: str,
        ip_address: str,
        action: str,
        status: str,
        target: Optional[str] = None,
        detail: Optional[str] = None,
    ) -> None:
        now = time.time()
        safe_detail = (detail or "")[:300] or None
        safe_target = (target or "")[:200] or None
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, actor, ip_address, action, target, status, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (now, actor[:80], ip_address[:64], action[:80], safe_target, status[:32], safe_detail),
            )
            conn.execute(
                """
                DELETE FROM audit_logs
                WHERE id NOT IN (
                    SELECT id FROM audit_logs ORDER BY id DESC LIMIT ?
                )
                """,
                (self.max_rows,),
            )
        logger.info("AUDIT actor=%s ip=%s action=%s target=%s status=%s", actor, ip_address, action, safe_target, status)

    def list_recent(self, limit: int = 100) -> List[AuditEvent]:
        capped = max(1, min(limit, 500))
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT id, timestamp, actor, ip_address, action, target, status, detail FROM audit_logs ORDER BY id DESC LIMIT ?",
                (capped,),
            ).fetchall()
        events: List[AuditEvent] = []
        for row in rows:
            ts = float(row["timestamp"])
            iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
            events.append(
                AuditEvent(
                    id=int(row["id"]),
                    timestamp=ts,
                    iso_time=iso,
                    actor=str(row["actor"]),
                    ip_address=str(row["ip_address"]),
                    action=str(row["action"]),
                    target=row["target"],
                    status=str(row["status"]),
                    detail=row["detail"],
                )
            )
        return events
