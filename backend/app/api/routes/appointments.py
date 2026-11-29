from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.api.academic_access import department_scope
from app.api.deps import get_current_user, record_audit, require_roles
from app.db.models import Appointment, Lecturer, User
from app.db.session import get_db
from app.schemas import AppointmentCreate, AppointmentOut, AppointmentStaffUpdate
from app.services.notifications import create_notification

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("", response_model=list[AppointmentOut])
def list_appointments(limit: int = Query(100, ge=1, le=250), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    roles = {role.role_code for role in user.roles}
    stmt = select(Appointment)
    if "system_admin" in roles:
        pass
    elif "department_admin" in roles:
        stmt = stmt.where(Appointment.department_id == department_scope(user))
    elif "lecturer" in roles or "student_support_officer" in roles:
        stmt = stmt.where(Appointment.staff_user_id == user.id)
    else:
        stmt = stmt.where(Appointment.student_user_id == user.id)
    student_user = aliased(User)
    staff_user = aliased(User)
    rows = db.execute(
        stmt.add_columns(student_user, staff_user, Lecturer.job_title)
        .join(student_user, student_user.id == Appointment.student_user_id)
        .outerjoin(staff_user, staff_user.id == Appointment.staff_user_id)
        .outerjoin(Lecturer, Lecturer.user_id == Appointment.staff_user_id)
        .order_by(Appointment.scheduled_start)
        .limit(limit)
    ).all()
    return [
        AppointmentOut.model_validate(appointment).model_copy(
            update={
                "student_name": f"{student.first_name} {student.last_name}",
                "lecturer_name": f"{staff.first_name} {staff.last_name}" if staff else None,
                "lecturer_job_title": job_title,
            }
        )
        for appointment, student, staff, job_title in rows
    ]


@router.post("", response_model=AppointmentOut, status_code=201)
def create_appointment(payload: AppointmentCreate, db: Session = Depends(get_db), student: User = Depends(require_roles("student"))):
    start = payload.scheduled_start
    end = payload.scheduled_end
    if start.tzinfo is not None:
        start = start.astimezone(UTC).replace(tzinfo=None)
    if end.tzinfo is not None:
        end = end.astimezone(UTC).replace(tzinfo=None)
    now = datetime.now(UTC).replace(tzinfo=None)
    if start <= now or end <= start:
        raise HTTPException(422, "Appointment time must be in the future and end after start")
    if payload.staff_user_id is not None:
        lecturer = db.get(Lecturer, payload.staff_user_id)
        staff_user = db.get(User, payload.staff_user_id)
        if (
            lecturer is None
            or lecturer.employment_status != "active"
            or staff_user is None
            or staff_user.account_status != "active"
            or "lecturer" not in {role.role_code for role in staff_user.roles}
        ):
            raise HTTPException(422, "Select an active lecturer")
        if payload.department_id is not None and payload.department_id != lecturer.department_id:
            raise HTTPException(422, "Lecturer and appointment department do not match")
        appointment_department_id = lecturer.department_id
    else:
        raise HTTPException(422, "Choose a lecturer for this appointment request")
    collision = db.scalar(
        select(Appointment.id).where(
            Appointment.staff_user_id == payload.staff_user_id,
            Appointment.appointment_status.in_(["requested", "confirmed"]),
            Appointment.scheduled_start < end,
            Appointment.scheduled_end > start,
        ).limit(1).with_for_update()
    )
    if collision is not None:
        raise HTTPException(409, "This lecturer already has an appointment request or booking during that time")
    appointment = Appointment(student_user_id=student.id, scheduled_start=start, scheduled_end=end,
                              appointment_status="requested", **payload.model_dump(exclude={"scheduled_start", "scheduled_end", "department_id"}),
                              department_id=appointment_department_id)
    db.add(appointment)
    db.flush()
    create_notification(
        db,
        payload.staff_user_id,
        "appointment_request",
        "New appointment request",
        f"A student requested: {payload.subject}",
        "appointment",
        appointment.id,
    )
    create_notification(
        db,
        student.id,
        "appointment_request",
        "Appointment request sent",
        f"Your request to meet with a lecturer about {payload.subject} was sent.",
        "appointment",
        appointment.id,
    )
    db.commit()
    db.refresh(appointment)
    return appointment


@router.patch("/{appointment_id}", response_model=AppointmentOut)
def update_appointment(appointment_id: int, payload: AppointmentStaffUpdate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise HTTPException(404, "Appointment not found")
    roles = {role.role_code for role in actor.roles}
    if "system_admin" not in roles:
        if "department_admin" in roles:
            if appointment.department_id != department_scope(actor):
                raise HTTPException(404, "Appointment not found")
        elif appointment.staff_user_id != actor.id or "lecturer" not in roles:
            raise HTTPException(403, "Only assigned staff can update this appointment")
    transitions = {
        "requested": {"confirmed", "rejected", "cancelled"},
        "confirmed": {"completed", "cancelled", "no_show"},
    }
    if payload.appointment_status == appointment.appointment_status:
        if appointment.appointment_status not in {"requested", "confirmed"}:
            raise HTTPException(409, "This appointment can no longer be updated")
    elif payload.appointment_status not in transitions.get(appointment.appointment_status, set()):
        raise HTTPException(409, "This appointment cannot move to the requested status")
    appointment.appointment_status = payload.appointment_status
    appointment.staff_note = payload.staff_note
    status_message = {
        "confirmed": "Your appointment request was confirmed.",
        "rejected": "Your appointment request was declined by the lecturer.",
        "completed": "Your appointment was marked complete.",
        "cancelled": "Your appointment was cancelled by staff.",
        "no_show": "The appointment was marked as missed.",
    }[payload.appointment_status]
    create_notification(
        db,
        appointment.student_user_id,
        "appointment_update",
        "Appointment status updated",
        status_message,
        "appointment",
        appointment.id,
    )
    record_audit(db, actor.id, "appointment.staff_updated", "appointment", appointment.id, {"status": payload.appointment_status})
    db.commit()
    db.refresh(appointment)
    return appointment


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(appointment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    appointment = db.get(Appointment, appointment_id)
    if appointment is None or (appointment.student_user_id != user.id and "system_admin" not in {r.role_code for r in user.roles}):
        raise HTTPException(404, "Appointment not found")
    if appointment.appointment_status in {"completed", "cancelled", "no_show"}:
        raise HTTPException(409, "Appointment cannot be cancelled")
    appointment.appointment_status = "cancelled"
    if appointment.staff_user_id is not None:
        create_notification(
            db,
            appointment.staff_user_id,
            "appointment_update",
            "Appointment request cancelled",
            f"The student cancelled the appointment about {appointment.subject}.",
            "appointment",
            appointment.id,
        )
    db.commit()
    db.refresh(appointment)
    return appointment
