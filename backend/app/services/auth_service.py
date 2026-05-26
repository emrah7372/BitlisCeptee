from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse


# ---------------------------------------------------------------------------
# Domain exception — converted to HTTPException in the router layer
# ---------------------------------------------------------------------------

class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

async def register_user(data: RegisterRequest, db: AsyncSession) -> User:
    """
    Create a new user account.
    Raises AuthError(409) on duplicate email or phone.
    """
    # Duplicate email check
    result = await db.execute(
        select(User).where(User.email == data.email, User.deleted_at.is_(None))
    )
    if result.scalar_one_or_none():
        raise AuthError("This email address is already registered.", status_code=409)

    # Duplicate phone check (only when provided)
    if data.phone:
        result = await db.execute(
            select(User).where(User.phone == data.phone, User.deleted_at.is_(None))
        )
        if result.scalar_one_or_none():
            raise AuthError("This phone number is already registered.", status_code=409)

    user = User(
        email=str(data.email),
        phone=data.phone,
        full_name=data.full_name,
        district=data.district,
        marketing_opt_in=data.marketing_opt_in,
        password_hash=hash_password(data.password),
        role="user",
        is_active=True,
    )
    db.add(user)
    await db.flush()  # populate user.id without committing the transaction
    return user


# ---------------------------------------------------------------------------
# Login / authentication
# ---------------------------------------------------------------------------

async def authenticate_user(data: LoginRequest, db: AsyncSession) -> User:
    """
    Verify email + password.
    Always raises AuthError(401) with a generic message on failure
    (no hint whether the email or password was wrong).
    """
    result = await db.execute(
        select(User).where(User.email == data.email, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()

    # Use a constant-time comparison even for the "user not found" path
    # to prevent user enumeration via timing attacks.
    dummy_hash = "$2b$12$invalidhashfortimingattempts00000000000000000000000000"
    stored_hash = user.password_hash if (user and user.password_hash) else dummy_hash
    password_ok = verify_password(data.password, stored_hash)

    if not user or not user.password_hash or not password_ok:
        raise AuthError("Invalid email or password.", status_code=401)

    if not user.is_active:
        raise AuthError("Your account has been deactivated. Please contact support.", status_code=403)

    return user


# ---------------------------------------------------------------------------
# Token issuance
# ---------------------------------------------------------------------------

async def issue_tokens(
    user: User,
    db: AsyncSession,
    device_info: str | None = None,
) -> TokenResponse:
    """
    Create a new access + refresh token pair for the given user.
    The refresh token is stored as a SHA-256 hash in the database.
    The raw token is returned to the caller (once only).
    """
    jti = str(uuid.uuid4())
    access_token = create_access_token(user_id=user.id, role=user.role, jti=jti)

    raw_refresh = generate_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)

    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        device_info=device_info,
        expires_at=expires_at,
    )
    db.add(refresh_record)
    await db.flush()

    return TokenResponse(access_token=access_token, refresh_token=raw_refresh)


# ---------------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------------

async def refresh_access_token(raw_refresh: str, db: AsyncSession) -> str:
    """
    Validate a refresh token and return a new access token.
    Does NOT rotate the refresh token (simple MVP approach).
    """
    token_hash = hash_token(raw_refresh)

    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        raise AuthError("Invalid refresh token.", status_code=401)

    # Normalise to UTC-aware datetime for comparison
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at < datetime.now(timezone.utc):
        raise AuthError("Refresh token has expired. Please log in again.", status_code=401)

    # Load the associated user
    result = await db.execute(
        select(User).where(User.id == record.user_id, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise AuthError("User account not found or deactivated.", status_code=401)

    jti = str(uuid.uuid4())
    return create_access_token(user_id=user.id, role=user.role, jti=jti)


# ---------------------------------------------------------------------------
# Logout / revocation
# ---------------------------------------------------------------------------

async def revoke_refresh_token(raw_refresh: str, db: AsyncSession) -> None:
    """
    Mark a refresh token as revoked.
    Silent no-op if the token is not found (idempotent logout).
    """
    token_hash = hash_token(raw_refresh)

    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
        )
    )
    record = result.scalar_one_or_none()

    if record:
        record.revoked_at = datetime.now(timezone.utc)
        await db.flush()


# ---------------------------------------------------------------------------
# Google Sign-In
# ---------------------------------------------------------------------------

