from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.api.routes import auth as auth_routes
from app.core import sms as sms_service
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import hash_password, otp_matches, verify_password
from app.db.base import Base
from app.db.models import (
    Announcement,
    Course,
    Department,
    Document,
    DocumentChunk,
    EmailVerification,
    Lecturer,
    Notification,
    Programme,
    Role,
    Student,
    User,
    UserRole,
)
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "otp_verification_enabled", True)
    monkeypatch.setattr(auth_routes, "limiter", InMemoryRateLimiter())
    test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(test_engine)

    with TestingSession() as db:
        db.add(Department(id=1, department_code="TEST-COMP", name="Test Computing", is_active=True))
        db.add(Programme(id=1, department_id=1, programme_code="TEST-BSC", name="Test Programme", is_active=True))
        db.add(Course(id=1, department_id=1, programme_id=1, course_code="TEST-101", title="Test Course", is_active=True))
        role_codes = ["student", "lecturer", "department_admin", "student_support_officer", "system_admin"]
        roles = {code: Role(role_code=code, display_name=code, description="test role", is_system_role=True) for code in role_codes}
        db.add_all(roles.values())
        db.flush()
        accounts = {
            "student": User(id=10, email="student@example.org", password_hash=hash_password("student-pass"), first_name="Test", last_name="Student", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True),
            "lecturer": User(id=11, email="lecturer@example.org", password_hash=hash_password("lecturer-pass"), first_name="Test", last_name="Lecturer", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True),
            "admin": User(id=12, email="admin@example.org", password_hash=hash_password("admin-pass"), first_name="Test", last_name="Admin", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True),
            "support": User(id=13, email="support@example.org", password_hash=hash_password("support-pass"), first_name="Test", last_name="Support", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True),
            "department_admin": User(id=14, email="department-admin@example.org", password_hash=hash_password("department-pass"), first_name="Test", last_name="Department Admin", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True),
        }
        db.add_all(accounts.values())
        db.flush()
        for key, code in [("student", "student"), ("lecturer", "lecturer"), ("admin", "system_admin"), ("support", "student_support_officer"), ("department_admin", "department_admin")]:
            db.add(UserRole(user_id=accounts[key].id, role_id=roles[code].id))
        db.add(Student(user_id=10, student_number="TEST-STUDENT", programme_id=1, current_level=1, enrollment_status="active"))
        db.add(Lecturer(user_id=11, staff_number="TEST-STAFF", department_id=1, employment_status="active"))
        document = Document(id=1, department_id=1, uploaded_by_user_id=11, title="Test handbook", original_filename="handbook.txt", storage_key="tests/handbook.txt", mime_type="text/plain", file_size_bytes=50, document_status="published", access_scope="authenticated")
        db.add(document)
        db.flush()
        db.add(DocumentChunk(id=1, document_id=1, chunk_index=0, chunk_text="Students can find registration guidance in this test handbook."))
        db.add(Announcement(id=1, title="Public test notice", body="Test announcement", audience_scope="public", announcement_status="published", publish_at=datetime.now(UTC).replace(tzinfo=None)))
        db.add(Notification(id=1, user_id=10, notification_type="test", title="Test notification", body="Read me"))
        db.commit()

    def override_get_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.state.testing_session = TestingSession
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


