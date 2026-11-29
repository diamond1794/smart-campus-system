"""Add department head assignment.

Revision ID: 0003_department_heads
Revises: 0002_auth_otp_sessions
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT

revision = "0003_department_heads"
down_revision = "0002_auth_otp_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("departments")}
    if "head_user_id" not in columns:
        op.add_column("departments", sa.Column("head_user_id", BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"), nullable=True))
    inspector = sa.inspect(op.get_bind())
    unique_constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("departments")}
    if "uq_departments_head_user" not in unique_constraints:
        op.create_unique_constraint("uq_departments_head_user", "departments", ["head_user_id"])
    inspector = sa.inspect(op.get_bind())
    foreign_keys = {foreign_key["name"] for foreign_key in inspector.get_foreign_keys("departments")}
    if "fk_departments_head_user" not in foreign_keys:
        op.create_foreign_key("fk_departments_head_user", "departments", "users", ["head_user_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    foreign_keys = {foreign_key["name"] for foreign_key in inspector.get_foreign_keys("departments")}
    if "fk_departments_head_user" in foreign_keys:
        op.drop_constraint("fk_departments_head_user", "departments", type_="foreignkey")
    inspector = sa.inspect(op.get_bind())
    unique_constraints = {constraint["name"] for constraint in inspector.get_unique_constraints("departments")}
    if "uq_departments_head_user" in unique_constraints:
        op.drop_constraint("uq_departments_head_user", "departments", type_="unique")
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("departments")}
    if "head_user_id" in columns:
        op.drop_column("departments", "head_user_id")
