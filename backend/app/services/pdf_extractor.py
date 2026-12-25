from dataclasses import dataclass
import fitz  # PyMuPDF

from app.services.ocr_service import OCREngineError, extract_text_via_ocr

MAX_PDF_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PDF_PAGES = 25
ALLOWED_MIME_TYPES = {"application/pdf", "application/x-pdf", ""}
MIN_SELECTABLE_TEXT_CHARS = 20


class PDFValidationError(Exception):
    """Raised when an uploaded file fails validation or extraction."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class ExtractedPDF:
    text: str
    page_count: int
    filename: str
    extraction_method: str = "pdf_text"
    ocr_confidence: float | None = None
    low_confidence_warning: bool = False


def extract_text_from_pdf(
    file_bytes: bytes,
    filename: str,
    content_type: str | None = None,
) -> ExtractedPDF:
    """Validate an uploaded PDF and extract text via PyMuPDF, falling back to OCR if needed.

    Never executes uploaded content. Rejects non-PDF, empty, >5MB,
    and corrupted PDFs with clear error messages.
    """
    safe_name = (filename or "").strip()
    if not safe_name.lower().endswith(".pdf"):
        raise PDFValidationError(
            "Only PDF files (.pdf) are supported in this version.",
            status_code=400,
        )

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime and normalized_mime not in ALLOWED_MIME_TYPES:
        raise PDFValidationError(
            f"Unsupported content type '{normalized_mime}'. Please upload a valid PDF.",
            status_code=400,
        )

    if not file_bytes or len(file_bytes) == 0:
        raise PDFValidationError(
            "The uploaded PDF file is empty (0 bytes).",
            status_code=400,
        )

    if len(file_bytes) > MAX_PDF_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise PDFValidationError(
            f"File size ({size_mb:.2f} MB) exceeds the 5 MB limit.",
            status_code=413,
        )

    if not file_bytes.lstrip().startswith(b"%PDF-"):
        raise PDFValidationError(
            "Invalid PDF document: missing PDF header signature.",
            status_code=400,
        )

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFValidationError(
            "Unable to read PDF document. The file may be corrupted or encrypted.",
            status_code=400,
        ) from exc

    try:
        if doc.needs_pass:
            raise PDFValidationError(
                "Password-protected PDFs are not supported. Please upload an unlocked PDF.",
                status_code=422,
            )

        page_count = len(doc)
        if page_count == 0:
            raise PDFValidationError(
                "The PDF document contains no pages.",
                status_code=422,
            )
        if page_count > MAX_PDF_PAGES:
            raise PDFValidationError(
                f"PDF has {page_count} pages, which exceeds the maximum limit of {MAX_PDF_PAGES} pages.",
                status_code=422,
            )

        pages_text: list[str] = []
        for page in doc:
            page_text = page.get_text("text") or ""
            if page_text.strip():
                pages_text.append(page_text.strip())

        combined_text = "\n\n".join(pages_text).strip()
        non_ws_len = len("".join(combined_text.split()))

        # First choice: normal PyMuPDF selectable text extraction
        if non_ws_len >= MIN_SELECTABLE_TEXT_CHARS:
            return ExtractedPDF(
                text=combined_text,
                page_count=page_count,
                filename=safe_name,
                extraction_method="pdf_text",
                ocr_confidence=None,
                low_confidence_warning=False,
            )

        # Fallback: scanned/image-only PDF -> local Tesseract OCR
        try:
            ocr_result = extract_text_via_ocr(doc, lang="eng")
        except OCREngineError as exc:
            raise PDFValidationError(exc.message, status_code=exc.status_code) from exc

        return ExtractedPDF(
            text=ocr_result.text,
            page_count=ocr_result.page_count,
            filename=safe_name,
            extraction_method="ocr",
            ocr_confidence=ocr_result.average_confidence,
            low_confidence_warning=ocr_result.low_confidence_warning,
        )
    finally:
        doc.close()
