from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.academic_access import check_department, department_scope
from app.api.deps import get_optional_user, record_audit, require_roles
from app.db.models import Course, Department, Programme, User
from app.db.session import get_db
from app.schemas import CourseCreate, CourseOut, CourseUpdate

router = APIRouter(prefix="/courses", tags=["courses"])


def validate_course_department(db: Session, department_id: int, programme_id: int | None) -> None:
    department = db.get(Department, department_id)
    if department is None or not department.is_active:
        raise HTTPException(422, "Select an active department")
    if programme_id is not None:
        programme = db.get(Programme, programme_id)
        if programme is None or not programme.is_active:
            raise HTTPException(422, "Select an active programme")
        if programme.department_id != department_id:
            raise HTTPException(422, "Course and programme must belong to the same department")


@router.get("", response_model=list[CourseOut])
def list_courses(
    department_id: int | None = None,
    programme_id: int | None = None,
    include_inactive: bool = False,
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: User | None = Depends(get_optional_user),
):
    stmt = select(Course)
    if not include_inactive:
        stmt = stmt.where(Course.is_active.is_(True))
    if department_id is not None:
        stmt = stmt.where(Course.department_id == department_id)
    if programme_id is not None:
        stmt = stmt.where(Course.programme_id == programme_id)
    if include_inactive:
        if actor is None:
            raise HTTPException(401, "Authentication required")
        scope = department_scope(actor)
        if scope is not None:
            if department_id not in (None, scope):
                raise HTTPException(403, "You cannot search outside your department")
            stmt = stmt.where(Course.department_id == scope)
        elif department_id is not None:
            check_department(actor, department_id)
    return list(db.scalars(stmt.order_by(Course.course_code).limit(limit)))


@router.get("/{course_id}", response_model=CourseOut)
def get_course(course_id: int, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None or not course.is_active:
        raise HTTPException(404, "Course not found")
    return course


@router.post("", response_model=CourseOut, status_code=201)
def create_course(payload: CourseCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("system_admin", "department_admin"))):
    validate_course_department(db, payload.department_id, payload.programme_id)
    check_department(actor, payload.department_id)
    course = Course(**payload.model_dump())
    db.add(course)
    try:
        db.flush()
        record_audit(db, actor.id, "course.created", "course", course.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Course code already exists") from None
    db.refresh(course)
    return course


@router.patch("/{course_id}", response_model=CourseOut)
def update_course(course_id: int, payload: CourseUpdate, db: Session = Depends(get_db), actor: User = Depends(require_roles("system_admin", "department_admin"))):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found")
    check_department(actor, course.department_id)
    changes = payload.model_dump(exclude_unset=True)
    department_id = changes.get("department_id", course.department_id)
    programme_id = changes.get("programme_id", course.programme_id)
    validate_course_department(db, department_id, programme_id)
    check_department(actor, department_id)
    for key, value in changes.items():
        setattr(course, key, value)
    record_audit(db, actor.id, "course.updated", "course", course.id, {"fields": list(changes)})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Course code already exists") from None
    db.refresh(course)
    return course
