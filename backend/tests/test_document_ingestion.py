from zipfile import ZIP_DEFLATED, ZipFile

from app.core.config import settings
from app.services import document_ingestion


def test_extract_txt_docx_and_chunk(tmp_path):
    text_file = tmp_path / "guide.txt"
    text_file.write_text("  Course registration\r\n\r\nSubmit the approved form.  ", encoding="utf-8")
    assert document_ingestion.extract_pages(text_file, "text/plain")[0][1].startswith("  Course registration")

    docx_file = tmp_path / "guide.docx"
    with ZipFile(docx_file, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>Attachment process details.</w:t></w:r></w:p></w:body></w:document>",
        )
    assert "Attachment process details." in document_ingestion.extract_pages(
        docx_file, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )[0][1]

    original_size = settings.ai_chunk_chars
    original_overlap = settings.ai_chunk_overlap
    settings.ai_chunk_chars = 300
    settings.ai_chunk_overlap = 40
    try:
        chunks = document_ingestion.chunk_text("Paragraph one. " * 80, 3)
    finally:
        settings.ai_chunk_chars = original_size
        settings.ai_chunk_overlap = original_overlap
    assert len(chunks) > 1
    assert all(page == 3 and len(text) <= 300 for page, text in chunks)
