"""Single-use QR/PIN pairing sessions and one-time device credential issuance."""

from __future__ import annotations

import base64
import hmac
import io
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from uuid import uuid4

import qrcode

from app.config import PAIRING_REQUEST_TTL_SECONDS, PAIRING_TOKEN_TTL_SECONDS
from app.core.security import new_token, token_hash
from app.services.database import connect, iso_time


def create_pairing(path: str | Path, host: str, port: int) -> dict:
    now = time.time()
    session_id = uuid4().hex
    pairing_token = new_token()
    manual_code = f"{secrets.randbelow(10_000):04d}"
    expires_at = now + PAIRING_TOKEN_TTL_SECONDS
    payload = {
        "service": "LocalShare",
        "version": 1,
        "host": host,
        "port": port,
        "session_id": session_id,
        "token": pairing_token,
    }
    pairing_data = json.dumps(payload, separators=(",", ":"))
    image = qrcode.make(pairing_data)
    output = io.BytesIO()
    image.save(output, format="PNG")
    qr_code = "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "UPDATE pairing_sessions SET state = 'expired', token_hash = NULL, manual_code_hash = NULL WHERE state = 'open' AND expires_at <= ?",
            (now,),
        )
        connection.execute(
            "DELETE FROM pairing_sessions WHERE created_at <= ? AND state IN ('expired', 'rejected', 'completed')",
            (now - 7 * 24 * 60 * 60,),
        )
        code_hash = token_hash(manual_code)
        for _ in range(100):
            collision = connection.execute(
                "SELECT 1 FROM pairing_sessions WHERE manual_code_hash = ? AND state = 'open' AND expires_at > ? LIMIT 1",
                (code_hash, now),
            ).fetchone()
            if collision is None:
                break
            manual_code = f"{secrets.randbelow(10_000):04d}"
            code_hash = token_hash(manual_code)
        else:
            connection.rollback()
            raise RuntimeError("Unable to allocate a unique pairing PIN")
        connection.execute(
            "INSERT INTO pairing_sessions(session_id, token_hash, manual_code_hash, created_at, expires_at, state) VALUES(?, ?, ?, ?, ?, 'open')",
            (session_id, token_hash(pairing_token), code_hash, now, expires_at),
        )
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "session_id": session_id,
        "host": host,
        "port": port,
        "expires_at": iso_time(expires_at),
        "qr_code": qr_code,
        "manual_code": manual_code,
        # The temporary QR payload is also exposed for browsers without camera access.
        "pairing_data": pairing_data,
    }


def accept_pairing_request(
    path: str | Path,
    session_id: str | None,
    pairing_token: str | None,
    device_name: str,
    platform: str,
    client_ip: str,
    manual_code: str | None = None,
) -> dict:
    now = time.time()
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        if manual_code is not None:
            if re.fullmatch(r"\d{4}", manual_code) is None:
                connection.rollback()
                raise ValueError("PAIRING_INVALID")
            code_hash = token_hash(manual_code)
            session = connection.execute(
                "SELECT * FROM pairing_sessions WHERE manual_code_hash = ? AND state = 'open' AND expires_at > ? LIMIT 1",
                (code_hash, now),
            ).fetchone()
            if session is None:
                expired = connection.execute(
                    "SELECT session_id FROM pairing_sessions WHERE manual_code_hash = ? AND state = 'open' AND expires_at <= ?",
                    (code_hash, now),
                ).fetchall()
                if expired:
                    connection.execute(
                        "UPDATE pairing_sessions SET state = 'expired', token_hash = NULL, manual_code_hash = NULL WHERE manual_code_hash = ? AND state = 'open' AND expires_at <= ?",
                        (code_hash, now),
                    )
                    connection.commit()
                    raise ValueError("PAIRING_EXPIRED")
                connection.rollback()
                raise ValueError("PAIRING_INVALID")
        else:
            session = connection.execute("SELECT * FROM pairing_sessions WHERE session_id = ?", (session_id,)).fetchone()
            if session is None or session["state"] != "open" or session["token_hash"] is None:
                connection.rollback()
                raise ValueError("PAIRING_USED")
        if session["expires_at"] <= now:
            connection.execute("UPDATE pairing_sessions SET state = 'expired', token_hash = NULL, manual_code_hash = NULL WHERE session_id = ?", (session["session_id"],))
            connection.commit()
            raise ValueError("PAIRING_EXPIRED")
        if manual_code is None and (
            pairing_token is None or session["token_hash"] is None or
            not hmac.compare_digest(token_hash(pairing_token), session["token_hash"])
        ):
            connection.rollback()
            raise ValueError("PAIRING_INVALID")
        if manual_code is not None:
            device_id = uuid4().hex
            access_token = new_token()
            connection.execute(
                "INSERT INTO devices(device_id, name, platform, registered_at, token_hash) VALUES(?, ?, ?, ?, ?)",
                (device_id, device_name, platform, now, token_hash(access_token)),
            )
            connection.execute(
                "UPDATE pairing_sessions SET token_hash = NULL, manual_code_hash = NULL, state = 'completed', device_id = ? WHERE session_id = ?",
                (device_id, session["session_id"]),
            )
            connection.commit()
            return {"status": "approved", "device_id": device_id, "access_token": access_token}
        request_id = uuid4().hex
        request_token = new_token()
        connection.execute(
            """UPDATE pairing_sessions
               SET token_hash = NULL, manual_code_hash = NULL, state = 'pending', request_id = ?, request_token_hash = ?,
                   request_expires_at = ?, device_name = ?, platform = ?, client_ip = ?
               WHERE session_id = ?""",
            (request_id, token_hash(request_token), now + PAIRING_REQUEST_TTL_SECONDS, device_name, platform, client_ip, session["session_id"]),
        )
        connection.commit()
        return {"request_id": request_id, "request_token": request_token, "status": "pending", "expires_in": PAIRING_REQUEST_TTL_SECONDS}
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def pending_requests(path: str | Path) -> list[dict]:
    now = time.time()
    connection = connect(path)
    try:
        connection.execute("UPDATE pairing_sessions SET state = 'expired', request_token_hash = NULL WHERE state IN ('pending', 'approved') AND request_expires_at <= ?", (now,))
        rows = connection.execute(
            """SELECT request_id, session_id, device_name, platform, client_ip, created_at, state
               FROM pairing_sessions WHERE state IN ('pending', 'approved') ORDER BY created_at"""
        ).fetchall()
        return [
            {
                "request_id": row["request_id"], "session_id": row["session_id"],
                "device_name": row["device_name"], "platform": row["platform"],
                "client_ip": row["client_ip"], "requested_at": iso_time(row["created_at"]), "status": row["state"],
            }
            for row in rows
        ]
    finally:
        connection.close()


