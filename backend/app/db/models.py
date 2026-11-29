from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

ID_TYPE = MySQLBigInteger(unsigned=True).with_variant(Integer, "sqlite")


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    department_code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    head_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    head: Mapped["User | None"] = relationship(foreign_keys=[head_user_id])


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    role_code: Mapped[str] = mapped_column(String(48), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(255))
    is_system_role: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class UserRole(Base):
    __tablename__ = "user_roles"
    user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("roles.id", ondelete="RESTRICT"), primary_key=True)
    granted_by_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"))
    granted_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(32))
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    account_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    roles: Mapped[list[Role]] = relationship(
        "Role", secondary="user_roles", lazy="selectin",
        primaryjoin="User.id == UserRole.user_id", secondaryjoin="Role.id == UserRole.role_id",
    )
    student: Mapped["Student | None"] = relationship(back_populates="user", uselist=False)
    lecturer: Mapped["Lecturer | None"] = relationship(back_populates="user", uselist=False)

    @property
    def staff_number(self) -> str | None:
        return self.lecturer.staff_number if self.lecturer else None

    @property
    def lecturer_department_id(self) -> int | None:
        return self.lecturer.department_id if self.lecturer else None


class Programme(Base):
    __tablename__ = "programmes"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    department_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("departments.id"))
    programme_code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    award_level: Mapped[str | None] = mapped_column(String(80))
    duration_years: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    department: Mapped[Department] = relationship()


class Student(Base):
    __tablename__ = "students"
    user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    student_number: Mapped[str] = mapped_column(String(40), unique=True)
    programme_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("programmes.id", ondelete="SET NULL"))
    programme_interest: Mapped[str | None] = mapped_column(String(180))
    current_level: Mapped[int | None] = mapped_column(Integer)
    enrollment_status: Mapped[str] = mapped_column(String(20), default="applicant")
    enrollment_year: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    user: Mapped[User] = relationship(back_populates="student")
    programme: Mapped[Programme | None] = relationship()


class Lecturer(Base):
    __tablename__ = "lecturers"
    user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    staff_number: Mapped[str] = mapped_column(String(40), unique=True)
    department_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("departments.id"))
    job_title: Mapped[str | None] = mapped_column(String(120))
    employment_status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    user: Mapped[User] = relationship(back_populates="lecturer")


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    department_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("departments.id"))
    programme_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("programmes.id", ondelete="SET NULL"))
    course_code: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text)
    credit_units: Mapped[float | None] = mapped_column(Numeric(4, 1))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    department_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("departments.id", ondelete="SET NULL"))
    course_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("courses.id", ondelete="SET NULL"))
    uploaded_by_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(80), default="general", server_default="general", index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(512), unique=True)
    mime_type: Mapped[str] = mapped_column(String(127))
    file_size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64))
    document_status: Mapped[str] = mapped_column(String(20), default="pending_review", index=True)
    processing_status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending", index=True)
    processing_error: Mapped[str | None] = mapped_column(Text)
    access_scope: Mapped[str] = mapped_column(String(20), default="authenticated", index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    document_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    page_number: Mapped[int | None] = mapped_column(Integer)
    section_title: Mapped[str | None] = mapped_column(String(255))
    chunk_text: Mapped[str] = mapped_column(Text)
    text_sha256: Mapped[str | None] = mapped_column(String(64))
    embedding_provider: Mapped[str | None] = mapped_column(String(80))
    embedding_model: Mapped[str | None] = mapped_column(String(120))
    vector_reference: Mapped[str | None] = mapped_column(String(255))
    embedding_vector: Mapped[list[float] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    __table_args__ = (UniqueConstraint("document_id", "chunk_index"),)


class EmailVerification(Base):
    __tablename__ = "email_verifications"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    purpose: Mapped[str] = mapped_column(String(30), default="email_verification", server_default="email_verification")
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str | None] = mapped_column(String(180))
    conversation_status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    sender_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"))
    sender_type: Mapped[str] = mapped_column(String(20))
    message_text: Mapped[str] = mapped_column(Text)
    model_name: Mapped[str | None] = mapped_column(String(120))
    token_count: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class MessageCitation(Base):
    __tablename__ = "message_citations"
    message_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True)
    document_chunk_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("document_chunks.id", ondelete="RESTRICT"), primary_key=True)
    relevance_score: Mapped[float | None] = mapped_column(Numeric(8, 6))


class Announcement(Base):
    __tablename__ = "announcements"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    department_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("departments.id", ondelete="SET NULL"))
    author_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    audience_scope: Mapped[str] = mapped_column(String(40), default="authenticated")
    announcement_type: Mapped[str] = mapped_column(String(32), default="general", server_default="general")
    announcement_status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    publish_at: Mapped[datetime | None] = mapped_column(DateTime)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class Appointment(Base):
    __tablename__ = "appointments"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    student_user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    staff_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"))
    department_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("departments.id", ondelete="SET NULL"))
    subject: Mapped[str] = mapped_column(String(180))
    student_note: Mapped[str | None] = mapped_column(Text)
    staff_note: Mapped[str | None] = mapped_column(Text)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime)
    appointment_status: Mapped[str] = mapped_column(String(20), default="requested", index=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    user_id: Mapped[int] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    notification_type: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(180))
    body: Mapped[str] = mapped_column(String(1000))
    resource_type: Mapped[str | None] = mapped_column(String(64))
    resource_id: Mapped[int | None] = mapped_column(ID_TYPE)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ID_TYPE, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action_code: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[int | None] = mapped_column(ID_TYPE)
    request_id: Mapped[str | None] = mapped_column(String(80))
    ip_address: Mapped[bytes | None] = mapped_column(LargeBinary(16))
    user_agent: Mapped[str | None] = mapped_column(String(500))
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
