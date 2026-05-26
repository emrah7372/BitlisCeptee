"""In-app notification models.

Separate from `announcements` on purpose: announcements are long-lived
content (published to the mobile feed, curated, often image-rich), while
notifications are short-lived per-user messages (the bell icon feed,
"you got mail" style).

An announcement's publish flow also inserts a fan-out `Notification` per
eligible user so the bell badge lights up — see
`services/notification_service.py::fanout_for_announcement`.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class Notification(Base):
    """A per-user in-app notification.

    Each recipient gets their own row — makes the bell/unread query a
    trivial `WHERE user_id = :me AND read_at IS NULL`. Cheap to store
    (text-only) and easy to delete: `ON DELETE CASCADE` from users.

    `source_type`/`source_id` let us trace back to the announcement (or
    other origin) without an FK — that origin may be deleted while the
    notification remains in the user's inbox.
    """
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    # Free-form: "announcement", "system", "alert", "promo" — admin-chosen.
    type: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    # Where did this come from? Optional back-pointer for deep-linking on tap.
    source_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Delivery channel: 'inapp' (bell inbox) or 'email' (SMTP blast)
    channel: Mapped[str] = mapped_column(
        String(20), nullable=False, default="inapp", server_default="inapp"
    )

    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    read_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="notifications")

    __table_args__ = (
        # Powers the bell unread query on every RefreshBus tick.
        Index(
            "ix_notifications_user_unread",
            "user_id",
            "is_read",
            postgresql_where=text("is_read = false"),
        ),
        # Powers the notifications list screen (newest first).
        Index("ix_notifications_user_created_desc", "user_id", "created_at"),
    )
