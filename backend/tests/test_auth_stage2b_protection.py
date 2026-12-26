from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import fitz

from app.db.database import (
    get_student_preferences,
    init_db,
    insert_notice,
    insert_student_session,
    list_notifications,
)
from app.main import create_app
from app.services.notification_service import create_notifications_for_notice
from app.services.security_config import CSRF_HEADER_NAME, SESSION_COOKIE_NAME
from app.services.session_service import generate_session_token, hash_session_token, revoke_all_sessions
from tests.conftest import DEV_ORIGIN, login_as_admin, register_and_login_student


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


def test_unauthenticated_and_invalid_sessions_rejected(tmp_path):
    db_file = tmp_path / "stage2b_unauth.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as anon:
        # Unauthenticated notice browsing -> 401
        assert anon.get("/api/notices").status_code == 401
        assert anon.get("/api/notices/NR-1").status_code == 401
        assert anon.get("/api/notices/NR-1/versions").status_code == 401
        assert anon.get("/api/notices/NR-1/diff").status_code == 401

        # Unauthenticated notifications & preferences -> 401
        assert anon.get("/api/notifications").status_code == 401
        assert anon.patch("/api/notifications/N-1/read").status_code == 401
        assert anon.post("/api/notifications/mark-all-read").status_code == 401
        assert anon.get("/api/preferences").status_code == 401
        assert anon.put("/api/preferences", json={"categories": ["Academics"]}).status_code == 401

        # Unauthenticated admin routes -> 401
        pdf = _build_pdf(["Dean", "Subject: Test"])
        assert anon.post("/api/notices/upload", files={"file": ("t.pdf", pdf, "application/pdf")}).status_code == 401
        assert anon.post("/api/notices/confirm-match", json={"pendingId": "P-1", "action": "create_new"}).status_code == 401
        assert anon.delete("/api/notices/NR-1").status_code == 401

        # Invalid session token -> 401
        anon.cookies.set(SESSION_COOKIE_NAME, "forged-token-value")
        assert anon.get("/api/notices").status_code == 401
        assert anon.get("/api/notifications").status_code == 401

    # Expired & revoked sessions -> 401 on protected routes
    student_client, _hdrs, student = register_and_login_student(app)
    with student_client:
        assert student_client.get("/api/notices").status_code == 200
        revoke_all_sessions(student["id"], db_path=db_file)
        assert student_client.get("/api/notices").status_code == 401
        assert student_client.get("/api/notifications").status_code == 401

        raw_exp = generate_session_token()
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        insert_student_session(
            session_id="SESS-2B-EXP",
            student_id=student["id"],
            token_hash=hash_session_token(raw_exp),
            expires_at=past,
            created_at=now,
            db_path=db_file,
        )
        student_client.cookies.set(SESSION_COOKIE_NAME, raw_exp)
        assert student_client.get("/api/preferences").status_code == 401


def test_role_based_authorization_student_vs_admin(tmp_path):
    db_file = tmp_path / "stage2b_rbac.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    admin_client, admin_headers = login_as_admin(app, db_file)
    student_client, student_headers, _ = register_and_login_student(app)

    pdf = _build_pdf(["Controller of Examinations", "Subject: Exam Notice 2026-12-28"])

    with admin_client, student_client:
        # Student cannot upload, confirm-match, or delete notices (403)
        assert student_client.post(
            "/api/notices/upload",
            headers=student_headers,
            files={"file": ("s.pdf", pdf, "application/pdf")},
        ).status_code == 403

        assert student_client.post(
            "/api/notices/confirm-match",
            headers=student_headers,
            json={"pendingId": "PEND-1", "action": "create_new"},
        ).status_code == 403

        assert student_client.delete(
            "/api/notices/NR-ANY",
            headers=student_headers,
        ).status_code == 403

        # Admin CAN upload & delete notices (201 / 200)
        up = admin_client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("a.pdf", pdf, "application/pdf")},
        )
        assert up.status_code == 201
        nid = up.json()["id"]

        # Student CAN read notices
        assert student_client.get(f"/api/notices/{nid}").status_code == 200
        assert student_client.get(f"/api/notices/{nid}/versions").status_code == 200

        # Admin CANNOT access student-only notification/preference endpoints (403)
        assert admin_client.get("/api/notifications").status_code == 403
        assert admin_client.post("/api/notifications/mark-all-read", headers=admin_headers).status_code == 403
        assert admin_client.get("/api/preferences").status_code == 403
        assert admin_client.put(
            "/api/preferences",
            headers=admin_headers,
            json={"categories": ["Examinations"]},
        ).status_code == 403

        # Admin CAN delete notice
        assert admin_client.delete(f"/api/notices/{nid}", headers=admin_headers).status_code == 200


