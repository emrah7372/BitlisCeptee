"""add_google_oauth_fields

Adds `google_sub` (stable Google user id) and `avatar_url` to users so that
accounts can be created or linked via Google Sign-In without forcing a
password. The unique index on google_sub is partial: only rows where the
column is non-null are constrained, so existing email/password users with
NULL remain valid.

Revision ID: a1b2c3d4e5f6
Revises: 301180b2d9d7
Create Date: 2026-04-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "301180b2d9d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("google_sub", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("avatar_url", sa.String(length=512), nullable=True),
    )
    op.create_index(
        "ix_users_google_sub",
        "users",
        ["google_sub"],
        unique=True,
        postgresql_where=sa.text("google_sub IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_users_google_sub", table_name="users")
    op.drop_column("users", "avatar_url")
    op.drop_column("users", "google_sub")
