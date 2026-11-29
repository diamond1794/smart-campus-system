"""Store an unconfirmed programme interest for student applicants."""

import sqlalchemy as sa
from alembic import op

revision = "0008_student_programme_interest"
down_revision = "0007_legacy_schema_compat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("students", sa.Column("programme_interest", sa.String(length=180), nullable=True))


def downgrade() -> None:
    op.drop_column("students", "programme_interest")
