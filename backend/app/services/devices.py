"""Persistent registered-device administration."""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3
import time

from app.services.database import connect, iso_time


def _serialize(row: sqlite3.Row) -> dict:
    revoked = row["revoked_at"] is not None
    return {
        "device_id": row["device_id"],
        "name": row["name"],
        "platform": row["platform"],
        "registered_at": iso_time(row["registered_at"]),
        "last_active": iso_time(row["last_active"]),
        "status": "revoked" if revoked else "active",
        "revoked_at": iso_time(row["revoked_at"]),
    }


def list_devices(path: str | Path) -> list[dict]:
    connection = connect(path)
    try:
        rows = connection.execute("SELECT * FROM devices ORDER BY registered_at DESC").fetchall()
        return [_serialize(row) for row in rows]
    finally:
        connection.close()


def get_device(path: str | Path, device_id: str) -> dict | None:
    if re.fullmatch(r"[0-9a-f]{32}", device_id) is None:
        return None
    connection = connect(path)
    try:
        row = connection.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        return _serialize(row) if row else None
    finally:
        connection.close()


def rename_device(path: str | Path, device_id: str, name: str) -> dict | None:
    if re.fullmatch(r"[0-9a-f]{32}", device_id) is None:
        return None
    connection = connect(path)
    try:
        connection.execute("UPDATE devices SET name = ? WHERE device_id = ?", (name, device_id))
        row = connection.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        return _serialize(row) if row else None
    finally:
        connection.close()


def revoke_device(path: str | Path, device_id: str) -> dict | None:
    if re.fullmatch(r"[0-9a-f]{32}", device_id) is None:
        return None
    connection = connect(path)
    try:
        connection.execute("UPDATE devices SET revoked_at = COALESCE(revoked_at, ?) WHERE device_id = ?", (time.time(), device_id))
        row = connection.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        return _serialize(row) if row else None
    finally:
        connection.close()
