"""Remove redundant unique indexes duplicated by unique constraints.

Revision ID: 0003_drop_redundant_auth_idx
Revises: 0002_auth_profiles_addresses
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0003_drop_redundant_auth_idx"
down_revision: Union[str, None] = "0002_auth_profiles_addresses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Safe on both fresh DBs (from 0002) and already-cleaned DBs.
    # Underlying UNIQUE constraints (user_profiles_user_id_key, access_tokens_token_hash_key) remain intact.
    op.execute("DROP INDEX IF EXISTS ix_user_profiles_user_id")
    op.execute("DROP INDEX IF EXISTS ix_access_tokens_token_hash")


def downgrade() -> None:
    # Recreate original 0002 redundant indexes to preserve exact reversible history.
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ix_user_profiles_user_id ON user_profiles (user_id)"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ix_access_tokens_token_hash ON access_tokens (token_hash)"
    )
