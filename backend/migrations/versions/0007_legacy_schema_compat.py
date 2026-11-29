"""Add current application columns to the earlier Smart Campus schema.

Legacy columns are retained. Existing legacy role rows are preserved under
legacy role codes, and the five current role codes are inserted separately.
"""
import re

import sqlalchemy as sa
from alembic import op
from sqlalchemy import text

from app.db.base import Base
from app.db import models as _models  # noqa: F401 - register metadata

revision = "0007_legacy_schema_compat"
down_revision = "0006_communication_targets"
branch_labels = None
depends_on = None

CURRENT_ROLES = (
    ("student", "Student", "Student-facing campus information and assistance."),
    ("lecturer", "Lecturer", "Teaching staff with assigned academic content access."),
    ("department_admin", "Department Administrator", "Department-scoped content and service administration."),
    ("student_support_officer", "Student Support Officer", "Assigned student support case handling."),
    ("system_admin", "System Administrator", "Platform account, role and configuration administration."),
)


def _columns(bind, table_name: str) -> dict[str, dict]:
    return {column["name"]: column for column in sa.inspect(bind).get_columns(table_name)}


def _has_fk(bind, table_name: str, local: tuple[str, ...], remote_table: str, remote: tuple[str, ...]) -> bool:
    return any(
        tuple(fk["constrained_columns"]) == local
        and fk["referred_table"] == remote_table
        and tuple(fk["referred_columns"]) == remote
        for fk in sa.inspect(bind).get_foreign_keys(table_name)
    )


def _add_missing_columns(bind) -> None:
    existing_tables = set(sa.inspect(bind).get_table_names())
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        existing_columns = _columns(bind, table.name)
        for column in table.columns:
            if column.name in existing_columns:
                continue
            # New app columns stay nullable during adoption so pre-existing rows
            # remain intact. ORM/API validation supplies values for new records.
            op.add_column(
                table.name,
                sa.Column(
                    column.name,
                    column.type,
                    nullable=True,
                    server_default=column.server_default,
                ),
            )


def _relax_unused_legacy_columns(bind) -> None:
    """Retain old fields while allowing current ORM inserts to omit them."""
    for table in Base.metadata.sorted_tables:
        if table.name not in set(sa.inspect(bind).get_table_names()):
            continue
        current_names = set(table.columns.keys())
        for column in _columns(bind, table.name).values():
            if column["name"] in current_names or column.get("nullable", True):
                continue
            if column.get("default") is not None or column.get("autoincrement") is True:
                continue
            if column["name"] in {key.name for key in table.primary_key.columns}:
                continue
            op.alter_column(
                table.name,
                column["name"],
                existing_type=column["type"],
                existing_nullable=False,
                nullable=True,
            )


def _backfill_legacy_values(bind) -> None:
    tables = set(sa.inspect(bind).get_table_names())
    cols = {table: set(_columns(bind, table)) for table in tables}
    if "roles" in tables and {"role_name", "role_code", "display_name"}.issubset(cols["roles"]):
        rows = bind.execute(text("SELECT id, role_name, role_code FROM roles")).all()
        for role_id, role_name, role_code in rows:
            if role_code:
                if not bind.execute(text("SELECT display_name FROM roles WHERE id=:id"), {"id": role_id}).scalar():
                    bind.execute(text("UPDATE roles SET display_name=:name WHERE id=:id"), {"name": role_name, "id": role_id})
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", str(role_name).lower()).strip("_") or f"role_{role_id}"
            bind.execute(
                text("UPDATE roles SET role_code=:code, display_name=:name WHERE id=:id"),
                {"code": f"legacy_{slug}"[:48], "name": str(role_name)[:100], "id": role_id},
            )

    mappings = (
        ("users", "first_name", "full_name", "SUBSTRING_INDEX(TRIM(full_name), ' ', 1)"),
        ("users", "last_name", "full_name", "TRIM(SUBSTRING(TRIM(full_name), LENGTH(SUBSTRING_INDEX(TRIM(full_name), ' ', 1)) + 1))"),
        ("departments", "name", "department_name", "department_name"),
        ("programmes", "name", "programme_name", "programme_name"),
        ("students", "student_number", "student_id", "student_id"),
        ("lecturers", "staff_number", "staff_id", "staff_id"),
        ("courses", "title", "course_name", "course_name"),
        ("courses", "credit_units", "credit_hours", "credit_hours"),
        ("document_chunks", "chunk_index", "chunk_number", "chunk_number"),
        ("messages", "sender_type", "sender", "CASE WHEN LOWER(sender) IN ('assistant','ai','bot') THEN 'assistant' ELSE 'user' END"),
        ("notifications", "body", "message", "message"),
        ("announcements", "body", "content", "content"),
        ("announcements", "author_user_id", "created_by", "created_by"),
        ("audit_logs", "action_code", "action", "LEFT(action, 100)"),
        ("audit_logs", "actor_user_id", "user_id", "user_id"),
    )
    for table, destination, source, expression in mappings:
        if table in tables and {destination, source}.issubset(cols[table]):
            bind.execute(text(
                f"UPDATE `{table}` SET `{destination}`={expression} "
                f"WHERE `{destination}` IS NULL AND `{source}` IS NOT NULL"
            ))

    if "departments" in tables and {"department_code", "id"}.issubset(cols["departments"]):
        bind.execute(text("UPDATE departments SET department_code=CONCAT('LEGACY-', id) WHERE department_code IS NULL"))
    if "programmes" in tables and {"programme_code", "id"}.issubset(cols["programmes"]):
        bind.execute(text("UPDATE programmes SET programme_code=CONCAT('LEGACY-PROG-', id) WHERE programme_code IS NULL"))
    if "courses" in tables and {"department_id", "programme_id"}.issubset(cols["courses"]):
        bind.execute(text(
            "UPDATE courses c JOIN programmes p ON p.id=c.programme_id "
            "SET c.department_id=p.department_id WHERE c.department_id IS NULL"
        ))
    if "appointments" in tables and {"staff_user_id", "lecturer_user_id"}.issubset(cols["appointments"]):
        bind.execute(text("UPDATE appointments SET staff_user_id=lecturer_user_id WHERE staff_user_id IS NULL"))
    if "appointments" in tables and {"subject", "purpose"}.issubset(cols["appointments"]):
        bind.execute(text("UPDATE appointments SET subject=purpose WHERE subject IS NULL AND purpose IS NOT NULL"))
    if "appointments" in tables and {"scheduled_start", "appointment_date"}.issubset(cols["appointments"]):
        bind.execute(text("UPDATE appointments SET scheduled_start=appointment_date WHERE scheduled_start IS NULL"))
    if "appointments" in tables and {"scheduled_end", "appointment_date"}.issubset(cols["appointments"]):
        bind.execute(text("UPDATE appointments SET scheduled_end=appointment_date WHERE scheduled_end IS NULL"))
    if "documents" in tables and {"original_filename", "file_path"}.issubset(cols["documents"]):
        bind.execute(text(
            "UPDATE documents SET original_filename=SUBSTRING_INDEX(REPLACE(file_path, '\\\\', '/'), '/', -1) "
            "WHERE original_filename IS NULL AND file_path IS NOT NULL"
        ))
    if "notifications" in tables and {"read_at", "is_read", "created_at"}.issubset(cols["notifications"]):
        bind.execute(text("UPDATE notifications SET read_at=created_at WHERE read_at IS NULL AND is_read=1"))


