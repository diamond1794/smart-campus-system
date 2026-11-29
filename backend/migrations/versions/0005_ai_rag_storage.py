"""Add document processing state and MySQL JSON embeddings."""
import sqlalchemy as sa
from alembic import op

revision = "0005_ai_rag_storage"
down_revision = "0004_document_categories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("documents")}
    if "processing_status" not in columns:
        op.add_column("documents", sa.Column("processing_status", sa.String(20), nullable=False, server_default="pending"))
    if "processing_error" not in columns:
        op.add_column("documents", sa.Column("processing_error", sa.Text(), nullable=True))
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("documents")}
    if "ix_documents_processing_status" not in indexes:
        op.create_index("ix_documents_processing_status", "documents", ["processing_status"])
    chunk_columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("document_chunks")}
    if "embedding_vector" not in chunk_columns:
        op.add_column("document_chunks", sa.Column("embedding_vector", sa.JSON(), nullable=True))


def downgrade() -> None:
    chunk_columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("document_chunks")}
    if "embedding_vector" in chunk_columns:
        op.drop_column("document_chunks", "embedding_vector")
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("documents")}
    if "ix_documents_processing_status" in indexes:
        op.drop_index("ix_documents_processing_status", table_name="documents")
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("documents")}
    if "processing_error" in columns:
        op.drop_column("documents", "processing_error")
    if "processing_status" in columns:
        op.drop_column("documents", "processing_status")
