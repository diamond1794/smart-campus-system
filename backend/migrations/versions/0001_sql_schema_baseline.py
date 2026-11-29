"""Baseline marker for the schema imported from database/smart_campus_db.sql.

The SQL file is the initial schema source of truth. Apply it through phpMyAdmin
before running Alembic, then run `alembic stamp head` once. Later revisions are
generated and reviewed against the live schema and ORM metadata.
"""

revision = "0001_sql_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
