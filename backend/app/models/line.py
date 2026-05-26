from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.announcement import AnnouncementLine
    from app.models.favorite import FavoriteLine
    from app.models.schedule import Schedule
    from app.models.stop import LineStop
    from app.models.user import User
    from app.models.vehicle import VehicleAssignment


class LineType(Base):
    __tablename__ = "line_types"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(50), nullable=False)

    # Relationships
    lines: Mapped[list["Line"]] = relationship("Line", back_populates="line_type")


class Line(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "lines"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    line_type_id: Mapped[int | None] = mapped_column(
        SmallInteger,
        ForeignKey("line_types.id"),
        nullable=True,
    )
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    origin_label: Mapped[str] = mapped_column(String(100), nullable=False)
    destination_label: Mapped[str] = mapped_column(String(100), nullable=False)
    color_hex: Mapped[str | None] = mapped_column(String(7), nullable=True)
    route_geojson: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    operator_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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
    line_type: Mapped["LineType | None"] = relationship("LineType", back_populates="lines")
    line_stops: Mapped[list["LineStop"]] = relationship(
        "LineStop", back_populates="line", cascade="all, delete-orphan"
    )
    schedules: Mapped[list["Schedule"]] = relationship(
        "Schedule", back_populates="line", cascade="all, delete-orphan"
    )
    vehicle_assignments: Mapped[list["VehicleAssignment"]] = relationship(
        "VehicleAssignment", back_populates="line"
    )
    announcement_lines: Mapped[list["AnnouncementLine"]] = relationship(
        "AnnouncementLine", back_populates="line", cascade="all, delete-orphan"
    )
    favorite_lines: Mapped[list["FavoriteLine"]] = relationship(
        "FavoriteLine", back_populates="line", cascade="all, delete-orphan"
    )
    created_by_user: Mapped["User | None"] = relationship(
        "User", foreign_keys=[created_by], primaryjoin="Line.created_by == User.id"
    )
    updated_by_user: Mapped["User | None"] = relationship(
        "User", foreign_keys=[updated_by], primaryjoin="Line.updated_by == User.id"
    )
