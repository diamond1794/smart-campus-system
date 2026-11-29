from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.models import (
    Announcement,
    Appointment,
    AuditLog,
    Conversation,
    Course,
    Department,
    Document,
    Lecturer,
    Message,
    Programme,
    Student,
    User,
)
from app.db.session import get_db

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _date_bounds(start_date: date | None, end_date: date | None) -> tuple[date, date, datetime, datetime]:
    today = datetime.now(UTC).date()
    start = start_date or today - timedelta(days=29)
    end = end_date or today
    if start > end:
        raise HTTPException(422, "Start date must be on or before end date")
    if (end - start).days > 366:
        raise HTTPException(422, "Date range cannot exceed 367 days")
    return start, end, datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)


def _count(db: Session, stmt) -> int:
    return int(db.scalar(stmt) or 0)


@router.get("/summary")
def summary(db: Session = Depends(get_db), _: User = Depends(require_roles("system_admin"))):
    real_user = User.is_sample_data.is_(False)
    verified = or_(User.phone_verified_at.is_not(None), User.email_verified_at.is_not(None))
    registered_users = _count(db, select(func.count(User.id)).where(real_user))
    students = _count(db, select(func.count(Student.user_id)).join(User, User.id == Student.user_id).where(real_user))
    lecturers = _count(db, select(func.count(Lecturer.user_id)).join(User, User.id == Lecturer.user_id).where(real_user))
    verified_accounts = _count(db, select(func.count(User.id)).where(real_user, verified))
    unverified_accounts = _count(db, select(func.count(User.id)).where(real_user, User.phone_verified_at.is_(None), User.email_verified_at.is_(None)))
    requested_appointments = _count(db, select(func.count(Appointment.id)).where(Appointment.appointment_status == "requested"))
    published_documents = _count(db, select(func.count(Document.id)).where(Document.document_status == "published"))
    pending_documents = _count(db, select(func.count(Document.id)).where(Document.document_status == "pending_review"))
    archived_documents = _count(db, select(func.count(Document.id)).where(Document.document_status == "archived"))
    published_announcements = _count(db, select(func.count(Announcement.id)).where(Announcement.announcement_status == "published"))
    draft_announcements = _count(db, select(func.count(Announcement.id)).where(Announcement.announcement_status == "draft"))
    archived_announcements = _count(db, select(func.count(Announcement.id)).where(Announcement.announcement_status == "archived"))
    conversation_count = _count(db, select(func.count(Conversation.id)).join(User, User.id == Conversation.user_id).where(real_user))
    chatbot_questions = _count(
        db,
        select(func.count(Message.id))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(User, User.id == Conversation.user_id)
        .where(real_user, Message.sender_type == "user"),
    )
    account_status_breakdown = {
        account_status: _count(
            db,
            select(func.count(User.id)).where(real_user, User.account_status == account_status),
        )
        for account_status in ("active", "pending", "suspended", "disabled")
    }

    return {
        "users": registered_users,
        "total_users": registered_users,
        "total_students": students,
        "students": students,
        "total_lecturers": lecturers,
        "lecturers": lecturers,
        "total_departments": _count(db, select(func.count(Department.id))),
        "departments": _count(db, select(func.count(Department.id))),
        "total_programmes": _count(db, select(func.count(Programme.id))),
        "total_courses": _count(db, select(func.count(Course.id))),
        "verified_accounts": verified_accounts,
        "unverified_accounts": unverified_accounts,
        "active_accounts": account_status_breakdown["active"],
        "pending_accounts": account_status_breakdown["pending"],
        "suspended_accounts": account_status_breakdown["suspended"],
        "disabled_accounts": account_status_breakdown["disabled"],
        "account_status_breakdown": account_status_breakdown,
        "pending_appointments": requested_appointments,
        "appointments_requested": requested_appointments,
        "uploaded_documents": _count(db, select(func.count(Document.id))),
        "published_documents": published_documents,
        "pending_documents": pending_documents,
        "archived_documents": archived_documents,
        "announcement_stats": {
            "total": _count(db, select(func.count(Announcement.id))),
            "published": published_announcements,
            "draft": draft_announcements,
            "archived": archived_announcements,
        },
        "published_announcements": published_announcements,
        "conversations": conversation_count,
        "chatbot_questions": chatbot_questions,
        "chatbot_usage": {"conversations": conversation_count, "questions": chatbot_questions},
    }


