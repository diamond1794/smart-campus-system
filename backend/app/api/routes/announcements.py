from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.api.academic_access import department_scope
from app.api.deps import (
    get_optional_user,
    record_audit,
    require_roles,
)
from app.db.models import Announcement, Department, Programme, User
from app.db.session import get_db
from app.schemas import AnnouncementCreate, AnnouncementOut, AnnouncementUpdate
from app.services.notifications import ROLE_SCOPES, notify_announcement

router = APIRouter(prefix="/announcements", tags=["announcements"])
MANAGER_ROLES = ("department_admin", "student_support_officer", "system_admin")
ANNOUNCEMENT_AUDIENCES = {
    "public", "authenticated", "department", "students", "lecturers", *ROLE_SCOPES,
}


def _user_departments(user: User, db: Session) -> set[int]:
    department_ids = set()
    if user.lecturer is not None:
        department_ids.add(user.lecturer.department_id)
    if user.student is not None and user.student.programme_id is not None:
        programme = db.get(Programme, user.student.programme_id)
        if programme is not None:
            department_ids.add(programme.department_id)
    return department_ids


def _announcement_department_scope(actor: User, department_id: int | None) -> None:
    roles = {role.role_code for role in actor.roles}
    if "system_admin" in roles or "student_support_officer" in roles:
        return
    if department_id is None or department_id != department_scope(actor):
        raise HTTPException(404, "Announcement not found")


def _authorize_audience(actor: User, audience_scope: str, department_id: int | None) -> None:
    roles = {role.role_code for role in actor.roles}
    if "department_admin" in roles and not roles.intersection({"system_admin", "student_support_officer"}):
        allowed_scopes = {"department", "students", "lecturers", "student", "lecturer", "department_admin"}
        if audience_scope not in allowed_scopes:
            raise HTTPException(403, "Department administrators must target their own department or its users")
    _announcement_department_scope(actor, department_id)


def _check_target(db: Session, audience_scope: str, department_id: int | None) -> None:
    if audience_scope not in ANNOUNCEMENT_AUDIENCES:
        raise HTTPException(422, "Invalid announcement audience")
    if audience_scope == "department" and department_id is None:
        raise HTTPException(422, "Department audience requires a department")
    if audience_scope in {"public", "authenticated"} and department_id is not None:
        raise HTTPException(422, "Public and all-account announcements cannot be restricted to one department")
    if department_id is not None:
        department = db.get(Department, department_id)
        if department is None or not department.is_active:
            raise HTTPException(422, "Select an active department")


def _normalize_times(values: dict) -> dict:
    for key in ("publish_at", "expires_at"):
        value = values.get(key)
        if value is not None and value.tzinfo is not None:
            values[key] = value.astimezone(UTC).replace(tzinfo=None)
    return values


@router.get("", response_model=list[AnnouncementOut])
def list_announcements(
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    now = datetime.now(UTC).replace(tzinfo=None)
    stmt = select(Announcement).where(Announcement.announcement_status == "published")
    stmt = stmt.where(or_(Announcement.publish_at.is_(None), Announcement.publish_at <= now))
    stmt = stmt.where(or_(Announcement.expires_at.is_(None), Announcement.expires_at > now))
    if user is None:
        stmt = stmt.where(Announcement.audience_scope == "public")
    else:
        roles = {role.role_code for role in user.roles}
        departments = _user_departments(user, db)
        allowed = [Announcement.audience_scope.in_(["public", "authenticated"])]
        if "student" in roles:
            allowed.append(and_(
                Announcement.audience_scope == "students",
                or_(Announcement.department_id.is_(None), Announcement.department_id.in_(departments))
                if departments else Announcement.department_id.is_(None),
            ))
        if "lecturer" in roles:
            allowed.append(and_(
                Announcement.audience_scope == "lecturers",
                or_(Announcement.department_id.is_(None), Announcement.department_id.in_(departments))
                if departments else Announcement.department_id.is_(None),
            ))
        if departments:
            allowed.append(and_(Announcement.audience_scope == "department", Announcement.department_id.in_(departments)))
        for role_code in roles.intersection(ROLE_SCOPES):
            role_filter = Announcement.audience_scope == role_code
            if departments:
                role_filter = and_(role_filter, or_(Announcement.department_id.is_(None), Announcement.department_id.in_(departments)))
            else:
                role_filter = and_(role_filter, Announcement.department_id.is_(None))
            allowed.append(role_filter)
        stmt = stmt.where(or_(*allowed))
    return list(db.scalars(stmt.order_by(Announcement.publish_at.desc(), Announcement.id.desc()).limit(limit)))


@router.get("/manage", response_model=list[AnnouncementOut])
def manage_announcements(
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*MANAGER_ROLES)),
):
    roles = {role.role_code for role in actor.roles}
    stmt = select(Announcement)
    if "system_admin" not in roles and "student_support_officer" not in roles:
        department_id = department_scope(actor)
        stmt = stmt.where(Announcement.department_id == department_id)
    return list(db.scalars(stmt.order_by(Announcement.created_at.desc(), Announcement.id.desc()).limit(limit)))


