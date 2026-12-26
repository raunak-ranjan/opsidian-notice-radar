from unittest.mock import patch
from fastapi.testclient import TestClient
import fitz
import pytest

from app.db.database import init_db
from app.main import create_app
from app.services.pdf_extractor import PDFValidationError, extract_text_from_pdf
from tests.conftest import login_as_admin


def _build_image_only_pdf(pages_lines: list[list[str]], dpi: int = 150) -> bytes:
    """Create a real scanned-style PDF containing only rasterized page images (no selectable text)."""
    out_doc = fitz.open()
    for lines in pages_lines:
        tmp_doc = fitz.open()
        tmp_page = tmp_doc.new_page()
        y = 90
        for line in lines:
            tmp_page.insert_text((72, y), line, fontsize=14)
            y += 26
        pix = tmp_page.get_pixmap(dpi=dpi, alpha=False)
        png_bytes = pix.tobytes("png")
        rect = tmp_page.rect
        tmp_doc.close()

        img_page = out_doc.new_page(width=rect.width, height=rect.height)
        img_page.insert_image(rect, stream=png_bytes)

    pdf_bytes = out_doc.tobytes(deflate=True)
    out_doc.close()
    return pdf_bytes


def test_normal_text_pdf_skips_ocr():
    doc = fitz.open()
    p = doc.new_page()
    p.insert_text((72, 72), "Controller of Examinations\nSubject: Normal Text PDF Notice 2026-12-20")
    pdf_bytes = doc.tobytes()
    doc.close()

    result = extract_text_from_pdf(pdf_bytes, "normal.pdf", "application/pdf")
    assert result.extraction_method == "pdf_text"
    assert result.ocr_confidence is None
    assert result.low_confidence_warning is False


def test_real_tesseract_ocr_on_scanned_pdf():
    scanned_pdf = _build_image_only_pdf([
        [
            "Controller of Examinations",
            "Subject: Scanned End-Semester Viva Schedule",
            "Last date to submit lab file: 2026-12-21.",
            "Students must carry their ID card.",
        ]
    ])

    # Confirm the PDF has zero selectable text before OCR
    check_doc = fitz.open(stream=scanned_pdf, filetype="pdf")
    assert check_doc[0].get_text("text").strip() == ""
    check_doc.close()

    result = extract_text_from_pdf(scanned_pdf, "scanned_viva.pdf", "application/pdf")
    assert result.extraction_method == "ocr"
    assert result.page_count == 1
    assert result.ocr_confidence is not None
    assert result.ocr_confidence > 0
    assert "Examinations" in result.text
    assert "2026-12-21" in result.text


def test_multipage_scanned_pdf_preserves_page_order():
    scanned_pdf = _build_image_only_pdf([
        ["Page One Header", "Controller of Examinations"],
        ["Page Two Details", "Last date to register: 2026-12-25."],
    ])
    result = extract_text_from_pdf(scanned_pdf, "multipage_scan.pdf", "application/pdf")
    assert result.extraction_method == "ocr"
    assert result.page_count == 2
    idx_one = result.text.find("Page One")
    idx_two = result.text.find("Page Two")
    assert idx_one != -1 and idx_two != -1 and idx_one < idx_two


def test_low_confidence_ocr_flagged(tmp_path):
    scanned_pdf = _build_image_only_pdf([
        ["Controller of Examinations", "Subject: Blurry Circular", "Last date: 2026-12-22."]
    ])
    mock_data = {
        "text": ["Controller", "of", "Examinations", "Subject:", "Blurry", "Circular", "Last", "date:", "2026-12-22."],
        "conf": ["42", "38", "45", "50", "35", "40", "48", "44", "51"],
        "block_num": [1] * 9,
        "par_num": [1] * 9,
        "line_num": [1, 1, 1, 2, 2, 2, 3, 3, 3],
    }

    db_file = tmp_path / "ocr_low_conf.db"
    init_db(db_file)
    app = create_app(db_path=db_file)
    client, admin_headers = login_as_admin(app, db_file)

    with patch("app.services.ocr_service.pytesseract.image_to_data", return_value=mock_data):
        with client:
            resp = client.post(
                "/api/notices/upload",
                headers=admin_headers,
                files={"file": ("blurry.pdf", scanned_pdf, "application/pdf")},
            )
            assert resp.status_code == 201
            data = resp.json()
            assert data["extractionMethod"] == "ocr"
            assert data["lowConfidenceWarning"] is True
            assert data["ocrConfidence"] < 60.0
            assert data["provenance"]["title"] == "ocr_low_confidence"