@router.get("/reports")
def reports(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("system_admin")),
):
    start, end, lower, upper = _date_bounds(start_date, end_date)

    activity_rows = db.execute(
        select(
            func.date(AuditLog.created_at).label("day"),
            func.count(AuditLog.id).label("events"),
            func.count(func.distinct(AuditLog.actor_user_id)).label("active_users"),
        )
        .join(User, User.id == AuditLog.actor_user_id)
        .where(User.is_sample_data.is_(False), AuditLog.created_at >= lower, AuditLog.created_at < upper)
        .group_by(func.date(AuditLog.created_at))
        .order_by(func.date(AuditLog.created_at))
    ).all()

    document_rows = db.execute(
        select(
            func.date(AuditLog.created_at).label("day"),
            AuditLog.action_code,
            func.count(AuditLog.id).label("events"),
        )
        .join(User, User.id == AuditLog.actor_user_id)
        .where(
            User.is_sample_data.is_(False),
            AuditLog.entity_type == "document",
            AuditLog.action_code.like("document.%"),
            AuditLog.created_at >= lower,
            AuditLog.created_at < upper,
        )
        .group_by(func.date(AuditLog.created_at), AuditLog.action_code)
        .order_by(func.date(AuditLog.created_at), AuditLog.action_code)
    ).all()

    chatbot_rows = db.execute(
        select(func.date(Message.created_at).label("day"), func.count(Message.id).label("questions"))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(User, User.id == Conversation.user_id)
        .where(
            User.is_sample_data.is_(False),
            Message.sender_type == "user",
            Message.created_at >= lower,
            Message.created_at < upper,
        )
        .group_by(func.date(Message.created_at))
        .order_by(func.date(Message.created_at))
    ).all()

    def day_string(value) -> str:
        return value.isoformat() if hasattr(value, "isoformat") else str(value)

    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "user_activity": [
            {"date": day_string(row.day), "events": int(row.events), "active_users": int(row.active_users)}
            for row in activity_rows
        ],
        "document_usage": [
            {"date": day_string(row.day), "action": row.action_code, "events": int(row.events)}
            for row in document_rows
        ],
        "chatbot_usage": [
            {"date": day_string(row.day), "questions": int(row.questions)}
            for row in chatbot_rows
        ],
    }


@router.get("/lecturer-summary")
def lecturer_summary(db: Session = Depends(get_db), user: User = Depends(require_roles("lecturer"))):
    profile = db.get(Lecturer, user.id)
    if profile is None:
        raise HTTPException(404, "Lecturer profile not found")

    appointment_rows = db.execute(
        select(Appointment.appointment_status, func.count(Appointment.id))
        .where(Appointment.staff_user_id == user.id)
        .group_by(Appointment.appointment_status)
    ).all()
    appointment_counts = {status: int(count) for status, count in appointment_rows}
    document_rows = db.execute(
        select(Document.document_status, func.count(Document.id))
        .where(Document.uploaded_by_user_id == user.id)
        .group_by(Document.document_status)
    ).all()
    document_counts = {status: int(count) for status, count in document_rows}
    department_students = _count(
        db,
        select(func.count(Student.user_id))
        .join(Programme, Programme.id == Student.programme_id)
        .where(Programme.department_id == profile.department_id),
    )
    department_courses = _count(
        db,
        select(func.count(Course.id)).where(
            Course.department_id == profile.department_id,
            Course.is_active.is_(True),
        ),
    )

    appointment_statuses = ("requested", "confirmed", "rejected", "completed", "cancelled", "no_show")
    document_statuses = ("pending_review", "published", "rejected", "archived")
    return {
        "department_students": department_students,
        "department_active_courses": department_courses,
        "appointments_total": sum(appointment_counts.values()),
        "appointments_by_status": [
            {"status": status, "count": appointment_counts.get(status, 0)}
            for status in appointment_statuses
        ],
        "documents_uploaded": sum(document_counts.values()),
        "documents_by_status": [
            {"status": status, "count": document_counts.get(status, 0)}
            for status in document_statuses
        ],
    }
