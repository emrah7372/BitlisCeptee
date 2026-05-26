"""add smtp_settings table

Revision ID: a2b3c4d5e6f7
Revises: 9a8b7c6d5e4f
Create Date: 2026-05-14 00:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "a2b3c4d5e6f7"
down_revision = "9a8b7c6d5e4f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "smtp_settings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "singleton_key",
            sa.String(16),
            nullable=False,
            unique=True,
        ),
        sa.Column("host", sa.String(255), nullable=False, server_default=""),
        sa.Column("port", sa.Integer(), nullable=False, server_default="587"),
        sa.Column("username", sa.String(255), nullable=False, server_default=""),
        sa.Column("encrypted_password", sa.Text(), nullable=True),
        sa.Column(
            "from_email",
            sa.String(255),
            nullable=False,
            server_default="noreply@bitliscepte.com",
        ),
        sa.Column(
            "from_name",
            sa.String(255),
            nullable=False,
            server_default="BitlisCepte",
        ),
        sa.Column("reply_to", sa.String(255), nullable=True),
        sa.Column(
            "encryption",
            sa.String(20),
            nullable=False,
            server_default="starttls",
        ),
        sa.Column("timeout", sa.Integer(), nullable=False, server_default="10"),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default="true",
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


def downgrade() -> None:
    op.drop_table("smtp_settings")
