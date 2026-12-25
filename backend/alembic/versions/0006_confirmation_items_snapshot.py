"""Add immutable items_snapshot JSONB column to order_confirmations.

Safely invalidates all pre-existing unconsumed confirmations from 0005 so no empty
snapshot can ever be reviewed, approved, or used to place an order.

Revision ID: 0006_confirmation_items_snap
Revises: 0005_phase4_remediation
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006_confirmation_items_snap"
down_revision: Union[str, None] = "0005_phase4_remediation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.add_column(
        "order_confirmations",
        sa.Column(
            "items_snapshot",
            _JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    # Invalidate every pre-existing unconsumed confirmation lacking an item snapshot.
    op.execute(
        sa.text(
            "UPDATE order_confirmations "
            "SET consumed_at = now(), review_nonce_hash = NULL "
            "WHERE consumed_at IS NULL AND items_snapshot = '[]'::jsonb"
        )
    )
    op.alter_column("order_confirmations", "items_snapshot", server_default=None)


def downgrade() -> None:
    op.drop_column("order_confirmations", "items_snapshot")
