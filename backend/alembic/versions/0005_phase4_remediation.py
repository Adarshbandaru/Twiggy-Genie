"""Phase 4 remediation: idempotency fingerprint and out-of-band review nonce.

Revision ID: 0005_phase4_remediation
Revises: 0004_commerce_tx_engine
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_phase4_remediation"
down_revision: Union[str, None] = "0004_commerce_tx_engine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "order_confirmations",
        sa.Column("review_nonce_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "order_confirmations",
        sa.Column("review_nonce_issued_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_order_confirmations_review_nonce_hash",
        "order_confirmations",
        "review_nonce_hash IS NULL OR review_nonce_hash ~ '^[0-9a-f]{64}$'",
    )

    op.add_column(
        "orders",
        sa.Column(
            "idempotency_fingerprint",
            sa.String(length=64),
            nullable=False,
            server_default="0" * 64,
        ),
    )
    op.alter_column("orders", "idempotency_fingerprint", server_default=None)
    op.create_check_constraint(
        "ck_orders_idempotency_fingerprint",
        "orders",
        "idempotency_fingerprint ~ '^[0-9a-f]{64}$'",
    )


def downgrade() -> None:
    op.drop_constraint("ck_orders_idempotency_fingerprint", "orders", type_="check")
    op.drop_column("orders", "idempotency_fingerprint")
    op.drop_constraint(
        "ck_order_confirmations_review_nonce_hash",
        "order_confirmations",
        type_="check",
    )
    op.drop_column("order_confirmations", "review_nonce_issued_at")
    op.drop_column("order_confirmations", "review_nonce_hash")
