from __future__ import annotations

from dataclasses import dataclass
import io
import math
import os
import shutil
import threading
import time
import fitz  # PyMuPDF
from PIL import Image
import pytesseract

WINDOWS_TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
MAX_IMAGE_DIMENSION = 2400
MAX_OCR_PAGES = 15
MAX_TOTAL_OCR_PIXELS = 40_000_000  # 40 MP total budget across pages
OCR_PAGE_TIMEOUT_SECONDS = 15
MAX_OCR_DOCUMENT_SECONDS = 45.0
MAX_CONCURRENT_OCR_JOBS = 2
OCR_QUEUE_WAIT_SECONDS = 5.0
DEFAULT_RENDER_DPI = 180
LOW_CONFIDENCE_THRESHOLD = 60.0

# Process-local concurrency guard: bounds concurrent OCR jobs per Uvicorn worker process.
_OCR_SEMAPHORE = threading.BoundedSemaphore(MAX_CONCURRENT_OCR_JOBS)


class OCREngineError(Exception):
    """Raised when Tesseract OCR is missing, misconfigured, or cannot read pages."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class OCRResult:
    text: str
    page_count: int
    average_confidence: float
    low_confidence_warning: bool


def configure_tesseract() -> str:
    """Configure pytesseract executable path without requiring PATH changes."""
    if os.path.exists(WINDOWS_TESSERACT_PATH):
        pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT_PATH
        return WINDOWS_TESSERACT_PATH

    found = shutil.which("tesseract")
    if found:
        pytesseract.pytesseract.tesseract_cmd = found
        return found

    raise OCREngineError(
        "Tesseract OCR executable was not found at 'C:\\Program Files\\Tesseract-OCR\\tesseract.exe' or on PATH.",
        status_code=503,
    )


def _render_page_to_pil(page: fitz.Page, dpi: int = DEFAULT_RENDER_DPI) -> Image.Image:
    """Render a PyMuPDF page at controlled resolution to bound memory usage."""
    rect = page.rect
    if rect.width <= 0 or rect.height <= 0:
        raise OCREngineError(
            "PDF page has invalid or zero dimensions.",
            status_code=422,
        )

    zoom = dpi / 72.0
    if rect.width * zoom > MAX_IMAGE_DIMENSION or rect.height * zoom > MAX_IMAGE_DIMENSION:
        max_side = max(rect.width, rect.height, 1.0)
        zoom = MAX_IMAGE_DIMENSION / max_side

    matrix = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=matrix, alpha=False)
    try:
        png_bytes = pix.tobytes("png")
    finally:
        pix = None

    return Image.open(io.BytesIO(png_bytes))


def _reconstruct_text_and_confidence(data: dict) -> tuple[str, list[float]]:
    """Rebuild ordered lines and collect valid word confidence scores from Tesseract data."""
    lines_map: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []

    texts = data.get("text", [])
    confs = data.get("conf", [])
    blocks = data.get("block_num", [])
    pars = data.get("par_num", [])
    lines = data.get("line_num", [])

    for idx, word in enumerate(texts):
        cleaned = (word or "").strip()
        if not cleaned:
            continue

        key = (
            int(blocks[idx]) if idx < len(blocks) else 0,
            int(pars[idx]) if idx < len(pars) else 0,
            int(lines[idx]) if idx < len(lines) else 0,
        )
        lines_map.setdefault(key, []).append(cleaned)

        if idx < len(confs):
            try:
                conf_val = float(confs[idx])
                if math.isfinite(conf_val) and 0.0 <= conf_val <= 100.0:
                    confidences.append(conf_val)
            except (TypeError, ValueError):
                pass

    ordered_lines = [" ".join(words) for _, words in sorted(lines_map.items())]
    return "\n".join(ordered_lines).strip(), confidences


def extract_text_via_ocr(doc: fitz.Document, lang: str = "eng") -> OCRResult:
    """Run Tesseract OCR across all PDF pages with concurrency, memory, and deadline limits."""
    configure_tesseract()

    if len(doc) > MAX_OCR_PAGES:
        raise OCREngineError(
            f"Scanned PDF has {len(doc)} pages, which exceeds the OCR limit of {MAX_OCR_PAGES} pages.",
            status_code=422,
        )

    acquired = _OCR_SEMAPHORE.acquire(timeout=OCR_QUEUE_WAIT_SECONDS)
    if not acquired:
        raise OCREngineError(
            "OCR engine is busy processing other documents. Please try again shortly.",
            status_code=503,
        )

    deadline_at = time.monotonic() + MAX_OCR_DOCUMENT_SECONDS
    page_texts: list[str] = []
    all_confidences: list[float] = []
    total_pixels = 0

    try:
        for page_index in range(len(doc)):
            if deadline_at - time.monotonic() <= 0:
                raise OCREngineError(
                    f"Document-level OCR deadline ({int(MAX_OCR_DOCUMENT_SECONDS)}s) exceeded before page {page_index + 1}.",
                    status_code=504,
                )

            try:
                page = doc[page_index]
                with _render_page_to_pil(page) as img:
                    total_pixels += img.width * img.height
                    if total_pixels > MAX_TOTAL_OCR_PIXELS:
                        raise OCREngineError(
                            "Total rendered image size exceeds OCR memory budget.",
                            status_code=422,
                        )
                    remaining_after_render = deadline_at - time.monotonic()
                    if remaining_after_render <= 0:
                        raise OCREngineError(
                            f"Document-level OCR deadline ({int(MAX_OCR_DOCUMENT_SECONDS)}s) exceeded during rendering of page {page_index + 1}.",
                            status_code=504,
                        )
                    page_timeout = min(float(OCR_PAGE_TIMEOUT_SECONDS), remaining_after_render)
                    data = pytesseract.image_to_data(
                        img,
                        lang=lang,
                        output_type=pytesseract.Output.DICT,
                        timeout=page_timeout,
                    )
            except RuntimeError as exc:
                raise OCREngineError(
                    f"OCR timed out while processing page {page_index + 1}.",
                    status_code=504,
                ) from exc
            except pytesseract.TesseractNotFoundError as exc:
                raise OCREngineError(
                    "Tesseract OCR executable is missing or inaccessible.",
                    status_code=503,
                ) from exc
            except pytesseract.TesseractError as exc:
                msg = str(exc)
                if "Failed loading language" in msg or "Error opening data file" in msg:
                    raise OCREngineError(
                        f"Tesseract language data for '{lang}' is missing. Please install the '{lang}' traineddata pack.",
                        status_code=422,
                    ) from exc
                raise OCREngineError(
                    f"OCR failed while reading page {page_index + 1}: {msg}",
                    status_code=422,
                ) from exc
            except OCREngineError:
                raise
            except Exception as exc:
                raise OCREngineError(
                    f"Unable to render or read page {page_index + 1} for OCR.",
                    status_code=422,
                ) from exc

            page_text, page_confs = _reconstruct_text_and_confidence(data)
            if page_text:
                page_texts.append(page_text)
            all_confidences.extend(page_confs)
    finally:
        _OCR_SEMAPHORE.release()

    combined_text = "\n\n".join(page_texts).strip()
    if not combined_text:
        raise OCREngineError(
            "OCR could not extract readable text from this scanned PDF. The pages may be blank or unreadable.",
            status_code=422,
        )

    avg_conf = (
        round(sum(all_confidences) / len(all_confidences), 1)
        if all_confidences
        else 0.0
    )
    low_conf = avg_conf < LOW_CONFIDENCE_THRESHOLD

    return OCRResult(
        text=combined_text,
        page_count=len(doc),
        average_confidence=avg_conf,
        low_confidence_warning=low_conf,
    )