def test_missing_tesseract_handled_gracefully():
    scanned_pdf = _build_image_only_pdf([["Some Scanned Text"]])
    with patch("app.services.ocr_service.os.path.exists", return_value=False), \
         patch("app.services.ocr_service.shutil.which", return_value=None):
        with pytest.raises(PDFValidationError) as exc:
            extract_text_from_pdf(scanned_pdf, "scanned.pdf", "application/pdf")
        assert exc.value.status_code == 503
        assert "Tesseract OCR executable" in exc.value.message


def test_ocr_initial_and_revised_upload_with_change_detection(tmp_path):
    db_file = tmp_path / "ocr_versions.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    scan_v1 = _build_image_only_pdf([
        [
            "Controller of Examinations",
            "Subject: Scanned Practical Exam Notice",
            "Last date to submit lab file: 2026-12-19.",
            "Students must carry their signed manual.",
        ]
    ])
    scan_v2 = _build_image_only_pdf([
        [
            "Controller of Examinations",
            "Subject: Scanned Practical Exam Notice (Revised)",
            "Last date to submit lab file: 2026-12-24.",
            "Students must upload scanned code online.",
        ]
    ])

    client, admin_headers = login_as_admin(app, db_file)
    with client:
        r1 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("scan_v1.pdf", scan_v1, "application/pdf")},
        )
        assert r1.status_code == 201
        v1 = r1.json()
        assert v1["extractionMethod"] == "ocr"
        assert v1["version"] == 1
        nid = v1["id"]

        r2 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("scan_v2.pdf", scan_v2, "application/pdf")},
            data={"target_notice_id": nid},
        )
        assert r2.status_code == 201
        v2 = r2.json()
        assert v2["id"] == nid
        assert v2["version"] == 2
        assert v2["extractionMethod"] == "ocr"
        assert v2["changeDetected"] is True
        assert any(
            c["changeType"] == "deadline"
            and c["previous"] == "2026-12-19"
            and c["updated"] == "2026-12-24"
            for c in v2["changes"]
        )

        hist = client.get(f"/api/notices/{nid}/versions").json()
        assert len(hist["versions"]) == 2
        assert hist["versions"][0]["extractionMethod"] == "ocr"
        assert hist["versions"][1]["extractionMethod"] == "ocr"


def test_rejects_excessive_page_count():
    doc = fitz.open()
    for _ in range(26):
        doc.new_page()
    pdf_bytes = doc.tobytes(deflate=True)
    doc.close()

    with pytest.raises(PDFValidationError) as exc:
        extract_text_from_pdf(pdf_bytes, "too_many_pages.pdf", "application/pdf")
    assert exc.value.status_code == 422
    assert "exceeds the maximum limit" in exc.value.message


def test_ocr_timeout_returns_504():
    scanned_pdf = _build_image_only_pdf([["Controller of Examinations"]])
    with patch(
        "app.services.ocr_service.pytesseract.image_to_data",
        side_effect=RuntimeError("Tesseract process timeout"),
    ):
        with pytest.raises(PDFValidationError) as exc:
            extract_text_from_pdf(scanned_pdf, "slow.pdf", "application/pdf")
        assert exc.value.status_code == 504
        assert "timed out" in exc.value.message.lower()


def test_ocr_total_pixel_budget_enforced():
    scanned_pdf = _build_image_only_pdf([["Page 1"], ["Page 2"]])
    with patch("app.services.ocr_service.MAX_TOTAL_OCR_PIXELS", 1000):
        with pytest.raises(PDFValidationError) as exc:
            extract_text_from_pdf(scanned_pdf, "huge_pixels.pdf", "application/pdf")
        assert exc.value.status_code == 422
        assert "memory budget" in exc.value.message.lower()


def test_ocr_confidence_excludes_invalid_and_blank_pages():
    from app.services.ocr_service import _reconstruct_text_and_confidence

    text_blank, confs_blank = _reconstruct_text_and_confidence(
        {"text": ["", "   "], "conf": ["-1", "-1"], "block_num": [1, 1], "par_num": [1, 1], "line_num": [1, 1]}
    )
    assert text_blank == ""
    assert confs_blank == []

    text_valid, confs_valid = _reconstruct_text_and_confidence(
        {
            "text": ["", "Notice", "2026", "bad"],
            "conf": ["-1", "90", "80", "150"],
            "block_num": [1, 1, 1, 1],
            "par_num": [1, 1, 1, 1],
            "line_num": [1, 1, 1, 1],
        }
    )
    assert text_valid == "Notice 2026 bad"
    assert confs_valid == [90.0, 80.0]


