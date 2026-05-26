from __future__ import annotations

import random
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_token_payload
from app.config import settings
from app.core.rate_limit import (
    RateLimit,
    check_auth_lockout,
    clear_auth_failure,
    get_client_ip,
    record_auth_failure,
)
from app.database import get_db
from app.models.user import User
from app.redis_client import OTP_ATTEMPTS_KEY, OTP_KEY, redis_client
from app.schemas.auth import (
    AccessTokenResponse,
    GoogleLoginRequest,
    LoginRequest,
    OtpRequestRequest,
    OtpVerifyRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserResponse
from app.services.auth_service import (
    AuthError,
    authenticate_user,
    issue_tokens,
    login_with_google,
    refresh_access_token,
    register_user,
    revoke_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["Auth"])

# ---------------------------------------------------------------------------
# Module-level rate limit dependencies — created once at import, reused per request.
# Values come from settings so they are overridable via environment variables.
# ---------------------------------------------------------------------------

_RL_LOGIN    = RateLimit("auth:login",    settings.rate_limit_login_max,    settings.rate_limit_login_window)
_RL_REGISTER = RateLimit("auth:register", settings.rate_limit_register_max, settings.rate_limit_register_window)
_RL_REFRESH  = RateLimit("auth:refresh",  settings.rate_limit_refresh_max,  settings.rate_limit_refresh_window)
_RL_OTP      = RateLimit("auth:otp",      5,                                60)

_OTP_TTL          = 600  # 10 minutes
_OTP_MAX_ATTEMPTS = 5


def _raise(exc: AuthError) -> None:
    """Convert a service-layer AuthError into a FastAPI HTTPException."""
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ---------------------------------------------------------------------------
# POST /register
# ---------------------------------------------------------------------------


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    data: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rl: None = _RL_REGISTER,
) -> TokenResponse:
    """
    Create a new user account and return an access + refresh token pair.
    The user is immediately signed in after registration.
    Rate-limited: 5 registrations per IP per 5 minutes.
    """
    try:
        user = await register_user(data, db)
        return await issue_tokens(user, db, device_info=request.headers.get("user-agent"))
    except AuthError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# POST /login
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate with email and password",
)
async def login(
    data: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rl: None = _RL_LOGIN,
) -> TokenResponse:
    """
    Verify credentials and return an access + refresh token pair.

    Rate-limited: 10 requests per IP per minute.
    Brute-force protected: 5 consecutive failures lock the IP for 15 minutes.
    """
    ip = get_client_ip(request)

    # Brute-force check — runs BEFORE credential verification so locked IPs
    # receive no timing signal about whether the password was correct.
    await check_auth_lockout(ip)

    try:
        user = await authenticate_user(data, db)
        # Successful login — clear any accumulated failure count.
        await clear_auth_failure(ip)
        return await issue_tokens(user, db, device_info=request.headers.get("user-agent"))
    except AuthError as exc:
        # Record the failure so the brute-force counter advances.
        await record_auth_failure(ip)
        _raise(exc)


# ---------------------------------------------------------------------------
# POST /google
# ---------------------------------------------------------------------------


@router.post(
    "/google",
    response_model=TokenResponse,
    summary="Sign in with a Google ID token",
)
async def google_login(
    data: GoogleLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rl: None = _RL_LOGIN,
) -> TokenResponse:
    """
    Accept a Google ID token (from `google_sign_in` on mobile or Google Identity
    Services on web), verify it against Google's public keys, then log the
    user in — creating an account on first use. Returns the same access +
    refresh token pair as the email/password flow.
    """
    try:
        return await login_with_google(
            data.id_token,
            db,
            device_info=request.headers.get("user-agent"),
            raw_access_token=data.access_token,
        )
    except AuthError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# POST /refresh
# ---------------------------------------------------------------------------


@router.post(
    "/refresh",
    response_model=AccessTokenResponse,
    summary="Exchange a refresh token for a new access token",
)
async def refresh(
    data: RefreshRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rl: None = _RL_REFRESH,
) -> AccessTokenResponse:
    """
    Validate the provided refresh token and issue a new short-lived access token.
    The refresh token itself is NOT rotated (MVP approach).
    Rate-limited: 20 requests per IP per minute.
    """
    try:
        new_access = await refresh_access_token(data.refresh_token, db)
        return AccessTokenResponse(access_token=new_access)
    except AuthError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# POST /logout
