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


def test_initial_upload_and_high_confidence_revision_preserves_versions(tmp_path):
    db_file = tmp_path / "m3_revision.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    client, admin_headers = login_as_admin(app, db_file)
    with client:
        # 1. Initial notice upload (v1)
        pdf_v1 = _build_pdf([
            "Controller of Examinations",
            "Subject: End-Semester Theory Examination Schedule",
            "Last date to register: 2026-12-18.",
            "CS-301 exam scheduled at 02:00 PM in Hall A.",
            "Students must carry their signed admit card.",
            "Students must report 15 minutes before the exam.",
        ])
        r1 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("exam_v1.pdf", pdf_v1, "application/pdf")},
        )
        assert r1.status_code == 201
        v1_data = r1.json()
        notice_id = v1_data["id"]
        assert v1_data["version"] == 1
        assert v1_data["changeDetected"] is False

        # 2. Upload revised notice with matching title & department (v2)
        pdf_v2 = _build_pdf([
            "Controller of Examinations",
            "Subject: End-Semester Theory Examination Schedule (Revised)",
            "Last date to register: 2026-12-21.",
            "CS-301 exam scheduled at 09:30 AM in Hall B.",
            "Students must carry their signed admit card.",
            "Students must upload lab clearance certificate online.",
        ])
        r2 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("exam_v2.pdf", pdf_v2, "application/pdf")},
        )
        assert r2.status_code == 201
        v2_data = r2.json()
        assert v2_data["id"] == notice_id
        assert v2_data["version"] == 2
        assert v2_data["changeDetected"] is True
        assert v2_data["deadline"] == "2026-12-21T17:00:00Z"

        # 3. Verify version history preserves both v1 and v2
        hist_resp = client.get(f"/api/notices/{notice_id}/versions")
        assert hist_resp.status_code == 200
        hist = hist_resp.json()
        assert hist["currentVersion"] == 2
        assert len(hist["versions"]) == 2
        assert hist["versions"][0]["version"] == 2
        assert hist["versions"][1]["version"] == 1
        assert "Hall A" in hist["versions"][1]["extractedText"]
        assert "Hall B" in hist["versions"][0]["extractedText"]

        # 4. Verify diff endpoint detects deadline, schedule, and added/removed instructions
        diff_resp = client.get(
            f"/api/notices/{notice_id}/diff?from_version=1&to_version=2"
        )
        assert diff_resp.status_code == 200
        diff = diff_resp.json()
        changes = diff["changes"]
        assert any(
            c["changeType"] == "deadline"
            and c["previous"] == "2026-12-18"
            and c["updated"] == "2026-12-21"
            for c in changes
        )
        assert any(c["changeType"] == "schedule" for c in changes)
        assert any(
            c["changeType"] == "instruction" and "report 15 minutes" in c["previous"]
            for c in changes
        )
        assert any(
            c["changeType"] == "instruction" and "lab clearance" in c["updated"]
            for c in changes
        )


def test_uncertain_match_requires_confirmation_and_supports_merge_or_reject(tmp_path):
    db_file = tmp_path / "m3_confirm.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    client, admin_headers = login_as_admin(app, db_file)
    with client:
        # Initial notice
        pdf_orig = _build_pdf([
            "Training & Placement Cell",
            "Subject: Campus Internship Recruitment Drive 2027",
            "Eligible students must submit resume by 2026-12-20.",
            "Minimum CGPA 7.5 required for software engineering roles.",
        ])
        r1 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("tnp_orig.pdf", pdf_orig, "application/pdf")},
        )
        assert r1.status_code == 201
        orig_id = r1.json()["id"]

        # Ambiguous/partial match: same department, partially overlapping title/topic
        pdf_maybe = _build_pdf([
            "Training & Placement Cell",
            "Subject: Software Engineering Internship Assessment Guidelines",
            "Eligible students must register by 2026-12-22.",
            "Bring laptop and resume for technical interview round.",
        ])
        r2 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("tnp_maybe.pdf", pdf_maybe, "application/pdf")},
        )
        assert r2.status_code == 202
        pending = r2.json()
        assert pending["status"] == "confirmation_required"
        assert len(pending["candidates"]) >= 1
        assert pending["candidates"][0]["noticeId"] == orig_id

        # Reject match -> save as separate new notice
        reject_resp = client.post(
            "/api/notices/confirm-match",
            headers=admin_headers,
            json={"pendingId": pending["pendingId"], "action": "create_new"},
        )
        assert reject_resp.status_code == 201
        new_notice = reject_resp.json()
        assert new_notice["id"] != orig_id
        assert new_notice["version"] == 1

        # Upload another partial match and confirm merge into orig_id
        pdf_maybe_2 = _build_pdf([
            "Training & Placement Cell",
            "Subject: Campus Internship Drive Eligibility Update",
            "Eligible students must submit resume by 2026-12-23.",
            "Minimum CGPA 7.0 required for software engineering roles.",
        ])
        r3 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("tnp_update.pdf", pdf_maybe_2, "application/pdf")},
        )
        assert r3.status_code == 202
        pending_2 = r3.json()

        merge_resp = client.post(
            "/api/notices/confirm-match",
            headers=admin_headers,
            json={
                "pendingId": pending_2["pendingId"],
                "action": "merge",
                "targetNoticeId": orig_id,
            },
        )
        assert merge_resp.status_code == 201
        merged = merge_resp.json()
        assert merged["id"] == orig_id
        assert merged["version"] == 2
        assert merged["changeDetected"] is True
        assert merged["deadline"] == "2026-12-23T17:00:00Z"


def test_ambiguous_date_change_marked_uncertain(tmp_path):
    db_file = tmp_path / "m3_uncertain_date.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    client, admin_headers = login_as_admin(app, db_file)
    with client:
        pdf_1 = _build_pdf([
            "Dean of Academic Affairs",
            "Subject: Spring Semester Orientation Notice",
            "Event scheduled on 2026-12-20. Last date to RSVP: 2026-12-18.",
        ])
        r1 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("orient_v1.pdf", pdf_1, "application/pdf")},
        )
        assert r1.status_code == 201
        nid = r1.json()["id"]

        # Revised version removes explicit deadline cue and leaves multiple dates
        pdf_2 = _build_pdf([
            "Dean of Academic Affairs",
            "Subject: Spring Semester Orientation Notice (Revised)",
            "Sessions on 2026-12-22 and 2026-12-23 in Main Auditorium.",
        ])
        r2 = client.post(
            "/api/notices/upload",
            headers=admin_headers,
            files={"file": ("orient_v2.pdf", pdf_2, "application/pdf")},
            data={"target_notice_id": nid},
        )
        assert r2.status_code == 201
        v2 = r2.json()
        assert v2["deadlineStatus"] == "missing_or_uncertain"
        deadline_changes = [
            c for c in v2["changes"] if c["changeType"] == "deadline"
        ]
        assert len(deadline_changes) >= 1
        assert deadline_changes[0]["confidence"] == "uncertain"
