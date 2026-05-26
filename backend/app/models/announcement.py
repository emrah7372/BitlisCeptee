from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, Boolean, ForeignKey, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.line import Line
    from app.models.user import User


class Announcement(Base, TimestampMixin):
    __tablename__ = "announcements"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False, default="general")
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    # Pinned announcements always sort to the very top of the list regardless
    # of priority. Used for sticky notices (e.g. "service will be closed on X").
    is_pinned: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    # Optional cover image shown as the list-tile hero and the detail header.
    # Stored as a URL (CDN / object storage / public asset); uploading is
    # delegated to the admin's existing media flow — here we only hold the ref.
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    published_at: Mapped[str | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    expires_at: Mapped[str | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    announcement_lines: Mapped[list["AnnouncementLine"]] = relationship(
        "AnnouncementLine", back_populates="announcement", cascade="all, delete-orphan"
    )
    created_by_user: Mapped["User | None"] = relationship(
        "User", foreign_keys=[created_by], primaryjoin="Announcement.created_by == User.id"
    )
    updated_by_user: Mapped["User | None"] = relationship(
        "User", foreign_keys=[updated_by], primaryjoin="Announcement.updated_by == User.id"
    )


class AnnouncementLine(Base):
    __tablename__ = "announcement_lines"

    announcement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("announcements.id", ondelete="CASCADE"),
        primary_key=True,
    )
    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lines.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # Relationships
    announcement: Mapped["Announcement"] = relationship(
        "Announcement", back_populates="announcement_lines"
    )
    line: Mapped["Line"] = relationship("Line", back_populates="announcement_lines")
