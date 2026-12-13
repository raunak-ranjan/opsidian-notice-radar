import fitz
import pytest

from app.services.pdf_extractor import (
    MAX_PDF_SIZE_BYTES,
    PDFValidationError,
    extract_text_from_pdf,
)


def make_text_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line)
        y += 18
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_blank_pdf() -> bytes:
    doc = fitz.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_extract_valid_pdf_text():
    pdf_bytes = make_text_pdf([
        "Controller of Examinations",
        "Subject: End-Semester Practical Viva Schedule",
        "Last date to submit project report: 2026-12-20",
    ])
    result = extract_text_from_pdf(pdf_bytes, "exam_viva.pdf", "application/pdf")
    assert result.page_count == 1
    assert result.filename == "exam_viva.pdf"
    assert "End-Semester Practical Viva Schedule" in result.text
    assert "2026-12-20" in result.text


def test_reject_non_pdf_extension():
    with pytest.raises(PDFValidationError) as exc:
        extract_text_from_pdf(b"hello world", "notes.txt", "text/plain")
    assert exc.value.status_code == 400
    assert "Only PDF files" in exc.value.message


def test_reject_empty_file():
    with pytest.raises(PDFValidationError) as exc:
        extract_text_from_pdf(b"", "empty.pdf", "application/pdf")
    assert exc.value.status_code == 400
    assert "empty" in exc.value.message.lower()


def test_reject_oversized_pdf():
    oversized = b"%PDF-1.4\n" + b"0" * (MAX_PDF_SIZE_BYTES + 10)
    with pytest.raises(PDFValidationError) as exc:
        extract_text_from_pdf(oversized, "huge.pdf", "application/pdf")
    assert exc.value.status_code == 413
    assert "5 MB" in exc.value.message


def test_reject_corrupted_pdf():
    with pytest.raises(PDFValidationError) as exc:
        extract_text_from_pdf(b"%PDF-1.4\ncorrupted-bytes", "broken.pdf", "application/pdf")
    assert exc.value.status_code == 400


def test_reject_scanned_or_blank_pdf_with_ocr_message():
    blank_pdf = make_blank_pdf()
    with pytest.raises(PDFValidationError) as exc:
        extract_text_from_pdf(blank_pdf, "scanned.pdf", "application/pdf")
    assert exc.value.status_code == 422
    assert "OCR is not supported yet" in exc.value.message
