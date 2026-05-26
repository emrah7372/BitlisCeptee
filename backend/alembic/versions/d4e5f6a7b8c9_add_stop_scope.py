"""add scope column to stops

Classifies each stop as:
- `city`      — urban / in-city transit stop (default)
- `intercity` — inter-city terminal / stop

A CHECK constraint pins it to those two values so bad writes fail loudly
instead of silently accepting junk. Existing rows default to 'city' which
matches the historical data model (single urban network).

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-04-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "stops",
        sa.Column(
            "scope",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'city'"),
        ),
    )
    op.create_check_constraint(
        "ck_stops_scope",
        "stops",
        "scope IN ('city', 'intercity')",
    )
    op.create_index("ix_stops_scope", "stops", ["scope"])


def downgrade() -> None:
    op.drop_index("ix_stops_scope", table_name="stops")
    op.drop_constraint("ck_stops_scope", "stops", type_="check")
    op.drop_column("stops", "scope")
