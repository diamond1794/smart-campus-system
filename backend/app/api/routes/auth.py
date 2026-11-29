import logging
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_audit
from app.core.config import settings
from app.core.email import MailDeliveryError, send_otp_email
from app.core.rate_limit import limiter, request_identity
from app.core.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    hash_password,
    otp_matches,
    verify_password,
)
from app.core.sms import SmsDeliveryError, send_otp_sms
from app.db.models import (
    AuditLog,
    Department,
    EmailVerification,
    Lecturer,
    Programme,
    Role,
    Student,
    User,
    UserRole,
)
from app.db.session import get_db
from app.schemas import (
    EmailCodeInput,
    EmailInput,
    LoginInput,
    PasswordResetInput,
    PhoneCodeInput,
    PhoneInput,
    StudentRegistration,
    TokenOut,
    UserOut,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])
VERIFY_PURPOSE = "phone_verification"
EMAIL_VERIFY_PURPOSE = "email_verification"
RESET_PURPOSE = "password_reset"


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def enforce_limit(request: Request, action: str, identity: str, maximum: int, window: int) -> None:
    limiter.check(f"{action}:{request_identity(request, identity)}", maximum, window)


def latest_challenge(db: Session, user_id: int, purpose: str) -> EmailVerification | None:
    return db.scalar(
        select(EmailVerification)
        .where(EmailVerification.user_id == user_id, EmailVerification.purpose == purpose)
        .order_by(EmailVerification.created_at.desc(), EmailVerification.id.desc())
        .limit(1)
        .with_for_update()
    )


