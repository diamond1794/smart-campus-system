from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import record_audit, require_roles
from app.db.models import AuditLog, Lecturer, Role, User, UserRole
from app.db.session import get_db
from app.schemas import AuditLogOut, RoleOut, UserAccountStatusUpdate, UserOut
from app.services.notifications import create_notification

router = APIRouter(prefix="/administrators", tags=["administrators"])
ADMIN_ROLE = "system_admin"
MANAGED_ROLE_CODES = {
    "student", "lecturer", "department_admin", "student_support_officer", "system_admin",
}
ACCOUNT_STATUSES = "^(active|pending|suspended|disabled)$"


def _date_bounds(start_date: date | None, end_date: date | None) -> tuple[datetime | None, datetime | None]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "Start date must be on or before end date")
    if start_date and end_date and (end_date - start_date).days > 366:
        raise HTTPException(422, "Date range cannot exceed 367 days")
    lower = datetime.combine(start_date, time.min) if start_date else None
    upper = datetime.combine(end_date + timedelta(days=1), time.min) if end_date else None
    return lower, upper


def _active_admin_exists(db: Session, excluding_user_id: int) -> bool:
    return bool(db.scalar(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            User.id != excluding_user_id,
            User.account_status == "active",
            Role.role_code == ADMIN_ROLE,
        )
        .limit(1)
    ))


@router.get("/users", response_model=list[UserOut])
def list_users(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    account_status: str | None = Query(default=None, pattern=ACCOUNT_STATUSES),
    role_code: str | None = Query(default=None, pattern="^(student|lecturer|department_admin|student_support_officer|system_admin)$"),
    verified: bool | None = None,
    limit: int = Query(100, ge=1, le=250),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(ADMIN_ROLE)),
):
    stmt = select(User).options(selectinload(User.roles)).order_by(User.created_at.desc(), User.id.desc())
    if account_status:
        stmt = stmt.where(User.account_status == account_status)
    if role_code:
        stmt = stmt.where(User.roles.any(Role.role_code == role_code))
    if verified is True:
        stmt = stmt.where(or_(User.phone_verified_at.is_not(None), User.email_verified_at.is_not(None)))
    elif verified is False:
        stmt = stmt.where(User.phone_verified_at.is_(None), User.email_verified_at.is_(None))
    if q:
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        stmt = stmt.where(or_(
            User.email.ilike(pattern, escape="\\"),
            User.first_name.ilike(pattern, escape="\\"),
            User.last_name.ilike(pattern, escape="\\"),
        ))
    return list(db.scalars(stmt.limit(limit).offset(offset)))


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db), _: User = Depends(require_roles(ADMIN_ROLE))):
    return list(db.scalars(
        select(Role).where(Role.role_code.in_(MANAGED_ROLE_CODES)).order_by(Role.display_name)
    ))


@router.patch("/users/{user_id}/status", response_model=UserOut)
def update_user_status(
    user_id: int,
    payload: UserAccountStatusUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ADMIN_ROLE)),
):
    target = db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
    if target is None:
        raise HTTPException(404, "User not found")
    if target.account_status == payload.account_status:
        return target

    target_role_codes = {role.role_code for role in target.roles}
    if payload.account_status != "active" and ADMIN_ROLE in target_role_codes:
        if target.id == actor.id or not _active_admin_exists(db, target.id):
            raise HTTPException(409, "Keep at least one other active system administrator.")

    previous = target.account_status
    target.account_status = payload.account_status
    target.token_version += 1
    lecturer_profile = db.get(Lecturer, target.id)
    if lecturer_profile is not None:
        lecturer_profile.employment_status = "active" if payload.account_status == "active" else "inactive"
    record_audit(db, actor.id, "account.status_updated", "user", target.id, {
        "from": previous,
        "to": payload.account_status,
    })
    db.commit()
    db.refresh(target)
    return target


@router.post("/users/{user_id}/roles/{role_code}", status_code=204)
def grant_role(
    user_id: int,
    role_code: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ADMIN_ROLE)),
):
    if role_code not in MANAGED_ROLE_CODES:
        raise HTTPException(404, "Role not found")
    target = db.get(User, user_id)
    role = db.scalar(select(Role).where(Role.role_code == role_code))
    if target is None or role is None:
        raise HTTPException(404, "User or role not found")
    if db.get(UserRole, (user_id, role.id)) is None:
        db.add(UserRole(user_id=user_id, role_id=role.id, granted_by_user_id=actor.id))
        create_notification(db, user_id, "account_role", "Campus access updated", f"Your account was assigned the {role.display_name} role.", "account", user_id)
    record_audit(db, actor.id, "role.grant", "user", user_id, {"role_code": role_code})
    db.commit()


@router.delete("/users/{user_id}/roles/{role_code}", status_code=204)
def revoke_role(
    user_id: int,
    role_code: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ADMIN_ROLE)),
):
    if role_code not in MANAGED_ROLE_CODES:
        raise HTTPException(404, "Role not found")
    role = db.scalar(select(Role).where(Role.role_code == role_code))
    target = db.get(User, user_id)
    if role is None or target is None:
        raise HTTPException(404, "User or role not found")
    assignment = db.get(UserRole, (user_id, role.id))
    if assignment is None:
        return None
    if role_code == ADMIN_ROLE and not _active_admin_exists(db, user_id):
        raise HTTPException(409, "Keep at least one other active system administrator.")

    db.delete(assignment)
    create_notification(db, user_id, "account_role", "Campus access updated", f"The {role.display_name} role was removed from your account.", "account", user_id)
    record_audit(db, actor.id, "role.revoke", "user", user_id, {"role_code": role_code})
    db.commit()


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    start_date: date | None = None,
    end_date: date | None = None,
    actor_user_id: int | None = Query(default=None, gt=0),
    action_code: str | None = Query(default=None, min_length=2, max_length=100),
    entity_type: str | None = Query(default=None, min_length=2, max_length=80),
    limit: int = Query(100, ge=1, le=250),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(ADMIN_ROLE)),
):
    lower, upper = _date_bounds(start_date, end_date)
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if lower:
        stmt = stmt.where(AuditLog.created_at >= lower)
    if upper:
        stmt = stmt.where(AuditLog.created_at < upper)
    if actor_user_id:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    if action_code:
        stmt = stmt.where(AuditLog.action_code.ilike(f"{action_code.strip()}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.strip())
    return list(db.scalars(stmt.limit(limit).offset(offset)))
