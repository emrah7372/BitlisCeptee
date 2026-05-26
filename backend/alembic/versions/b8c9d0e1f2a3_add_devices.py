"""add devices table for live-tracking auth

Adds the `devices` table — the persistent identity that a phone or
hardware tracker uses when it pushes location heartbeats. A device pairs
with one vehicle (or none, while it sits on a workshop bench), holds a
SHA-256-hashed bearer token that the heartbeat endpoint validates, and
remembers its last-seen position so the operator can spot dead feeds in
the admin dashboard.

The actual heartbeat endpoint and device-auth dependency land in the
follow-up migration; this one is pure schema so the model can be wired
up incrementally.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-05-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "devices",
        sa.Column(
            "id",
            sa.dialects.postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "vehicle_id",
            sa.dialects.postgresql.UUID(as_uuid=True),
            # ON DELETE SET NULL — losing the vehicle should not orphan the
            # device row, the operator may want to repair it later.
            sa.ForeignKey("vehicles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("device_type", sa.String(length=20), nullable=False),
        # SHA-256 hex of the bearer token. Always 64 chars; we never store
        # the raw token. Unique so a stolen-token check is a single-row
        # lookup.
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        # First 8 chars of the raw token, kept clear-text for display only
        # (admin UI shows "btx_a3f9…"). Useful when the operator has the
        # token printed on a sticker and wants to identify which row it is.
        sa.Column("token_prefix", sa.String(length=12), nullable=False),
        sa.Column(
            "last_seen_at",
            sa.TIMESTAMP(timezone=True),
            nullable=True,
        ),
        sa.Column("last_latitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("last_longitude", sa.Numeric(9, 6), nullable=True),
        sa.Column(
            "last_trip_id",
            sa.dialects.postgresql.UUID(as_uuid=True),
            sa.ForeignKey("vehicle_trips.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "is_active",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_check_constraint(
        "ck_devices_device_type",
        "devices",
        "device_type IN ('phone', 'tracker', 'simulator')",
    )

    # Listing devices for a given vehicle is a routine admin query, and
    # filtering by is_active narrows it further on the live-tracking page.
    op.create_index(
        "ix_devices_vehicle_active",
        "devices",
        ["vehicle_id", "is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_devices_vehicle_active", table_name="devices")
    op.drop_constraint("ck_devices_device_type", "devices", type_="check")
    op.drop_table("devices")
