from unittest.mock import patch

from app.db.database import (
    delete_notice,
    get_connection,
    get_notice_by_id,
    get_student_preferences,
    init_db,
    insert_notice,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    upsert_student_preferences,
)
from app.services.notification_service import create_notifications_for_notice


def _sample_notice(
    notice_id: str = "NR-TEST-1",
    version: int = 1,
    category: str = "Examinations",
    department: str = "Controller of Examinations",
    urgency: str = "medium",
    title: str = "B.Tech 5th Semester Exam Schedule",
    extracted_text: str = "B.Tech CSE 5th Semester theory exams begin Dec 20.",
    changes: list[dict] | None = None,
    change_summary: str | None = None,
    low_confidence: bool = False,
    ocr_confidence: float | None = None,
) -> dict:
    return {
        "id": notice_id,
        "title": title,
        "category": category,
        "department": department,
        "publishedAt": "2026-12-25T10:00:00Z",
        "deadline": "2026-12-28T17:00:00Z",
        "deadlineStatus": "urgent" if urgency == "high" else "upcoming",
        "daysUntilDeadline": 3,
        "urgency": urgency,
        "version": version,
        "changeDetected": bool(changes),
        "changeSummary": change_summary,
        "changes": changes or [],
        "summary": "Theory examination circular for B.Tech students.",
        "keyPoints": ["Carry admit card"],
        "importantDates": [],
        "extractedText": extracted_text,
        "sourceFile": "exam.pdf",
        "pageCount": 1,
        "extractionMethod": "ocr" if low_confidence else "pdf_text",
        "ocrConfidence": ocr_confidence,
        "lowConfidenceWarning": low_confidence,
        "provenance": {
            "title": "extracted",
            "department": "extracted",
            "category": "inferred",
            "deadline": "extracted",
        },
        "isDemo": False,
    }


def test_db_init_and_repeated_init_idempotent(tmp_path):
    db_file = tmp_path / "notif_init.db"
    init_db(db_file)
    init_db(db_file)

    with get_connection(db_file) as conn:
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        indexes = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        fk_status = conn.execute("PRAGMA foreign_keys").fetchone()[0]

    assert "student_preferences" in tables
    assert "notifications" in tables
    assert "idx_notifications_student_read_created" in indexes
    assert "idx_notifications_notice_id" in indexes
    assert fk_status == 1


def test_default_preferences_creation(tmp_path):
    db_file = tmp_path / "prefs_default.db"
    init_db(db_file)

    prefs = get_student_preferences(db_path=db_file)
    assert prefs["studentId"] == "default-student"
    assert set(prefs["categories"]) == {
        "Academics",
        "Examinations",
        "Placements",
        "Events",
        "Scholarships",
        "Administration",
    }
    assert prefs["departments"] == []
    assert prefs["courseKeywords"] == []
    assert prefs["semesterKeywords"] == []
    assert prefs["importantOnly"] is False
    assert prefs["inAppEnabled"] is True


def test_category_filtering(tmp_path):
    db_file = tmp_path / "cat_filter.db"
    init_db(db_file)
    upsert_student_preferences({"categories": ["Placements"]}, db_path=db_file)

    n_exam = _sample_notice(notice_id="NR-EXAM-1", category="Examinations")
    n_place = _sample_notice(notice_id="NR-PLC-1", category="Placements")
    insert_notice(n_exam, db_file)
    insert_notice(n_place, db_file)

    assert create_notifications_for_notice(n_exam, db_path=db_file) == []
    created = create_notifications_for_notice(n_place, db_path=db_file)
    assert len(created) == 1
    assert created[0]["noticeId"] == "NR-PLC-1"


def test_course_and_semester_keyword_matching(tmp_path):
    db_file = tmp_path / "kw_filter.db"
    init_db(db_file)
    upsert_student_preferences(
        {
            "courseKeywords": ["B.Tech"],
            "semesterKeywords": ["5th Semester"],
        },
        db_path=db_file,
    )

    match_notice = _sample_notice(
        notice_id="NR-KW-1",
        title="B.Tech 5th Semester Theory Schedule",
    )
    mismatch_notice = _sample_notice(
        notice_id="NR-KW-2",
        title="MBA 1st Semester Orientation",
        extracted_text="Welcome session for MBA 1st semester.",
    )
    insert_notice(match_notice, db_file)
    insert_notice(mismatch_notice, db_file)

    assert len(create_notifications_for_notice(match_notice, db_path=db_file)) == 1
    assert create_notifications_for_notice(mismatch_notice, db_path=db_file) == []


