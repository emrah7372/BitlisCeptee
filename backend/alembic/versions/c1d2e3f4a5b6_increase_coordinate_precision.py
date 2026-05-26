"""increase coordinate precision from Numeric(9,6) to Numeric(11,8)

Revision ID: c1d2e3f4a5b6
Revises: 9a8b7c6d5e4f
Create Date: 2026-05-15

"""
from alembic import op
import sqlalchemy as sa

revision = 'c1d2e3f4a5b6'
down_revision = 'a2b3c4d5e6f7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        'stops', 'latitude',
        type_=sa.Numeric(11, 8),
        existing_type=sa.Numeric(9, 6),
        existing_nullable=False,
    )
    op.alter_column(
        'stops', 'longitude',
        type_=sa.Numeric(11, 8),
        existing_type=sa.Numeric(9, 6),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        'stops', 'latitude',
        type_=sa.Numeric(9, 6),
        existing_type=sa.Numeric(11, 8),
        existing_nullable=False,
    )
    op.alter_column(
        'stops', 'longitude',
        type_=sa.Numeric(9, 6),
        existing_type=sa.Numeric(11, 8),
        existing_nullable=False,
    )