def bearer(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"identifier": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_docs_health_and_public_read_endpoints(client: TestClient):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ready", "database": "connected"}
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/api/v1/departments").status_code == 200
    assert client.get("/api/v1/departments/1").status_code == 200
    assert client.get("/api/v1/programmes").status_code == 200
    assert client.get("/api/v1/courses").status_code == 200
    assert client.get("/api/v1/courses/1").status_code == 200
    assert client.get("/api/v1/announcements").status_code == 200
    assert client.get("/api/v1/documents").status_code == 200


def test_authenticated_modules_and_role_protection(client: TestClient):
    student = bearer(client, "student@example.org", "student-pass")
    lecturer = bearer(client, "lecturer@example.org", "lecturer-pass")
    admin = bearer(client, "admin@example.org", "admin-pass")
    dept_admin = bearer(client, "department-admin@example.org", "department-pass")

    assert client.get("/api/v1/auth/me", headers=student).status_code == 200
    assert client.get("/api/v1/students/me", headers=student).status_code == 200
    lecturer_directory = client.get("/api/v1/lecturers/directory", headers=student)
    assert lecturer_directory.status_code == 200
    assert lecturer_directory.json()[0]["user_id"] == 11
    assert "email" not in lecturer_directory.json()[0]
    assert client.get("/api/v1/students/10", headers=student).status_code == 200
    assert client.get("/api/v1/students/me", headers=lecturer).status_code == 403
    assert client.get("/api/v1/lecturers/me", headers=lecturer).status_code == 200
    assert client.get("/api/v1/lecturers/11", headers=lecturer).status_code == 200
    assert client.get("/api/v1/administrators/users", headers=admin).status_code == 200
    assert client.get("/api/v1/analytics/summary", headers=admin).status_code == 200
    assert client.get("/api/v1/administrators/users", headers=dept_admin).status_code == 403
    scoped_upload = client.post("/api/v1/documents", headers=dept_admin, data={
        "department_id": "1", "title": "Out of scope", "access_scope": "department",
    }, files={"file": ("x.txt", b"out of scope", "text/plain")})
    assert scoped_upload.status_code == 403
    assert client.get("/api/v1/documents", headers=student).status_code == 200
    assert client.get("/api/v1/notifications", headers=student).status_code == 200
    assert client.post("/api/v1/notifications/1/read", headers=student).status_code == 200


def test_mutation_and_chat_endpoints(client: TestClient, monkeypatch, tmp_path):
    from app.api.routes import chatbot as chatbot_routes
    from app.core.config import settings

    monkeypatch.setattr(settings, "document_storage_dir", tmp_path)
    monkeypatch.setattr(settings, "ai_api_key", "test-key")
    monkeypatch.setattr(settings, "ai_embedding_model", "test-embedding")
    monkeypatch.setattr(settings, "ai_chat_model", "test-chat")
    monkeypatch.setattr(chatbot_routes, "embed_texts", lambda texts: [[1.0, 0.0] for _ in texts])
    monkeypatch.setattr(chatbot_routes, "generate_answer", lambda question, excerpts, history: f"Grounded response from [{excerpts[0]['label']}].")
    with client.app.state.testing_session() as db:
        db.get(DocumentChunk, 1).embedding_vector = [1.0, 0.0]
        db.commit()
    student = bearer(client, "student@example.org", "student-pass")
    lecturer = bearer(client, "lecturer@example.org", "lecturer-pass")
    admin = bearer(client, "admin@example.org", "admin-pass")

    question = client.post("/api/v1/chatbot/ask", headers=student, json={"question": "Where is registration guidance?"})
    assert question.status_code == 200, question.text
    assert question.json()["citations"]
    assert question.json()["answer"] == "Grounded response from [S1]."
    conversation_id = question.json()["conversation_id"]
    assert client.post("/api/v1/chatbot/ask", headers=student, json={"question": "More information please", "conversation_id": conversation_id}).status_code == 200
    conversations = client.get("/api/v1/chatbot/conversations", headers=student)
    assert conversations.status_code == 200 and conversations.json()[0]["id"] == conversation_id
    history = client.get(f"/api/v1/chatbot/conversations/{conversation_id}", headers=student)
    assert history.status_code == 200 and len(history.json()["messages"]) == 4
    assert history.json()["messages"][1]["citations"]
    assert client.get(f"/api/v1/chatbot/conversations/{conversation_id}", headers=lecturer).status_code == 404
    with client.app.state.testing_session() as db:
        db.add(Document(id=2, department_id=1, uploaded_by_user_id=11, title="Private note", original_filename="private.txt", storage_key="private.txt", mime_type="text/plain", file_size_bytes=60, document_status="published", access_scope="restricted"))
        db.flush()
        db.add(DocumentChunk(id=2, document_id=2, chunk_index=0, chunk_text="Obsidian lantern procedure codeword zqvqx."))
        db.commit()
    monkeypatch.setattr(settings, "ai_api_key", "")
    private_answer = client.post("/api/v1/chatbot/ask", headers=student, json={"question": "What is the obsidian lantern procedure codeword zqvqx?"})
    assert private_answer.status_code == 200 and private_answer.json()["abstained"]
    assert private_answer.json()["citations"] == []

    department = client.post("/api/v1/departments", headers=admin, json={"department_code": "TEST-NEW", "name": "Test New Department"})
    assert department.status_code == 201, department.text
    grant = client.post("/api/v1/administrators/users/10/roles/lecturer", headers=admin)
    assert grant.status_code == 204
    revoke = client.delete("/api/v1/administrators/users/10/roles/lecturer", headers=admin)
    assert revoke.status_code == 204

    uploaded = client.post("/api/v1/documents", headers=lecturer, data={
        "department_id": "1", "title": "Test uploaded guide", "access_scope": "department",
    }, files={"file": ("guide.txt", b"Sample academic guide for upload checks.", "text/plain")})
    assert uploaded.status_code == 201, uploaded.text
    assert client.post(f"/api/v1/documents/{uploaded.json()['id']}/publish", headers=admin).status_code == 200
    from app.api.routes import documents as documents_routes
    monkeypatch.setattr(documents_routes, "process_document_background", lambda document_id: None)
    assert client.post(f"/api/v1/documents/{uploaded.json()['id']}/process", headers=lecturer).status_code == 403
    assert client.post(f"/api/v1/documents/{uploaded.json()['id']}/process", headers=admin).status_code == 202

    notice = client.post("/api/v1/announcements", headers=admin, json={"title": "Test published notice", "body": "For testing", "audience_scope": "public"})
    assert notice.status_code == 201, notice.text
    assert client.post(f"/api/v1/announcements/{notice.json()['id']}/publish", headers=admin).status_code == 200

    start = datetime.now(UTC) + timedelta(days=2)
    appointment = client.post("/api/v1/appointments", headers=student, json={
        "staff_user_id": 11, "department_id": 1, "subject": "Academic guidance",
        "scheduled_start": start.isoformat(), "scheduled_end": (start + timedelta(minutes=30)).isoformat(),
    })
    assert appointment.status_code == 201, appointment.text
    confirmed = client.patch(f"/api/v1/appointments/{appointment.json()['id']}", headers=lecturer, json={
        "appointment_status": "confirmed", "staff_note": "I can meet at the requested time.",
    })
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["appointment_status"] == "confirmed"
    assert confirmed.json()["staff_note"] == "I can meet at the requested time."
    assert client.get("/api/v1/appointments", headers=student).status_code == 200
    assert client.post(f"/api/v1/appointments/{appointment.json()['id']}/cancel", headers=student).status_code == 200


def test_role_targeted_announcement_notifications_and_archive(client: TestClient):
    admin = bearer(client, "admin@example.org", "admin-pass")
    student = bearer(client, "student@example.org", "student-pass")
    lecturer = bearer(client, "lecturer@example.org", "lecturer-pass")
    created = client.post("/api/v1/announcements", headers=admin, json={
        "department_id": 1,
        "title": "Sample academic reminder",
        "body": "Check the sample study plan.",
        "audience_scope": "student",
        "announcement_type": "academic_reminder",
    })
    assert created.status_code == 201, created.text
    announcement_id = created.json()["id"]
    assert not any(row["id"] == announcement_id for row in client.get("/api/v1/announcements", headers=student).json())
    published = client.post(f"/api/v1/announcements/{announcement_id}/publish", headers=admin)
    assert published.status_code == 200, published.text
    assert any(row["id"] == announcement_id for row in client.get("/api/v1/announcements", headers=student).json())
    assert not any(row["id"] == announcement_id for row in client.get("/api/v1/announcements", headers=lecturer).json())
    student_notifications = client.get("/api/v1/notifications", headers=student).json()
    delivered = [row for row in student_notifications if row["resource_type"] == "announcement" and row["resource_id"] == announcement_id]
    assert len(delivered) == 1 and delivered[0]["notification_type"] == "academic_reminder"
    assert client.patch(f"/api/v1/announcements/{announcement_id}", headers=admin, json={"audience_scope": "lecturer"}).status_code == 409
    updated = client.patch(f"/api/v1/announcements/{announcement_id}", headers=admin, json={"body": "Updated sample reminder."})
    assert updated.status_code == 200 and updated.json()["body"] == "Updated sample reminder."
    assert client.delete(f"/api/v1/announcements/{announcement_id}", headers=admin).status_code == 204
    assert not any(row["id"] == announcement_id for row in client.get("/api/v1/announcements", headers=student).json())
    assert any(row["id"] == announcement_id and row["announcement_status"] == "archived" for row in client.get("/api/v1/announcements/manage", headers=admin).json())


def test_appointment_notifications_rejection_and_student_scope(client: TestClient):
    student = bearer(client, "student@example.org", "student-pass")
    lecturer = bearer(client, "lecturer@example.org", "lecturer-pass")
    start = datetime.now(UTC) + timedelta(days=4)
    created = client.post("/api/v1/appointments", headers=student, json={
        "staff_user_id": 11,
        "department_id": 1,
        "subject": "Sample advising request",
        "scheduled_start": start.isoformat(),
        "scheduled_end": (start + timedelta(minutes=30)).isoformat(),
    })
    assert created.status_code == 201, created.text
    appointment_id = created.json()["id"]
    collision = client.post("/api/v1/appointments", headers=student, json={
        "staff_user_id": 11,
        "subject": "Conflicting sample request",
        "scheduled_start": start.isoformat(),
        "scheduled_end": (start + timedelta(minutes=20)).isoformat(),
    })
    assert collision.status_code == 409
    invalid_time = client.post("/api/v1/appointments", headers=student, json={
        "staff_user_id": 11,
        "subject": "Past sample request",
        "scheduled_start": (datetime.now(UTC) - timedelta(hours=1)).isoformat(),
        "scheduled_end": (datetime.now(UTC) - timedelta(minutes=30)).isoformat(),
    })
    assert invalid_time.status_code == 422
    lecturer_notifications = client.get("/api/v1/notifications", headers=lecturer).json()
    assert any(row["resource_type"] == "appointment" and row["resource_id"] == appointment_id for row in lecturer_notifications)
    visible = client.get("/api/v1/appointments", headers=lecturer)
    assert visible.status_code == 200
    assert next(row for row in visible.json() if row["id"] == appointment_id)["student_name"] == "Test Student"
    rejected = client.patch(f"/api/v1/appointments/{appointment_id}", headers=lecturer, json={
        "appointment_status": "rejected",
        "staff_note": "Please choose another time.",
    })
    assert rejected.status_code == 200 and rejected.json()["appointment_status"] == "rejected"
    student_notifications = client.get("/api/v1/notifications", headers=student).json()
    assert any(row["resource_type"] == "appointment" and row["resource_id"] == appointment_id and row["notification_type"] == "appointment_update" for row in student_notifications)


def test_processing_published_document_stores_embeddings(client: TestClient, monkeypatch, tmp_path):
    from app.core.config import settings
    from app.services import document_ingestion

    monkeypatch.setattr(settings, "document_storage_dir", tmp_path)
    monkeypatch.setattr(settings, "ai_embedding_model", "test-embedding")
    monkeypatch.setattr(document_ingestion, "SessionLocal", client.app.state.testing_session)
    monkeypatch.setattr(document_ingestion, "embed_texts", lambda texts: [[0.25, 0.75] for _ in texts])
    storage_key = "a" * 32 + ".txt"
    (tmp_path / storage_key).write_text("Course registration starts with the student portal.", encoding="utf-8")
    with client.app.state.testing_session() as db:
        db.add(Document(
            id=2,
            department_id=1,
            uploaded_by_user_id=11,
            title="Registration help",
            original_filename="registration.txt",
            storage_key=storage_key,
            mime_type="text/plain",
            file_size_bytes=50,
            document_status="published",
            access_scope="authenticated",
        ))
        db.commit()

    document_ingestion.process_document_background(2)

    with client.app.state.testing_session() as db:
        document = db.get(Document, 2)
        chunk = db.query(DocumentChunk).filter_by(document_id=2).one()
        assert document.processing_status == "ready"
        assert chunk.embedding_vector == [0.25, 0.75]
        assert "student portal" in chunk.chunk_text


def test_authentication_failures(client: TestClient):
    assert client.post("/api/v1/auth/login", json={"identifier": "student@example.org", "password": "wrong"}).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/administrators/users", headers={"Authorization": "Bearer invalid"}).status_code == 401


def registration_payload(email="new-student@example.org", student_id="STU-NEW-1001"):
    return {
        "full_name": "Nana Akua Mensah",
        "student_id": student_id,
        "email": email,
        "phone": "+233241234567",
        "programme_id": 1,
        "academic_level": 2,
        "password": "A-long-test-passphrase-42",
        "confirm_password": "A-long-test-passphrase-42",
    }


def mock_sms(monkeypatch, code="246810"):
    sent = []
    monkeypatch.setattr(auth_routes, "generate_otp", lambda: code)
    monkeypatch.setattr(auth_routes, "send_otp_sms", lambda phone, value, purpose: sent.append((phone, value, purpose)))
    return sent


def mock_mail(monkeypatch, code="246810"):
    sent = []
    monkeypatch.setattr(auth_routes, "generate_otp", lambda: code)
    monkeypatch.setattr(auth_routes, "send_otp_email", lambda email, value, purpose: sent.append((email, value, purpose)))
    return sent


def test_complete_student_registration_verification_and_logout(client: TestClient, monkeypatch):
    sent = mock_mail(monkeypatch)
    payload = registration_payload()
    registered = client.post("/api/v1/auth/register", json=payload)
    assert registered.status_code == 202, registered.text
    assert sent == [(payload["email"], "246810", "email_verification")]

    with client.app.state.testing_session() as db:
        user = db.query(User).filter_by(email=payload["email"]).one()
        student = db.query(Student).filter_by(user_id=user.id).one()
        assignment = db.query(UserRole).filter_by(user_id=user.id).one()
        challenge = db.query(EmailVerification).filter_by(user_id=user.id).one()
        assert user.account_status == "pending"
        assert user.email_verified_at is None
        assert student.student_number == payload["student_id"]
        assert student.current_level == 2
        assert db.get(Role, assignment.role_id).role_code == "student"
        assert verify_password(payload["password"], user.password_hash)
        assert challenge.token_hash != "246810"
        assert otp_matches(payload["email"], "email_verification", "246810", challenge.token_hash)

    unverified_login = client.post("/api/v1/auth/login", json={
        "identifier": payload["email"], "password": payload["password"],
    })
    assert unverified_login.status_code == 403

    invalid = client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "000000"})
    assert invalid.status_code == 400
    verified = client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "246810"})
    assert verified.status_code == 200, verified.text
    assert client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "246810"}).status_code == 400

    login_by_student_id = client.post("/api/v1/auth/login", json={
        "identifier": payload["student_id"], "password": payload["password"],
    })
    assert login_by_student_id.status_code == 200, login_by_student_id.text
    token = login_by_student_id.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_otp_maximum_attempts_and_expiration(client: TestClient, monkeypatch):
    mock_mail(monkeypatch, "135790")
    payload = registration_payload("otp-limit@example.org", "STU-OTP-1002")
    assert client.post("/api/v1/auth/register", json=payload).status_code == 202
    for attempt in range(5):
        response = client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "000000"})
        assert response.status_code == (429 if attempt == 4 else 400)
    assert client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "135790"}).status_code == 400

    sent = mock_mail(monkeypatch, "975310")
    base = datetime.now(UTC).replace(tzinfo=None)
    monkeypatch.setattr(auth_routes, "utc_now", lambda: base)
    expired_payload = registration_payload("otp-expired@example.org", "STU-OTP-1003")
    expired_payload["phone"] = "+233241234568"
    assert client.post("/api/v1/auth/register", json=expired_payload).status_code == 202
    monkeypatch.setattr(auth_routes, "utc_now", lambda: base + timedelta(minutes=11))
    expired = client.post("/api/v1/auth/verify-email", json={"email": expired_payload["email"], "code": sent[-1][1]})
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"]


