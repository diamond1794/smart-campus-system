import hashlib
import logging
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from pypdf import PdfReader
from sqlalchemy import select

from app.core.ai_provider import AIProviderError, embed_texts
from app.core.config import settings
from app.core.document_storage import resolve_storage_key
from app.db.models import Document, DocumentChunk
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract_pages(path: Path, mime_type: str) -> list[tuple[int | None, str]]:
    if mime_type == "application/pdf":
        reader = PdfReader(path)
        return [(index + 1, page.extract_text() or "") for index, page in enumerate(reader.pages)]
    if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        with zipfile.ZipFile(path) as archive:
            root = ElementTree.fromstring(archive.read("word/document.xml"))
        paragraphs = []
        for paragraph in root.iter(f"{WORD_NS}p"):
            text = "".join(node.text or "" for node in paragraph.iter(f"{WORD_NS}t")).strip()
            if text:
                paragraphs.append(text)
        return [(None, "\n".join(paragraphs))]
    if mime_type == "text/plain":
        return [(None, path.read_text(encoding="utf-8-sig"))]
    raise ValueError("Unsupported document format")


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\t\f\v ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def chunk_text(text: str, page_number: int | None = None) -> list[tuple[int | None, str]]:
    text = clean_text(text)
    size = max(300, settings.ai_chunk_chars)
    overlap = min(max(settings.ai_chunk_overlap, 0), size // 2)
    result = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = max(text.rfind("\n", start + size // 2, end), text.rfind(". ", start + size // 2, end))
            if boundary > start:
                end = boundary + (1 if text[boundary] == "\n" else 2)
        piece = text[start:end].strip()
        if piece:
            result.append((page_number, piece))
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return result


def process_document_background(document_id: int) -> None:
    with SessionLocal() as db:
        document = db.get(Document, document_id)
        if document is None or document.document_status != "published":
            return
        document.processing_status = "processing"
        document.processing_error = None
        db.commit()
        storage_key = document.storage_key
        mime_type = document.mime_type

    try:
        pages = extract_pages(resolve_storage_key(storage_key), mime_type)
        chunks = [chunk for page, text in pages for chunk in chunk_text(text, page)]
        if not chunks:
            raise ValueError("No readable text was found in the document")
        vectors: list[list[float]] = []
        chunk_texts = [text for _, text in chunks]
        for offset in range(0, len(chunk_texts), 64):
            vectors.extend(embed_texts(chunk_texts[offset : offset + 64]))
        with SessionLocal() as db:
            document = db.get(Document, document_id)
            if document is None or document.document_status != "published":
                return
            old_chunks = list(db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == document_id)))
            if old_chunks:
                from app.db.models import MessageCitation

                cited_ids = set(db.scalars(select(MessageCitation.document_chunk_id).where(
                    MessageCitation.document_chunk_id.in_([chunk.id for chunk in old_chunks])
                )))
                if cited_ids:
                    raise ValueError("This document has chat citations and cannot be reprocessed")
                for old in old_chunks:
                    db.delete(old)
                db.flush()
            for index, ((page, text), vector) in enumerate(zip(chunks, vectors, strict=True)):
                db.add(DocumentChunk(
                    document_id=document_id,
                    chunk_index=index,
                    page_number=page,
                    chunk_text=text,
                    text_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    embedding_provider="openai-compatible",
                    embedding_model=settings.ai_embedding_model,
                    embedding_vector=vector,
                ))
            document.processing_status = "ready"
            document.processing_error = None
            db.commit()
    except Exception as error:
        logger.exception("Document processing failed document_id=%s", document_id)
        safe_message = str(error) if isinstance(error, (ValueError, AIProviderError)) else "Document processing failed; check server logs."
        with SessionLocal() as db:
            document = db.get(Document, document_id)
            if document is not None:
                document.processing_status = "failed"
                document.processing_error = safe_message[:500]
                db.commit()
