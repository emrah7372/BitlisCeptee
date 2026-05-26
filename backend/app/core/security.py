from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import bcrypt as _bcrypt_lib
from jose import JWTError, jwt

from app.config import settings

# ---------------------------------------------------------------------------
# Password hashing  (bcrypt 5.x direct — passlib 1.7.4 not compatible)
# ---------------------------------------------------------------------------


def hash_password(plain: str) -> str:
    return _bcrypt_lib.hashpw(plain.encode("utf-8"), _bcrypt_lib.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _bcrypt_lib.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Refresh token — opaque random string, stored as SHA-256 hash in DB
# ---------------------------------------------------------------------------

def generate_refresh_token() -> str:
    """Return a cryptographically random URL-safe token (86 chars)."""
    return secrets.token_urlsafe(64)


def hash_token(raw: str) -> str:
    """SHA-256 hex digest of a raw token string."""
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# JWT access token
# ---------------------------------------------------------------------------

def create_access_token(user_id: str | UUID, role: str, jti: str) -> str:
    """
    Create a signed JWT access token.

    Payload fields:
      sub  — user UUID as string
      role — user role string
      jti  — unique token ID (used for Redis blacklisting on logout)
      type — 'access' (safety guard against misuse of refresh tokens as access)
      iat  — issued-at timestamp
      exp  — expiry timestamp
    """
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "jti": jti,
        "type": "access",
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT access token.
    Raises jose.JWTError on any failure (expired, bad signature, wrong type).
    """
    payload: dict[str, Any] = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.algorithm],
    )
    if payload.get("type") != "access":
        raise JWTError("Token type mismatch — expected 'access'")
    return payload
