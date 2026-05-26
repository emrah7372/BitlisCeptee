from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.enums import AnnouncementType, Platform


# ---------------------------------------------------------------------------
# Announcement — requests
# ---------------------------------------------------------------------------


class AnnouncementCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    body: str = Field(min_length=1)
    type: AnnouncementType = AnnouncementType.general
    priority: int = Field(default=0, ge=0, le=10, description="0 = normal, 10 = critical")
    is_pinned: bool = Field(default=False, description="Sticky to top regardless of priority")
    image_url: str | None = Field(default=None, max_length=512)
    line_ids: list[uuid.UUID] = Field(
        default_factory=list,
        description="Empty list = global announcement visible on all lines",
    )
    expires_at: datetime | None = Field(
        default=None,
        description="Optional expiry. If set must be a future datetime.",
    )


class AnnouncementUpdate(BaseModel):
    """All fields optional — PATCH semantics."""
    title: str | None = Field(default=None, min_length=1, max_length=150)
    body: str | None = Field(default=None, min_length=1)
    type: AnnouncementType | None = None
    priority: int | None = Field(default=None, ge=0, le=10)
    is_pinned: bool | None = None
    image_url: str | None = Field(default=None, max_length=512)
    line_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="null = leave unchanged. Empty list [] = clear all line targets (make global).",
    )
    expires_at: datetime | None = None


# ---------------------------------------------------------------------------
# Announcement — responses
# ---------------------------------------------------------------------------


class AnnouncementResponse(BaseModel):
    """Full response used in admin views."""
    id: uuid.UUID
    title: str
    body: str
    type: AnnouncementType
    priority: int
    is_pinned: bool
    image_url: str | None
    is_published: bool
    published_at: datetime | None
    expires_at: datetime | None
    line_ids: list[uuid.UUID]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnnouncementPublicResponse(BaseModel):
    """
    Stripped-down response for Flutter.
    No admin-internal fields (created_by, updated_by, etc.).
    """
    id: uuid.UUID
    title: str
    body: str
    type: AnnouncementType
    priority: int
    is_pinned: bool
    image_url: str | None
    published_at: datetime | None
    expires_at: datetime | None
    line_ids: list[uuid.UUID]


# ---------------------------------------------------------------------------
# Notification settings — requests / responses
# ---------------------------------------------------------------------------


class NotificationSettingResponse(BaseModel):
    announcements_enabled: bool
    favorite_line_alerts: bool

    model_config = {"from_attributes": True}


class NotificationSettingUpdate(BaseModel):
    announcements_enabled: bool | None = None
    favorite_line_alerts: bool | None = None


# ---------------------------------------------------------------------------
# Push token — requests / responses
# ---------------------------------------------------------------------------


class PushTokenRegisterRequest(BaseModel):
    token: str = Field(min_length=1, description="FCM or APNS device token")
    platform: Platform


class PushTokenResponse(BaseModel):
    id: uuid.UUID
    platform: str
    created_at: datetime

    model_config = {"from_attributes": True}