def test_student_data_isolation_and_legacy_preservation(tmp_path):
    db_file = tmp_path / "stage2b_isolation.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    # Seed legacy default-student notice + notification before any registration
    legacy_notice = {
        "id": "NR-LEGACY-2B",
        "title": "Legacy Circular",
        "category": "Academics",
        "department": "Dean",
        "publishedAt": "2026-12-01T10:00:00Z",
        "deadline": None,
        "deadlineStatus": "missing_or_uncertain",
        "daysUntilDeadline": None,
        "urgency": "low",
        "version": 1,
        "changeDetected": False,
        "changeSummary": None,
        "changes": [],
        "summary": "Legacy",
        "keyPoints": [],
        "importantDates": [],
        "extractedText": "Legacy text",
        "sourceFile": "legacy.pdf",
        "pageCount": 1,
        "extractionMethod": "pdf_text",
        "ocrConfidence": None,
        "lowConfidenceWarning": False,
        "provenance": {"title": "extracted", "department": "extracted", "category": "inferred", "deadline": "not_found"},
        "isDemo": False,
    }
    insert_notice(legacy_notice, db_file)
    create_notifications_for_notice(legacy_notice, student_id="default-student", db_path=db_file)

    admin_client, admin_headers = login_as_admin(app, db_file)
    stu_a_client, stu_a_headers, stu_a = register_and_login_student(
        app, email="alice@kiit.ac.in", full_name="Alice"
    )
    stu_b_client, stu_b_headers, stu_b = register_and_login_student(
        app, email="bob@kiit.ac.in", full_name="Bob"
    )

    with admin_client, stu_a_client, stu_b_client:
        # Student A subscribes only to Placements; Student B subscribes only to Examinations
        assert stu_a_client.put(
            "/api/preferences",
            headers=stu_a_headers,
            json={"categories": ["Placements"]},
        ).status_code == 200
        assert stu_b_client.put(
            "/api/preferences",
            headers=stu_b_headers,
            json={"categories": ["Examinations"]},
        ).status_code == 200

        # Student A cannot override studentId in body or query
        assert stu_a_client.put(
            "/api/preferences",
            headers=stu_a_headers,
            json={"studentId": stu_b["id"], "categories": ["Events"]},
        ).status_code == 422
        assert stu_a_client.put(
            "/api/preferences",
            headers=stu_a_headers,
            json={"studentId": "default-student", "categories": ["Events"]},
        ).status_code == 422

        # Even if client passes ?student_id=... on GET, session identity is used
        prefs_a = stu_a_client.get(f"/api/preferences?student_id={stu_b['id']}").json()
        assert prefs_a["studentId"] == stu_a["id"]
        assert prefs_a["categories"] == ["Placements"]

        # Admin uploads an Examinations notice -> only Bob receives a notification
        exam_pdf = _build_pdf([
            "Controller of Examinations",
            "Subject: Final Exam Schedule",
            "Last date: 2026-12-29.",
        ])
        assert admin_client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("exam.pdf", exam_pdf, "application/pdf")},
        ).status_code == 201

        notifs_a = stu_a_client.get("/api/notifications").json()
        notifs_b = stu_b_client.get("/api/notifications").json()
        assert notifs_a["count"] == 0
        assert notifs_b["count"] == 1
        bob_notif_id = notifs_b["notifications"][0]["id"]

        # Alice cannot mark Bob's notification as read (404)
        assert stu_a_client.patch(
            f"/api/notifications/{bob_notif_id}/read",
            headers=stu_a_headers,
        ).status_code == 404

        # Bob's notification remains unread
        assert stu_b_client.get("/api/notifications").json()["unreadCount"] == 1

    # Legacy default-student data remains untouched
    assert len(list_notifications("default-student", db_path=db_file)) == 1
    assert get_student_preferences("default-student", db_path=db_file)["studentId"] == "default-student"


def test_csrf_and_origin_required_on_protected_mutations(tmp_path):
    db_file = tmp_path / "stage2b_csrf.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    admin_client, admin_headers = login_as_admin(app, db_file)
    student_client, student_headers, _ = register_and_login_student(app)

    pdf = _build_pdf(["Dean of Academic Affairs", "Subject: CSRF Test Notice"])

    with admin_client, student_client:
        # Missing CSRF token rejected (403) on student & admin mutations
        assert student_client.put(
            "/api/preferences",
            headers={"Origin": DEV_ORIGIN},
            json={"categories": ["Academics"]},
        ).status_code == 403

        assert student_client.post(
            "/api/notifications/mark-all-read",
            headers={"Origin": DEV_ORIGIN},
        ).status_code == 403

        assert admin_client.post(
            "/api/notices/upload",
            headers={"Origin": DEV_ORIGIN},
            files={"file": ("c.pdf", pdf, "application/pdf")},
        ).status_code == 403

        # Invalid CSRF token rejected (403)
        assert student_client.put(
            "/api/preferences",
            headers={"Origin": DEV_ORIGIN, CSRF_HEADER_NAME: "bad-csrf"},
            json={"categories": ["Academics"]},
        ).status_code == 403

        # Untrusted Origin rejected (403) even with valid CSRF token
        assert admin_client.post(
            "/api/notices/upload",
            headers={"Origin": "https://evil.example.com", CSRF_HEADER_NAME: admin_headers[CSRF_HEADER_NAME]},
            files={"file": ("c.pdf", pdf, "application/pdf")},
        ).status_code == 403

        # Valid Origin + CSRF succeeds
        up = admin_client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("c.pdf", pdf, "application/pdf")},
        )
        assert up.status_code == 201
        nid = up.json()["id"]

        assert student_client.put(
            "/api/preferences",
            headers=student_headers,
            json={"categories": ["Academics"]},
        ).status_code == 200

        assert admin_client.delete(f"/api/notices/{nid}", headers=admin_headers).status_code == 200
