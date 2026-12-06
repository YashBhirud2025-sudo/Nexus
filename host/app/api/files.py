"""Restricted file browsing, upload, and download API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse

from host.app.models.schemas import FileListResponse
from host.app.security.authentication import AuthenticatedSession
from host.app.security.permissions import require_permission
from host.app.security.rate_limit import get_client_ip
from host.app.services.file_service import PathSecurityError

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("/roots")
def list_approved_roots(
    request: Request,
    _session: AuthenticatedSession = Depends(require_permission("files_read")),
) -> dict:
    return {
        "roots": request.app.state.file_service.list_roots(),
        "max_upload_mb": request.app.state.settings.nexus_max_upload_mb,
    }


@router.get("/list", response_model=FileListResponse)
def list_files(
    request: Request,
    root_id: int = Query(default=0, ge=0),
    path: str = Query(default="", max_length=512),
    _session: AuthenticatedSession = Depends(require_permission("files_read")),
) -> FileListResponse:
    try:
        return request.app.state.file_service.list_directory(root_id, path)
    except PathSecurityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/download")
def download_file(
    request: Request,
    root_id: int = Query(default=0, ge=0),
    path: str = Query(..., min_length=1, max_length=512),
    session: AuthenticatedSession = Depends(require_permission("files_read")),
) -> FileResponse:
    try:
        file_path = request.app.state.file_service.get_download_path(root_id, path)
    except PathSecurityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="file_download",
        target=f"root={root_id}:{path}",
        status="ok",
    )
    return FileResponse(path=str(file_path), filename=file_path.name)


@router.post("/upload")
async def upload_file(
    request: Request,
    root_id: int = Form(default=0),
    path: str = Form(default=""),
    file: UploadFile = File(...),
    session: AuthenticatedSession = Depends(require_permission("files_write")),
) -> dict:
    max_bytes = request.app.state.file_service.max_upload_bytes
    chunks = []
    total = 0
    while True:
        chunk = await file.read(1024 * 256)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum allowed size ({request.app.state.settings.nexus_max_upload_mb} MB).",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    try:
        saved_rel, size_bytes = request.app.state.file_service.save_uploaded_bytes(
            root_id,
            path,
            file.filename or "upload.bin",
            content,
        )
    except PathSecurityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    request.app.state.audit_service.record(
        actor=session.device_name,
        ip_address=get_client_ip(request),
        action="file_upload",
        target=f"root={root_id}:{saved_rel}",
        status="ok",
        detail=f"{size_bytes} bytes",
    )
    return {"ok": True, "relative_path": saved_rel, "size_bytes": size_bytes}
