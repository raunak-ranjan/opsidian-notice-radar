from unittest.mock import patch
from fastapi.testclient import TestClient
import fitz

from app.db.database import init_db
from app.main import create_app


def _build_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line)
        y += 18
    data = doc.tobytes()
    doc.close()
    return data


def _build_image_pdf(lines: list[str]) -> bytes:
    out_doc = fitz.open()
    tmp_doc = fitz.open()
    tmp_page = tmp_doc.new_page()
    y = 90
    for line in lines:
        tmp_page.insert_text((72, y), line, fontsize=14)
        y += 26
    pix = tmp_page.get_pixmap(dpi=150, alpha=False)
    png_bytes = pix.tobytes("png")
    rect = tmp_page.rect
    tmp_doc.close()

    img_page = out_doc.new_page(width=rect.width, height=rect.height)
    img_page.insert_image(rect, stream=png_bytes)
    pdf_bytes = out_doc.tobytes(deflate=True)
    out_doc.close()
    return pdf_bytes


def test_preferences_get_update_and_validation(tmp_path):
    db_file = tmp_path / "prefs_api.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # 1. Default preferences
        r_get = client.get("/api/preferences")
        assert r_get.status_code == 200
        prefs = r_get.json()
        assert prefs["studentId"] == "default-student"
        assert "Examinations" in prefs["categories"]
        assert prefs["inAppEnabled"] is True

        # 2. Update preferences
        r_put = client.put(
            "/api/preferences",
            json={
                "categories": ["Examinations", "Placements"],
                "departments": ["Controller of Examinations"],
                "courseKeywords": ["B.Tech"],
                "semesterKeywords": ["5th Semester"],
                "importantOnly": True,
                "inAppEnabled": True,
            },
        )
        assert r_put.status_code == 200
        updated = r_put.json()
        assert updated["categories"] == ["Examinations", "Placements"]
        assert updated["importantOnly"] is True
        assert updated["courseKeywords"] == ["B.Tech"]

        # 3. Invalid preference payload (invalid category)
        r_bad = client.put(
            "/api/preferences",
            json={"categories": ["NotACategory"]},
        )
        assert r_bad.status_code == 422


def test_notifications_lifecycle_read_unread_and_404(tmp_path):
    db_file = tmp_path / "notif_api_lifecycle.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # Upload two notices to create two notifications
        pdf1 = _build_pdf([
            "Controller of Examinations",
            "Subject: Theory Exam Timetable 2026",
            "Last date to register: 2026-12-28.",
        ])
        pdf2 = _build_pdf([
            "Training & Placement Cell",
            "Subject: Summer Internship Hiring 2027",
            "Students must apply by 2026-12-29.",
        ])
        assert client.post("/api/notices/upload", files={"file": ("n1.pdf", pdf1, "application/pdf")}).status_code == 201
        assert client.post("/api/notices/upload", files={"file": ("n2.pdf", pdf2, "application/pdf")}).status_code == 201

        # Fetch all notifications
        r_all = client.get("/api/notifications")
        assert r_all.status_code == 200
        body = r_all.json()
        assert body["count"] == 2
        assert body["unreadCount"] == 2

        first_id = body["notifications"][0]["id"]

        # Mark one as read
        r_read = client.patch(f"/api/notifications/{first_id}/read")
        assert r_read.status_code == 200
        assert r_read.json()["isRead"] is True

        # Unread-only filtering
        r_unread = client.get("/api/notifications?unread_only=true")
        assert r_unread.status_code == 200
        assert r_unread.json()["count"] == 1
        assert r_unread.json()["unreadCount"] == 1

        # Invalid notification ID -> 404
        r_missing = client.patch("/api/notifications/NOTIF-DOES-NOT-EXIST/read")
        assert r_missing.status_code == 404

        # Mark all read
        r_mark_all = client.post("/api/notifications/mark-all-read")
        assert r_mark_all.status_code == 200
        assert r_mark_all.json()["markedCount"] == 1

        r_after = client.get("/api/notifications?unread_only=true")
        assert r_after.json()["count"] == 0
        assert r_after.json()["unreadCount"] == 0


