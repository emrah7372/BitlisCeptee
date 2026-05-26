"""Singleton SMTP configuration stored in the database.

Only one row should exist. The admin API enforces this by upserting on a
fixed singleton_key column rather than ever inserting a second row.
The password is stored Fernet-encrypted; the plain text is never persisted.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func, text

from app.models.base import Base


class SmtpSettings(Base):
    __tablename__ = "smtp_settings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    # Singleton guard — we always upsert on this column.
    singleton_key: Mapped[str] = mapped_column(
        String(16), nullable=False, unique=True, default="default"
    )

    host: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    port: Mapped[int] = mapped_column(Integer, nullable=False, default=587)
    username: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    # Fernet-encrypted password — never returned to the client.
    encrypted_password: Mapped[str | None] = mapped_column(Text, nullable=True)

    from_email: Mapped[str] = mapped_column(
        String(255), nullable=False, default="noreply@bitliscepte.com"
    )
    from_name: Mapped[str] = mapped_column(
        String(255), nullable=False, default="BitlisCepte"
    )
    reply_to: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # "starttls" (port 587), "ssl" (port 465), or "none"
    encryption: Mapped[str] = mapped_column(
        String(20), nullable=False, default="starttls"
    )

    timeout: Mapped[int] = mapped_column(Integer, nullable=False, default=10)

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
