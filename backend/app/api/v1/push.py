from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.database import get_db
from app.models.favorite import PushToken
from app.models.user import User
from app.services.notification_service import fanout, resolve_recipients

router = APIRouter(tags=["Admin — Push"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

from pydantic import BaseModel


class PushTokenOut(BaseModel):
    id: str
    user_id: str | None
    device_token: str
    platform: str
    created_at: str

    model_config = {"from_attributes": True}


class PaginatedTokens(BaseModel):
    items: list[PushTokenOut]
    total: int
    skip: int
    limit: int


class PlatformStat(BaseModel):
    platform: str
    count: int


class PushTokenStats(BaseModel):
    total: int
    by_platform: list[PlatformStat]


class SendPushRequest(BaseModel):
    title: str
    body: str
    data: dict[str, str] | None = None
    line_ids: list[str] | None = None


class PushSendResult(BaseModel):
    sent: int
    failed: int
    total_tokens: int


def _token_out(t: PushToken) -> PushTokenOut:
    return PushTokenOut(
        id=str(t.id),
        user_id=str(t.user_id) if t.user_id else None,
        device_token=t.token,
        platform=t.platform,
        created_at=str(t.created_at),
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/admin/push-tokens/stats", response_model=PushTokenStats)
async def get_push_stats(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> PushTokenStats:
    total = (await db.execute(select(func.count()).select_from(PushToken))).scalar_one()

    platform_rows = (
        await db.execute(
            select(PushToken.platform, func.count(PushToken.id).label("cnt"))
            .group_by(PushToken.platform)
            .order_by(PushToken.platform)
        )
    ).all()

    return PushTokenStats(
        total=total,
        by_platform=[PlatformStat(platform=r.platform, count=r.cnt) for r in platform_rows],
    )


@router.get("/admin/push-tokens", response_model=PaginatedTokens)
async def list_push_tokens(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    platform: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> PaginatedTokens:
    q = select(PushToken)
    if platform:
        q = q.where(PushToken.platform == platform)

    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = (
        await db.execute(q.order_by(PushToken.created_at.desc()).offset(skip).limit(limit))
    ).scalars().all()

    return PaginatedTokens(
        items=[_token_out(t) for t in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post("/admin/push/send", response_model=PushSendResult)
async def send_push(
    body: SendPushRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> PushSendResult:
    """Send an in-app notification blast.

    Kept under the historical `/admin/push/send` path so the existing
    admin UI keeps working. Under the hood this no longer simulates —
    it resolves recipients and inserts one `notifications` row each, the
    same mechanism announcement publishes use.
    """
    target_line_uuids: list[uuid.UUID] | None = None
    if body.line_ids:
        try:
            target_line_uuids = [uuid.UUID(x) for x in body.line_ids]
        except ValueError:
            target_line_uuids = None

    recipients = await resolve_recipients(
        db,
        target_line_ids=target_line_uuids,
        only_active_users=True,
        respect_user_settings=True,
    )
    delivered = await fanout(
        db,
        user_ids=recipients,
        title=body.title,
        body=body.body,
        type="system",
    )

    # `total_tokens` historically meant "how many devices" — kept in
    # response for the admin UI but now reflects notifications inserted
    # so admins see a truthful number.
    return PushSendResult(
        sent=delivered,
        failed=max(0, len(recipients) - delivered),
        total_tokens=len(recipients),
    )
