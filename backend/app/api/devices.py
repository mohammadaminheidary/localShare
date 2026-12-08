"""Administrator-only registered device management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from app.services.auth import require_local_dashboard
from app.services.devices import get_device, list_devices, rename_device, revoke_device


router = APIRouter(prefix="/api/devices", tags=["devices"], dependencies=[Depends(require_local_dashboard)])


class RenameBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def safe_name(cls, value: str) -> str:
        value = "".join(character for character in value if character.isprintable()).strip()
        if not value:
            raise ValueError("Device name cannot be empty")
        return value


@router.get("")
async def devices(request: Request) -> dict:
    return {"devices": list_devices(request.app.state.database_path)}


@router.get("/{device_id}")
async def device_detail(device_id: str, request: Request) -> dict:
    device = get_device(request.app.state.database_path, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


@router.delete("/{device_id}")
async def delete_device(device_id: str, request: Request) -> dict:
    device = revoke_device(request.app.state.database_path, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


@router.post("/{device_id}/revoke")
async def revoke(device_id: str, request: Request) -> dict:
    device = revoke_device(request.app.state.database_path, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


@router.post("/{device_id}/rename")
async def rename(device_id: str, body: RenameBody, request: Request) -> dict:
    device = rename_device(request.app.state.database_path, device_id, body.name)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device