def _verify_google_id_token_sync(raw_token: str, accepted_aud: set[str]) -> dict:
    """
    Synchronous helper that verifies an ID token against Google's public keys.

    Done in a thread via asyncio.to_thread because google-auth performs a
    blocking HTTPS GET to fetch the Google OAuth2 certs (cached internally).

    Raises AuthError on any verification failure.
    """
    # Imported lazily so the backend can boot even if google-auth is missing
    # in a dev environment where Google Sign-In is disabled.
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token as google_id_token

    try:
        # `audience=None` → verify_oauth2_token skips audience check; we do
        # it manually below against the configured client-ID set so that a
        # single backend can accept tokens from our web + iOS + Android apps.
        payload = google_id_token.verify_oauth2_token(
            raw_token,
            google_requests.Request(),
            audience=None,
        )
    except ValueError as exc:
        # Bad signature, malformed JWT, expired, etc.
        raise AuthError("Google token doğrulanamadı.", status_code=401) from exc

    # Issuer must be Google (guards against forged tokens that somehow pass
    # signature check — belt-and-suspenders).
    iss = payload.get("iss", "")
    if iss not in ("accounts.google.com", "https://accounts.google.com"):
        raise AuthError("Google token sahteci olabilir.", status_code=401)

    # Audience must match one of our registered OAuth client IDs.
    aud = payload.get("aud")
    if aud not in accepted_aud:
        raise AuthError(
            "Google token bu uygulama için düzenlenmemiş.",
            status_code=401,
        )

    if payload.get("email_verified") is not True:
        raise AuthError(
            "Google hesabının e-posta adresi doğrulanmamış.",
            status_code=401,
        )

    return payload


async def _fetch_google_userinfo(access_token: str) -> dict:
    """
    Trade an OAuth2 access token for the user's identity claims.

    Flutter web's `google_sign_in_web` (GIS) doesn't surface an ID token —
    only the access token from the OAuth2 flow. To recover sub/email/name
    we hit Google's standard userinfo endpoint, which validates the token
    server-side as a side effect of accepting the Bearer header.
    """
    import httpx

    url = "https://openidconnect.googleapis.com/v1/userinfo"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                url, headers={"Authorization": f"Bearer {access_token}"}
            )
    except httpx.HTTPError as exc:
        raise AuthError(
            "Google ile bağlantı kurulamadı, tekrar dene.",
            status_code=502,
        ) from exc
    if res.status_code != 200:
        raise AuthError(
            "Google access token doğrulanamadı.", status_code=401
        )
    data = res.json()
    if not data.get("sub"):
        raise AuthError("Google profili eksik döndü.", status_code=401)
    if data.get("email_verified") is not True:
        raise AuthError(
            "Google hesabının e-posta adresi doğrulanmamış.",
            status_code=401,
        )
    return data


async def login_with_google(
    raw_id_token: str | None,
    db: AsyncSession,
    device_info: str | None = None,
    raw_access_token: str | None = None,
) -> TokenResponse:
    """
    Verify a Google credential and log in (or sign up) the corresponding user.

    Two credential paths:
      - `raw_id_token`: signed JWT issued to mobile clients. We validate it
        directly against Google's public keys (offline once certs are
        cached) — fast and audience-locked.
      - `raw_access_token`: opaque OAuth2 token issued to web clients via
        `google_sign_in_web` (GIS). We exchange it at Google's userinfo
        endpoint for the same identity claims.

    Flow after extraction:
      1. Look up user by google_sub (stable per Google account).
      2. Fallback: match by verified email → link google_sub to that user.
      3. Otherwise create a new user with no password_hash.
      4. Issue our own access + refresh tokens.
    """
    accepted_aud = settings.google_client_id_set
    if not accepted_aud:
        raise AuthError(
            "Google ile giriş bu sunucuda etkin değil.",
            status_code=503,
        )

    if raw_id_token:
        payload = await asyncio.to_thread(
            _verify_google_id_token_sync, raw_id_token, accepted_aud
        )
    elif raw_access_token:
        payload = await _fetch_google_userinfo(raw_access_token)
    else:
        raise AuthError(
            "Google için id_token veya access_token gerekli.",
            status_code=400,
        )

    sub: str = payload["sub"]
    email: str | None = payload.get("email")
    full_name: str | None = payload.get("name")
    picture: str | None = payload.get("picture")

    # 1. Match by google_sub
    result = await db.execute(
        select(User).where(User.google_sub == sub, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()

    # 2. Fallback: match by email (link to existing email/password account)
    if user is None and email:
        result = await db.execute(
            select(User).where(User.email == email, User.deleted_at.is_(None))
        )
        user = result.scalar_one_or_none()
        if user is not None:
            user.google_sub = sub
            if picture and not user.avatar_url:
                user.avatar_url = picture
            if full_name and not user.full_name:
                user.full_name = full_name

    # 3. Create new user
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            google_sub=sub,
            avatar_url=picture,
            password_hash=None,  # OAuth-only account
            role="user",
            is_active=True,
        )
        db.add(user)
        await db.flush()

    if not user.is_active:
        raise AuthError(
            "Hesabın devre dışı. Lütfen destekle iletişime geç.",
            status_code=403,
        )

    return await issue_tokens(user, db, device_info=device_info)