def test_sqlite_migration_idempotent_on_legacy_db(tmp_path):
    import sqlite3
    from app.db.database import get_notice_by_id, get_notice_versions

    legacy_db = tmp_path / "legacy_m3.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.execute(
        """
        CREATE TABLE notices (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            department TEXT NOT NULL,
            published_at TEXT NOT NULL,
            deadline TEXT,
            deadline_status TEXT NOT NULL,
            days_until_deadline INTEGER,
            urgency TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            change_detected INTEGER NOT NULL DEFAULT 0,
            change_summary TEXT,
            changes_json TEXT NOT NULL DEFAULT '[]',
            summary TEXT NOT NULL,
            key_points_json TEXT NOT NULL DEFAULT '[]',
            important_dates_json TEXT NOT NULL DEFAULT '[]',
            extracted_text TEXT NOT NULL,
            source_file TEXT NOT NULL,
            page_count INTEGER NOT NULL,
            provenance_json TEXT NOT NULL,
            is_demo INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        INSERT INTO notices (
            id, title, category, department, published_at, deadline,
            deadline_status, days_until_deadline, urgency, version,
            change_detected, change_summary, changes_json, summary,
            key_points_json, important_dates_json, extracted_text,
            source_file, page_count, provenance_json, is_demo
        ) VALUES (
            'NR-LEGACY-1', 'Legacy Notice', 'Academics', 'Dean', '2026-12-01T00:00:00Z',
            NULL, 'missing_or_uncertain', NULL, 'low', 1, 0, NULL, '[]',
            'Legacy summary', '[]', '[]', 'Legacy text', 'legacy.pdf', 1,
            '{"title":"extracted","department":"extracted","category":"inferred","deadline":"not_found"}', 0
        )
        """
    )
    conn.commit()
    conn.close()

    # Repeated init_db() calls must succeed idempotently and preserve legacy record
    init_db(legacy_db)
    init_db(legacy_db)

    notice = get_notice_by_id("NR-LEGACY-1", legacy_db)
    assert notice is not None
    assert notice["extractionMethod"] == "pdf_text"
    assert notice["ocrConfidence"] is None
    assert notice["lowConfidenceWarning"] is False

    versions, _ = get_notice_versions("NR-LEGACY-1", legacy_db)
    assert len(versions) == 1
    assert versions[0]["extractionMethod"] == "pdf_text"


def test_ocr_document_deadline_exceeded_returns_504_and_releases_semaphore():
    from app.services import ocr_service

    scanned_pdf = _build_image_only_pdf([["Page 1"], ["Page 2"]])
    # Ticks: deadline_at(100), page1 pre-render(101), page1 post-render(102), page2 pre-render(150 -> expired)
    ticks = iter([100.0, 101.0, 102.0, 150.0])

    with patch("app.services.ocr_service.time.monotonic", side_effect=lambda: next(ticks)), \
         patch(
             "app.services.ocr_service.pytesseract.image_to_data",
             return_value={"text": ["Page", "1"], "conf": ["95", "95"], "block_num": [1, 1], "par_num": [1, 1], "line_num": [1, 1]},
         ):
        with pytest.raises(PDFValidationError) as exc:
            extract_text_from_pdf(scanned_pdf, "deadline_exceeded.pdf", "application/pdf")
        assert exc.value.status_code == 504
        assert "document-level ocr deadline" in exc.value.message.lower()

    # Verify semaphore was released after failure
    acquired = ocr_service._OCR_SEMAPHORE.acquire(blocking=False)
    assert acquired is True
    ocr_service._OCR_SEMAPHORE.release()


def test_ocr_deadline_includes_rendering_time():
    from app.services import ocr_service

    scanned_pdf = _build_image_only_pdf([["Page 1"]])
    # Ticks: deadline_at(100), pre-render(101), post-render(146 -> rendering itself exhausted 45s budget)
    ticks = iter([100.0, 101.0, 146.0])

    with patch("app.services.ocr_service.time.monotonic", side_effect=lambda: next(ticks)), \
         patch("app.services.ocr_service.pytesseract.image_to_data") as mock_tess:
        with pytest.raises(PDFValidationError) as exc:
            extract_text_from_pdf(scanned_pdf, "slow_render.pdf", "application/pdf")
        assert exc.value.status_code == 504
        assert "during rendering" in exc.value.message.lower()
        mock_tess.assert_not_called()

    acquired = ocr_service._OCR_SEMAPHORE.acquire(blocking=False)
    assert acquired is True
    ocr_service._OCR_SEMAPHORE.release()


def test_ocr_concurrency_limit_returns_503_when_busy():
    scanned_pdf = _build_image_only_pdf([["Busy Test"]])
    with patch("app.services.ocr_service._OCR_SEMAPHORE") as mock_sem:
        mock_sem.acquire.return_value = False
        with pytest.raises(PDFValidationError) as exc:
            extract_text_from_pdf(scanned_pdf, "busy.pdf", "application/pdf")
        assert exc.value.status_code == 503
        assert "busy" in exc.value.message.lower()
        mock_sem.release.assert_not_called()

