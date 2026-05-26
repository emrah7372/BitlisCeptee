"""add district and marketing_opt_in to users

Captures the new profile fields collected on the register screen:
- `district` — user-selected Bitlis ilçe (Merkez, Tatvan, Ahlat, ...)
- `marketing_opt_in` — explicit consent for promotional emails; defaults
  to false so existing rows remain non-opted-in.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-04-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("district", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "marketing_opt_in",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "marketing_opt_in")
    op.drop_column("users", "district")
