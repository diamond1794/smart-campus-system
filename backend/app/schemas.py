import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class LoginInput(BaseModel):
    identifier: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def normalize_ghana_phone(value: str) -> str:
    cleaned = re.sub(r"[\s().-]", "", value)
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if cleaned.startswith("0"):
        cleaned = "+233" + cleaned[1:]
    elif cleaned.startswith("233"):
        cleaned = "+" + cleaned
    if not re.fullmatch(r"\+233\d{9}", cleaned):
        raise ValueError("Enter a Ghanaian number, for example 0241234567 or +233241234567")
    return cleaned


class StudentRegistration(BaseModel):
    account_type: Literal["student", "lecturer"] = "student"
    full_name: str = Field(min_length=3, max_length=201)
    student_id: str | None = Field(default=None, min_length=3, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9/._ -]*$")
    staff_number: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9/._ -]*$")
    department_id: int | None = Field(default=None, gt=0)
    email: EmailStr
    phone: str | None = Field(default=None, min_length=10, max_length=20)
    programme_id: int | None = Field(default=None, gt=0)
    programme_interest: str | None = Field(default=None, min_length=2, max_length=180)
    academic_level: int | None = Field(default=None, ge=1, le=8)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Enter a valid Ghanaian mobile number")
        return normalize_ghana_phone(value)

    @model_validator(mode="after")
    def validate_registration(self):
        self.full_name = " ".join(self.full_name.split())
        if self.student_id is not None:
            self.student_id = self.student_id.strip()
        if self.staff_number is not None:
            self.staff_number = self.staff_number.strip()
        if len(self.full_name.split()) < 2:
            raise ValueError("Enter your first and last name")
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        if self.account_type == "student":
            if not self.student_id:
                raise ValueError("Enter your student ID")
            if self.academic_level is None:
                raise ValueError("Choose your academic level")
            if self.staff_number or self.department_id:
                raise ValueError("Lecturer details cannot be used for student registration")
            if self.programme_id is None and not (self.programme_interest and self.programme_interest.strip()):
                raise ValueError("Choose a programme or programme of interest")
            if self.programme_id is not None and self.programme_interest:
                raise ValueError("Choose either a listed programme or a programme of interest")
        else:
            if not self.staff_number:
                raise ValueError("Enter your staff ID")
            if self.department_id is None:
                raise ValueError("Choose your department")
            if self.student_id or self.programme_id or self.programme_interest or self.academic_level is not None:
                raise ValueError("Student academic details cannot be used for lecturer registration")
        if self.programme_interest is not None:
            self.programme_interest = " ".join(self.programme_interest.split()) or None
        return self


class PhoneCodeInput(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    code: str = Field(pattern=r"^\d{6}$")

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value):
        if not isinstance(value, str):
            raise ValueError("Enter a valid Ghanaian mobile number")
        return normalize_ghana_phone(value)


class EmailCodeInput(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class PhoneInput(BaseModel):
    phone: str = Field(min_length=10, max_length=20)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value):
        if not isinstance(value, str):
            raise ValueError("Enter a valid Ghanaian mobile number")
        return normalize_ghana_phone(value)


class EmailInput(BaseModel):
    email: EmailStr


class PasswordResetInput(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class RoleOut(ORMModel):
    role_code: str
    display_name: str


class UserOut(ORMModel):
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    account_status: str
    phone_verified_at: datetime | None
    email_verified_at: datetime | None
    created_at: datetime
    is_sample_data: bool = False
    staff_number: str | None = None
    lecturer_department_id: int | None = None
    roles: list[RoleOut] = []


class UserAccountStatusUpdate(BaseModel):
    account_status: Literal["active", "pending", "suspended", "disabled"]


class AuditLogOut(ORMModel):
    id: int
    actor_user_id: int | None
    action_code: str
    entity_type: str
    entity_id: int | None
    created_at: datetime
    details: dict | None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class DepartmentOut(ORMModel):
    id: int
    department_code: str
    name: str
    description: str | None
    is_active: bool
    head_user_id: int | None = None


class DepartmentCreate(BaseModel):
    department_code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=160)
    description: str | None = None


