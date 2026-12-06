"""One-time 6-digit pairing code manager with brute-force lockout."""

from __future__ import annotations

import logging
import secrets
import threading
import time
from typing import Optional

from host.app.security.authentication import hash_secret
from host.app.security.database import Database

logger = logging.getLogger("nexus.pairing")


class PairingService:
    """Manages short-lived one-time pairing codes shown on the Windows host."""

    def __init__(
        self,
        db: Database,
        ttl_seconds: int = 300,
        max_attempts: int = 5,
        lockout_seconds: int = 120,
    ) -> None:
        self.db = db
        self.ttl_seconds = ttl_seconds
        self.max_attempts = max_attempts
        self.lockout_seconds = lockout_seconds
        self._lock = threading.Lock()
        self._active_plain_code: Optional[str] = None
        self._active_expires_at: float = 0.0
        self._failed_attempts: int = 0
        self._lockout_until: float = 0.0

    def generate_code(self) -> tuple[str, float]:
        """Generate a fresh 6-digit pairing code, invalidating prior unused codes."""
        code = f"{secrets.randbelow(1_000_000):06d}"
        now = time.time()
        expires_at = now + self.ttl_seconds
        code_hash = hash_secret(code)

        with self._lock:
            with self.db.connection() as conn:
                conn.execute("UPDATE pairing_codes SET used = 1 WHERE used = 0")
                conn.execute(
                    "INSERT INTO pairing_codes (code_hash, created_at, expires_at, used) VALUES (?, ?, ?, 0)",
                    (code_hash, now, expires_at),
                )
            self._active_plain_code = code
            self._active_expires_at = expires_at
            self._failed_attempts = 0
            self._lockout_until = 0.0

        logger.info("Generated new NEXUS pairing code (expires in %ds).", self.ttl_seconds)
        return code, expires_at

    def get_active_code_for_localhost(self) -> Optional[dict]:
        """Return active code ONLY for host-local display; returns None if expired/used."""
        with self._lock:
            now = time.time()
            if not self._active_plain_code or now >= self._active_expires_at:
                return None
            return {
                "code": self._active_plain_code,
                "expires_at": self._active_expires_at,
                "seconds_remaining": int(self._active_expires_at - now),
            }

    def verify_and_consume(self, submitted_code: str) -> tuple[bool, str]:
        """Validate a submitted pairing code and consume it on success."""
        cleaned = submitted_code.strip()
        now = time.time()

        with self._lock:
            if now < self._lockout_until:
                wait_secs = int(self._lockout_until - now) + 1
                return False, f"Pairing locked due to failed attempts. Retry in {wait_secs}s."

            code_hash = hash_secret(cleaned)
            with self.db.connection() as conn:
                row = conn.execute(
                    """
                    SELECT id, expires_at, used
                    FROM pairing_codes
                    WHERE code_hash = ? AND used = 0
                    ORDER BY id DESC LIMIT 1
                    """,
                    (code_hash,),
                ).fetchone()

                if row and float(row["expires_at"]) > now:
                    conn.execute("UPDATE pairing_codes SET used = 1 WHERE id = ?", (row["id"],))
                    self._active_plain_code = None
                    self._active_expires_at = 0.0
                    self._failed_attempts = 0
                    return True, "paired"

            self._failed_attempts += 1
            if self._failed_attempts >= self.max_attempts:
                self._lockout_until = now + self.lockout_seconds
                self._active_plain_code = None
                self._active_expires_at = 0.0
                with self.db.connection() as conn:
                    conn.execute("UPDATE pairing_codes SET used = 1 WHERE used = 0")
                return False, f"Too many failed pairing attempts. Code invalidated; retry in {self.lockout_seconds}s."
            return False, "Invalid or expired pairing code."
