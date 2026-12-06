"""Restricted file management service with strict approved-root containment."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

from host.app.models.schemas import FileEntry, FileListResponse

INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class PathSecurityError(PermissionError):
    """Raised when a path attempts to escape an approved root."""


class FileService:
    """Allows browsing, uploading, and downloading strictly inside approved folders."""

    def __init__(self, allowed_roots: List[Path], max_upload_mb: int = 50) -> None:
        self.roots: List[Path] = []
        for root in allowed_roots:
            resolved = root.resolve()
            resolved.mkdir(parents=True, exist_ok=True)
            self.roots.append(resolved)
        self.max_upload_bytes = max_upload_mb * 1024 * 1024

    def list_roots(self) -> List[dict]:
        return [
            {"root_id": idx, "label": root.name or str(root), "path": str(root)}
            for idx, root in enumerate(self.roots)
        ]

    def _get_root(self, root_id: int) -> Path:
        if root_id < 0 or root_id >= len(self.roots):
            raise PathSecurityError("Invalid or unapproved root folder ID.")
        return self.roots[root_id]

    def resolve_safe_path(self, root_id: int, relative_path: str = "") -> tuple[Path, Path]:
        root = self._get_root(root_id)
        cleaned = (relative_path or "").replace("\\", "/").strip()
        if "\x00" in cleaned:
            raise PathSecurityError("Invalid null byte in path.")
        if cleaned.startswith("/") or (len(cleaned) >= 2 and cleaned[1] == ":"):
            raise PathSecurityError("Absolute or drive-qualified paths are not permitted.")

        target = (root / cleaned).resolve() if cleaned else root
        if target != root and not target.is_relative_to(root):
            raise PathSecurityError("Path traversal outside approved root is blocked.")
        return root, target

    def validate_filename(self, filename: str) -> str:
        name = Path(filename).name.strip()
        if not name or name in {".", ".."} or INVALID_FILENAME_RE.search(name):
            raise ValueError("Invalid filename.")
        return name

    def list_directory(self, root_id: int, relative_path: str = "") -> FileListResponse:
        root, target = self.resolve_safe_path(root_id, relative_path)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError("Requested folder does not exist.")

        entries: List[FileEntry] = []
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            resolved_child = child.resolve()
            if not resolved_child.is_relative_to(root):
                # Skip symlinks pointing outside the approved root.
                continue
            try:
                stat = child.stat()
            except OSError:
                continue
            rel = resolved_child.relative_to(root).as_posix()
            mod_iso = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
            entries.append(
                FileEntry(
                    name=child.name,
                    relative_path=rel,
                    is_dir=child.is_dir(),
                    size_bytes=0 if child.is_dir() else int(stat.st_size),
                    modified_iso=mod_iso,
                )
            )

        current_rel = "" if target == root else target.relative_to(root).as_posix()
        return FileListResponse(
            root_id=root_id,
            root_label=root.name or str(root),
            current_path=current_rel,
            entries=entries,
        )

    def get_download_path(self, root_id: int, relative_path: str) -> Path:
        _, target = self.resolve_safe_path(root_id, relative_path)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError("Requested file does not exist.")
        return target

    def save_uploaded_bytes(self, root_id: int, relative_dir: str, filename: str, content: bytes) -> Tuple[str, int]:
        if len(content) > self.max_upload_bytes:
            raise ValueError(f"File exceeds maximum allowed size ({self.max_upload_bytes // (1024 * 1024)} MB).")
        safe_name = self.validate_filename(filename)
        root, dest_dir = self.resolve_safe_path(root_id, relative_dir)
        if not dest_dir.exists() or not dest_dir.is_dir():
            raise FileNotFoundError("Destination folder does not exist.")

        dest_file = (dest_dir / safe_name).resolve()
        if not dest_file.is_relative_to(root):
            raise PathSecurityError("Upload destination escaped approved root.")
        dest_file.write_bytes(content)
        return dest_file.relative_to(root).as_posix(), len(content)