# ---------------------------------------------------------------------------


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Revoke refresh token and blacklist the current access token",
)
async def logout(
    data: RefreshRequest,
    payload: dict = Depends(get_token_payload),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Two-step logout:
      1. Mark the refresh token as revoked in PostgreSQL.
      2. Add the access token's JTI to the Redis blacklist (TTL = remaining lifetime).

    The access token is technically still valid until its natural expiry, but
    get_current_user checks the Redis blacklist on every request, so it is
    effectively invalidated immediately.
    """
    # 1 — Revoke refresh token in DB
    await revoke_refresh_token(data.refresh_token, db)

    # 2 — Blacklist the JTI of the current access token in Redis
    from app.redis_client import redis_client

    jti: str | None = payload.get("jti")
    exp: int | None = payload.get("exp")

    if jti and exp:
        now_ts = int(datetime.now(timezone.utc).timestamp())
        ttl = max(exp - now_ts, 60)  # minimum 60s TTL to avoid premature expiry
        await redis_client.setex(f"blacklist:{jti}", ttl, "1")


# ---------------------------------------------------------------------------
# GET /me
# ---------------------------------------------------------------------------


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Return the currently authenticated user's profile",
)
async def me(
    current_user: User = Depends(get_current_active_user),
) -> UserResponse:
    return UserResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# POST /otp/request  — send a 6-digit login code to the user's email
# ---------------------------------------------------------------------------


@router.post(
    "/otp/request",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request a one-time login code via email",
)
async def otp_request(
    data: OtpRequestRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rl: None = _RL_OTP,
) -> dict:
    """
    Generate a 6-digit OTP, store it in Redis for 10 minutes, and email it.
    Always returns 202 regardless of whether the email is registered, so we
    don't leak which addresses exist in the system.
    """
    from app.services.email_service import build_otp_html, send_email_blast

    normalized = data.email.lower().strip()
    user: User | None = (
        await db.execute(
            select(User).where(User.email == normalized, User.deleted_at.is_(None))
        )
    ).scalar_one_or_none()

    if user is not None:
        code = f"{random.randint(0, 999_999):06d}"
        otp_key      = OTP_KEY.format(identifier=normalized)
        attempts_key = OTP_ATTEMPTS_KEY.format(identifier=normalized)

        await redis_client.setex(otp_key, _OTP_TTL, code)
        await redis_client.delete(attempts_key)

        html, plain = build_otp_html(code, user.full_name or normalized)
        await send_email_blast(
            [(normalized, user.full_name or "")],
            "Giriş Kodunuz — BitlisCepte",
            html,
            plain,
        )

    return {"message": "Kod gönderildi."}


# ---------------------------------------------------------------------------
# POST /otp/verify  — exchange code for a token pair
# ---------------------------------------------------------------------------


@router.post(
    "/otp/verify",
    response_model=TokenResponse,
    summary="Verify an OTP code and return access + refresh tokens",
)
async def otp_verify(
    data: OtpVerifyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rl: None = _RL_OTP,
) -> TokenResponse:
    """
    Validate the 6-digit code sent to *email*.
    Locks out after 5 wrong attempts (until the key expires or a new code is requested).
    """
    normalized    = data.email.lower().strip()
    otp_key       = OTP_KEY.format(identifier=normalized)
    attempts_key  = OTP_ATTEMPTS_KEY.format(identifier=normalized)

    attempts = int((await redis_client.get(attempts_key)) or 0)
    if attempts >= _OTP_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Çok fazla hatalı deneme. Lütfen yeni kod talep edin.",
        )

    stored_code = await redis_client.get(otp_key)
    if stored_code is None or stored_code != data.code:
        new_attempts = await redis_client.incr(attempts_key)
        await redis_client.expire(attempts_key, _OTP_TTL)
        remaining = max(_OTP_MAX_ATTEMPTS - new_attempts, 0)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Geçersiz veya süresi dolmuş kod. ({remaining} deneme hakkı kaldı)",
        )

    user: User | None = (
        await db.execute(
            select(User).where(User.email == normalized, User.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=400, detail="Geçersiz veya süresi dolmuş kod.")

    await redis_client.delete(otp_key)
    await redis_client.delete(attempts_key)

    try:
        return await issue_tokens(user, db, device_info=request.headers.get("user-agent"))
    except AuthError as exc:
        _raise(exc)