def decide_request(path: str | Path, request_id: str, approved: bool) -> dict:
    now = time.time()
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT state, request_expires_at FROM pairing_sessions WHERE request_id = ?", (request_id,)).fetchone()
        if row is None:
            connection.rollback()
            raise LookupError("PAIRING_REQUEST_NOT_FOUND")
        if row["request_expires_at"] is None or row["request_expires_at"] <= now:
            connection.execute("UPDATE pairing_sessions SET state = 'expired', request_token_hash = NULL WHERE request_id = ?", (request_id,))
            connection.commit()
            raise TimeoutError("PAIRING_REQUEST_EXPIRED")
        if row["state"] != "pending":
            connection.rollback()
            raise ValueError("PAIRING_REQUEST_ALREADY_DECIDED")
        state = "approved" if approved else "rejected"
        connection.execute("UPDATE pairing_sessions SET state = ?, approved_at = ? WHERE request_id = ?", (state, now if approved else None, request_id))
        connection.commit()
        return {"request_id": request_id, "status": state}
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def issue_approved_device(path: str | Path, request_id: str, request_token: str) -> dict:
    """Atomically consume an approved poll credential and return one device token."""
    now = time.time()
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT * FROM pairing_sessions WHERE request_id = ?", (request_id,)).fetchone()
        if row is None or row["request_token_hash"] is None or not hmac.compare_digest(token_hash(request_token), row["request_token_hash"]):
            connection.rollback()
            raise PermissionError("PAIRING_POLL_INVALID")
        if row["request_expires_at"] is None or row["request_expires_at"] <= now:
            connection.execute("UPDATE pairing_sessions SET state = 'expired', request_token_hash = NULL WHERE request_id = ?", (request_id,))
            connection.commit()
            raise TimeoutError("PAIRING_REQUEST_EXPIRED")
        if row["state"] == "pending":
            connection.commit()
            return {"status": "pending"}
        if row["state"] == "rejected":
            connection.commit()
            return {"status": "rejected"}
        if row["state"] != "approved":
            connection.rollback()
            raise PermissionError("PAIRING_POLL_INVALID")
        device_id = uuid4().hex
        access_token = new_token()
        connection.execute(
            "INSERT INTO devices(device_id, name, platform, registered_at, token_hash) VALUES(?, ?, ?, ?, ?)",
            (device_id, row["device_name"], row["platform"], now, token_hash(access_token)),
        )
        connection.execute(
            "UPDATE pairing_sessions SET state = 'completed', request_token_hash = NULL, device_id = ? WHERE request_id = ?",
            (device_id, request_id),
        )
        connection.commit()
        return {"status": "approved", "device_id": device_id, "access_token": access_token}
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()
