import io
import re
import zipfile
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.core.config import settings

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}
STORAGE_KEY_PATTERN = re.compile(r"^[a-f0-9]{32}\.(pdf|docx|txt)$")


def storage_root() -> Path:
    root = Path(settings.document_storage_dir).expanduser()
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[3] / root
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root


def validate_content(extension: str, content: bytes) -> str:
    if not content:
        raise HTTPException(400, "The uploaded file is empty")
    if extension == ".pdf":
        if not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
            raise HTTPException(415, "The file content is not a valid PDF")
    elif extension == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                names = set(archive.namelist())
                total_uncompressed = sum(item.file_size for item in archive.infolist())
                document = archive.getinfo("word/document.xml")
                content_types = archive.read("[Content_Types].xml")
                if total_uncompressed > 100 * 1024 * 1024 or document.file_size > 20 * 1024 * 1024:
                    raise HTTPException(413, "The DOCX expands beyond the allowed size")
                if "[Content_Types].xml" not in names or b"wordprocessingml" not in content_types:
                    raise HTTPException(415, "The file content is not a valid DOCX document")
        except (zipfile.BadZipFile, KeyError, OSError):
            raise HTTPException(415, "The file content is not a valid DOCX document") from None
    elif extension == ".txt":
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(415, "Text files must use UTF-8 encoding") from None
        if "\x00" in decoded:
            raise HTTPException(415, "Text files cannot contain binary data")
    return ALLOWED_TYPES[extension]


async def read_and_store(upload: UploadFile) -> tuple[str, str, int, str]:
    original_filename = (upload.filename or "").replace("\\", "/").split("/")[-1].strip()
    extension = Path(original_filename).suffix.lower()
    if extension not in ALLOWED_TYPES:
        raise HTTPException(415, "Only PDF, DOCX, and TXT documents are accepted")

    pieces: list[bytes] = []
    size = 0
    max_size = settings.document_max_upload_bytes
    while piece := await upload.read(1024 * 1024):
        size += len(piece)
        if size > max_size:
            raise HTTPException(413, f"File exceeds the {max_size // (1024 * 1024)} MB upload limit")
        pieces.append(piece)
    content = b"".join(pieces)
    mime_type = validate_content(extension, content)
    storage_key = f"{uuid4().hex}{extension}"
    destination = storage_root() / storage_key
    try:
        with destination.open("xb") as stored_file:
            stored_file.write(content)
    except OSError:
        destination.unlink(missing_ok=True)
        raise HTTPException(500, "The document could not be saved") from None
    return storage_key, original_filename[:255], size, mime_type


def resolve_storage_key(storage_key: str) -> Path:
    if not STORAGE_KEY_PATTERN.fullmatch(storage_key):
        raise HTTPException(404, "Document file not found")
    root = storage_root()
    candidate = (root / storage_key).resolve()
    if candidate.parent != root or not candidate.is_file():
        raise HTTPException(404, "Document file not found")
    return candidate


def remove_storage_key(storage_key: str) -> None:
    path = resolve_storage_key(storage_key)
    path.unlink(missing_ok=True)
