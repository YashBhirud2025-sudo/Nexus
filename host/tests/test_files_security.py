"""Security and functional tests for restricted file browser, upload, and download."""

from __future__ import annotations

from pathlib import Path

from host.tests.conftest import issue_token


def test_file_upload_list_download_and_traversal_blocked(nexus_env):
    app, client, shared_dir = nexus_env
    token, _ = issue_token(app, permissions=["files_read", "files_write"])
    hdr = {"Authorization": f"Bearer {token}"}

    # Upload inside approved root
    up = client.post(
        "/api/files/upload",
        data={"root_id": "0", "path": ""},
        files={"file": ("hello.txt", b"nexus-file-content", "text/plain")},
        headers=hdr,
    )
    assert up.status_code == 200
    assert (shared_dir / "hello.txt").read_bytes() == b"nexus-file-content"

    # List directory
    lst = client.get("/api/files/list?root_id=0&path=", headers=hdr)
    assert lst.status_code == 200
    assert any(e["name"] == "hello.txt" for e in lst.json()["entries"])

    # Download file
    dl = client.get("/api/files/download?root_id=0&path=hello.txt", headers=hdr)
    assert dl.status_code == 200
    assert dl.content == b"nexus-file-content"

    # Path traversal attempts MUST be blocked (403)
    for bad_path in ("../nexus_test.db", "../../Windows/win.ini", "C:/Windows/win.ini", "/etc/passwd"):
        r_list = client.get(f"/api/files/list?root_id=0&path={bad_path}", headers=hdr)
        assert r_list.status_code == 403
        r_dl = client.get(f"/api/files/download?root_id=0&path={bad_path}", headers=hdr)
        assert r_dl.status_code == 403

    # Oversized upload (>1 MB in test fixture) MUST be rejected (413)
    big_bytes = b"A" * (1024 * 1024 + 128)
    big_up = client.post(
        "/api/files/upload",
        data={"root_id": "0", "path": ""},
        files={"file": ("too_big.bin", big_bytes, "application/octet-stream")},
        headers=hdr,
    )
    assert big_up.status_code == 413
