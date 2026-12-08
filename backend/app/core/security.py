"""Device token primitives. Plaintext bearer tokens are never persisted."""

from __future__ import annotations

import hashlib
import hmac
import secrets


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def secure_equal(left: str | bytes, right: str | bytes) -> bool:
    return hmac.compare_digest(left, right)
