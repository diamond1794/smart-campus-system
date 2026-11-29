from fastapi import HTTPException

from app.db.models import User


def department_scope(user: User) -> int | None:
    """Return a department-admin's assigned department; None means system-wide access."""
    roles = {role.role_code for role in user.roles}
    if "system_admin" in roles:
        return None
    if "department_admin" in roles and user.lecturer is not None:
        return user.lecturer.department_id
    raise HTTPException(403, "Academic management access is not allowed")


def check_department(user: User, department_id: int) -> None:
    scope = department_scope(user)
    if scope is not None and scope != department_id:
        raise HTTPException(404, "Academic record not found")
