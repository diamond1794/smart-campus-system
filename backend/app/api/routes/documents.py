from datetime import UTC, datetime
from hashlib import sha256

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    get_optional_user,
    record_audit,
    require_roles,
)
from app.core.document_access import can_manage, can_read
from app.core.document_storage import read_and_store, resolve_storage_key
from app.db.models import AuditLog, Course, Department, Document, User
from app.db.session import get_db
from app.schemas import DocumentHistoryOut, DocumentMetadataUpdate, DocumentOut
from app.services.document_ingestion import process_document_background

router = APIRouter(prefix="/documents", tags=["documents"])
CONTENT_ROLES = ("lecturer", "department_admin", "student_support_officer", "system_admin")
MANAGER_ROLES = ("lecturer", "department_admin", "student_support_officer", "system_admin")
ACCESS_SCOPES = {"public", "authenticated", "department", "course", "restricted"}


def check_upload_permissions(
    actor: User,
    department_id: int | None,
    course_id: int | None,
    access_scope: str,
    db: Session,
) -> int | None:
    roles = {role.role_code for role in actor.roles}
    if access_scope not in ACCESS_SCOPES:
        raise HTTPException(422, "Choose a valid document access scope")
    if course_id is not None:
        course = db.get(Course, course_id)
        if course is None or not course.is_active:
            raise HTTPException(422, "Select an active course")
        if department_id is not None and department_id != course.department_id:
            raise HTTPException(422, "The course and department must match")
        department_id = course.department_id
    if access_scope == "course" and course_id is None:
        raise HTTPException(422, "Course access requires a course")
    if access_scope == "department" and department_id is None:
        raise HTTPException(422, "Department access requires a department")
    if department_id is not None:
        department = db.get(Department, department_id)
        if department is None or not department.is_active:
            raise HTTPException(422, "Select an active department")

    if "system_admin" in roles or "student_support_officer" in roles:
        return department_id
    if actor.lecturer is None:
        raise HTTPException(403, "A lecturer profile is required for department document access")
    if department_id != actor.lecturer.department_id:
        raise HTTPException(403, "You may only upload to your assigned department")
    if access_scope not in {"department", "course", "restricted"}:
        raise HTTPException(403, "Only an administrator can publish campus-wide document permissions")
    return department_id


def check_manage_permission(actor: User, document: Document) -> None:
    if not can_manage(actor, document):
        raise HTTPException(404, "Document not found")


@router.get("/manage", response_model=list[DocumentOut])
def manage_documents(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    category: str | None = Query(default=None, max_length=80),
    document_status: str | None = Query(default=None, pattern="^(pending_review|published|rejected|archived)$"),
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*MANAGER_ROLES)),
):
    roles = {role.role_code for role in actor.roles}
    stmt = select(Document)
    if "system_admin" not in roles:
        if "department_admin" in roles and actor.lecturer is not None:
            stmt = stmt.where(Document.department_id == actor.lecturer.department_id)
        else:
            stmt = stmt.where(Document.uploaded_by_user_id == actor.id)
    if category:
        stmt = stmt.where(Document.category == category)
    if document_status:
        stmt = stmt.where(Document.document_status == document_status)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Document.title.ilike(pattern), Document.description.ilike(pattern), Document.original_filename.ilike(pattern)))
    return list(db.scalars(stmt.order_by(Document.created_at.desc()).limit(limit)))


@router.get("", response_model=list[DocumentOut])
def list_documents(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    category: str | None = Query(default=None, max_length=80),
    department_id: int | None = Query(default=None, gt=0),
    limit: int = Query(100, ge=1, le=250),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    stmt = select(Document).where(Document.document_status == "published")
    if category:
        stmt = stmt.where(Document.category == category)
    if department_id is not None:
        stmt = stmt.where(Document.department_id == department_id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Document.title.ilike(pattern), Document.description.ilike(pattern), Document.original_filename.ilike(pattern)))
    candidates = db.scalars(stmt.order_by(Document.title).limit(min(limit * 4, 1000))).all()
    return [document for document in candidates if can_read(user, document, db)][:limit]


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=2, max_length=255),
    category: str = Form("general", min_length=2, max_length=80, pattern=r"^[A-Za-z0-9 _/-]+$"),
    description: str | None = Form(default=None, max_length=10000),
    department_id: int | None = Form(default=None, gt=0),
    course_id: int | None = Form(default=None, gt=0),
    access_scope: str = Form("department"),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*CONTENT_ROLES)),
):
    department_id = check_upload_permissions(actor, department_id, course_id, access_scope, db)
    storage_key, original_filename, file_size, mime_type = await read_and_store(file)
    document = Document(
        department_id=department_id,
        course_id=course_id,
        uploaded_by_user_id=actor.id,
        title=title.strip(),
        description=description.strip() if description else None,
        category=category.strip(),
        original_filename=original_filename,
        storage_key=storage_key,
        mime_type=mime_type,
        file_size_bytes=file_size,
        sha256_checksum=sha256(resolve_storage_key(storage_key).read_bytes()).hexdigest(),
        document_status="pending_review",
        access_scope=access_scope,
    )
    db.add(document)
    try:
        db.flush()
        record_audit(db, actor.id, "document.uploaded", "document", document.id, {
            "original_filename": original_filename,
            "file_size_bytes": file_size,
            "sha256_checksum": document.sha256_checksum,
            "category": document.category,
        })
        db.commit()
    except Exception as error:
        db.rollback()
        resolve_storage_key(storage_key).unlink(missing_ok=True)
        if isinstance(error, IntegrityError):
            raise HTTPException(409, "Document metadata conflicts with an existing record") from None
        raise
    db.refresh(document)
    return document


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    document = db.get(Document, document_id)
    if document is None or not can_read(user, document, db):
        raise HTTPException(404, "Document not found")
    return document


