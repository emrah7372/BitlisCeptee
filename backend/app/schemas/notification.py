from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------------------------------------------------------------------
# Admin — request
# ---------------------------------------------------------------------------


# Literal — keep the admin UI honest. Free-text `type` in the DB column is
# for future-proofing; the API surface stays curated.
NotificationType = Literal["system", "alert", "promo", "announcement"]
NotificationChannel = Literal["inapp", "email"]


class AdminNotificationSend(BaseModel):
    """Payload for POST /admin/notifications — admin sends a notification blast."""

    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=2000)
    type: NotificationType = "system"

    # Channels to deliver on. Default: in-app only. Set ["inapp","email"] to
    # deliver both; ["email"] for email-only.
    channels: list[NotificationChannel] = Field(
        default=["inapp"],
        description="Delivery channels: 'inapp' (bell inbox) and/or 'email' (SMTP).",
    )

    # Targeting. Exactly one targeting mode is used at a time, but the API
    # accepts any combination and intersects them — e.g. "users who favorite
    # line X AND are in the given user list".
    target_user_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="If set, only these users receive the notification.",
    )
    target_line_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="If set, only users who favor at least one of these lines receive it.",
    )
    only_active_users: bool = Field(
        default=True,
        description="Exclude inactive / soft-deleted users (default True).",
    )
    respect_user_settings: bool = Field(
        default=True,
        description=(
            "When True, users who disabled announcements in their notification "
            "settings are skipped. Turn off for forced system alerts."
        ),
    )

    # Optional deep-link
    source_type: str | None = Field(default=None, max_length=32)
    source_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _empty_lists_mean_none(self) -> "AdminNotificationSend":
        # An empty list [] in JSON should behave like "not provided" —
        # otherwise it silently matches no one and the admin wonders why
        # nothing was delivered.
        if self.target_user_ids is not None and len(self.target_user_ids) == 0:
            self.target_user_ids = None
        if self.target_line_ids is not None and len(self.target_line_ids) == 0:
            self.target_line_ids = None
        if not self.channels:
            self.channels = ["inapp"]
        return self


class AdminNotificationSendResult(BaseModel):
    """POST /admin/notifications returns a delivery summary."""

    delivered: int
    recipients: int
    email_sent: int = 0
    email_failed: int = 0
    # `recipients` may be smaller than the raw target if settings filtered
    # some out. `delivered` is the number of in-app rows actually inserted.


# ---------------------------------------------------------------------------
# Mobile / user — responses
# ---------------------------------------------------------------------------


class NotificationResponse(BaseModel):
    """A single notification as shown in the mobile bell inbox."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    type: str
    is_read: bool
    read_at: datetime | None
    created_at: datetime
    source_type: str | None
    source_id: uuid.UUID | None


class NotificationUnreadCount(BaseModel):
    """GET /me/notifications/unread-count response."""

    unread: int


class MarkReadRequest(BaseModel):
    """POST /me/notifications/mark-read — mark a subset (or all) as read."""

    # If empty/omitted, server treats this as "mark all my notifications as read".
    ids: list[uuid.UUID] = Field(default_factory=list)


class MarkReadResult(BaseModel):
    updated: int


# ---------------------------------------------------------------------------
# Admin — list response
# ---------------------------------------------------------------------------


class AdminNotificationListItem(BaseModel):
    """A notification row enriched with recipient info for the admin grid."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    user_email: str | None
    user_full_name: str | None
    title: str
    body: str
    type: str
    channel: str
    is_read: bool
    read_at: datetime | None
    created_at: datetime
    source_type: str | None
    source_id: uuid.UUID | None


class AdminNotificationListResponse(BaseModel):
    items: list[AdminNotificationListItem]
    total: int
    skip: int
    limit: int
