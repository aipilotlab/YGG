"""Preserve source precision for booking money values.

Revision ID: 20261210_0002
Revises: 20261209_0001
"""

import sqlalchemy as sa
from alembic import op

revision = "20261210_0002"
down_revision = "20261209_0001"
branch_labels = None
depends_on = None

MONEY_COLUMNS = (
    "prev_turnover",
    "curr_turnover",
    "prev_revenue",
    "curr_revenue",
)


def upgrade() -> None:
    for table_name in ("bookings", "booking_snapshots"):
        for column_name in MONEY_COLUMNS:
            op.alter_column(
                table_name,
                column_name,
                existing_type=sa.Numeric(18, 2),
                type_=sa.Numeric(20, 8),
                existing_nullable=True,
            )


def downgrade() -> None:
    for table_name in ("bookings", "booking_snapshots"):
        for column_name in MONEY_COLUMNS:
            op.alter_column(
                table_name,
                column_name,
                existing_type=sa.Numeric(20, 8),
                type_=sa.Numeric(18, 2),
                existing_nullable=True,
            )
