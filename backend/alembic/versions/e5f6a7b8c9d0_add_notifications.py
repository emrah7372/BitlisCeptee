"""add in-app notifications table

Creates the per-user `notifications` table that powers the bell-icon
inbox. One row per (user, notification) so the unread query is a
trivial index scan. `source_type`/`source_id` are an informal
back-pointer — not an FK because origin rows (e.g. announcements) may
be deleted while the notification lives on in the inbox.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-04-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.UUID(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "type",
            sa.String(length=32),
            nullable=False,
            server_default="system",
        ),
        sa.Column("source_type", sa.String(length=32), nullable=True),
        sa.Column(
            "source_id",
            sa.UUID(),
            nullable=True,
        ),
        sa.Column(
            "is_read",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "read_at",
            sa.TIMESTAMP(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    # Partial index: only unread rows. Makes the bell-count query O(k)
    # in the number of unread notifications for a user, regardless of
    # how many they've accumulated historically.
    op.create_index(
        "ix_notifications_user_unread",
        "notifications",
        ["user_id", "is_read"],
        postgresql_where=sa.text("is_read = false"),
    )

    # Full list ordering for the notifications screen.
    op.create_index(
        "ix_notifications_user_created_desc",
        "notifications",
        ["user_id", "created_at"],
    )

    # Single-column index on user_id is implicit via the partial +
    # composite indexes, but add an explicit one for joins and simple
    # count queries.
    op.create_index(
        "ix_notifications_user_id",
        "notifications",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_index("ix_notifications_user_created_desc", table_name="notifications")
    op.drop_index("ix_notifications_user_unread", table_name="notifications")
    op.drop_table("notifications")
