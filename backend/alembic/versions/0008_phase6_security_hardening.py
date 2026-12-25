"""Phase 6 security hardening: token scopes, interactive credentials, and WebAuthn passkeys.

Revision ID: 0008_phase6_security
Revises: 0007_browser_sessions
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_phase6_security"
down_revision: Union[str, None] = "0007_browser_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Explicit token scopes (existing tokens default safely to least-privilege mcp:commerce).
    op.add_column(
        "access_tokens",
        sa.Column(
            "scope",
            sa.String(length=32),
            nullable=False,
            server_default="mcp:commerce",
        ),
    )
    op.create_check_constraint(
        "ck_access_tokens_scope",
        "access_tokens",
        "scope IN ('mcp:commerce', 'user:interactive')",
    )

    # 2. Optional interactive account credentials (NULL for eval-only accounts).
    op.add_column("users", sa.Column("email", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("password_hash", sa.String(length=255), nullable=True))
    op.create_unique_constraint("uq_users_email", "users", ["email"])

    # 3. WebAuthn ES256 credentials & single-use challenges.
    op.create_table(
        "webauthn_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("credential_id", sa.String(length=512), nullable=False, unique=True),
        sa.Column("public_key_pem", sa.Text(), nullable=False),
        sa.Column("sign_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("sign_count >= 0", name="ck_webauthn_credentials_sign_count_nonneg"),
    )
    op.create_index("ix_webauthn_credentials_user_id", "webauthn_credentials", ["user_id"])

    op.create_table(
        "webauthn_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column(
            "confirmation_id",
            sa.Uuid(),
            sa.ForeignKey("order_confirmations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("cart_hash", sa.String(length=64), nullable=True),
        sa.Column("total_amount", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("challenge_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "challenge_hash ~ '^[0-9a-f]{64}$'",
            name="ck_webauthn_challenges_hash_sha256",
        ),
        sa.CheckConstraint(
            "purpose IN ('register', 'approve_high_value')",
            name="ck_webauthn_challenges_purpose",
        ),
        sa.CheckConstraint("expires_at > created_at", name="ck_webauthn_challenges_expiry"),
    )
    op.create_index("ix_webauthn_challenges_user_id", "webauthn_challenges", ["user_id"])
    op.create_index("ix_webauthn_challenges_expires_at", "webauthn_challenges", ["expires_at"])

    # 4. Bind high-value approvals to verified WebAuthn credential metadata.
    op.add_column(
        "high_value_approvals",
        sa.Column(
            "credential_id",
            sa.Uuid(),
            sa.ForeignKey("webauthn_credentials.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "high_value_approvals",
        sa.Column(
            "verified_by_webauthn",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("high_value_approvals", "verified_by_webauthn")
    op.drop_column("high_value_approvals", "credential_id")
    op.drop_index("ix_webauthn_challenges_expires_at", table_name="webauthn_challenges")
    op.drop_index("ix_webauthn_challenges_user_id", table_name="webauthn_challenges")
    op.drop_table("webauthn_challenges")
    op.drop_index("ix_webauthn_credentials_user_id", table_name="webauthn_credentials")
    op.drop_table("webauthn_credentials")
    op.drop_constraint("uq_users_email", "users", type_="unique")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "email")
    op.drop_constraint("ck_access_tokens_scope", "access_tokens", type_="check")
    op.drop_column("access_tokens", "scope")
