"""Pytest fixtures for isolated NEXUS integration and security tests."""

from __future__ import annotations

from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient

from host.app.config import Settings
from host.app.main import create_app


@pytest.fixture()
def nexus_env(tmp_path: Path):
    shared_dir = tmp_path / "shared"
    shared_dir.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        NEXUS_DB_PATH=str(tmp_path / "nexus_test.db"),
        NEXUS_LOG_FILE=str(tmp_path / "nexus_test.log"),
        NEXUS_ALLOWED_ROOTS=str(shared_dir),
        NEXUS_MAX_UPLOAD_MB=1,
        NEXUS_HISTORY_PERSIST="true",
        NEXUS_LAN_ONLY="true",
    )
    app = create_app(custom_settings=settings)
    with TestClient(app) as client:
        yield app, client, shared_dir


def issue_token(app, device_name: str = "TestPhone", permissions: List[str] | None = None) -> tuple[str, str]:
    perms = permissions if permissions is not None else app.state.settings.default_permissions_list
    token, session = app.state.auth_service.create_session(device_name, perms)
    return token, session.device_id
