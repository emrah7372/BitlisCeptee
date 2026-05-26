"""add image_url and is_pinned to announcements

Adds two new fields to the announcements table:
- `image_url` — optional cover image shown on the mobile list tile and
  announcement detail screen. Stored as a 512-char URL (no binary blob).
- `is_pinned` — sticky flag that floats an announcement to the top of the
  list regardless of priority. Defaults to false so existing rows are
  unaffected.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-04-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "announcements",
        sa.Column(
            "is_pinned",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "announcements",
        sa.Column("image_url", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("announcements", "image_url")
    op.drop_column("announcements", "is_pinned")
