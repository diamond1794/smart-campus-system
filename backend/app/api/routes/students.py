from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, record_audit, require_roles
from app.db.models import Programme, Student, User
from app.db.session import get_db
from app.schemas import (
    StudentAdminUpdate,
    StudentListOut,
    StudentProfileOut,
    StudentProfileUpdate,
    StudentStatsOut,
)
from app.services.notifications import create_notification

router = APIRouter(prefix="/students", tags=["students"])


def assigned_department(user: User) -> int | None:
    """Department administrators use their linked staff profile as their scope."""
    return user.lecturer.department_id if user.lecturer is not None else None


def admin_scope(user: User) -> int | None:
    roles = {role.role_code for role in user.roles}
    if "system_admin" in roles:
        return None
    if "department_admin" in roles:
        department_id = assigned_department(user)
        if department_id is not None:
            return department_id
    raise HTTPException(403, "Student records access is not allowed for this account")


def check_student_scope(user: User, student: Student) -> None:
    roles = {role.role_code for role in user.roles}
    if "system_admin" in roles:
        return
    if "department_admin" not in roles:
        raise HTTPException(403, "Student record access is not allowed")
    department_id = assigned_department(user)
    student_department_id = student.programme.department_id if student.programme else None
    if department_id is None or student_department_id != department_id:
        raise HTTPException(404, "Student record not found")


def student_query(db: Session, user_id: int) -> Student | None:
    return db.scalar(
        select(Student)
        .options(
            joinedload(Student.user),
            joinedload(Student.programme).joinedload(Programme.department),
        )
        .where(Student.user_id == user_id)
    )


def profile_data(student: Student) -> dict:
    programme = student.programme
    department = programme.department if programme else None
    user = student.user
    return {
        "user_id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": user.phone,
        "phone_verified_at": user.phone_verified_at,
        "email_verified_at": user.email_verified_at,
        "account_status": user.account_status,
        "student_number": student.student_number,
        "programme_id": student.programme_id,
        "programme_interest": student.programme_interest,
        "programme_name": programme.name if programme else None,
        "programme_code": programme.programme_code if programme else None,
        "department_id": programme.department_id if programme else None,
        "department_name": department.name if department else None,
        "current_level": student.current_level,
        "enrollment_status": student.enrollment_status,
        "enrollment_year": student.enrollment_year,
    }


@router.get("/me", response_model=StudentProfileOut)
def my_student_profile(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    student = student_query(db, user.id)
    if student is None:
        raise HTTPException(404, "Student profile not found")
    return profile_data(student)


@router.patch("/me", response_model=StudentProfileOut)
def update_my_profile(
    payload: StudentProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("student")),
):
    changes = payload.model_dump(exclude_unset=True)
    for key in ("first_name", "last_name"):
        if key in changes and changes[key] is not None:
            changes[key] = changes[key].strip()
    if "phone" in changes and changes["phone"] is not None:
        changes["phone"] = changes["phone"].strip() or None
    for key, value in changes.items():
        setattr(user, key, value)
    record_audit(db, user.id, "student.profile_updated", "student", user.id, {"fields": list(changes)})
    db.commit()
    student = student_query(db, user.id)
    if student is None:
        raise HTTPException(404, "Student profile not found")
    return profile_data(student)