@router.get("/{document_id}/history", response_model=list[DocumentHistoryOut])
def document_history(document_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    check_manage_permission(actor, document)
    rows = db.scalars(select(AuditLog).where(
        AuditLog.entity_type == "document", AuditLog.entity_id == document_id,
    ).order_by(AuditLog.created_at.desc()).limit(100)).all()
    return [
        {"action_code": row.action_code, "actor_user_id": row.actor_user_id, "created_at": row.created_at, "details": row.details}
        for row in rows
    ]


@router.get("/{document_id}/download")
def download_document(document_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    document = db.get(Document, document_id)
    if document is None or not can_read(user, document, db):
        raise HTTPException(404, "Document not found")
    path = resolve_storage_key(document.storage_key)
    if user is not None:
        record_audit(db, user.id, "document.downloaded", "document", document.id)
        db.commit()
    safe_filename = "".join(char if char.isprintable() and char not in "\r\n" else "_" for char in document.original_filename)
    return FileResponse(path, media_type=document.mime_type, filename=safe_filename, content_disposition_type="attachment")


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: int,
    payload: DocumentMetadataUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*CONTENT_ROLES)),
):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    check_manage_permission(actor, document)
    changes = payload.model_dump(exclude_unset=True)
    department_id = changes.get("department_id", document.department_id)
    course_id = changes.get("course_id", document.course_id)
    access_scope = changes.get("access_scope", document.access_scope)
    department_id = check_upload_permissions(actor, department_id, course_id, access_scope, db)
    changes["department_id"] = department_id
    for key, value in changes.items():
        setattr(document, key, value)
    record_audit(db, actor.id, "document.updated", "document", document.id, {"fields": list(payload.model_fields_set)})
    db.commit()
    db.refresh(document)
    return document


@router.post("/{document_id}/publish", response_model=DocumentOut)
def publish_document(document_id: int, db: Session = Depends(get_db), actor: User = Depends(require_roles("department_admin", "student_support_officer", "system_admin"))):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    roles = {role.role_code for role in actor.roles}
    if "system_admin" not in roles and "student_support_officer" not in roles:
        if actor.lecturer is None or document.department_id != actor.lecturer.department_id:
            raise HTTPException(404, "Document not found")
    if document.document_status != "pending_review":
        raise HTTPException(409, "Only documents awaiting review can be published")
    document.document_status = "published"
    document.published_at = datetime.now(UTC).replace(tzinfo=None)
    record_audit(db, actor.id, "document.published", "document", document.id)
    db.commit()
    db.refresh(document)
    return document


@router.post("/{document_id}/process", response_model=DocumentOut, status_code=202)
def process_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("department_admin", "student_support_officer", "system_admin")),
):
    document = db.get(Document, document_id)
    roles = {role.role_code for role in actor.roles}
    if document is None or (
        "system_admin" not in roles
        and "student_support_officer" not in roles
        and (actor.lecturer is None or document.department_id != actor.lecturer.department_id)
    ):
        raise HTTPException(404, "Document not found")
    if document.document_status != "published":
        raise HTTPException(409, "Only published documents can be prepared for the assistant")
    if document.processing_status == "processing":
        raise HTTPException(409, "Document processing is already in progress")
    document.processing_status = "processing"
    document.processing_error = None
    record_audit(db, actor.id, "document.processing_started", "document", document.id)
    db.commit()
    db.refresh(document)
    background_tasks.add_task(process_document_background, document.id)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_document(document_id: int, db: Session = Depends(get_db), actor: User = Depends(require_roles(*CONTENT_ROLES))):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    check_manage_permission(actor, document)
    if document.document_status == "archived":
        return None
    document.document_status = "archived"
    document.published_at = None
    record_audit(db, actor.id, "document.archived", "document", document.id)
    db.commit()
    return None
