from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from datetime import datetime

from sqlalchemy import TIMESTAMP, Boolean, ForeignKey, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.models.base import Base, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.favorite import FavoriteLine, FavoriteStop, NotificationSetting, PushToken
    from app.models.notification import Notification


class User(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # OAuth — Google's stable user id ("sub" claim). Null for email/password
    # accounts. Stored separately from email so that users can later link or
    # change their email without breaking the OAuth link.
    google_sub: Mapped[str | None] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Profile / onboarding fields captured at registration
    district: Mapped[str | None] = mapped_column(String(50), nullable=True)
    marketing_opt_in: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    # Relationships
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken", back_populates="user", cascade="all, delete-orphan"
    )
    favorite_lines: Mapped[list["FavoriteLine"]] = relationship(
        "FavoriteLine", back_populates="user", cascade="all, delete-orphan"
    )
    favorite_stops: Mapped[list["FavoriteStop"]] = relationship(
        "FavoriteStop", back_populates="user", cascade="all, delete-orphan"
    )
    notification_settings: Mapped["NotificationSetting | None"] = relationship(
        "NotificationSetting", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    push_tokens: Mapped[list["PushToken"]] = relationship(
        "PushToken", back_populates="user", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )

    # Read-only auth-provider flags. Surfaced through ProfileResponse so the
    # mobile Bağlı Hesaplar card can show what's linked without ever leaking
    # the secret hash or the OAuth subject identifier.
    @property
    def has_password(self) -> bool:
        return bool(self.password_hash)

    @property
    def has_google(self) -> bool:
        return bool(self.google_sub)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    device_info: Mapped[str | None] = mapped_column(String(200), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")
