"""Disk-backed file operations. Upload contents are streamed in bounded chunks."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from uuid import uuid4

from fastapi import UploadFile

from app.config import CHUNK_SIZE, MAX_UPLOAD_BYTES, STORAGE_DIR


class UploadTooLargeError(Exception):
    """Raised when an upload exceeds the configured size limit."""


def _metadata_path(file_id: str) -> Path:
    return STORAGE_DIR / f"{file_id}.json"


def _content_path(file_id: str, suffix: str) -> Path:
    return STORAGE_DIR / f"{file_id}{suffix}"


def _valid_record(record: object, file_id: str) -> bool:
    if not isinstance(record, dict):
        return False
    suffix = record.get("suffix")
    return (
        record.get("id") == file_id
        and isinstance(record.get("name"), str)
        and isinstance(suffix, str)
        and len(suffix) <= 20
        and (suffix == "" or re.fullmatch(r"\.[^./\\]+", suffix) is not None)
    )


def list_files() -> list[dict]:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    for path in STORAGE_DIR.glob("*.json"):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            file_id = path.stem
            if not _valid_record(record, file_id):
                continue
            content_path = _content_path(record["id"], record["suffix"])
            if content_path.is_file():
                record["size"] = content_path.stat().st_size
                records.append(record)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(records, key=lambda item: item["name"].casefold())


def get_file(file_id: str) -> tuple[dict, Path] | None:
    if re.fullmatch(r"[0-9a-f]{32}", file_id) is None:
        return None
    metadata_path = _metadata_path(file_id)
    try:
        record = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not _valid_record(record, file_id):
            return None
        content_path = _content_path(file_id, record["suffix"])
        if content_path.is_file():
            record["size"] = content_path.stat().st_size
            return record, content_path
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return None


async def save_upload(upload: UploadFile) -> dict:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    # Strip any client-supplied directory components and control characters.
    supplied_name = (upload.filename or "upload").replace("\\", "/").split("/")[-1]
    safe_name = "".join(ch for ch in supplied_name if ch.isprintable()).strip(" .") or "upload"
    suffix = Path(safe_name).suffix[:20]
    file_id = uuid4().hex
    destination = _content_path(file_id, suffix)
    size = 0

    try:
        with destination.open("xb") as output:
            while chunk := await upload.read(CHUNK_SIZE):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise UploadTooLargeError
                output.write(chunk)
        record = {
            "id": file_id,
            "name": safe_name,
            "suffix": suffix,
            "size": size,
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }
        _metadata_path(file_id).write_text(json.dumps(record), encoding="utf-8")
        return record
    except BaseException:
        destination.unlink(missing_ok=True)
        _metadata_path(file_id).unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