def create_and_send_challenge(db: Session, user: User, purpose: str) -> None:
    if not user.phone:
        raise SmsDeliveryError("A mobile number is required for OTP delivery")
    now = utc_now()
    db.execute(
        update(EmailVerification)
        .where(
            EmailVerification.user_id == user.id,
            EmailVerification.purpose == purpose,
            EmailVerification.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    code = generate_otp()
    db.add(EmailVerification(
        user_id=user.id,
        token_hash=hash_otp(user.phone, purpose, code),
        purpose=purpose,
        attempts=0,
        expires_at=now + timedelta(minutes=settings.otp_expiry_minutes),
    ))
    db.flush()
    send_otp_sms(user.phone, code, purpose)


def create_and_send_email_challenge(
    db: Session, user: User, purpose: str = EMAIL_VERIFY_PURPOSE,
) -> None:
    now = utc_now()
    db.execute(
        update(EmailVerification)
        .where(
            EmailVerification.user_id == user.id,
            EmailVerification.purpose == purpose,
            EmailVerification.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    code = generate_otp()
    db.add(EmailVerification(
        user_id=user.id,
        token_hash=hash_otp(user.email, purpose, code),
        purpose=purpose,
        attempts=0,
        expires_at=now + timedelta(minutes=settings.otp_expiry_minutes),
    ))
    db.flush()
    send_otp_email(user.email, code, purpose)


def consume_failed_attempt(db: Session, challenge: EmailVerification) -> None:
    challenge.attempts += 1
    if challenge.attempts >= settings.otp_max_attempts:
        challenge.consumed_at = utc_now()
    db.commit()


def require_valid_challenge(
    db: Session, user: User | None, purpose: str, code: str,
) -> EmailVerification:
    challenge = latest_challenge(db, user.id, purpose) if user else None
    now = utc_now()
    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    if challenge.attempts >= settings.otp_max_attempts:
        raise HTTPException(429, "Too many incorrect codes. Request a new code.")
    if not user.phone or not otp_matches(user.phone, purpose, code, challenge.token_hash):
        consume_failed_attempt(db, challenge)
        if challenge.attempts >= settings.otp_max_attempts:
            raise HTTPException(429, "Too many incorrect codes. Request a new code.")
        raise HTTPException(400, "The code is invalid or has expired.")
    return challenge


def require_valid_email_challenge(
    db: Session, user: User, code: str, purpose: str = EMAIL_VERIFY_PURPOSE,
) -> EmailVerification:
    challenge = latest_challenge(db, user.id, purpose)
    now = utc_now()
    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    if challenge.attempts >= settings.otp_max_attempts:
        raise HTTPException(429, "Too many incorrect codes. Request a new code.")
    if not otp_matches(user.email, purpose, code, challenge.token_hash):
        consume_failed_attempt(db, challenge)
        if challenge.attempts >= settings.otp_max_attempts:
            raise HTTPException(429, "Too many incorrect codes. Request a new code.")
        raise HTTPException(400, "The code is invalid or has expired.")
    return challenge


def check_resend_cooldown(challenge: EmailVerification | None) -> None:
    if challenge is None:
        return
    sent_at = challenge.created_at
    if sent_at is None:
        return
    elapsed = (utc_now() - sent_at).total_seconds()
    remaining = settings.otp_resend_cooldown_seconds - elapsed
    if remaining > 0:
        raise HTTPException(
            429,
            "Please wait before requesting another code.",
            headers={"Retry-After": str(max(1, int(remaining)))},
        )


@router.post("/register", status_code=status.HTTP_202_ACCEPTED)
def register_student(payload: StudentRegistration, request: Request, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    phone = payload.phone
    student_number = payload.student_id.strip() if payload.student_id else ""
    enforce_limit(request, "register", email, 5, 3600)
    if phone:
        enforce_limit(request, "register-phone", phone, 5, 3600)

    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(409, "An account with this email already exists.")
    if payload.account_type == "student" and db.scalar(select(Student.user_id).where(func.lower(Student.student_number) == student_number.lower())):
        raise HTTPException(409, "This student ID is already registered.")
    if payload.account_type == "lecturer" and db.scalar(select(Lecturer.user_id).where(func.lower(Lecturer.staff_number) == payload.staff_number.lower())):
        raise HTTPException(409, "This staff ID is already registered.")
    if phone and db.scalar(select(User.id).where(User.phone == phone)):
        raise HTTPException(409, "This phone number is already associated with an account.")
    programme = None
    if payload.account_type == "student" and payload.programme_id is not None:
        programme = db.scalar(select(Programme).where(Programme.id == payload.programme_id, Programme.is_active.is_(True)))
        if programme is None:
            raise HTTPException(422, "Select an active listed programme.")
    department = None
    if payload.account_type == "lecturer":
        department = db.get(Department, payload.department_id)
        if department is None or not department.is_active:
            raise HTTPException(422, "Select an active department.")
    role_code = payload.account_type
    account_role = db.scalar(select(Role).where(Role.role_code == role_code))
    if account_role is None:
        raise HTTPException(503, "Registration is temporarily unavailable.")

    name_parts = payload.full_name.split()
    first_name, last_name = name_parts[0], " ".join(name_parts[1:])
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        first_name=first_name,
        last_name=last_name,
        phone=phone,
        account_status="pending" if settings.otp_verification_enabled or payload.account_type == "lecturer" else "active",
        email_verified_at=None,
        phone_verified_at=None,
        is_sample_data=False,
        token_version=0,
    )
    db.add(user)
    try:
        db.flush()
        if payload.account_type == "student":
            db.add(Student(
                user_id=user.id,
                student_number=student_number,
                programme_id=programme.id if programme else None,
                programme_interest=payload.programme_interest,
                current_level=payload.academic_level,
                enrollment_status="applicant",
            ))
        else:
            db.add(Lecturer(
                user_id=user.id,
                staff_number=payload.staff_number,
                department_id=department.id,
                employment_status="inactive",
            ))
        db.add(UserRole(user_id=user.id, role_id=account_role.id))
        if settings.otp_verification_enabled:
            create_and_send_email_challenge(db, user)
        record_audit(db, user.id, "auth.registered", "user", user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email or student ID already exists.") from None
    except (SmsDeliveryError, MailDeliveryError):
        db.rollback()
        raise HTTPException(503, "We could not send a verification email. Check the email service configuration and try again.") from None

    if settings.otp_verification_enabled:
        return {"verification_required": True, "message": "Registration received. Check your email for a verification code."}
    if payload.account_type == "lecturer":
        return {"verification_required": False, "approval_required": True, "message": "Email verified. Your lecturer account is waiting for administrator approval."}
    return {"verification_required": False, "message": "Account created. You can now use the student dashboard."}


@router.post("/verify-email")
def verify_email(payload: EmailCodeInput, request: Request, db: Session = Depends(get_db)):
    if not settings.otp_verification_enabled:
        raise HTTPException(404, "Email verification is temporarily disabled.")
    email = str(payload.email).strip().lower()
    enforce_limit(request, "verify-email", email, 10, 600)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or user.email_verified_at is not None:
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    challenge = require_valid_email_challenge(db, user, payload.code)
    now = utc_now()
    challenge.consumed_at = now
    user.email_verified_at = now
    user.account_status = "pending" if user.lecturer is not None else "active"
    record_audit(db, user.id, "auth.email_verified", "user", user.id)
    db.commit()
    if user.lecturer is not None:
        return {"message": "Email verified. Your lecturer account is waiting for administrator approval."}
    return {"message": "Email verified. You can now sign in."}


@router.post("/resend-email-otp", status_code=status.HTTP_202_ACCEPTED)
def resend_email_otp(payload: EmailInput, request: Request, db: Session = Depends(get_db)):
    if not settings.otp_verification_enabled:
        raise HTTPException(404, "Email verification is temporarily disabled.")
    email = str(payload.email).strip().lower()
    enforce_limit(request, "resend-email-otp", email, 5, 3600)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    generic = {"message": "If the account needs verification, a new code will be sent when eligible."}
    if user is None or user.email_verified_at is not None or user.account_status not in {"pending", "active"}:
        return generic
    try:
        check_resend_cooldown(latest_challenge(db, user.id, EMAIL_VERIFY_PURPOSE))
        create_and_send_email_challenge(db, user)
        db.commit()
    except HTTPException as exc:
        if exc.status_code == 429:
            db.rollback()
            return generic
        raise
    except MailDeliveryError:
        db.rollback()
        raise HTTPException(503, "We could not send a verification email. Please try again shortly.") from None
    return generic


@router.post("/verify-phone")
def verify_phone(payload: PhoneCodeInput, request: Request, db: Session = Depends(get_db)):
    if not settings.otp_verification_enabled:
        raise HTTPException(404, "Phone verification is temporarily disabled.")
    phone = payload.phone
    enforce_limit(request, "verify-phone", phone, 10, 600)
    user = db.scalar(select(User).where(User.phone == phone))
    if user is None or user.phone_verified_at is not None:
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    challenge = require_valid_challenge(db, user, VERIFY_PURPOSE, payload.code)
    now = utc_now()
    challenge.consumed_at = now
    user.phone_verified_at = now
    user.account_status = "active"
    db.add(AuditLog(actor_user_id=user.id, action_code="auth.phone_verified", entity_type="user", entity_id=user.id))
    db.commit()
    return {"message": "Phone number verified. You can now sign in."}


@router.post("/resend-phone-otp", status_code=status.HTTP_202_ACCEPTED)
def resend_phone_otp(payload: PhoneInput, request: Request, db: Session = Depends(get_db)):
    if not settings.otp_verification_enabled:
        raise HTTPException(404, "Phone verification is temporarily disabled.")
    phone = payload.phone
    enforce_limit(request, "resend-phone-otp", phone, 5, 3600)
    user = db.scalar(select(User).where(User.phone == phone))
    if user is None or user.phone_verified_at is not None or user.account_status not in {"pending", "active"}:
        return {"message": "If the account needs verification, a new code will be sent when eligible."}
    challenge = latest_challenge(db, user.id, VERIFY_PURPOSE)
    try:
        check_resend_cooldown(challenge)
    except HTTPException as exc:
        if exc.status_code == 429:
            return {"message": "If the account needs verification, a new code will be sent when eligible."}
        raise
    try:
        create_and_send_challenge(db, user, VERIFY_PURPOSE)
        db.commit()
    except SmsDeliveryError:
        db.rollback()
        raise HTTPException(503, "We could not send an SMS verification code. Please try again shortly.") from None
    return {"message": "If the account needs verification, a new code will be sent when eligible."}


@router.post("/login", response_model=TokenOut)
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    enforce_limit(request, "login", identifier, 10, 600)
    user = db.scalar(
        select(User).outerjoin(Student, Student.user_id == User.id)
        .where(or_(func.lower(User.email) == identifier.lower(),
                   func.lower(Student.student_number) == identifier.lower()))
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email/student ID or password")
    if settings.otp_verification_enabled and user.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Verify your email before signing in.")
    if user.account_status != "active":
        raise HTTPException(status_code=403, detail="This account is not active.")
    user.last_login_at = utc_now()
    record_audit(db, user.id, "auth.login", "user", user.id)
    db.commit()
    return TokenOut(
        access_token=create_access_token(user.id, user.token_version),
        expires_in=settings.access_token_minutes * 60,
        user=user,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.token_version += 1
    db.add(AuditLog(actor_user_id=user.id, action_code="auth.logout", entity_type="user", entity_id=user.id))
    db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(payload: EmailInput, request: Request, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    enforce_limit(request, "forgot-password", email, 5, 3600)
    message = "If an active verified account exists for this email, a password reset code will be sent."
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or user.account_status != "active":
        return {"message": message}
    try:
        challenge = latest_challenge(db, user.id, RESET_PURPOSE)
        check_resend_cooldown(challenge)
        create_and_send_email_challenge(db, user, RESET_PURPOSE)
        db.commit()
    except HTTPException as exc:
        if exc.status_code == 429:
            db.rollback()
            return {"message": message}
        raise
    except MailDeliveryError:
        db.rollback()
        logger.warning("Password reset email could not be sent")
        raise HTTPException(503, "We could not send the password reset email. Please try again shortly.") from None
    return {"message": message}


@router.post("/reset-password")
def reset_password(payload: PasswordResetInput, request: Request, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    enforce_limit(request, "reset-password", email, 10, 600)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or user.account_status != "active":
        raise HTTPException(400, "The code is invalid or has expired. Request a new code.")
    challenge = require_valid_email_challenge(db, user, payload.code, RESET_PURPOSE)
    now = utc_now()
    challenge.consumed_at = now
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    db.add(AuditLog(actor_user_id=user.id, action_code="auth.password_reset", entity_type="user", entity_id=user.id))
    db.commit()
    return {"message": "Password updated. You can sign in with your new password."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
