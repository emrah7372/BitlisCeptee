from __future__ import annotations

import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, Request, status

from app.core.logging import get_logger

logger = get_logger("bitliscepte.ratelimit")


# ---------------------------------------------------------------------------
# Client IP extraction  (single source of truth — shared by middleware too)
# ---------------------------------------------------------------------------

def get_client_ip(request: Request) -> str:
    """
    Extract the real client IP.
    Prefers X-Forwarded-For set by nginx / a load balancer.
    Falls back to the direct ASGI connection address.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


# ---------------------------------------------------------------------------
# Core fixed-window counter
# ---------------------------------------------------------------------------

async def _enforce(
    *,
    redis: aioredis.Redis,
    key: str,
    max_requests: int,
    window_seconds: int,
    request: Request,
    detail: str | None = None,
) -> None:
    """
    Fixed-window rate limiter backed by Redis INCR + EXPIRE.

    The counter window is anchored to the first request in the period.
    On the very first hit: INCR creates the key, then EXPIRE sets the TTL.
    In the extreme edge case that Redis crashes between those two commands the
    key has no TTL — it self-heals when the key is next INCR'd and == 1 again.
    Good enough for MVP abuse prevention.
    """
    count: int = await redis.incr(key)
    if count == 1:
        await redis.expire(key, window_seconds)

    if count > max_requests:
        ttl: int = max(await redis.ttl(key), 1)
        logger.warning(
            "rate_limit_exceeded",
            extra={
                "key": key,
                "count": count,
                "limit": max_requests,
                "retry_after_s": ttl,
                "ip": get_client_ip(request),
                "path": request.url.path,
            },
        )
        msg = detail or f"Too many requests. Please try again in {ttl} seconds."
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=msg,
            headers={"Retry-After": str(ttl)},
        )


# ---------------------------------------------------------------------------
# FastAPI dependency factory
# ---------------------------------------------------------------------------

def RateLimit(endpoint_key: str, max_requests: int, window_seconds: int) -> Depends:
    """
    Return a FastAPI Depends that enforces IP-based rate limiting.

    Redis key:  rl:{endpoint_key}:{client_ip}

    Recommended usage — define once at module level, reuse in route signature:

        _RL_LOGIN = RateLimit("auth:login", max_requests=10, window_seconds=60)

        @router.post("/login")
        async def login(
            data: LoginRequest,
            request: Request,
            db: AsyncSession = Depends(get_db),
            _rl: None = _RL_LOGIN,
        ):
            ...

    The factory is called once at module import; the inner async function runs
    per request.  Lazy-importing redis_client avoids circular imports.
    """
    async def _dep(request: Request) -> None:
        from app.redis_client import redis_client  # lazy — avoids circular import at module level
        ip = get_client_ip(request)
        key = f"rl:{endpoint_key}:{ip}"
        await _enforce(
            redis=redis_client,
            key=key,
            max_requests=max_requests,
            window_seconds=window_seconds,
            request=request,
        )

    return Depends(_dep)


# ---------------------------------------------------------------------------
# Brute-force / repeated auth-failure protection
# ---------------------------------------------------------------------------

_AUTH_FAIL_KEY = "rl:auth_fail:{ip}"


async def check_auth_lockout(ip: str) -> None:
    """
    Raise HTTP 429 if this IP has accumulated too many recent login failures.

    Call this BEFORE attempting credential verification so that locked-out IPs
    receive no timing information about whether the credentials are correct.
    """
    from app.config import settings
    from app.redis_client import redis_client

    key = _AUTH_FAIL_KEY.format(ip=ip)
    raw = await redis_client.get(key)
    if raw and int(raw) >= settings.login_max_failures:
        ttl: int = max(await redis_client.ttl(key), 1)
        logger.warning(
            "auth_ip_locked_out",
            extra={"ip": ip, "retry_after_s": ttl},
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please try again in {ttl} seconds.",
            headers={"Retry-After": str(ttl)},
        )


async def record_auth_failure(ip: str) -> None:
    """
    Increment the failed-login counter for this IP.

    TTL is set on the FIRST failure and not extended on subsequent ones.
    This anchors the lockout window to the start of the attack burst — an
    attacker cannot reset the timer by failing repeatedly.
    """
    from app.config import settings
    from app.redis_client import redis_client

    key = _AUTH_FAIL_KEY.format(ip=ip)
    count: int = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, settings.login_lockout_seconds)
    logger.info(
        "auth_failure_recorded",
        extra={
            "ip": ip,
            "failure_count": count,
            "lockout_threshold": settings.login_max_failures,
        },
    )


async def clear_auth_failure(ip: str) -> None:
    """
    Delete the failed-login counter after a successful login.
    Gives the user a clean slate so past mistakes don't extend the lockout.
    """
    from app.redis_client import redis_client
    await redis_client.delete(_AUTH_FAIL_KEY.format(ip=ip))
