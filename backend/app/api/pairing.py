"""Admin pairing controls and the public Android pairing protocol."""

from __future__ import annotations

import ipaddress
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.auth import client_ip, require_local_dashboard
from app.services.network import network_info
from app.services.pairing import accept_pairing_request, create_pairing, decide_request, issue_approved_device, pending_requests
from app.services.rate_limit import allow


router = APIRouter(prefix="/api", tags=["pairing"])


class CreatePairingBody(BaseModel):
    host: str = Field(min_length=7, max_length=45)
    port: int = Field(ge=1, le=65535)

    @field_validator("host")
    @classmethod
    def require_private_ipv4(cls, value: str) -> str:
        try:
            address = ipaddress.ip_address(value)
        except ValueError as error:
            raise ValueError("host must be an IPv4 address") from error
        private_ranges = (ipaddress.ip_network("10.0.0.0/8"), ipaddress.ip_network("172.16.0.0/12"), ipaddress.ip_network("192.168.0.0/16"))
        if address.version != 4 or not any(address in network for network in private_ranges):
            raise ValueError("host must be a private LAN IPv4 address")
        return str(address)


class PairingRequestBody(BaseModel):
    session_id: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    token: Optional[str] = Field(default=None, min_length=32, max_length=128)
    pin: Optional[str] = Field(default=None, pattern=r"^\d{4}$")
    device_name: str = Field(min_length=1, max_length=80)
    platform: str = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def require_pairing_credential(self):
        qr_credentials = self.session_id is not None and self.token is not None
        if self.pin is not None:
            if self.session_id is not None or self.token is not None:
                raise ValueError("provide either the pairing PIN or QR credentials")
        elif not qr_credentials:
            raise ValueError("provide either the pairing PIN or QR credentials")
        return self

    @field_validator("device_name", "platform")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = "".join(character for character in value if character.isprintable()).strip()
        if not value:
            raise ValueError("value cannot be empty")
        return value


def _request_token(request: Request) -> str:
    scheme, separator, token = request.headers.get("authorization", "").partition(" ")
    if not separator or scheme.lower() != "bearer" or len(token) > 256:
        raise HTTPException(status_code=401, detail="Pairing request authentication required", headers={"WWW-Authenticate": "Bearer"})
    return token.strip()


@router.get("/network/info")
async def get_network_info(_: object = Depends(require_local_dashboard)) -> dict:
    return network_info()


@router.post("/pairing/create")
async def create_pairing_session(body: CreatePairingBody, request: Request, response: Response, _: object = Depends(require_local_dashboard)) -> dict:
    path = request.app.state.database_path
    if not allow(path, "pairing-create", client_ip(request), limit=8, window_seconds=600):
        raise HTTPException(status_code=429, detail="Pairing creation rate limit reached")
    info = create_pairing(path, body.host, body.port)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return info


@router.post("/pairing/request", status_code=202)
async def request_pairing(body: PairingRequestBody, request: Request, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    path = request.app.state.database_path
    address = client_ip(request)
    if body.pin is not None and not allow(path, "pairing-pin-request", address, limit=3, window_seconds=120):
        raise HTTPException(status_code=429, detail="Pairing PIN attempt limit reached")
    if not allow(path, "pairing-request", address, limit=5, window_seconds=60):
        raise HTTPException(status_code=429, detail="Pairing request rate limit reached")
    try:
        result = accept_pairing_request(path, body.session_id, body.token, body.device_name, body.platform, address, manual_code=body.pin)
        if body.pin is not None:
            response.status_code = 200
        return result
    except ValueError as error:
        reason = str(error)
        if reason == "PAIRING_EXPIRED":
            raise HTTPException(status_code=410, detail="Pairing session expired")
        if reason == "PAIRING_USED":
            raise HTTPException(status_code=409, detail="Pairing token is no longer available")
        raise HTTPException(status_code=401, detail="Invalid pairing credentials")


@router.get("/pairing/requests/{request_id}/status")
async def pairing_status(request_id: str, request: Request, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    if re.fullmatch(r"[0-9a-f]{32}", request_id) is None:
        raise HTTPException(status_code=404, detail="Pairing request not found")
    path = request.app.state.database_path
    if not allow(path, "pairing-poll", client_ip(request), limit=30, window_seconds=60):
        raise HTTPException(status_code=429, detail="Pairing status rate limit reached")
    try:
        return issue_approved_device(path, request_id, _request_token(request))
    except TimeoutError:
        raise HTTPException(status_code=410, detail="Pairing request expired")
    except PermissionError:
        raise HTTPException(status_code=401, detail="Invalid pairing request credentials")


@router.get("/pairing/requests")
async def list_pairing_requests(request: Request, _: object = Depends(require_local_dashboard)) -> dict:
    return {"requests": pending_requests(request.app.state.database_path)}


async def _decide(request_id: str, approved: bool, request: Request) -> dict:
    if re.fullmatch(r"[0-9a-f]{32}", request_id) is None:
        raise HTTPException(status_code=404, detail="Pairing request not found")
    try:
        return decide_request(request.app.state.database_path, request_id, approved)
    except LookupError:
        raise HTTPException(status_code=404, detail="Pairing request not found")
    except TimeoutError:
        raise HTTPException(status_code=410, detail="Pairing request expired")
    except ValueError:
        raise HTTPException(status_code=409, detail="Pairing request is no longer pending")


@router.post("/pairing/requests/{request_id}/approve")
async def approve_pairing(request_id: str, request: Request, _: object = Depends(require_local_dashboard)) -> dict:
    return await _decide(request_id, True, request)


@router.post("/pairing/requests/{request_id}/reject")
async def reject_pairing(request_id: str, request: Request, _: object = Depends(require_local_dashboard)) -> dict:
    return await _decide(request_id, False, request)