def test_important_only_filtering(tmp_path):
    db_file = tmp_path / "important_only.db"
    init_db(db_file)
    upsert_student_preferences({"importantOnly": True}, db_path=db_file)

    ordinary = _sample_notice(notice_id="NR-ORD-1", urgency="medium")
    urgent = _sample_notice(notice_id="NR-URG-1", urgency="high")
    insert_notice(ordinary, db_file)
    insert_notice(urgent, db_file)

    assert create_notifications_for_notice(ordinary, db_path=db_file) == []
    created = create_notifications_for_notice(urgent, db_path=db_file)
    assert len(created) == 1
    assert created[0]["severity"] == "urgent"


def test_disabled_in_app_notifications(tmp_path):
    db_file = tmp_path / "disabled_in_app.db"
    init_db(db_file)
    upsert_student_preferences({"inAppEnabled": False}, db_path=db_file)

    notice = _sample_notice(notice_id="NR-DIS-1", urgency="high")
    insert_notice(notice, db_file)

    assert create_notifications_for_notice(notice, db_path=db_file) == []
    assert list_notifications(db_path=db_file) == []


def test_new_notice_and_read_status_helpers(tmp_path):
    db_file = tmp_path / "new_notif.db"
    init_db(db_file)

    notice = _sample_notice(notice_id="NR-NEW-1", version=1)
    insert_notice(notice, db_file)
    created = create_notifications_for_notice(notice, db_path=db_file)

    assert len(created) == 1
    assert created[0]["triggerType"] == "new_notice"
    assert created[0]["isRead"] is False

    unread = list_notifications(unread_only=True, db_path=db_file)
    assert len(unread) == 1

    assert mark_notification_read(created[0]["id"], db_path=db_file) is True
    assert list_notifications(unread_only=True, db_path=db_file) == []


def test_revised_notice_and_important_change_notifications(tmp_path):
    db_file = tmp_path / "revised_notif.db"
    init_db(db_file)

    revised = _sample_notice(
        notice_id="NR-REV-1",
        version=2,
        urgency="high",
        changes=[
            {
                "changeType": "deadline",
                "field": "Deadline",
                "previous": "2026-12-26",
                "updated": "2026-12-28",
                "confidence": "high",
            }
        ],
        change_summary="Deadline extended to 2026-12-28.",
    )
    insert_notice(revised, db_file)
    created = create_notifications_for_notice(revised, db_path=db_file)

    trigger_types = {n["triggerType"] for n in created}
    assert trigger_types == {"notice_revised", "important_change"}

    marked = mark_all_notifications_read(db_path=db_file)
    assert marked == 2
    assert list_notifications(unread_only=True, db_path=db_file) == []


def test_ocr_low_confidence_warning_notification(tmp_path):
    db_file = tmp_path / "ocr_warn_notif.db"
    init_db(db_file)

    notice = _sample_notice(
        notice_id="NR-OCR-1",
        version=1,
        low_confidence=True,
        ocr_confidence=48.5,
    )
    insert_notice(notice, db_file)
    created = create_notifications_for_notice(notice, db_path=db_file)

    trigger_types = {n["triggerType"] for n in created}
    assert trigger_types == {"new_notice", "ocr_low_confidence"}
    ocr_notif = next(n for n in created if n["triggerType"] == "ocr_low_confidence")
    assert ocr_notif["severity"] == "warning"
    assert "48.5%" in ocr_notif["message"]


def test_duplicate_notification_prevention(tmp_path):
    db_file = tmp_path / "dedupe.db"
    init_db(db_file)

    notice = _sample_notice(notice_id="NR-DUP-1", version=1)
    insert_notice(notice, db_file)

    first = create_notifications_for_notice(notice, db_path=db_file)
    second = create_notifications_for_notice(notice, db_path=db_file)

    assert len(first) == 1
    assert second == []
    assert len(list_notifications(db_path=db_file)) == 1


def test_notice_deletion_cascades_to_notifications(tmp_path):
    db_file = tmp_path / "cascade.db"
    init_db(db_file)

    notice = _sample_notice(notice_id="NR-DEL-1", version=1)
    insert_notice(notice, db_file)
    create_notifications_for_notice(notice, db_path=db_file)
    assert len(list_notifications(db_path=db_file)) == 1

    assert delete_notice("NR-DEL-1", db_path=db_file) is True
    assert list_notifications(db_path=db_file) == []


def test_notification_failure_does_not_corrupt_notice_data(tmp_path, caplog):
    db_file = tmp_path / "fail_safe.db"
    init_db(db_file)

    notice = _sample_notice(notice_id="NR-SAFE-1", version=1)
    insert_notice(notice, db_file)

    with patch(
        "app.services.notification_service.insert_notification",
        side_effect=RuntimeError("simulated sqlite failure"),
    ):
        result = create_notifications_for_notice(notice, db_path=db_file)

    assert result == []
    assert "Failed to generate notifications" in caplog.text
    assert get_notice_by_id("NR-SAFE-1", db_path=db_file) is not None
