"""Application configuration and structured logging setup for NEXUS."""

from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ALL_PERMISSIONS: tuple[str, ...] = (
    "telemetry",
    "processes_read",
    "processes_control",
    "media",
    "remote_input",
    "system_controls",
    "files_read",
    "files_write",
    "admin",
)

DEFAULT_APPROVED_APPS: Dict[str, str] = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "explorer": "explorer.exe",
    "task_manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "paint": "mspaint.exe",
}


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    nexus_host: str = Field(default="0.0.0.0", alias="NEXUS_HOST")
    nexus_port: int = Field(default=8443, ge=1, le=65535, alias="NEXUS_PORT")
    nexus_lan_only: bool = Field(default=True, alias="NEXUS_LAN_ONLY")
    nexus_tls_enabled: bool = Field(default=False, alias="NEXUS_TLS_ENABLED")
    nexus_tls_cert_path: str = Field(default="data/certs/nexus-cert.pem", alias="NEXUS_TLS_CERT_PATH")
    nexus_tls_key_path: str = Field(default="data/certs/nexus-key.pem", alias="NEXUS_TLS_KEY_PATH")

    nexus_db_path: str = Field(default="data/nexus.db", alias="NEXUS_DB_PATH")
    nexus_log_level: str = Field(default="INFO", alias="NEXUS_LOG_LEVEL")
    nexus_log_file: str = Field(default="data/nexus.log", alias="NEXUS_LOG_FILE")

    nexus_pairing_ttl_seconds: int = Field(default=300, ge=30, le=3600, alias="NEXUS_PAIRING_TTL_SECONDS")
    nexus_session_ttl_hours: int = Field(default=168, ge=1, le=8760, alias="NEXUS_SESSION_TTL_HOURS")
    nexus_pairing_max_attempts: int = Field(default=5, ge=1, le=20, alias="NEXUS_PAIRING_MAX_ATTEMPTS")
    nexus_pairing_lockout_seconds: int = Field(default=120, ge=10, le=3600, alias="NEXUS_PAIRING_LOCKOUT_SECONDS")
    nexus_default_permissions: str = Field(
        default="telemetry,processes_read,media,remote_input,files_read,admin",
        alias="NEXUS_DEFAULT_PERMISSIONS",
    )

    nexus_default_refresh_ms: int = Field(default=2000, ge=500, le=60000, alias="NEXUS_DEFAULT_REFRESH_MS")
    nexus_history_memory_max_points: int = Field(default=600, ge=30, le=10000, alias="NEXUS_HISTORY_MEMORY_MAX_POINTS")
    nexus_history_db_max_rows: int = Field(default=5000, ge=100, le=100000, alias="NEXUS_HISTORY_DB_MAX_ROWS")
    nexus_history_persist: bool = Field(default=True, alias="NEXUS_HISTORY_PERSIST")

    nexus_allowed_roots: str = Field(default="data/shared", alias="NEXUS_ALLOWED_ROOTS")
    nexus_max_upload_mb: int = Field(default=50, ge=1, le=1024, alias="NEXUS_MAX_UPLOAD_MB")
    nexus_approved_apps: str = Field(default="", alias="NEXUS_APPROVED_APPS")

    @field_validator("nexus_log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        upper = value.strip().upper()
        if upper not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            return "INFO"
        return upper

    def resolve_path(self, raw_path: str) -> Path:
        """Resolve relative paths against PROJECT_ROOT."""
        candidate = Path(raw_path)
        if candidate.is_absolute():
            return candidate.resolve()
        return (PROJECT_ROOT / candidate).resolve()

    @property
    def db_path(self) -> Path:
        return self.resolve_path(self.nexus_db_path)

    @property
    def log_file_path(self) -> Path:
        return self.resolve_path(self.nexus_log_file)

    @property
    def tls_cert_path(self) -> Path:
        return self.resolve_path(self.nexus_tls_cert_path)

    @property
    def tls_key_path(self) -> Path:
        return self.resolve_path(self.nexus_tls_key_path)

    @property
    def default_permissions_list(self) -> List[str]:
        items = [p.strip() for p in self.nexus_default_permissions.split(",") if p.strip()]
        return [p for p in items if p in ALL_PERMISSIONS]

    @property
    def allowed_roots_paths(self) -> List[Path]:
        if not self.nexus_allowed_roots.strip():
            return []
        sep = ";" if ";" in self.nexus_allowed_roots else os.pathsep
        roots: List[Path] = []
        for raw in self.nexus_allowed_roots.split(sep):
            trimmed = raw.strip()
            if trimmed:
                roots.append(self.resolve_path(trimmed))
        return roots

    @property
    def approved_apps_map(self) -> Dict[str, str]:
        apps = dict(DEFAULT_APPROVED_APPS)
        raw = self.nexus_approved_apps.strip()
        if not raw:
            return apps
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                for k, v in parsed.items():
                    if isinstance(k, str) and isinstance(v, str) and k.strip() and v.strip():
                        apps[k.strip().lower()] = v.strip()
                return apps
        except json.JSONDecodeError:
            pass
        for item in raw.split(","):
            if "=" in item:
                k, v = item.split("=", 1)
                if k.strip() and v.strip():
                    apps[k.strip().lower()] = v.strip()
        return apps


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime Settings instance."""
    return Settings()


def configure_logging(settings: Settings) -> logging.Logger:
    """Configure structured console and file logging without secret leakage."""
    settings.log_file_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("nexus")
    logger.setLevel(getattr(logging, settings.nexus_log_level, logging.INFO))
    logger.propagate = False

    if not logger.handlers:
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        file_handler = logging.FileHandler(settings.log_file_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
        logger.addHandler(file_handler)
    return logger