def test_upload_revision_confirm_match_and_important_change_notifications(tmp_path):
    db_file = tmp_path / "notif_api_flows.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # 1. New upload -> new_notice
        pdf_v1 = _build_pdf([
            "Controller of Examinations",
            "Subject: Practical Examination Schedule",
            "Last date to submit lab file: 2026-12-27.",
            "Students must bring signed manual.",
        ])
        r1 = client.post("/api/notices/upload", files={"file": ("v1.pdf", pdf_v1, "application/pdf")})
        assert r1.status_code == 201
        nid = r1.json()["id"]

        # 2. Revised upload -> notice_revised + important_change (deadline changed)
        pdf_v2 = _build_pdf([
            "Controller of Examinations",
            "Subject: Practical Examination Schedule (Revised)",
            "Last date to submit lab file: 2026-12-30.",
            "Students must upload scanned code online.",
        ])
        r2 = client.post("/api/notices/upload", files={"file": ("v2.pdf", pdf_v2, "application/pdf")})
        assert r2.status_code == 201
        assert r2.json()["id"] == nid

        notifs = client.get("/api/notifications").json()["notifications"]
        triggers = {n["triggerType"] for n in notifs}
        assert {"new_notice", "notice_revised", "important_change"}.issubset(triggers)

        # 3. Uncertain match -> confirm-match (create_new) -> new_notice
        pdf_maybe = _build_pdf([
            "Controller of Examinations",
            "Subject: Practical Lab Assessment Guidelines",
            "Last date to register for slot: 2026-12-31.",
        ])
        r3 = client.post("/api/notices/upload", files={"file": ("maybe.pdf", pdf_maybe, "application/pdf")})
        assert r3.status_code == 202
        pending_id = r3.json()["pendingId"]

        # Confirming with create_new creates notification only after persistence
        r_confirm = client.post(
            "/api/notices/confirm-match",
            json={"pendingId": pending_id, "action": "create_new"},
        )
        assert r_confirm.status_code == 201
        new_id = r_confirm.json()["id"]
        all_notifs = client.get("/api/notifications").json()["notifications"]
        assert any(n["noticeId"] == new_id and n["triggerType"] == "new_notice" for n in all_notifs)


def test_ocr_low_confidence_notification_and_dedupe(tmp_path):
    db_file = tmp_path / "notif_api_ocr.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    scanned = _build_image_pdf([["Controller of Examinations", "Subject: Blurry Notice", "Last date: 2026-12-29."]])
    mock_data = {
        "text": ["Controller", "of", "Examinations", "Subject:", "Blurry", "Notice", "Last", "date:", "2026-12-29."],
        "conf": ["40", "42", "45", "50", "35", "40", "48", "44", "51"],
        "block_num": [1] * 9,
        "par_num": [1] * 9,
        "line_num": [1, 1, 1, 2, 2, 2, 3, 3, 3],
    }

    with patch("app.services.ocr_service.pytesseract.image_to_data", return_value=mock_data):
        with TestClient(app) as client:
            resp = client.post("/api/notices/upload", files={"file": ("blurry.pdf", scanned, "application/pdf")})
            assert resp.status_code == 201
            nid = resp.json()["id"]

            notifs = client.get("/api/notifications").json()["notifications"]
            ocr_notifs = [n for n in notifs if n["noticeId"] == nid and n["triggerType"] == "ocr_low_confidence"]
            assert len(ocr_notifs) == 1
            assert ocr_notifs[0]["severity"] == "warning"

            # Repeated processing for same notice/version does not duplicate
            from app.services.notification_service import create_notifications_for_notice
            dup = create_notifications_for_notice(resp.json(), db_path=db_file)
            assert dup == []


def test_notification_service_failure_does_not_fail_upload(tmp_path):
    db_file = tmp_path / "notif_api_resilience.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    pdf = _build_pdf([
        "Dean of Academic Affairs",
        "Subject: Spring 2027 Course Registration",
        "Last date: 2026-12-30.",
    ])

    with patch(
        "app.main.create_notifications_for_notice",
        side_effect=RuntimeError("simulated notification failure"),
    ):
        with TestClient(app) as client:
            resp = client.post("/api/notices/upload", files={"file": ("resilient.pdf", pdf, "application/pdf")})
            assert resp.status_code == 201
            nid = resp.json()["id"]
            assert client.get(f"/api/notices/{nid}").status_code == 200
