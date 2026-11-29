from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.academic_access import check_department, department_scope
from app.api.deps import get_optional_user, record_audit, require_roles
from app.db.models import Department, Lecturer, Role, User, UserRole
from app.db.session import get_db
from app.schemas import DepartmentCreate, DepartmentOut, DepartmentUpdate

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("", response_model=list[DepartmentOut])
def list_departments(
    include_inactive: bool = False,
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: User | None = Depends(get_optional_user),
):
    stmt = select(Department)
    if not include_inactive:
        stmt = stmt.where(Department.is_active.is_(True))
    if include_inactive:
        if actor is None:
            raise HTTPException(401, "Authentication required")
        scope = department_scope(actor)
        if scope is not None:
            stmt = stmt.where(Department.id == scope)
    return list(db.scalars(stmt.order_by(Department.name).limit(limit)))


@router.get("/{department_id}", response_model=DepartmentOut)
def get_department(department_id: int, db: Session = Depends(get_db)):
    department = db.get(Department, department_id)
    if department is None or not department.is_active:
        raise HTTPException(404, "Department not found")
    return department


@router.post("", response_model=DepartmentOut, status_code=201)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("system_admin")),
):
    department = Department(**payload.model_dump())
    db.add(department)
    try:
        db.flush()
        record_audit(db, actor.id, "department.created", "department", department.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Department code already exists") from None
    db.refresh(department)
    return department


@router.patch("/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("system_admin", "department_admin")),
):
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(404, "Department not found")
    check_department(actor, department.id)
    changes = payload.model_dump(exclude_unset=True)
    if "head_user_id" in changes:
        if "system_admin" not in {role.role_code for role in actor.roles}:
            raise HTTPException(403, "Only a system administrator can assign a department head")
        new_head_id = changes["head_user_id"]
        if new_head_id is not None:
            lecturer = db.get(Lecturer, new_head_id)
            if lecturer is None or lecturer.department_id != department.id:
                raise HTTPException(422, "Department head must be a lecturer assigned to this department")
        old_head_id = department.head_user_id
        department.head_user_id = new_head_id
        if new_head_id is not None:
            role = db.scalar(select(Role).where(Role.role_code == "department_admin"))
            if role is not None and db.get(UserRole, (new_head_id, role.id)) is None:
                db.add(UserRole(user_id=new_head_id, role_id=role.id, granted_by_user_id=actor.id))
                new_head = db.get(User, new_head_id)
                new_head.token_version += 1
        if old_head_id is not None and old_head_id != new_head_id:
            still_head = db.scalar(select(Department.id).where(Department.head_user_id == old_head_id, Department.id != department.id))
            if still_head is None:
                role = db.scalar(select(Role).where(Role.role_code == "department_admin"))
                assignment = db.get(UserRole, (old_head_id, role.id)) if role else None
                if assignment is not None:
                    db.delete(assignment)
                    former_head = db.get(User, old_head_id)
                    former_head.token_version += 1
        changes.pop("head_user_id")
    for key, value in changes.items():
        setattr(department, key, value)
    record_audit(db, actor.id, "department.updated", "department", department.id, {"fields": list(payload.model_fields_set)})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Department code or head assignment is already in use") from None
    db.refresh(department)
    return department
