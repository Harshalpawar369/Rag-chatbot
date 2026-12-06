"""Turn an uploaded file into plain text, then into overlapping chunks.

Supported: PDF, DOCX, TXT, MD, CSV. The type is decided by extension AND verified
against the file's bytes, never by the browser-supplied content type.
"""
import io
import os
import zipfile

import pymupdf
from docx import Document as DocxDocument

SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".csv"}
SUPPORTED_LABEL = "PDF, DOCX, TXT, MD, CSV"
MAX_PAGES = 300
MAX_UNZIPPED_BYTES = 50 * 1024 * 1024  # guards against zip bombs inside .docx


class UnsupportedFile(ValueError):
    pass


def detect_kind(filename: str, data: bytes) -> str:
    ext = os.path.splitext(filename.lower())[1]
    if ext not in SUPPORTED:
        raise UnsupportedFile(ext or "no extension")
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise UnsupportedFile("not a real PDF")
        return "pdf"
    if ext == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise UnsupportedFile("not a real DOCX")
        return "docx"
    if b"\x00" in data[:4096]:
        raise UnsupportedFile("binary data in a text file")
    return "text"


def _pdf(data: bytes) -> str:
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if doc.page_count > MAX_PAGES:
            raise ValueError("too many pages")
        return "\n".join(page.get_text() for page in doc)


def _docx(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED_BYTES:
            raise ValueError("document expands too large")
        if "word/document.xml" not in z.namelist():
            raise UnsupportedFile("not a real DOCX")
    doc = DocxDocument(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def extract_text(filename: str, data: bytes) -> str:
    kind = detect_kind(filename, data)
    return {"pdf": _pdf, "docx": _docx, "text": _text}[kind](data)


def chunk_text(text: str, size: int = 1000, overlap: int = 150) -> list[str]:
    """Overlapping windows that prefer to end on a space so words aren't cut in half."""
    text = " ".join(text.split())
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start + size // 2, end)
            if cut != -1:
                end = cut
        chunk = text[start:end].strip()
        if len(chunk) > 40:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks
