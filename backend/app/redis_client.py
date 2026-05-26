from __future__ import annotations

from collections.abc import AsyncGenerator

import redis.asyncio as aioredis

from app.config import settings

# ---------------------------------------------------------------------------
# Redis key name helpers
# ---------------------------------------------------------------------------

# --- Live vehicle tracking ---
# Latest known position for a vehicle (JSON string, TTL = 2h)
VEHICLE_LATEST_KEY = "vehicle:{vehicle_id}:latest"
# Set of vehicle_id strings currently active on a line
LINE_ACTIVE_VEHICLES_KEY = "line:{line_id}:active_vehicles"
# Active trip lightweight state (JSON string, no TTL — deleted on trip end/cancel)
TRIP_STATE_KEY = "trip:{trip_id}:state"
# ETA placeholder cache per vehicle per line (JSON string, short TTL)
LINE_VEHICLE_ETA_KEY = "line:{line_id}:vehicle:{vehicle_id}:eta"

# --- Legacy key (kept for backwards compatibility) ---
VEHICLE_LOCATION_KEY = "vehicle:{vehicle_id}:location"

# --- Stop-level ETA ---
LINE_STOP_ETA_KEY = "line:{line_id}:stop:{stop_id}:eta"

# --- Content cache ---
CACHE_LINES_KEY = "cache:v1:lines"
CACHE_LINE_KEY = "cache:v1:line:{line_id}"
CACHE_ANNOUNCEMENTS_KEY = "cache:v1:announcements:active"

# --- Admin dashboard cache (TTL: 30-120s) ---
DASHBOARD_SUMMARY_KEY    = "dashboard:summary"
DASHBOARD_BREAKDOWN_KEY  = "dashboard:breakdown"
DASHBOARD_OPERATIONS_KEY = "dashboard:operations"
DASHBOARD_RECENT_KEY     = "dashboard:recent"

# --- User profile / favorites / notification settings ---
# Favorite line UUID list for a user (JSON array of strings, TTL 120s)
ME_FAV_LINES_KEY = "me:fav_lines:{user_id}"
# Notification settings for a user (JSON object, TTL 60s)
ME_NOTIF_KEY = "me:notif:{user_id}"

# --- Auth ---
SESSION_KEY = "session:{jti}"
OTP_KEY = "otp:{identifier}"
OTP_ATTEMPTS_KEY = "otp_attempts:{identifier}"
RATE_LIMIT_KEY = "rl:{endpoint}:{client_id}"

# ---------------------------------------------------------------------------
# Client instance
# ---------------------------------------------------------------------------

redis_client: aioredis.Redis = aioredis.from_url(
    settings.redis_url,
    encoding="utf-8",
    decode_responses=True,
)


async def get_redis() -> AsyncGenerator[aioredis.Redis, None]:
    """FastAPI dependency that yields the shared async Redis client."""
    try:
        yield redis_client
    finally:
        pass  # Connection pool is managed globally; do not close per-request.
