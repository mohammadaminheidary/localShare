"""Loopback dashboard access and bearer authentication for registered devices."""

from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import re
import time

from fastapi import HTTPException, Request

from app.core.security import secure_equal, token_hash
from app.services.database import connect


@dataclass(frozen=True)
class Principal:
    kind: str
    device_id: str | None = None


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def is_loopback(request: Request) -> bool:
    try:
        return ipaddress.ip_address(client_ip(request)).is_loopback
    except ValueError:
        return False


def verify_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    expected = f"{request.url.scheme}://{request.url.netloc}"
    if origin != expected:
        raise HTTPException(status_code=403, detail="Request origin is not allowed")


def require_local_dashboard(request: Request) -> Principal:
    """Allow dashboard controls only from the server machine, with same-origin writes."""
    if not is_loopback(request) or request.headers.get("authorization"):
        raise HTTPException(status_code=403, detail="Local dashboard access only")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        verify_same_origin(request)
    return Principal("local")


def _device_principal(request: Request, bearer: str) -> Principal | None:
    if len(bearer) > 256 or re.fullmatch(r"[A-Za-z0-9_-]{32,128}", bearer) is None:
        return None
    digest = token_hash(bearer)
    now = time.time()
    connection = connect(request.app.state.database_path)
    try:
        rows = connection.execute("SELECT device_id, token_hash FROM devices WHERE revoked_at IS NULL").fetchall()
        for row in rows:
            if secure_equal(digest, row["token_hash"]):
                connection.execute(
                    "UPDATE devices SET last_active = ? WHERE device_id = ? AND revoked_at IS NULL",
                    (now, row["device_id"]),
                )
                return Principal("device", row["device_id"])
        return None
    finally:
        connection.close()


def require_file_access(request: Request) -> Principal:
    authorization = request.headers.get("authorization")
    if authorization is not None:
        scheme, separator, credential = authorization.partition(" ")
        if separator and scheme.lower() == "bearer":
            principal = _device_principal(request, credential.strip())
            if principal is not None:
                return principal
        raise HTTPException(
            status_code=401,
            detail="A valid device bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return require_local_dashboard(request)
