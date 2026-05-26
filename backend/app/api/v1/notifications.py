"""Notification API — in-app bell inbox + email blasts.

Two surfaces:
  1. `/admin/notifications` — admin sends a broadcast (title/body + target filters).
  2. `/me/notifications*` — mobile user reads, counts, and marks read.
  3. `/admin/users/search` — user search for compose modal recipient picker.

There is no push transport here. Delivery is by the mobile app polling
on tab-switch / app-resume via RefreshBus; the server's job is to
insert per-recipient rows so the poll sees them instantly.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.notification import (
    AdminNotificationListItem,
    AdminNotificationListResponse,
    AdminNotificationSend,
    AdminNotificationSendResult,
    MarkReadRequest,
    MarkReadResult,
    NotificationResponse,
    NotificationUnreadCount,
)
from app.services.notification_service import (
    admin_delete,
    delete_for_user,
    fanout,
    get_user_emails,
    list_for_user,
    mark_read,
    resolve_recipients,
    unread_count,
)
from app.services.email_service import build_notification_html, send_email_blast

router = APIRouter()


# ===========================================================================
# Mobile / user endpoints
# ===========================================================================


@router.get(
    "/me/notifications",
    response_model=list[NotificationResponse],
    tags=["User — Notifications"],
    summary="List my notifications (newest first)",
)
async def list_my_notifications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    before: Annotated[
        datetime | None,
        Query(description="Cursor: return items with created_at < this value."),
    ] = None,
    unread_only: Annotated[bool, Query()] = False,
) -> list[NotificationResponse]:
    rows = await list_for_user(
        db,
        user_id=current_user.id,
        limit=limit,
        before=before,
        unread_only=unread_only,
    )
    return [NotificationResponse.model_validate(r) for r in rows]


@router.get(
    "/me/notifications/unread-count",
    response_model=NotificationUnreadCount,
    tags=["User — Notifications"],
    summary="Get my bell-icon badge count",
)
async def get_my_unread_count(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> NotificationUnreadCount:
    # Cheap on the ix_notifications_user_unread partial index.
    n = await unread_count(db, user_id=current_user.id)
    return NotificationUnreadCount(unread=n)


@router.post(
    "/me/notifications/mark-read",
    response_model=MarkReadResult,
    tags=["User — Notifications"],
    summary="Mark notifications as read (all, or the given ids)",
)
async def mark_my_notifications_read(
    data: MarkReadRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> MarkReadResult:
    updated = await mark_read(
        db,
        user_id=current_user.id,
        ids=data.ids or None,
    )
    return MarkReadResult(updated=updated)


@router.delete(
    "/me/notifications/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["User — Notifications"],
    summary="Dismiss a single notification",
)
async def delete_my_notification(
    notification_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Response:
    ok = await delete_for_user(
        db, user_id=current_user.id, notification_id=notification_id,
    )
    if not ok:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ===========================================================================
# Admin endpoints
# ===========================================================================


class UserSearchResult(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str | None


@router.get(
    "/admin/users/search",
    response_model=list[UserSearchResult],
    tags=["Admin — Notifications"],
    summary="[Admin] Search users by email or name (compose modal)",
)
async def admin_search_users(
    q: Annotated[str, Query(min_length=1, max_length=100, description="Email or name fragment")],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[UserSearchResult]:
    from sqlalchemy import or_, select
    like = f"%{q.strip()}%"
    stmt = (
        select(User.id, User.email, User.full_name)
        .where(
            User.is_active.is_(True),
            User.deleted_at.is_(None),
            or_(User.email.ilike(like), User.full_name.ilike(like)),
        )
        .order_by(User.email)
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [UserSearchResult(id=r.id, email=r.email, full_name=r.full_name) for r in rows]


@router.post(
    "/admin/notifications",
    response_model=AdminNotificationSendResult,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin — Notifications"],
    summary="[Admin] Send an in-app and/or email notification to matching users",
)
async def admin_send_notification(
    data: AdminNotificationSend,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminNotificationSendResult:
    """
    Resolves the target set according to the filters.

    - `channels: ["inapp"]`  — inserts one Notification row per recipient (bell inbox).
    - `channels: ["email"]`  — sends SMTP email only; inserts channel='email' rows for history.
    - `channels: ["inapp", "email"]` — does both.

    Email sending happens in a background task so the HTTP response is
    immediate. The email_sent/email_failed counts are NOT available in the
    response body when sent async (they'd always be 0). For an MVP this is
    acceptable — the admin can see the history rows in the list endpoint.
    """
    recipients = await resolve_recipients(
        db,
        target_user_ids=data.target_user_ids,
        target_line_ids=data.target_line_ids,
        only_active_users=data.only_active_users,
        respect_user_settings=data.respect_user_settings,
    )

    delivered = 0
    if "inapp" in data.channels:
        delivered = await fanout(
            db,
            user_ids=recipients,
            title=data.title,
            body=data.body,
            type=data.type,
            channel="inapp",
            source_type=data.source_type,
            source_id=data.source_id,
        )

    if "email" in data.channels:
        # Insert history rows for the email blast regardless of SMTP outcome.
        await fanout(
            db,
            user_ids=recipients,
            title=data.title,
            body=data.body,
            type=data.type,
            channel="email",
            source_type=data.source_type,
            source_id=data.source_id,
        )
        # Fire SMTP in a background task — non-blocking for the HTTP response.
        recipient_emails = await get_user_emails(db, user_ids=recipients)
        html, plain = build_notification_html(data.title, data.body, data.type)
        background_tasks.add_task(
            send_email_blast,
            recipient_emails,
            data.title,
            html,
            plain,
        )

    return AdminNotificationSendResult(
        delivered=delivered,
        recipients=len(recipients),
        email_sent=0,   # async — actual count unavailable at response time
        email_failed=0,
    )


@router.get(
    "/admin/notifications",
    response_model=AdminNotificationListResponse,
    tags=["Admin — Notifications"],
    summary="[Admin] List notifications across all users",
)
async def admin_list_notifications(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
    type: Annotated[
        str | None,
        Query(description="Filter by notification type (system/alert/promo/announcement)"),
    ] = None,
    channel: Annotated[
        str | None,
        Query(description="Filter by channel: inapp or email"),
    ] = None,
    is_read: Annotated[
        bool | None,
        Query(description="True = only read; False = only unread; null = both"),
    ] = None,
    user_search: Annotated[
        str | None,
        Query(description="Substring match against recipient email/full_name"),
    ] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AdminNotificationListResponse:
    """
    Returns the global notification feed enriched with the recipient's email
    and full_name. Filters apply at the DB level so paging stays cheap.
    """
    from sqlalchemy import func, or_, select

    from app.models.notification import Notification

    base = select(Notification, User).join(User, Notification.user_id == User.id)
    if type is not None:
        base = base.where(Notification.type == type)
    if channel is not None:
        base = base.where(Notification.channel == channel)
    if is_read is not None:
        base = base.where(Notification.is_read.is_(is_read))
    if user_search:
        like = f"%{user_search.strip()}%"
        base = base.where(
            or_(User.email.ilike(like), User.full_name.ilike(like))
        )

    total = (
        await db.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()

    rows = (
        await db.execute(
            base.order_by(Notification.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
    ).all()

    items = [
        AdminNotificationListItem(
            id=n.id,
            user_id=n.user_id,
            user_email=u.email,
            user_full_name=u.full_name,
            title=n.title,
            body=n.body,
            type=n.type,
            channel=n.channel,
            is_read=n.is_read,
            read_at=n.read_at,
            created_at=n.created_at,
            source_type=n.source_type,
            source_id=n.source_id,
        )
        for n, u in rows
    ]

    return AdminNotificationListResponse(
        items=items, total=total, skip=skip, limit=limit
    )


@router.delete(
    "/admin/notifications/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["Admin — Notifications"],
    summary="[Admin] Hard-delete any notification by ID",
)
async def admin_delete_notification(
    notification_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Response:
    ok = await admin_delete(db, notification_id=notification_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
