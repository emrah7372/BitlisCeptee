"""extend vehicles for live-tracking workflow

Adds the four columns the admin live-tracking workflow needs:

  - `code`           — short admin-visible identifier (e.g. "BUS-01"),
                       lets operators pick a vehicle by name in the UI
                       without having to read the plate.
  - `vehicle_type`   — 'bus' | 'minibus' | 'dolmus'. Drives icon choice
                       on the live map and lets schedules filter by class.
  - `status`         — 'active' | 'idle' | 'maintenance'. Operational
                       state — distinct from `is_active` which is the
                       system-level enable/disable flag.
  - `location_source`— 'phone' | 'simulator' | 'real_gps' (or NULL when
                       unconfigured). Tells the live map where the GPS
                       feed comes from for this vehicle so the operator
                       knows whether they're looking at a demo or a real
                       device.

Migration is non-destructive: every column has a sensible server-side
default and is otherwise nullable, so existing 15 vehicle rows stay
intact and the API surface keeps working with the new fields populated
to safe defaults.

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-05-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # `code` is nullable for now — existing fleet has no codes assigned and
    # we don't want to invent values during the migration. The admin UI
    # can prompt operators to fill it in over time. Once every row has a
    # code we can promote it to NOT NULL in a follow-up migration.
    op.add_column(
        "vehicles",
        sa.Column("code", sa.String(length=20), nullable=True, unique=True),
    )

    op.add_column(
        "vehicles",
        sa.Column(
            "vehicle_type",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'bus'"),
        ),
    )
    op.create_check_constraint(
        "ck_vehicles_vehicle_type",
        "vehicles",
        "vehicle_type IN ('bus', 'minibus', 'dolmus')",
    )

    op.add_column(
        "vehicles",
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'idle'"),
        ),
    )
    op.create_check_constraint(
        "ck_vehicles_status",
        "vehicles",
        "status IN ('active', 'idle', 'maintenance')",
    )

    op.add_column(
        "vehicles",
        sa.Column("location_source", sa.String(length=20), nullable=True),
    )
    op.create_check_constraint(
        "ck_vehicles_location_source",
        "vehicles",
        "location_source IS NULL OR location_source IN "
        "('phone', 'simulator', 'real_gps')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_vehicles_location_source", "vehicles", type_="check"
    )
    op.drop_column("vehicles", "location_source")

    op.drop_constraint("ck_vehicles_status", "vehicles", type_="check")
    op.drop_column("vehicles", "status")

    op.drop_constraint("ck_vehicles_vehicle_type", "vehicles", type_="check")
    op.drop_column("vehicles", "vehicle_type")

    op.drop_column("vehicles", "code")
