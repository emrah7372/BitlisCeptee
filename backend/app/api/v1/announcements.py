from __future__ import annotations

import uuid
from typing import Annotated

import redis.asyncio as aioredis
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin
from app.database import get_db
from app.models.user import User
from app.redis_client import get_redis
from app.schemas.announcement import (
    AnnouncementCreate,
    AnnouncementPublicResponse,
    AnnouncementResponse,
    AnnouncementUpdate,
    NotificationSettingResponse,
    NotificationSettingUpdate,
    PushTokenRegisterRequest,
    PushTokenResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.announcement_service import (
    AnnouncementServiceError,
    _build_public_response,
    _build_response,
    _is_currently_active,
    create_announcement,
    delete_announcement,
    get_active_public_announcements,
    get_announcement_by_id,
    get_or_create_notification_settings,
    list_announcements,
    list_user_push_tokens,
    publish_announcement,
    register_push_token,
    remove_push_token,
    unpublish_announcement,
    update_announcement,
    update_notification_settings,
)

router = APIRouter()


def _raise(exc: AnnouncementServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ===========================================================================
# Public / Mobile endpoints  (no auth required)
# ===========================================================================


@router.get(
    "/announcements",
    response_model=list[AnnouncementPublicResponse],
    tags=["Public — Announcements"],
    summary="List all currently active announcements (Flutter global feed)",
)
async def public_list_announcements(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> list[AnnouncementPublicResponse]:
    """
    Returns all published, non-expired announcements.
    Result is Redis-cached for 5 minutes.
    Ordered by priority desc, then published_at desc.
    """
    return await get_active_public_announcements(db, redis)


@router.get(
    "/announcements/{announcement_id}",
    response_model=AnnouncementPublicResponse,
    tags=["Public — Announcements"],
    summary="Get a single active announcement detail",
)
async def public_get_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> AnnouncementPublicResponse:
    try:
        ann = await get_announcement_by_id(
            announcement_id, db, include_unpublished=False
        )
        if not _is_currently_active(ann):
            raise HTTPException(status_code=404, detail="Announcement not found.")
        return _build_public_response(ann)
    except AnnouncementServiceError as exc:
        _raise(exc)


@router.get(
    "/lines/{line_id}/announcements",
    response_model=list[AnnouncementPublicResponse],
    tags=["Public — Announcements"],
    summary="Get active announcements for a specific line (global + line-targeted)",
)
async def public_line_announcements(
    line_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> list[AnnouncementPublicResponse]:
    """
    Returns global announcements + announcements explicitly targeting this line.
    Use this on the Flutter route detail screen.
    """
    return await get_active_public_announcements(db, redis, line_id=line_id)


# ===========================================================================
# Authenticated user — Notification settings & Push tokens
# ===========================================================================


@router.get(
    "/me/notification-settings",
    response_model=NotificationSettingResponse,
    tags=["User — Notifications"],
    summary="Get current user's notification preferences",
)
async def get_my_notification_settings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> NotificationSettingResponse:
    """Creates default settings (enabled) if user hasn't configured them yet."""
    settings = await get_or_create_notification_settings(current_user.id, db)
    return NotificationSettingResponse.model_validate(settings)


@router.put(
    "/me/notification-settings",
    response_model=NotificationSettingResponse,
    tags=["User — Notifications"],
    summary="Update current user's notification preferences",
)
async def update_my_notification_settings(
    data: NotificationSettingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> NotificationSettingResponse:
    settings = await update_notification_settings(current_user.id, data, db)
    return NotificationSettingResponse.model_validate(settings)


@router.get(
    "/me/push-tokens",
    response_model=list[PushTokenResponse],
    tags=["User — Notifications"],
    summary="List registered push tokens for the current user",
)
async def get_my_push_tokens(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[PushTokenResponse]:
    tokens = await list_user_push_tokens(current_user.id, db)
    return [PushTokenResponse.model_validate(t) for t in tokens]


@router.post(
    "/me/push-tokens",
    response_model=PushTokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["User — Notifications"],
    summary="Register a device push token (idempotent)",
)
async def register_my_push_token(
    data: PushTokenRegisterRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> PushTokenResponse:
    """
    Idempotent — calling with the same token returns the existing record.
    If the token was previously registered to another user, it is reassigned.
    """
    token = await register_push_token(current_user.id, data, db)
    return PushTokenResponse.model_validate(token)


@router.delete(
    "/me/push-tokens/{token}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["User — Notifications"],
    summary="Remove a device push token",
)
async def remove_my_push_token(
    token: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    try:
        await remove_push_token(token, current_user.id, db)
    except AnnouncementServiceError as exc:
        _raise(exc)


# ===========================================================================
# Admin — Announcement management
# ===========================================================================


@router.get(
    "/admin/announcements",
    response_model=PaginatedResponse[AnnouncementResponse],
    tags=["Admin — Announcements"],
    summary="[Admin] List all announcements including drafts",
)
async def admin_list_announcements(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    is_published: Annotated[bool | None, Query(description="Filter by published state")] = None,
    is_active: Annotated[
        bool | None,
        Query(description="true = published & not expired | false = draft or expired"),
    ] = None,
    line_id: Annotated[uuid.UUID | None, Query(description="Filter by targeted line")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PaginatedResponse[AnnouncementResponse]:
    items, total = await list_announcements(
        db,
        is_published=is_published,
        is_active=is_active,
        line_id=line_id,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[_build_response(a) for a in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/admin/announcements",
    response_model=AnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Announcements"],
    summary="[Admin] Create a new announcement (saved as draft)",
)
async def admin_create_announcement(
    data: AnnouncementCreate,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    admin: User = Depends(require_admin),
) -> AnnouncementResponse:
    """
    Announcement is created as a draft (is_published=False).
    Use the /publish endpoint to make it visible to users.
    """
    try:
        ann = await create_announcement(data, created_by=admin.id, db=db, redis=redis)
        return _build_response(ann)
    except AnnouncementServiceError as exc:
        _raise(exc)


@router.get(
    "/admin/announcements/{announcement_id}",
    response_model=AnnouncementResponse,
    tags=["Admin — Announcements"],
    summary="[Admin] Get announcement detail including drafts",
)
async def admin_get_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AnnouncementResponse:
    try:
        ann = await get_announcement_by_id(announcement_id, db, include_unpublished=True)
        return _build_response(ann)
    except AnnouncementServiceError as exc:
        _raise(exc)


@router.put(
    "/admin/announcements/{announcement_id}",
    response_model=AnnouncementResponse,
    tags=["Admin — Announcements"],
    summary="[Admin] Update announcement fields",
)
async def admin_update_announcement(
    announcement_id: uuid.UUID,
    data: AnnouncementUpdate,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    admin: User = Depends(require_admin),
) -> AnnouncementResponse:
    """
    PATCH semantics — only provided fields are updated.
    To clear line targets (make global): pass `\"line_ids\": []`.
    To leave line targets unchanged: omit the `line_ids` field entirely.
    """
    try:
        ann = await update_announcement(
            announcement_id, data, updated_by=admin.id, db=db, redis=redis
        )
        return _build_response(ann)
    except AnnouncementServiceError as exc:
        _raise(exc)


@router.patch(
    "/admin/announcements/{announcement_id}/publish",
    response_model=AnnouncementResponse,
    tags=["Admin — Announcements"],
    summary="[Admin] Publish a draft announcement",
)
async def admin_publish_announcement(
    announcement_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> AnnouncementResponse:
    """
    Sets is_published=True and records published_at=now().
    Fails if already published or if expires_at is already in the past.

    Push notification fan-out is queued as a BackgroundTask so it runs
    AFTER FastAPI's dependency-scoped DB session has committed. Doing it
    inline (via `asyncio.create_task`) raced the commit and intermittently
    produced 500s with `MissingGreenlet`.
    """
    try:
        ann = await publish_announcement(announcement_id, db, redis)
        payload = _build_response(ann)
    except AnnouncementServiceError as exc:
        _raise(exc)

    # Deferred import keeps the dispatcher (and its Redis + SQLAlchemy
    # imports) off the cold-start path. Safe at call-time.
    from app.database import AsyncSessionLocal
    from app.services.push_dispatcher import dispatch_announcement_push

    background_tasks.add_task(
        dispatch_announcement_push,
        announcement_id,
        AsyncSessionLocal,
    )

    return payload


@router.patch(
    "/admin/announcements/{announcement_id}/unpublish",
    response_model=AnnouncementResponse,
    tags=["Admin — Announcements"],
    summary="[Admin] Unpublish (retract) an announcement",
)
async def admin_unpublish_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> AnnouncementResponse:
    try:
        ann = await unpublish_announcement(announcement_id, db, redis)
        return _build_response(ann)
    except AnnouncementServiceError as exc:
        _raise(exc)


@router.delete(
    "/admin/announcements/{announcement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["Admin — Announcements"],
    summary="[Admin] Permanently delete an announcement",
)
async def admin_delete_announcement(
    announcement_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _admin: User = Depends(require_admin),
) -> None:
    try:
        await delete_announcement(announcement_id, db, redis)
    except AnnouncementServiceError as exc:
        _raise(exc)
