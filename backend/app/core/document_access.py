from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.models import Course, Document, Programme, User


def user_departments(user: User, db: Session) -> set[int]:
    department_ids: set[int] = set()
    if user.lecturer is not None:
        department_ids.add(user.lecturer.department_id)
    if user.student is not None and user.student.programme_id is not None:
        programme = db.get(Programme, user.student.programme_id)
        if programme is not None:
            department_ids.add(programme.department_id)
    return department_ids


def can_manage(user: User, document: Document) -> bool:
    roles = {role.role_code for role in user.roles}
    if "system_admin" in roles:
        return True
    if "department_admin" in roles and user.lecturer is not None:
        return document.department_id == user.lecturer.department_id
    return document.uploaded_by_user_id == user.id


def can_read(user: User | None, document: Document, db: Session) -> bool:
    if document.document_status != "published":
        return bool(user and can_manage(user, document))
    if document.access_scope == "public":
        return True
    if user is None:
        return False
    roles = {role.role_code for role in user.roles}
    if "system_admin" in roles or document.access_scope == "authenticated":
        return True
    if document.access_scope == "restricted":
        return can_manage(user, document)
    departments = user_departments(user, db)
    if document.access_scope == "department":
        return document.department_id in departments
    if document.access_scope == "course" and document.course_id is not None:
        course = db.get(Course, document.course_id)
        if course is None:
            return False
        return course.department_id in departments or bool(
            user.student and user.student.programme_id == course.programme_id
        )
    return False


def readable_documents_clause(user: User, db: Session):
    roles = {role.role_code for role in user.roles}
    base = [Document.document_status == "published"]
    if "system_admin" in roles:
        return and_(*base)
    scopes = [Document.access_scope.in_(["public", "authenticated"])]
    departments = user_departments(user, db)
    course_filters = []
    if departments:
        scopes.append(and_(Document.access_scope == "department", Document.department_id.in_(departments)))
        course_filters.append(Course.department_id.in_(departments))
    if user.student is not None and user.student.programme_id is not None:
        course_filters.append(Course.programme_id == user.student.programme_id)
    if course_filters:
        course_ids = select(Course.id).where(or_(*course_filters))
        scopes.append(and_(Document.access_scope == "course", Document.course_id.in_(course_ids)))
    if "department_admin" in roles and user.lecturer is not None:
        scopes.append(and_(Document.access_scope == "restricted", Document.department_id == user.lecturer.department_id))
    scopes.append(and_(Document.access_scope == "restricted", Document.uploaded_by_user_id == user.id))
    return and_(*base, or_(*scopes))
