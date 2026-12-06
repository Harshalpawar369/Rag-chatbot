import io

import pytest
from docx import Document as DocxDocument
from google.genai import errors as genai_errors

from app.core.errors import BUSY_MESSAGE, classify
from app.services.extract import UnsupportedFile, chunk_text, extract_text


def make_docx(text: str) -> bytes:
    d = DocxDocument()
    d.add_paragraph(text)
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Item", "Price"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_txt_md_csv():
    assert "hello" in extract_text("a.txt", b"hello world")
    assert "# Title" in extract_text("a.md", b"# Title\nbody")
    assert "a,b" in extract_text("a.csv", b"a,b\n1,2")
    assert "caf\u00e9" in extract_text("a.txt", "caf\u00e9".encode("cp1252"))  # non-UTF8 fallback


def test_docx_paragraphs_and_tables():
    out = extract_text("report.docx", make_docx("Quarterly summary"))
    assert "Quarterly summary" in out and "Item | Price" in out


@pytest.mark.parametrize("name,data", [
    ("virus.exe", b"MZ"), ("noext", b"hi"), ("fake.pdf", b"<script>"), ("fake.docx", b"hello"),
    ("bin.txt", b"abc\x00\x01\x02"),
])
def test_rejects_unsupported_or_fake_files(name, data):
    with pytest.raises(UnsupportedFile):
        extract_text(name, data)


def test_chunks_end_on_word_boundaries():
    chunks = chunk_text("lorem " * 800, size=500, overlap=50)
    assert len(chunks) > 5 and all(len(c) <= 500 and not c.startswith("orem") for c in chunks)


def test_classify_busy_and_timeout():
    busy = genai_errors.ServerError(503, {"error": {"message": "high demand", "status": "UNAVAILABLE"}})
    assert classify(busy) == ("busy", BUSY_MESSAGE)
    assert classify(TimeoutError())[0] == "timeout"
    assert classify(RuntimeError("boom"))[0] == "error"
