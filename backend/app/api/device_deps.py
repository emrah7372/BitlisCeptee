from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import hash_token
from app.database import get_db
from app.models.device import Device

# Separate scheme so the OpenAPI schema can label device endpoints with
# "Device Token" rather than the generic admin Bearer.
device_bearer_scheme = HTTPBearer(
    auto_error=True,
    scheme_name="DeviceToken",
    description=(
        "Bearer token issued by the admin Devices page. Format: "
        "'btx_<43 url-safe chars>'. The raw token is shown to the operator "
        "exactly once and must be configured into the driver phone or GPS "
        "tracker before it can stream heartbeats."
    ),
)


async def get_current_device(
    credentials: HTTPAuthorizationCredentials = Depends(device_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Device:
    """
    Resolve the device making the request from a Bearer device token.

    Checks:
      1. Token hashes to a row in `devices`.
      2. The device row is active (operator hasn't revoked it).

    The vehicle pairing is loaded eagerly so heartbeat handlers can read
    `device.vehicle_id` without another round-trip.
    """
    raw = credentials.credentials.strip()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cihaz tokenı eksik.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    th = hash_token(raw)
    res = await db.execute(
        select(Device)
        .options(selectinload(Device.vehicle))
        .where(Device.token_hash == th)
    )
    device = res.scalar_one_or_none()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz cihaz tokenı.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not device.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu cihaz devre dışı bırakılmış.",
        )
    return device
