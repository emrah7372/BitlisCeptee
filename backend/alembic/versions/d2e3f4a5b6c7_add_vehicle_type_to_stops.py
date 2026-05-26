"""add vehicle_type to stops

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-05-15

"""
from alembic import op
import sqlalchemy as sa

revision = 'd2e3f4a5b6c7'
down_revision = 'c1d2e3f4a5b6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'stops',
        sa.Column(
            'vehicle_type',
            sa.String(20),
            nullable=True,
            server_default=None,
        ),
    )


def downgrade() -> None:
    op.drop_column('stops', 'vehicle_type')