@router.get("", response_model=StudentListOut)
def list_students(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    department_id: int | None = Query(default=None, gt=0),
    programme_id: int | None = Query(default=None, gt=0),
    academic_level: int | None = Query(default=None, ge=1, le=8),
    account_status: str | None = Query(default=None, pattern="^(pending|active|suspended|disabled)$"),
    enrollment_status: str | None = Query(default=None, pattern="^(applicant|active|deferred|graduated|withdrawn)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    scope_department_id = admin_scope(actor)
    if scope_department_id is not None and department_id not in (None, scope_department_id):
        raise HTTPException(403, "You cannot search outside your department")
    department_filter = scope_department_id if scope_department_id is not None else department_id

    stmt = select(Student).join(User, User.id == Student.user_id)
    filters = []
    if department_filter is not None:
        filters.append(Student.programme.has(Programme.department_id == department_filter))
    if programme_id is not None:
        filters.append(Student.programme_id == programme_id)
    if academic_level is not None:
        filters.append(Student.current_level == academic_level)
    if account_status is not None:
        filters.append(User.account_status == account_status)
    if enrollment_status is not None:
        filters.append(Student.enrollment_status == enrollment_status)
    if q:
        terms = q.strip().split()
        for term in terms:
            pattern = f"%{term}%"
            filters.append(or_(
                Student.student_number.ilike(pattern),
                User.email.ilike(pattern),
                User.first_name.ilike(pattern),
                User.last_name.ilike(pattern),
            ))
    if filters:
        stmt = stmt.where(and_(*filters))

    total_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = db.scalar(total_stmt) or 0
    rows = db.scalars(
        stmt.options(
            joinedload(Student.user),
            joinedload(Student.programme).joinedload(Programme.department),
        )
        .order_by(User.last_name, User.first_name, Student.student_number)
        .limit(limit)
        .offset(offset)
    ).unique().all()
    return StudentListOut(
        items=[profile_data(student) for student in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/stats", response_model=StudentStatsOut)
def student_statistics(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    scope_department_id = admin_scope(actor)
    base = select(Student).join(User, User.id == Student.user_id)
    if scope_department_id is not None:
        base = base.where(Student.programme.has(Programme.department_id == scope_department_id))
    scoped_ids = base.with_only_columns(Student.user_id).subquery()
    total = db.scalar(select(func.count()).select_from(scoped_ids)) or 0

    def count_status(value: str) -> int:
        return db.scalar(
            select(func.count()).select_from(User)
            .join(Student, Student.user_id == User.id)
            .where(User.account_status == value)
            .where(Student.user_id.in_(select(scoped_ids.c.user_id)))
        ) or 0

    grouped = db.execute(
        select(Programme.id, Programme.name, func.count(Student.user_id))
        .select_from(Student)
        .outerjoin(Programme, Programme.id == Student.programme_id)
        .where(Student.user_id.in_(select(scoped_ids.c.user_id)))
        .group_by(Programme.id, Programme.name)
        .order_by(Programme.name)
    ).all()
    return StudentStatsOut(
        total=total,
        active=count_status("active"),
        pending=count_status("pending"),
        suspended=count_status("suspended"),
        by_programme=[
            {"programme_id": row[0], "programme_name": row[1] or "Unassigned", "student_count": row[2]}
            for row in grouped
        ],
    )


@router.get("/{user_id}", response_model=StudentProfileOut)
def get_student(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = student_query(db, user_id)
    if student is None:
        raise HTTPException(404, "Student profile not found")
    if user.id != user_id:
        check_student_scope(user, student)
    elif "student" not in {role.role_code for role in user.roles}:
        raise HTTPException(403, "Student profile access is not allowed")
    return profile_data(student)


@router.patch("/{user_id}", response_model=StudentProfileOut)
def update_student(
    user_id: int,
    payload: StudentAdminUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    scope_department_id = admin_scope(actor)
    student = student_query(db, user_id)
    if student is None:
        raise HTTPException(404, "Student record not found")
    if scope_department_id is not None:
        student_department_id = student.programme.department_id if student.programme else None
        if student_department_id != scope_department_id:
            raise HTTPException(404, "Student record not found")

    changes = payload.model_dump(exclude_unset=True)
    if "programme_id" in changes and changes["programme_id"] is not None:
        programme = db.scalar(select(Programme).where(
            Programme.id == changes["programme_id"], Programme.is_active.is_(True),
        ))
        if programme is None:
            raise HTTPException(422, "Select an active programme")
        if scope_department_id is not None and programme.department_id != scope_department_id:
            raise HTTPException(403, "You cannot transfer a student outside your department")
    if "student_number" in changes:
        changes["student_number"] = changes["student_number"].strip()

    old_account_status = student.user.account_status
    student_fields = {"student_number", "programme_id", "current_level", "enrollment_status"}
    for key, value in changes.items():
        if key in student_fields:
            setattr(student, key, value)
        elif key == "account_status":
            student.user.account_status = value
    if old_account_status != student.user.account_status:
        student.user.token_version += 1
        create_notification(
            db,
            student.user.id,
            "account_status",
            "Account status updated",
            f"Your campus account status is now {student.user.account_status.replace('_', ' ')}.",
            "account",
            student.user.id,
        )
    record_audit(db, actor.id, "student.record_updated", "student", user_id, {"fields": list(changes)})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Student ID is already assigned to another record") from None
    updated = student_query(db, user_id)
    return profile_data(updated)
