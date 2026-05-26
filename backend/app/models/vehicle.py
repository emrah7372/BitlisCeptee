from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, Boolean, ForeignKey, Index, Numeric, SmallInteger, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.line import Line
    from app.models.schedule import ScheduleTime
    from app.models.user import User


class Vehicle(Base, TimestampMixin):
    __tablename__ = "vehicles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    # Short admin-visible identifier (e.g. "BUS-01"). Optional during
    # rollout — once every row has one we'll promote to NOT NULL in a
    # follow-up migration.
    code: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    plate: Mapped[str] = mapped_column(String(15), unique=True, nullable=False)
    model: Mapped[str | None] = mapped_column(String(60), nullable=True)
    capacity: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    tracker_id: Mapped[str | None] = mapped_column(String(60), unique=True, nullable=True)
    # Vehicle class — drives icon + filtering. Pinned to the allowed set
    # at the DB level via a CHECK constraint.
    vehicle_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="bus", server_default=text("'bus'")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Operational state, distinct from `is_active` (system-level flag).
    # 'idle' = ready but not on a trip; 'active' = a VehicleTrip is open;
    # 'maintenance' = parked, won't be assigned.
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="idle", server_default=text("'idle'")
    )
    # Where does this vehicle's GPS come from? NULL until configured.
    # 'phone' = paired device pushes heartbeats; 'simulator' = synthetic;
    # 'real_gps' = hardware tracker.
    location_source: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    # Relationships
    vehicle_assignments: Mapped[list["VehicleAssignment"]] = relationship(
        "VehicleAssignment", back_populates="vehicle"
    )
    vehicle_trips: Mapped[list["VehicleTrip"]] = relationship(
        "VehicleTrip", back_populates="vehicle"
    )
    location_history: Mapped[list["VehicleLocation"]] = relationship(
        "VehicleLocation", back_populates="vehicle", cascade="all, delete-orphan"
    )


class VehicleAssignment(Base):
    __tablename__ = "vehicle_assignments"
    __table_args__ = (
        Index("ix_vehicle_assignments_vehicle_unassigned", "vehicle_id", "unassigned_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id"),
        nullable=False,
    )
    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lines.id"),
        nullable=False,
    )
    assigned_at: Mapped[str] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    unassigned_at: Mapped[str | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="vehicle_assignments")
    line: Mapped["Line"] = relationship("Line", back_populates="vehicle_assignments")
    assigned_by_user: Mapped["User | None"] = relationship(
        "User", foreign_keys=[assigned_by]
    )


class VehicleTrip(Base):
    __tablename__ = "vehicle_trips"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id"),
        nullable=False,
    )
    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lines.id"),
        nullable=False,
    )
    schedule_time_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("schedule_times.id"),
        nullable=True,
    )
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    started_at: Mapped[str] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    ended_at: Mapped[str | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="vehicle_trips")
    line: Mapped["Line"] = relationship("Line")
    schedule_time: Mapped["ScheduleTime | None"] = relationship(
        "ScheduleTime", back_populates="vehicle_trips"
    )
    locations: Mapped[list["VehicleLocation"]] = relationship(
        "VehicleLocation", back_populates="trip", cascade="all, delete-orphan"
    )


class VehicleLocation(Base):
    """Historical location snapshots for a vehicle. Written on every GPS update."""

    __tablename__ = "vehicle_locations"
    __table_args__ = (
        Index("ix_vehicle_locations_vehicle_recorded", "vehicle_id", "recorded_at"),
        Index("ix_vehicle_locations_trip", "trip_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
    )
    trip_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicle_trips.id", ondelete="SET NULL"),
        nullable=True,
    )
    latitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    speed_kmh: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    heading: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    recorded_at: Mapped[str] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="location_history")
    trip: Mapped["VehicleTrip | None"] = relationship("VehicleTrip", back_populates="locations")
