"""Track phone-based account verification."""

import sqlalchemy as sa
from alembic import op

revision = "0009_phone_otp_verification"
down_revision = "0008_student_programme_interest"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone_verified_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "phone_verified_at")
