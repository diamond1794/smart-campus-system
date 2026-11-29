from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.academic_access import check_department, department_scope
from app.api.deps import get_optional_user, record_audit, require_roles
from app.db.models import Department, Programme, User
from app.db.session import get_db
from app.schemas import ProgrammeCreate, ProgrammeOut, ProgrammeUpdate

router = APIRouter(prefix="/programmes", tags=["programmes"])


def active_department(db: Session, department_id: int) -> Department:
    department = db.get(Department, department_id)
    if department is None or not department.is_active:
        raise HTTPException(422, "Select an active department")
    return department


@router.get("", response_model=list[ProgrammeOut])
def list_programmes(
    department_id: int | None = None,
    include_inactive: bool = False,
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: User | None = Depends(get_optional_user),
):
    stmt = select(Programme)
    if not include_inactive:
        stmt = stmt.where(Programme.is_active.is_(True))
    if department_id is not None:
        stmt = stmt.where(Programme.department_id == department_id)
    if include_inactive:
        if actor is None:
            raise HTTPException(401, "Authentication required")
        scope = department_scope(actor)
        if scope is not None:
            if department_id not in (None, scope):
                raise HTTPException(403, "You cannot search outside your department")
            stmt = stmt.where(Programme.department_id == scope)
        elif department_id is not None:
            check_department(actor, department_id)
    return list(db.scalars(stmt.order_by(Programme.name).limit(limit)))


@router.post("", response_model=ProgrammeOut, status_code=201)
def create_programme(payload: ProgrammeCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("system_admin", "department_admin"))):
    active_department(db, payload.department_id)
    check_department(actor, payload.department_id)
    programme = Programme(**payload.model_dump())
    db.add(programme)
    try:
        db.flush()
        record_audit(db, actor.id, "programme.created", "programme", programme.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Programme code already exists") from None
    db.refresh(programme)
    return programme


@router.patch("/{programme_id}", response_model=ProgrammeOut)
def update_programme(programme_id: int, payload: ProgrammeUpdate, db: Session = Depends(get_db), actor: User = Depends(require_roles("system_admin", "department_admin"))):
    programme = db.get(Programme, programme_id)
    if programme is None:
        raise HTTPException(404, "Programme not found")
    check_department(actor, programme.department_id)
    changes = payload.model_dump(exclude_unset=True)
    target_department = changes.get("department_id", programme.department_id)
    active_department(db, target_department)
    check_department(actor, target_department)
    for key, value in changes.items():
        setattr(programme, key, value)
    record_audit(db, actor.id, "programme.updated", "programme", programme.id, {"fields": list(changes)})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Programme code already exists") from None
    db.refresh(programme)
    return programme