def test_resend_cooldown_and_password_reset(client: TestClient, monkeypatch):
    codes = iter(["111222", "333444", "555666"])
    sent = []
    monkeypatch.setattr(auth_routes, "generate_otp", lambda: next(codes))
    monkeypatch.setattr(auth_routes, "send_otp_sms", lambda phone, code, purpose: sent.append((phone, code, purpose)))
    sent_mail = []
    monkeypatch.setattr(auth_routes, "send_otp_email", lambda email, code, purpose: sent_mail.append((email, code, purpose)))
    payload = registration_payload("reset-student@example.org", "STU-RESET-1004")
    assert client.post("/api/v1/auth/register", json=payload).status_code == 202

    too_soon = client.post("/api/v1/auth/resend-email-otp", json={"email": payload["email"]})
    assert too_soon.status_code == 202
    assert len(sent_mail) == 1
    with client.app.state.testing_session() as db:
        challenge = db.query(EmailVerification).filter_by(purpose="email_verification").one()
        challenge.created_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=2)
        db.commit()
    assert client.post("/api/v1/auth/resend-email-otp", json={"email": payload["email"]}).status_code == 202
    assert len(sent_mail) == 2
    assert client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "111222"}).status_code == 400
    assert client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "333444"}).status_code == 200

    logged_in = client.post("/api/v1/auth/login", json={"identifier": payload["email"], "password": payload["password"]})
    assert logged_in.status_code == 200
    old_headers = {"Authorization": f"Bearer {logged_in.json()['access_token']}"}
    forgotten = client.post("/api/v1/auth/forgot-password", json={"email": payload["email"]})
    assert forgotten.status_code == 202
    reset = client.post("/api/v1/auth/reset-password", json={
        "email": payload["email"], "code": "555666",
        "new_password": "A-new-test-passphrase-73",
        "confirm_password": "A-new-test-passphrase-73",
    })
    assert reset.status_code == 200, reset.text
    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401
    assert client.post("/api/v1/auth/login", json={"identifier": payload["email"], "password": payload["password"]}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"identifier": payload["email"], "password": "A-new-test-passphrase-73"}).status_code == 200