class DepartmentUpdate(BaseModel):
    department_code: str | None = Field(default=None, min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = None
    is_active: bool | None = None
    head_user_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one department field to update")
        return self


class ProgrammeOut(ORMModel):
    id: int
    department_id: int
    programme_code: str
    name: str
    award_level: str | None
    duration_years: int | None
    is_active: bool


class ProgrammeCreate(BaseModel):
    department_id: int = Field(gt=0)
    programme_code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    name: str = Field(min_length=2, max_length=180)
    award_level: str | None = Field(default=None, max_length=80)
    duration_years: int | None = Field(default=None, ge=1, le=12)


class ProgrammeUpdate(BaseModel):
    department_id: int | None = Field(default=None, gt=0)
    programme_code: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    name: str | None = Field(default=None, min_length=2, max_length=180)
    award_level: str | None = Field(default=None, max_length=80)
    duration_years: int | None = Field(default=None, ge=1, le=12)
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one programme field to update")
        return self


class CourseOut(ORMModel):
    id: int
    department_id: int
    programme_id: int | None
    course_code: str
    title: str
    description: str | None
    credit_units: float | None
    is_active: bool


class CourseCreate(BaseModel):
    department_id: int = Field(gt=0)
    programme_id: int | None = Field(default=None, gt=0)
    course_code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    title: str = Field(min_length=2, max_length=180)
    description: str | None = None
    credit_units: float | None = Field(default=None, ge=0.5, le=99.9)


class CourseUpdate(BaseModel):
    department_id: int | None = Field(default=None, gt=0)
    programme_id: int | None = Field(default=None, gt=0)
    course_code: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    title: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = None
    credit_units: float | None = Field(default=None, ge=0.5, le=99.9)
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one course field to update")
        return self


class StudentOut(BaseModel):
    user_id: int
    student_number: str
    programme_id: int | None
    programme_interest: str | None = None
    current_level: int | None
    enrollment_status: str
    enrollment_year: int | None
    user: UserOut


class StudentProfileOut(BaseModel):
    user_id: int
    email: EmailStr
    first_name: str
    last_name: str
    phone: str | None
    phone_verified_at: datetime | None
    email_verified_at: datetime | None
    account_status: str
    student_number: str
    programme_id: int | None
    programme_interest: str | None
    programme_name: str | None
    programme_code: str | None
    department_id: int | None
    department_name: str | None
    current_level: int | None
    enrollment_status: str
    enrollment_year: int | None


class StudentProfileUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def ensure_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one profile field to update")
        for field in ("first_name", "last_name"):
            value = getattr(self, field)
            if field in self.model_fields_set and value is not None and not value.strip():
                raise ValueError(f"{field.replace('_', ' ').title()} cannot be blank")
        return self


class StudentAdminUpdate(BaseModel):
    student_number: str | None = Field(default=None, min_length=3, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    programme_id: int | None = Field(default=None, gt=0)
    current_level: int | None = Field(default=None, ge=1, le=8)
    enrollment_status: Literal["applicant", "active", "deferred", "graduated", "withdrawn"] | None = None
    account_status: Literal["pending", "active", "suspended", "disabled"] | None = None

    @model_validator(mode="after")
    def ensure_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one student field to update")
        return self


class StudentListOut(BaseModel):
    items: list[StudentProfileOut]
    total: int
    limit: int
    offset: int


class ProgrammeCountOut(BaseModel):
    programme_id: int | None
    programme_name: str
    student_count: int


class StudentStatsOut(BaseModel):
    total: int
    active: int
    pending: int
    suspended: int
    by_programme: list[ProgrammeCountOut]


class LecturerOut(BaseModel):
    user_id: int
    staff_number: str
    department_id: int
    job_title: str | None
    employment_status: str
    user: UserOut


class LecturerDirectoryOut(BaseModel):
    user_id: int
    first_name: str
    last_name: str
    staff_number: str
    department_id: int
    department_name: str
    job_title: str | None


class LecturerCreate(BaseModel):
    user_id: int = Field(gt=0)
    staff_number: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    department_id: int = Field(gt=0)
    job_title: str | None = Field(default=None, max_length=120)


class LecturerUpdate(BaseModel):
    staff_number: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[A-Za-z0-9/-]+$")
    department_id: int | None = Field(default=None, gt=0)
    job_title: str | None = Field(default=None, max_length=120)
    employment_status: Literal["active", "on_leave", "inactive"] | None = None

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one lecturer field to update")
        return self


class LecturerSelfUpdate(BaseModel):
    job_title: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one profile field to update")
        return self


class DocumentOut(ORMModel):
    id: int
    department_id: int | None
    course_id: int | None
    uploaded_by_user_id: int | None
    title: str
    description: str | None
    category: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str | None
    document_status: str
    access_scope: str
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None
    processing_status: str = "pending"
    processing_error: str | None = None


class DocumentMetadataUpdate(BaseModel):
    department_id: int | None = Field(default=None, gt=0)
    course_id: int | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    category: str | None = Field(default=None, min_length=2, max_length=80, pattern=r"^[A-Za-z0-9 _/-]+$")
    access_scope: Literal["public", "authenticated", "department", "course", "restricted"] | None = None

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one document field to update")
        return self


class DocumentHistoryOut(BaseModel):
    action_code: str
    actor_user_id: int | None
    created_at: datetime
    details: dict | None


class AnnouncementOut(ORMModel):
    id: int
    department_id: int | None
    title: str
    body: str
    audience_scope: str
    announcement_type: str = "general"
    announcement_status: str
    publish_at: datetime | None
    expires_at: datetime | None


class AnnouncementCreate(BaseModel):
    department_id: int | None = Field(default=None, gt=0)
    title: str = Field(min_length=2, max_length=255)
    body: str = Field(min_length=1, max_length=100000)
    audience_scope: Literal[
        "public", "authenticated", "department", "students", "lecturers",
        "student", "lecturer", "department_admin", "student_support_officer", "system_admin",
    ] = "authenticated"
    announcement_type: Literal["general", "academic_reminder"] = "general"
    publish_at: datetime | None = None
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.publish_at and self.expires_at:
            publish = _as_utc(self.publish_at)
            expiry = _as_utc(self.expires_at)
            if expiry <= publish:
                raise ValueError("Expiry must be later than the publication time")
        return self


class AnnouncementUpdate(BaseModel):
    department_id: int | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, min_length=2, max_length=255)
    body: str | None = Field(default=None, min_length=1, max_length=100000)
    audience_scope: Literal[
        "public", "authenticated", "department", "students", "lecturers",
        "student", "lecturer", "department_admin", "student_support_officer", "system_admin",
    ] | None = None
    announcement_type: Literal["general", "academic_reminder"] | None = None
    publish_at: datetime | None = None
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_fields_and_schedule(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one announcement field to update")
        if self.publish_at and self.expires_at and _as_utc(self.expires_at) <= _as_utc(self.publish_at):
            raise ValueError("Expiry must be later than the publication time")
        return self


class AppointmentCreate(BaseModel):
    staff_user_id: int = Field(gt=0)
    department_id: int | None = None
    subject: str = Field(min_length=2, max_length=180)
    student_note: str | None = Field(default=None, max_length=5000)
    scheduled_start: datetime
    scheduled_end: datetime

    @model_validator(mode="after")
    def validate_interval(self):
        if _as_utc(self.scheduled_end) <= _as_utc(self.scheduled_start):
            raise ValueError("Appointment end must be later than its start")
        return self


class AppointmentStaffUpdate(BaseModel):
    appointment_status: Literal["confirmed", "rejected", "completed", "cancelled", "no_show"]
    staff_note: str | None = Field(default=None, max_length=5000)


class AppointmentOut(ORMModel):
    id: int
    student_user_id: int
    staff_user_id: int | None
    department_id: int | None
    subject: str
    student_name: str | None = None
    lecturer_name: str | None = None
    lecturer_job_title: str | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    appointment_status: str
    student_note: str | None = None
    staff_note: str | None = None


class ChatAsk(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    conversation_id: int | None = None
    department_id: int | None = None


class CitationOut(BaseModel):
    document_id: int
    title: str
    chunk_id: int
    excerpt: str
    page_number: int | None = None
    section_title: str | None = None
    relevance_score: float | None = None


class ChatAnswer(BaseModel):
    conversation_id: int
    answer: str
    abstained: bool
    citations: list[CitationOut]


class ChatMessageOut(BaseModel):
    id: int
    sender_type: str
    message_text: str
    created_at: datetime
    citations: list[CitationOut] = Field(default_factory=list)


class ConversationSummaryOut(BaseModel):
    id: int
    title: str | None
    updated_at: datetime


class ConversationHistoryOut(ConversationSummaryOut):
    messages: list[ChatMessageOut]


class RoleGrant(BaseModel):
    role_code: str


class NotificationOut(ORMModel):
    id: int
    notification_type: str
    title: str
    body: str
    resource_type: str | None
    resource_id: int | None
    read_at: datetime | None
    created_at: datetime
