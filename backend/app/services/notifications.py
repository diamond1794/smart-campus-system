from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    Department,
    Lecturer,
    Notification,
    Programme,
    Role,
    Student,
    User,
    UserRole,
)

ROLE_SCOPES = {
    "student", "lecturer", "department_admin", "student_support_officer", "system_admin",
}


def _active_users(db: Session):
    return select(User.id).where(User.account_status == "active")


def _department_match(department_id: int):
    return or_(
        Lecturer.department_id == department_id,
        Programme.department_id == department_id,
        Department.head_user_id == User.id,
    )


def audience_user_ids(db: Session, audience_scope: str, department_id: int | None) -> list[int]:
    if audience_scope in {"public", "authenticated"}:
        stmt = _active_users(db)
        if department_id is not None:
            stmt = (
                stmt.outerjoin(Lecturer, Lecturer.user_id == User.id)
                .outerjoin(Student, Student.user_id == User.id)
                .outerjoin(Programme, Programme.id == Student.programme_id)
                .outerjoin(Department, Department.id == department_id)
                .where(_department_match(department_id))
            )
        return list(db.scalars(stmt.distinct()))

    role_codes = {
        "department": {"student", "lecturer", "department_admin", "student_support_officer"},
        "students": {"student"},
        "lecturers": {"lecturer"},
    }.get(audience_scope, {audience_scope})
    stmt = (
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(User.account_status == "active", Role.role_code.in_(role_codes))
    )
    if department_id is not None:
        stmt = (
            stmt.outerjoin(Lecturer, Lecturer.user_id == User.id)
            .outerjoin(Student, Student.user_id == User.id)
            .outerjoin(Programme, Programme.id == Student.programme_id)
            .outerjoin(Department, Department.id == department_id)
            .where(_department_match(department_id))
        )
    return list(db.scalars(stmt.distinct()))


def create_notification(
    db: Session,
    user_id: int,
    notification_type: str,
    title: str,
    body: str,
    resource_type: str | None = None,
    resource_id: int | None = None,
) -> None:
    db.add(Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title[:180],
        body=body[:1000],
        resource_type=resource_type,
        resource_id=resource_id,
    ))


def notify_announcement(db: Session, announcement) -> int:
    notification_type = "academic_reminder" if announcement.announcement_type == "academic_reminder" else "announcement"
    recipients = audience_user_ids(db, announcement.audience_scope, announcement.department_id)
    for user_id in recipients:
        create_notification(
            db,
            user_id,
            notification_type,
            announcement.title,
            announcement.body,
            "announcement",
            announcement.id,
        )
    return len(recipients)
