import fitz

from app.db.database import init_db
from app.main import create_app
from tests.conftest import login_as_admin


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


def test_upload_list_get_and_delete_notice(tmp_path):
    db_file = tmp_path / "test_notices.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    client, admin_headers = login_as_admin(app, db_file)
    with client:
        # Initially empty
        list_resp = client.get("/api/notices")
        assert list_resp.status_code == 200
        assert list_resp.json()["count"] == 0

        # Upload a real PDF
        pdf_bytes = _build_pdf([
            "Controller of Examinations",
            "Subject: End-Semester Examination Form Verification",
            "Students must submit signed forms on or before 2026-12-19.",
        ])
        upload_resp = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("exam_form.pdf", pdf_bytes, "application/pdf")},
        )
        assert upload_resp.status_code == 201
        created = upload_resp.json()
        notice_id = created["id"]
        assert created["category"] == "Examinations"
        assert created["department"] == "Controller of Examinations"
        assert created["deadline"] == "2026-12-19T17:00:00Z"

        # List returns 1
        list_after = client.get("/api/notices")
        assert list_after.status_code == 200
        assert list_after.json()["count"] == 1

        # Get by ID
        get_resp = client.get(f"/api/notices/{notice_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == notice_id

        # Delete by ID
        del_resp = client.delete(f"/api/notices/{notice_id}", headers=admin_headers)
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True

        # Confirm deleted
        get_missing = client.get(f"/api/notices/{notice_id}")
        assert get_missing.status_code == 404


def test_upload_invalid_file_returns_400(tmp_path):
    db_file = tmp_path / "test_invalid.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    client, admin_headers = login_as_admin(app, db_file)
    with client:
        resp = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("not_a_pdf.txt", b"plain text", "text/plain")},
        )
        assert resp.status_code == 400
        assert "Only PDF files" in resp.json()["detail"]