def test_registration_validation_and_duplicate_guards(client: TestClient, monkeypatch):
    mock_mail(monkeypatch)
    payload = registration_payload("duplicate-check@example.org", "STU-DUP-1005")
    assert client.post("/api/v1/auth/register", json=payload).status_code == 202
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409
    duplicate_student = registration_payload("different@example.org", "STU-DUP-1005")
    assert client.post("/api/v1/auth/register", json=duplicate_student).status_code == 409
    mismatch = registration_payload("mismatch@example.org", "STU-MISMATCH-1")
    mismatch["confirm_password"] = "not-the-same-passphrase"
    assert client.post("/api/v1/auth/register", json=mismatch).status_code == 422


def test_rate_limiter_and_hubtel_sms_delivery(monkeypatch):
    from fastapi import HTTPException

    rate_limiter = InMemoryRateLimiter()
    rate_limiter.check("single-use", 1, 60)
    with pytest.raises(HTTPException) as limited:
        rate_limiter.check("single-use", 1, 60)
    assert limited.value.status_code == 429

    delivered = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return b'{"status": "0"}'

    def fake_urlopen(request, timeout):
        delivered["request"] = request
        delivered["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(sms_service, "urlopen", fake_urlopen)
    monkeypatch.setattr(sms_service.settings, "hubtel_client_id", "test-client")
    monkeypatch.setattr(sms_service.settings, "hubtel_client_secret", "test-secret")
    monkeypatch.setattr(sms_service.settings, "hubtel_sender_id", "STUCampus")
    sms_service.send_otp_sms("+233241234567", "098765", "phone_verification")
    assert delivered["timeout"] == 15
    assert delivered["request"].get_method() == "POST"
    assert b"098765" in delivered["request"].data


def test_student_management_profile_permissions_search_and_admin_updates(client: TestClient):
    student = bearer(client, "student@example.org", "student-pass")
    admin = bearer(client, "admin@example.org", "admin-pass")
    student_profile_url = "/api/v1/students/me"

    profile = client.get(student_profile_url, headers=student)
    assert profile.status_code == 200
    assert profile.json()["student_number"] == "TEST-STUDENT"
    assert profile.json()["programme_name"] == "Test Programme"
    assert profile.json()["department_name"] == "Test Computing"

    updated_profile = client.patch(student_profile_url, headers=student, json={
        "first_name": "Updated", "phone": "+233200000000",
        "student_number": "FORGED-ID", "programme_id": 999, "current_level": 8,
    })
    assert updated_profile.status_code == 200, updated_profile.text
    assert updated_profile.json()["first_name"] == "Updated"
    assert updated_profile.json()["phone"] == "+233200000000"
    assert updated_profile.json()["student_number"] == "TEST-STUDENT"
    assert updated_profile.json()["programme_id"] == 1
    assert updated_profile.json()["current_level"] == 1

    assert client.patch("/api/v1/students/10", headers=student, json={"current_level": 8}).status_code == 403
    assert client.get("/api/v1/students", headers=student).status_code == 403

    found = client.get("/api/v1/students", headers=admin, params={"q": "Updated Student", "academic_level": 1})
    assert found.status_code == 200, found.text
    assert found.json()["total"] == 1
    assert found.json()["items"][0]["user_id"] == 10
    assert client.get("/api/v1/students", headers=admin, params={"account_status": "suspended"}).json()["total"] == 0

    changed = client.patch("/api/v1/students/10", headers=admin, json={
        "student_number": "STU-UPDATED-01", "current_level": 2,
        "enrollment_status": "active", "account_status": "suspended",
    })
    assert changed.status_code == 200, changed.text
    assert changed.json()["student_number"] == "STU-UPDATED-01"
    assert changed.json()["current_level"] == 2
    assert changed.json()["account_status"] == "suspended"

    stats = client.get("/api/v1/students/stats", headers=admin)
    assert stats.status_code == 200, stats.text
    assert stats.json()["total"] == 1
    assert stats.json()["suspended"] == 1
    assert stats.json()["by_programme"][0]["student_count"] == 1


def test_department_admin_student_scope(client: TestClient):
    from app.db.models import Department, Programme

    with client.app.state.testing_session() as db:
        db.add(Lecturer(user_id=14, staff_number="TEST-DEPT-ADMIN", department_id=1, employment_status="active"))
        db.add(Department(id=2, department_code="TEST-OTHER", name="Other Department", is_active=True))
        db.add(Programme(id=2, department_id=2, programme_code="TEST-OTHER-PROG", name="Other Programme", is_active=True))
        db.flush()
        db.add(User(id=20, email="other-student@example.org", password_hash=hash_password("other-pass"), first_name="Other", last_name="Student", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True))
        db.flush()
        student_role = db.query(Role).filter_by(role_code="student").one()
        db.add(UserRole(user_id=20, role_id=student_role.id))
        db.add(Student(user_id=20, student_number="OTHER-STUDENT", programme_id=2, current_level=1, enrollment_status="active"))
        db.commit()

    dept_admin = bearer(client, "department-admin@example.org", "department-pass")
    listed = client.get("/api/v1/students", headers=dept_admin)
    assert listed.status_code == 200, listed.text
    assert [item["user_id"] for item in listed.json()["items"]] == [10]
    assert client.get("/api/v1/students/20", headers=dept_admin).status_code == 404
    assert client.patch("/api/v1/students/20", headers=dept_admin, json={"account_status": "suspended"}).status_code == 404
    assert client.get("/api/v1/students/stats", headers=dept_admin).json()["total"] == 1
    assert client.get("/api/v1/students", headers=dept_admin, params={"department_id": 2}).status_code == 403
    assert client.post("/api/v1/announcements", headers=dept_admin, json={
        "title": "Out of scope", "body": "This should not be global", "audience_scope": "public",
    }).status_code == 403
    scoped_announcement = client.post("/api/v1/announcements", headers=dept_admin, json={
        "department_id": 1, "title": "Sample department notice", "body": "Fictional scoped test notice", "audience_scope": "department",
    })
    assert scoped_announcement.status_code == 201, scoped_announcement.text
    assert client.post(f"/api/v1/announcements/{scoped_announcement.json()['id']}/publish", headers=dept_admin).status_code == 200
    assert any(item["title"] == "Sample department notice" for item in client.get("/api/v1/announcements", headers=bearer(client, "student@example.org", "student-pass")).json())


def test_academic_management_crud_scope_and_department_head(client: TestClient):
    admin = bearer(client, "admin@example.org", "admin-pass")
    student = bearer(client, "student@example.org", "student-pass")

    assert client.post("/api/v1/departments", headers=student, json={"department_code": "NOPE", "name": "Unauthorized"}).status_code == 403
    created_department = client.post("/api/v1/departments", headers=admin, json={
        "department_code": "TEST-ACADEMIC", "name": "Test Academic Department", "description": "Sample department",
    })
    assert created_department.status_code == 201, created_department.text
    department_id = created_department.json()["id"]

    programme = client.post("/api/v1/programmes", headers=admin, json={
        "department_id": department_id, "programme_code": "TEST-ACAD-PROG", "name": "Sample Academic Programme",
        "award_level": "Sample award", "duration_years": 3,
    })
    assert programme.status_code == 201, programme.text
    programme_id = programme.json()["id"]
    course = client.post("/api/v1/courses", headers=admin, json={
        "department_id": department_id, "programme_id": programme_id, "course_code": "TEST-ACAD-101",
        "title": "Sample Academic Course", "credit_units": 3,
    })
    assert course.status_code == 201, course.text
    assert course.json()["programme_id"] == programme_id
    assert client.post("/api/v1/courses", headers=admin, json={
        "department_id": 1, "programme_id": programme_id, "course_code": "TEST-MISMATCH-1", "title": "Mismatch",
    }).status_code == 422
    edited_course = client.patch(f"/api/v1/courses/{course.json()['id']}", headers=admin, json={"title": "Updated Sample Course"})
    assert edited_course.status_code == 200
    assert edited_course.json()["title"] == "Updated Sample Course"

    with client.app.state.testing_session() as db:
        db.add(User(id=30, email="academic-lecturer@example.org", password_hash=hash_password("academic-pass"), first_name="Sample", last_name="Lecturer", account_status="active", email_verified_at=datetime.now(UTC).replace(tzinfo=None), is_sample_data=True))
        db.commit()
    created_lecturer = client.post("/api/v1/lecturers", headers=admin, json={
        "user_id": 30, "staff_number": "SAMPLE-ACAD-30", "department_id": department_id, "job_title": "Sample Lecturer",
    })
    assert created_lecturer.status_code == 201, created_lecturer.text
    assert any(role["role_code"] == "lecturer" for role in created_lecturer.json()["user"]["roles"])
    assigned_head = client.patch(f"/api/v1/departments/{department_id}", headers=admin, json={"head_user_id": 30})
    assert assigned_head.status_code == 200, assigned_head.text
    assert assigned_head.json()["head_user_id"] == 30

    lecturer_headers = bearer(client, "academic-lecturer@example.org", "academic-pass")
    assert client.get("/api/v1/lecturers?department_id=1", headers=lecturer_headers).status_code == 403
    scoped_programme = client.post("/api/v1/programmes", headers=lecturer_headers, json={
        "department_id": department_id, "programme_code": "TEST-HEAD-PROG", "name": "Department Head Sample Programme",
    })
    assert scoped_programme.status_code == 201, scoped_programme.text
    assert client.post("/api/v1/programmes", headers=lecturer_headers, json={
        "department_id": 1, "programme_code": "TEST-OUTSIDE", "name": "Outside Programme",
    }).status_code == 404


def test_document_upload_download_access_and_archive(client: TestClient, monkeypatch, tmp_path):
    from app.core.config import settings

    monkeypatch.setattr(settings, "document_storage_dir", tmp_path)
    student = bearer(client, "student@example.org", "student-pass")
    lecturer = bearer(client, "lecturer@example.org", "lecturer-pass")
    admin = bearer(client, "admin@example.org", "admin-pass")

    upload = client.post("/api/v1/documents", headers=lecturer, data={
        "department_id": "1", "course_id": "1", "title": "Sample protected guide",
        "description": "Fictional document test.", "category": "academic guide", "access_scope": "course",
    }, files={"file": ("guide.txt", b"A sample course guide containing documentation text.", "text/plain")})
    assert upload.status_code == 201, upload.text
    document = upload.json()
    assert document["document_status"] == "pending_review"
    assert document["category"] == "academic guide"
    assert document["file_size_bytes"] > 0
    assert len(document["sha256_checksum"]) == 64
    with client.app.state.testing_session() as db:
        saved_document = db.get(Document, document["id"])
        assert saved_document is not None
        assert (tmp_path / saved_document.storage_key).is_file()
    assert client.get(f"/api/v1/documents/{document['id']}/download", headers=student).status_code == 404

    edit = client.patch(f"/api/v1/documents/{document['id']}", headers=lecturer, json={
        "description": "Updated description", "category": "course material",
    })
    assert edit.status_code == 200, edit.text
    assert edit.json()["description"] == "Updated description"
    assert client.post(f"/api/v1/documents/{document['id']}/publish", headers=lecturer).status_code == 403

    published = client.post(f"/api/v1/documents/{document['id']}/publish", headers=admin)
    assert published.status_code == 200, published.text
    downloaded = client.get(f"/api/v1/documents/{document['id']}/download", headers=student)
    assert downloaded.status_code == 200
    assert downloaded.content == b"A sample course guide containing documentation text."
    assert any(row["id"] == document["id"] for row in client.get("/api/v1/documents", headers=student).json())

    assert client.delete(f"/api/v1/documents/{document['id']}", headers=student).status_code == 403
    assert client.delete(f"/api/v1/documents/{document['id']}", headers=lecturer).status_code == 204
    assert client.get(f"/api/v1/documents/{document['id']}/download", headers=student).status_code == 404
    assert client.get(f"/api/v1/documents/{document['id']}/download", headers=admin).status_code == 200
    history = client.get(f"/api/v1/documents/{document['id']}/history", headers=admin)
    assert history.status_code == 200
    assert {row["action_code"] for row in history.json()} >= {"document.uploaded", "document.updated", "document.published", "document.archived"}
    managed = client.get("/api/v1/documents/manage?document_status=archived", headers=admin)
    assert managed.status_code == 200
    assert managed.json()[0]["id"] == document["id"]


def test_document_upload_validates_type_size_and_permissions(client: TestClient, monkeypatch, tmp_path):
    from io import BytesIO
    from zipfile import ZIP_DEFLATED, ZipFile

    from app.core.config import settings

    monkeypatch.setattr(settings, "document_storage_dir", tmp_path)
    student = bearer(client, "student@example.org", "student-pass")
    admin = bearer(client, "admin@example.org", "admin-pass")

    unauthorized = client.post("/api/v1/documents", headers=student, data={"title": "Not allowed"}, files={
        "file": ("no.txt", b"student upload", "text/plain"),
    })
    assert unauthorized.status_code == 403

    spoofed = client.post("/api/v1/documents", headers=admin, data={"title": "Spoofed PDF", "access_scope": "authenticated"}, files={
        "file": ("bad.pdf", b"not a PDF", "application/pdf"),
    })
    assert spoofed.status_code == 415

    file_size_limit = settings.document_max_upload_bytes
    monkeypatch.setattr(settings, "document_max_upload_bytes", 8)
    too_large = client.post("/api/v1/documents", headers=admin, data={"title": "Oversize text", "access_scope": "authenticated"}, files={
        "file": ("big.txt", b"this is too large", "text/plain"),
    })
    assert too_large.status_code == 413
    monkeypatch.setattr(settings, "document_max_upload_bytes", file_size_limit)

    package = BytesIO()
    with ZipFile(package, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types>wordprocessingml</Types>")
        archive.writestr("word/document.xml", "<document>sample</document>")
    docx = client.post("/api/v1/documents", headers=admin, data={"title": "Sample DOCX", "access_scope": "authenticated"}, files={
        "file": ("sample.docx", package.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    })
    assert docx.status_code == 201, docx.text
    assert docx.json()["mime_type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    pdf = client.post("/api/v1/documents", headers=admin, data={"title": "Sample PDF", "access_scope": "authenticated"}, files={
        "file": ("sample.pdf", b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n", "application/pdf"),
    })
    assert pdf.status_code == 201, pdf.text
    assert pdf.json()["mime_type"] == "application/pdf"


def test_lecturer_analytics_are_scoped_and_role_protected(client: TestClient):
    lecturer_headers = bearer(client, "lecturer@example.org", "lecturer-pass")
    report = client.get("/api/v1/analytics/lecturer-summary", headers=lecturer_headers)
    assert report.status_code == 200, report.text
    assert report.json()["department_active_courses"] == 1
    assert {item["status"] for item in report.json()["appointments_by_status"]} >= {"requested", "confirmed"}

    student_headers = bearer(client, "student@example.org", "student-pass")
    assert client.get("/api/v1/analytics/lecturer-summary", headers=student_headers).status_code == 403


def test_lecturer_registration_requires_email_and_admin_approval(client: TestClient, monkeypatch):
    sent = mock_mail(monkeypatch, "864209")
    payload = {
        "account_type": "lecturer",
        "full_name": "Ama Serwaa Mensah",
        "staff_number": "STU-STAFF-2026",
        "department_id": 1,
        "email": "new-lecturer@example.org",
        "phone": None,
        "password": "A-long-test-passphrase-42",
        "confirm_password": "A-long-test-passphrase-42",
    }
    registered = client.post("/api/v1/auth/register", json=payload)
    assert registered.status_code == 202, registered.text
    assert sent == [(payload["email"], "864209", "email_verification")]
    with client.app.state.testing_session() as db:
        user = db.query(User).filter_by(email=payload["email"]).one()
        assert user.account_status == "pending"
        assert user.lecturer.staff_number == payload["staff_number"]
        assert user.lecturer.employment_status == "inactive"
        assert {role.role_code for role in user.roles} == {"lecturer"}

    verified = client.post("/api/v1/auth/verify-email", json={"email": payload["email"], "code": "864209"})
    assert verified.status_code == 200, verified.text
    assert "approval" in verified.json()["message"].lower()
    assert client.post("/api/v1/auth/login", json={"identifier": payload["email"], "password": payload["password"]}).status_code == 403

    admin = bearer(client, "admin@example.org", "admin-pass")
    with client.app.state.testing_session() as db:
        user_id = db.query(User).filter_by(email=payload["email"]).one().id
    approved = client.patch(f"/api/v1/administrators/users/{user_id}/status", headers=admin, json={"account_status": "active"})
    assert approved.status_code == 200, approved.text
    with client.app.state.testing_session() as db:
        assert db.get(Lecturer, user_id).employment_status == "active"
    assert client.post("/api/v1/auth/login", json={"identifier": payload["email"], "password": payload["password"]}).status_code == 200
