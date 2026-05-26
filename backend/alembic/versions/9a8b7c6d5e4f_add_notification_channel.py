"""add channel column to notifications

Adds a `channel` column (VARCHAR 20, NOT NULL, DEFAULT 'inapp') to the
notifications table so admin-sent email blasts can be recorded as
channel='email' rows for delivery history tracking.

Revision ID: 9a8b7c6d5e4f
Revises: b8c9d0e1f2a3
Create Date: 2026-05-14 00:00:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "9a8b7c6d5e4f"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "notifications",
        sa.Column(
            "channel",
            sa.String(20),
            nullable=False,
            server_default="inapp",
        ),
    )


def downgrade() -> None:
    op.drop_column("notifications", "channel")
