from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Profile — requests
# ---------------------------------------------------------------------------


class ProfileUpdateRequest(BaseModel):
    """
    PATCH /me — only provided fields are updated.
    role, is_active, password are intentionally excluded (privilege escalation guard).
    """

    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)


class NotificationSettingUpdateRequest(BaseModel):
    """PATCH /me/notification-settings — partial update, both fields optional."""

    announcements_enabled: bool | None = None
    favorite_line_alerts: bool | None = None


class ChangePasswordRequest(BaseModel):
    """POST /me/change-password — must know the current password to rotate."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


# ---------------------------------------------------------------------------
# Profile — responses
# ---------------------------------------------------------------------------


class ProfileResponse(BaseModel):
    """
    Full profile payload returned by GET /me and PATCH /me.
    Safe for mobile — no password_hash, no soft-delete internals.
    """

    id: uuid.UUID
    email: str | None
    phone: str | None
    full_name: str | None
    avatar_url: str | None
    role: str
    is_active: bool
    # Provider linkage flags. We don't expose google_sub or password_hash
    # directly — just whether either auth path is set up. The mobile
    # "Bağlı Hesaplar" card uses these to show what's linked without
    # leaking sensitive identifiers.
    has_password: bool = False
    has_google: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Favorites — responses
# ---------------------------------------------------------------------------


class FavoriteLineResponse(BaseModel):
    """
    A favorited line as returned to the mobile client.
    Includes the line's current is_active so the app can surface a warning
    if a previously active line has been deactivated.
    """

    id: uuid.UUID
    code: str
    name: str
    origin_label: str
    destination_label: str
    color_hex: str | None
    is_active: bool
    added_at: datetime


class FavoriteStopResponse(BaseModel):
    """
    A favorited stop as returned to the mobile client.
    """

    id: uuid.UUID
    name: str
    code: str | None
    latitude: float
    longitude: float
    is_terminal: bool
    is_active: bool
    added_at: datetime


# ---------------------------------------------------------------------------
# Notification settings — response
# ---------------------------------------------------------------------------


class NotificationSettingResponse(BaseModel):
    announcements_enabled: bool
    favorite_line_alerts: bool
    updated_at: datetime

    model_config = {"from_attributes": True}