@router.post("", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreate,
    db: Session = Depends(get_db),
    author: User = Depends(require_roles(*MANAGER_ROLES)),
):
    _check_target(db, payload.audience_scope, payload.department_id)
    _authorize_audience(author, payload.audience_scope, payload.department_id)
    announcement = Announcement(
        **_normalize_times(payload.model_dump()),
        author_user_id=author.id,
        announcement_status="draft",
    )
    db.add(announcement)
    db.flush()
    record_audit(db, author.id, "announcement.created", "announcement", announcement.id)
    db.commit()
    db.refresh(announcement)
    return announcement


@router.patch("/{announcement_id}", response_model=AnnouncementOut)
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*MANAGER_ROLES)),
):
    announcement = db.get(Announcement, announcement_id)
    if announcement is None or announcement.announcement_status == "archived":
        raise HTTPException(404, "Announcement not found")
    if announcement.announcement_status == "published" and "system_admin" not in {role.role_code for role in actor.roles}:
        raise HTTPException(403, "Only system administrators can edit published announcements")
    _announcement_department_scope(actor, announcement.department_id)
    changes = _normalize_times(payload.model_dump(exclude_unset=True))
    department_id = changes.get("department_id", announcement.department_id)
    audience_scope = changes.get("audience_scope", announcement.audience_scope)
    _check_target(db, audience_scope, department_id)
    _authorize_audience(actor, audience_scope, department_id)
    effective_publish = changes.get("publish_at", announcement.publish_at)
    effective_expiry = changes.get("expires_at", announcement.expires_at)
    if effective_publish is not None and effective_expiry is not None:
        publish_utc = effective_publish.replace(tzinfo=UTC) if effective_publish.tzinfo is None else effective_publish.astimezone(UTC)
        expiry_utc = effective_expiry.replace(tzinfo=UTC) if effective_expiry.tzinfo is None else effective_expiry.astimezone(UTC)
        if expiry_utc <= publish_utc:
            raise HTTPException(422, "Expiry must be later than the publication time")
    targeting_changes = (
        "department_id" in changes and changes["department_id"] != announcement.department_id
    ) or (
        "audience_scope" in changes and changes["audience_scope"] != announcement.audience_scope
    )
    if announcement.announcement_status == "published" and targeting_changes:
        raise HTTPException(409, "Announcement audience can only be changed while it is a draft")
    for key, value in changes.items():
        setattr(announcement, key, value)
    if announcement.announcement_status == "published" and {"title", "body", "announcement_type"}.intersection(changes):
        notify_announcement(db, announcement)
    record_audit(db, actor.id, "announcement.updated", "announcement", announcement.id, {"fields": list(changes)})
    db.commit()
    db.refresh(announcement)
    return announcement


@router.post("/{announcement_id}/publish", response_model=AnnouncementOut)
def publish_announcement(
    announcement_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("system_admin")),
):
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(404, "Announcement not found")
    _authorize_audience(actor, announcement.audience_scope, announcement.department_id)
    if announcement.announcement_status != "draft":
        raise HTTPException(409, "Only draft announcements can be published")
    now = datetime.now(UTC).replace(tzinfo=None)
    if announcement.publish_at is not None and announcement.publish_at > now:
        raise HTTPException(409, "A future announcement can be published once its start time arrives")
    if announcement.expires_at is not None and announcement.expires_at <= now:
        raise HTTPException(422, "An expired announcement cannot be published")
    announcement.announcement_status = "published"
    announcement.publish_at = now
    recipient_count = notify_announcement(db, announcement)
    record_audit(db, actor.id, "announcement.published", "announcement", announcement.id, {"notification_recipients": recipient_count})
    db.commit()
    db.refresh(announcement)
    return announcement


@router.delete("/{announcement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_announcement(
    announcement_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*MANAGER_ROLES)),
):
    announcement = db.get(Announcement, announcement_id)
    if announcement is None or announcement.announcement_status == "archived":
        raise HTTPException(404, "Announcement not found")
    _announcement_department_scope(actor, announcement.department_id)
    announcement.announcement_status = "archived"
    record_audit(db, actor.id, "announcement.archived", "announcement", announcement.id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
