from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.academic_access import check_department, department_scope
from app.api.deps import get_current_user, record_audit, require_roles
from app.db.models import Department, Lecturer, Role, User, UserRole
from app.db.session import get_db
from app.schemas import (
    LecturerCreate,
    LecturerDirectoryOut,
    LecturerOut,
    LecturerSelfUpdate,
    LecturerUpdate,
)

router = APIRouter(prefix="/lecturers", tags=["lecturers"])


def profile_query(db: Session, user_id: int) -> Lecturer | None:
    return db.scalar(select(Lecturer).options(joinedload(Lecturer.user).selectinload(User.roles)).where(Lecturer.user_id == user_id))


def lecturer_in_scope(actor: User, profile: Lecturer) -> None:
    check_department(actor, profile.department_id)


@router.get("/me", response_model=LecturerOut)
def my_lecturer_profile(user: User = Depends(require_roles("lecturer")), db: Session = Depends(get_db)):
    profile = profile_query(db, user.id)
    if profile is None:
        raise HTTPException(404, "Lecturer profile not found")
    return profile


@router.patch("/me", response_model=LecturerOut)
def update_my_lecturer_profile(payload: LecturerSelfUpdate, user: User = Depends(require_roles("lecturer")), db: Session = Depends(get_db)):
    profile = profile_query(db, user.id)
    if profile is None:
        raise HTTPException(404, "Lecturer profile not found")
    profile.job_title = payload.job_title
    record_audit(db, user.id, "lecturer.self_profile_updated", "lecturer", user.id, {"fields": list(payload.model_fields_set)})
    db.commit()
    return profile_query(db, user.id)


@router.get("/directory", response_model=list[LecturerDirectoryOut])
def lecturer_directory(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    department_id: int | None = Query(default=None, gt=0),
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("student", "lecturer", "department_admin", "system_admin")),
):
    stmt = select(Lecturer, User, Department.name).join(User, User.id == Lecturer.user_id).join(
        Department, Department.id == Lecturer.department_id,
    ).where(
        Lecturer.employment_status == "active", User.account_status == "active",
    )
    if department_id is not None:
        stmt = stmt.where(Lecturer.department_id == department_id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Lecturer.staff_number.ilike(pattern), User.first_name.ilike(pattern), User.last_name.ilike(pattern)))
    return [
        {"user_id": profile.user_id, "first_name": account.first_name, "last_name": account.last_name,
         "staff_number": profile.staff_number, "department_id": profile.department_id,
         "department_name": department_name, "job_title": profile.job_title}
        for profile, account, department_name in db.execute(stmt.order_by(User.last_name, User.first_name).limit(limit))
    ]


@router.get("", response_model=list[LecturerOut])
def list_lecturers(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    department_id: int | None = Query(default=None, gt=0),
    employment_status: str | None = Query(default=None, pattern="^(active|on_leave|inactive)$"),
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    scope = department_scope(actor)
    if scope is not None and department_id not in (None, scope):
        raise HTTPException(403, "You cannot search outside your department")
    target_department = scope if scope is not None else department_id
    stmt = select(Lecturer).join(User, User.id == Lecturer.user_id).options(joinedload(Lecturer.user).selectinload(User.roles))
    if target_department is not None:
        stmt = stmt.where(Lecturer.department_id == target_department)
    if employment_status is not None:
        stmt = stmt.where(Lecturer.employment_status == employment_status)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Lecturer.staff_number.ilike(pattern), User.email.ilike(pattern), User.first_name.ilike(pattern), User.last_name.ilike(pattern)))
    return list(db.scalars(stmt.order_by(User.last_name, User.first_name).limit(limit)).unique())


@router.post("", response_model=LecturerOut, status_code=201)
def create_lecturer(payload: LecturerCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("system_admin"))):
    check_department(actor, payload.department_id)
    department = db.get(Department, payload.department_id)
    user = db.get(User, payload.user_id)
    if department is None or not department.is_active:
        raise HTTPException(422, "Select an active department")
    if user is None:
        raise HTTPException(404, "User account not found")
    if user.lecturer is not None:
        raise HTTPException(409, "This account already has a lecturer profile")
    if user.account_status != "active":
        raise HTTPException(422, "Lecturer account must be active")
    profile = Lecturer(user_id=user.id, staff_number=payload.staff_number, department_id=payload.department_id, job_title=payload.job_title)
    db.add(profile)
    lecturer_role = db.scalar(select(Role).where(Role.role_code == "lecturer"))
    if lecturer_role is not None and db.get(UserRole, (user.id, lecturer_role.id)) is None:
        db.add(UserRole(user_id=user.id, role_id=lecturer_role.id, granted_by_user_id=actor.id))
        user.token_version += 1
    record_audit(db, actor.id, "lecturer.created", "lecturer", user.id, {"department_id": payload.department_id})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Staff number is already assigned") from None
    db.expire(user, ["roles"])
    return profile_query(db, user.id)


@router.get("/{user_id}", response_model=LecturerOut)
def get_lecturer(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = profile_query(db, user_id)
    if profile is None:
        raise HTTPException(404, "Lecturer profile not found")
    if user.id == user_id:
        if "lecturer" not in {role.role_code for role in user.roles}:
            raise HTTPException(403, "Lecturer profile access is not allowed")
    else:
        lecturer_in_scope(user, profile)
    return profile


@router.patch("/{user_id}", response_model=LecturerOut)
def update_lecturer(user_id: int, payload: LecturerUpdate, db: Session = Depends(get_db), actor: User = Depends(require_roles("system_admin", "department_admin"))):
    profile = db.get(Lecturer, user_id)
    if profile is None:
        raise HTTPException(404, "Lecturer profile not found")
    check_department(actor, profile.department_id)
    changes = payload.model_dump(exclude_unset=True)
    department_id = changes.get("department_id", profile.department_id)
    department = db.get(Department, department_id)
    if department is None or not department.is_active:
        raise HTTPException(422, "Select an active department")
    check_department(actor, department_id)
    if department_id != profile.department_id:
        existing_head = db.scalar(select(Department.id).where(Department.head_user_id == user_id))
        if existing_head is not None:
            raise HTTPException(409, "Reassign the department head before moving this lecturer")
    for key, value in changes.items():
        setattr(profile, key, value)
    record_audit(db, actor.id, "lecturer.updated", "lecturer", user_id, {"fields": list(changes)})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Staff number is already assigned") from None
    return profile_query(db, user_id)
