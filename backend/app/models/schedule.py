from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, ForeignKey, String, Time, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.line import Line
    from app.models.vehicle import VehicleTrip


class Schedule(Base, TimestampMixin):
    __tablename__ = "schedules"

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
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    day_type: Mapped[str] = mapped_column(String(20), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    valid_from: Mapped[str | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[str | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    line: Mapped["Line"] = relationship("Line", back_populates="schedules")
    schedule_times: Mapped[list["ScheduleTime"]] = relationship(
        "ScheduleTime", back_populates="schedule", cascade="all, delete-orphan"
    )


class ScheduleTime(Base):
    __tablename__ = "schedule_times"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    schedule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("schedules.id", ondelete="CASCADE"),
        nullable=False,
    )
    departure_time: Mapped[str] = mapped_column(Time, nullable=False)
    note: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationships
    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="schedule_times")
    vehicle_trips: Mapped[list["VehicleTrip"]] = relationship(
        "VehicleTrip", back_populates="schedule_time"
    )
