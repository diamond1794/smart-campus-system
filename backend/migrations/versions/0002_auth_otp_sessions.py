"""Add OTP purpose/attempt controls and token-version logout invalidation.

Revision ID: 0002_auth_otp_sessions
Revises: 0001_sql_baseline
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_auth_otp_sessions"
down_revision = "0001_sql_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("token_version", sa.SmallInteger(), nullable=False, server_default="0"),
    )
    op.add_column(
        "email_verifications",
        sa.Column("purpose", sa.String(length=30), nullable=False, server_default="email_verification"),
    )
    op.add_column(
        "email_verifications",
        sa.Column("attempts", sa.SmallInteger(), nullable=False, server_default="0"),
    )
    op.create_index(
        "ix_email_verifications_user_purpose",
        "email_verifications",
        ["user_id", "purpose", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_email_verifications_user_purpose", table_name="email_verifications")
    op.drop_column("email_verifications", "attempts")
    op.drop_column("email_verifications", "purpose")
    op.drop_column("users", "token_version")
