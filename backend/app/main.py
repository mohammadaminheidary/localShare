"""LocalShare's HTTP API and locally served dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Dict

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.devices import router as devices_router
from app.api.pairing import router as pairing_router
from app.config import DATABASE_PATH, FRONTEND_DIR, MAX_UPLOAD_BYTES
from app.services.auth import require_file_access
from app.services.database import initialize_database
from app.services.files import UploadTooLargeError, get_file, list_files, save_upload


@asynccontextmanager
async def lifespan(application: FastAPI):
    database_path = getattr(application.state, "database_path", DATABASE_PATH)
    application.state.database_path = database_path
    initialize_database(database_path)
    yield


app = FastAPI(title="LocalShare", version="0.2.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
app.include_router(pairing_router)
app.include_router(devices_router)


@app.get("/", include_in_schema=False)
async def dashboard() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/manifest.webmanifest", include_in_schema=False)
async def web_manifest() -> FileResponse:
    return FileResponse(
        FRONTEND_DIR / "manifest.webmanifest",
        media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/sw.js", include_in_schema=False)
async def service_worker() -> FileResponse:
    return FileResponse(
        FRONTEND_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


@app.get("/api/health")
async def health() -> Dict[str, str]:
    return {"status": "ok", "service": "LocalShare"}


@app.get("/api/files", dependencies=[Depends(require_file_access)])
async def files() -> dict:
    return {"files": list_files()}


@app.post("/api/files/upload", status_code=201, dependencies=[Depends(require_file_access)])
async def upload_file(file: UploadFile = File(...)) -> dict:
    try:
        return await save_upload(file)
    except UploadTooLargeError:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_BYTES} byte limit")


@app.get("/api/files/download/{file_id}", dependencies=[Depends(require_file_access)])
async def download_file(file_id: str) -> FileResponse:
    result = get_file(file_id)
    if result is None:
        raise HTTPException(status_code=404, detail="File not found")
    record, path = result
    return FileResponse(path, filename=record["name"], media_type="application/octet-stream")

