from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, Numeric, String, TIMESTAMP, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.vehicle import Vehicle, VehicleTrip


class Device(Base, TimestampMixin):
    """
    Persistent identity for a phone or hardware tracker that streams GPS
    heartbeats. Pair-with-vehicle lives here (not on Vehicle) because a
    device may be re-paired across the fleet without re-issuing tokens.
    """

    __tablename__ = "devices"
    __table_args__ = (
        Index("ix_devices_vehicle_active", "vehicle_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # 'phone' | 'tracker' | 'simulator' — pinned at the DB layer.
    device_type: Mapped[str] = mapped_column(String(20), nullable=False)
    # SHA-256 hex of the raw bearer token. We never store the raw token.
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    # First few chars of the raw token, kept clear-text for admin display.
    token_prefix: Mapped[str] = mapped_column(String(12), nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    last_latitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    last_longitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    last_trip_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicle_trips.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    # Relationships
    vehicle: Mapped["Vehicle | None"] = relationship("Vehicle", foreign_keys=[vehicle_id])
    last_trip: Mapped["VehicleTrip | None"] = relationship(
        "VehicleTrip", foreign_keys=[last_trip_id]
    )
