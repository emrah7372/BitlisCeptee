"""add direction column to line_stops

Splits a line's ordered stop list into two independent sequences — one for
the outbound (forward) leg and one for the return (backward) leg. Real
bus lines almost never share the same stop sequence in both directions
(turn-only streets, one-way pairs, dropped intermediate stops on the
return leg) so modelling them as a single ordered list was already
fighting reality.

Migration is non-destructive:

  - New `direction` column defaults to 'forward', so every existing
    LineStop row is implicitly the outbound leg of its line. The mobile
    app and admin's LineRoute screen continue to render today's data
    unchanged.
  - The previous unique constraint `(line_id, sequence_order)` is replaced
    with `(line_id, direction, sequence_order)` — stops can now occupy
    sequence_order=1 on both legs of the same line, which is the whole
    point.
  - A CHECK constraint pins direction to {'forward', 'backward'} so a
    typo at the API layer fails at insert time, not at read time.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-05-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1) Add direction column with safe default. Existing rows become
    #    forward-leg entries, matching today's read paths.
    op.add_column(
        "line_stops",
        sa.Column(
            "direction",
            sa.String(length=10),
            nullable=False,
            server_default=sa.text("'forward'"),
        ),
    )
    op.create_check_constraint(
        "ck_line_stops_direction",
        "line_stops",
        "direction IN ('forward', 'backward')",
    )

    # 2) Replace the old (line_id, sequence_order) uniqueness with one
    #    that accounts for direction. The old name is `uq_line_stop_sequence`
    #    (defined in app.models.stop.LineStop.__table_args__).
    op.drop_constraint("uq_line_stop_sequence", "line_stops", type_="unique")
    op.create_unique_constraint(
        "uq_line_stop_direction_sequence",
        "line_stops",
        ["line_id", "direction", "sequence_order"],
    )

    # 3) Index for the common read query: "stops on this line going this way".
    op.create_index(
        "ix_line_stops_line_direction",
        "line_stops",
        ["line_id", "direction", "sequence_order"],
    )


def downgrade() -> None:
    op.drop_index("ix_line_stops_line_direction", table_name="line_stops")
    op.drop_constraint(
        "uq_line_stop_direction_sequence", "line_stops", type_="unique"
    )
    op.create_unique_constraint(
        "uq_line_stop_sequence",
        "line_stops",
        ["line_id", "sequence_order"],
    )
    op.drop_constraint("ck_line_stops_direction", "line_stops", type_="check")
    op.drop_column("line_stops", "direction")
