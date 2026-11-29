"""Add document categorization.

Revision ID: 0004_document_categories
Revises: 0003_department_heads
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_document_categories"
down_revision = "0003_department_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("documents")}
    if "category" not in columns:
        op.add_column("documents", sa.Column("category", sa.String(length=80), nullable=False, server_default="general"))
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("documents")}
    if "ix_documents_category" not in indexes:
        op.create_index("ix_documents_category", "documents", ["category"])


def downgrade() -> None:
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("documents")}
    if "ix_documents_category" in indexes:
        op.drop_index("ix_documents_category", table_name="documents")
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("documents")}
    if "category" in columns:
        op.drop_column("documents", "category")
