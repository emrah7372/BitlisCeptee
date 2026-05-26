from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, SmallInteger, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.favorite import FavoriteStop
    from app.models.line import Line


class Stop(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "stops"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True)
    latitude: Mapped[float] = mapped_column(Numeric(11, 8), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(11, 8), nullable=False)
    is_terminal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Coverage scope — separates urban (city) from intercity stops so the
    # admin and mobile can filter/browse each group independently. Default
    # `city` matches the historical behaviour (existing seed is all urban).
    scope: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="city",
        server_default=text("'city'"),
    )

    # Primary vehicle type that serves this stop: 'bus', 'minibus', 'dolmus'.
    # Nullable — unset means "not specified".
    vehicle_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        default=None,
    )

    # Relationships
    line_stops: Mapped[list["LineStop"]] = relationship(
        "LineStop", back_populates="stop"
    )
    favorite_stops: Mapped[list["FavoriteStop"]] = relationship(
        "FavoriteStop", back_populates="stop", cascade="all, delete-orphan"
    )


class LineStop(Base):
    __tablename__ = "line_stops"
    __table_args__ = (
        # Sequence is unique *within* a (line, direction). The same stop_id
        # can legitimately appear on both legs of a line at any position.
        UniqueConstraint(
            "line_id",
            "direction",
            "sequence_order",
            name="uq_line_stop_direction_sequence",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lines.id", ondelete="CASCADE"),
        nullable=False,
    )
    stop_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("stops.id"),
        nullable=False,
    )
    # 'forward' = outbound (origin → destination), 'backward' = return.
    # Default keeps every pre-migration row in the outbound bucket so
    # existing read paths see no change. CHECK constraint at the DB
    # level pins values to those two strings.
    direction: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="forward",
        server_default=text("'forward'"),
    )
    sequence_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    distance_from_origin_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Relationships
    line: Mapped["Line"] = relationship("Line", back_populates="line_stops")
    stop: Mapped["Stop"] = relationship("Stop", back_populates="line_stops")
