"""Allow role-targeted announcements and reminder notifications."""
import sqlalchemy as sa
from alembic import op

revision = "0006_communication_targets"
down_revision = "0005_ai_rag_storage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("announcements")}
    if "announcement_type" not in columns:
        op.add_column(
            "announcements",
            sa.Column("announcement_type", sa.String(32), nullable=False, server_default="general"),
        )
    op.alter_column(
        "announcements",
        "audience_scope",
        existing_type=sa.Enum("public", "authenticated", "department", "students", "lecturers"),
        type_=sa.String(40),
        existing_nullable=False,
        existing_server_default="authenticated",
    )
    op.alter_column(
        "appointments",
        "appointment_status",
        existing_type=sa.Enum("requested", "confirmed", "completed", "cancelled", "no_show"),
        type_=sa.Enum("requested", "confirmed", "rejected", "completed", "cancelled", "no_show"),
        existing_nullable=False,
        existing_server_default="requested",
    )


def downgrade() -> None:
    op.alter_column(
        "announcements",
        "audience_scope",
        existing_type=sa.String(40),
        type_=sa.Enum("public", "authenticated", "department", "students", "lecturers"),
        existing_nullable=False,
        existing_server_default="authenticated",
    )
    op.alter_column(
        "appointments",
        "appointment_status",
        existing_type=sa.Enum("requested", "confirmed", "rejected", "completed", "cancelled", "no_show"),
        type_=sa.Enum("requested", "confirmed", "completed", "cancelled", "no_show"),
        existing_nullable=False,
        existing_server_default="requested",
    )
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("announcements")}
    if "announcement_type" in columns:
        op.drop_column("announcements", "announcement_type")