def _create_indexes(bind) -> None:
    for table in Base.metadata.sorted_tables:
        if table.name not in set(sa.inspect(bind).get_table_names()):
            continue
        inspector = sa.inspect(bind)
        indexes = {index["name"]: tuple(index["column_names"]) for index in inspector.get_indexes(table.name)}
        unique_columns = {
            tuple(constraint["column_names"])
            for constraint in inspector.get_unique_constraints(table.name)
        }
        for index in table.indexes:
            columns = tuple(column.name for column in index.columns)
            if index.name not in indexes and (not index.unique or columns not in unique_columns):
                op.create_index(index.name, table.name, list(columns), unique=index.unique)
                indexes[index.name] = columns
                if index.unique:
                    unique_columns.add(columns)
        for constraint in table.constraints:
            if not isinstance(constraint, sa.UniqueConstraint):
                continue
            columns = tuple(column.name for column in constraint.columns)
            if columns in unique_columns:
                continue
            name = constraint.name or f"uq_compat_{table.name}_{'_'.join(columns)}"
            op.create_unique_constraint(name, table.name, list(columns))
            unique_columns.add(columns)


def _create_foreign_keys(bind) -> None:
    for table in Base.metadata.sorted_tables:
        if table.name not in set(sa.inspect(bind).get_table_names()):
            continue
        inspector = sa.inspect(bind)
        for constraint in table.foreign_key_constraints:
            elements = list(constraint.elements)
            local = tuple(element.parent.name for element in elements)
            remote_table = elements[0].column.table.name
            remote = tuple(element.column.name for element in elements)
            if _has_fk(bind, table.name, local, remote_table, remote):
                continue
            name = constraint.name or f"fk_compat_{table.name}_{'_'.join(local)}"
            if name in {fk.get("name") for fk in inspector.get_foreign_keys(table.name)}:
                name = f"fk_compat_{table.name}_{'_'.join(local)}"
            op.create_foreign_key(
                name,
                table.name,
                remote_table,
                list(local),
                list(remote),
                ondelete=elements[0].ondelete,
                onupdate=elements[0].onupdate,
            )


def _seed_roles(bind) -> None:
    columns = set(_columns(bind, "roles"))
    required = {"role_code", "display_name", "description", "is_system_role"}
    if not required.issubset(columns):
        return
    for code, display_name, description in CURRENT_ROLES:
        exists = bind.execute(text("SELECT id FROM roles WHERE role_code=:code LIMIT 1"), {"code": code}).first()
        if exists is None:
            bind.execute(
                text(
                    "INSERT INTO roles (role_code, display_name, description, is_system_role) "
                    "VALUES (:code, :display_name, :description, 1)"
                ),
                {"code": code, "display_name": display_name, "description": description},
            )


def upgrade() -> None:
    bind = op.get_bind()
    _add_missing_columns(bind)
    _relax_unused_legacy_columns(bind)
    _backfill_legacy_values(bind)

    # This table was absent from the earlier schema; create it from current ORM metadata.
    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)

    _create_indexes(bind)
    _create_foreign_keys(bind)
    _seed_roles(bind)


def downgrade() -> None:
    raise RuntimeError(
        "The legacy compatibility migration preserves legacy columns and cannot be safely downgraded automatically."
    )
