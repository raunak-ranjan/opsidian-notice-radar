from __future__ import annotations

from datetime import datetime, timezone
import logging
from pathlib import Path
import uuid

from app.db.database import (
    DEFAULT_DB_PATH,
    get_student_preferences,
    insert_notification,
    list_active_student_ids,
)

logger = logging.getLogger(__name__)


def build_dedupe_key(notice_id: str, version: int, trigger_type: str) -> str:
    """Build a deterministic deduplication key for a notice version and trigger."""
    return f"{notice_id}:v{version}:{trigger_type}"


def _build_searchable_text(notice: dict) -> str:
    parts = [
        notice.get("title") or "",
        notice.get("summary") or "",
        notice.get("extractedText") or "",
        " ".join(notice.get("keyPoints") or []),
    ]
    return "\n".join(parts).lower()


def _matches_any_keyword(text: str, keywords: list[str]) -> bool:
    cleaned = [kw.strip().lower() for kw in keywords if kw and kw.strip()]
    if not cleaned:
        return True
    return any(kw in text for kw in cleaned)


def matches_preferences(notice: dict, prefs: dict, trigger_type: str) -> bool:
    """Evaluate whether a notification trigger passes the student's preferences."""
    if not prefs.get("inAppEnabled", True):
        return False

    categories = prefs.get("categories") or []
    if categories:
        allowed_cats = {c.strip().lower() for c in categories if c and c.strip()}
        if (notice.get("category") or "").strip().lower() not in allowed_cats:
            return False

    departments = prefs.get("departments") or []
    if departments:
        notice_dept = (notice.get("department") or "").lower()
        if not _matches_any_keyword(notice_dept, departments):
            return False

    searchable = _build_searchable_text(notice)
    course_keywords = prefs.get("courseKeywords") or []
    if course_keywords and not _matches_any_keyword(searchable, course_keywords):
        return False

    semester_keywords = prefs.get("semesterKeywords") or []
    if semester_keywords and not _matches_any_keyword(searchable, semester_keywords):
        return False

    if prefs.get("importantOnly"):
        is_important = (
            trigger_type in ("important_change", "ocr_low_confidence")
            or notice.get("urgency") == "high"
        )
        if not is_important:
            return False

    return True


def _has_important_change(notice: dict) -> bool:
    changes = notice.get("changes") or []
    for ch in changes:
        c_type = ch.get("changeType")
        conf = ch.get("confidence", "high")
        if c_type in ("deadline", "schedule") and conf == "high":
            return True
    return bool(changes) and notice.get("urgency") == "high"


def determine_triggers(notice: dict) -> list[dict]:
    """Identify notification payloads warranted by a notice state."""
    version = int(notice.get("version") or 1)
    title = notice.get("title") or "Untitled Notice"
    urgency = notice.get("urgency") or "medium"
    triggers: list[dict] = []

    if version <= 1:
        triggers.append(
            {
                "triggerType": "new_notice",
                "severity": "urgent" if urgency == "high" else "normal",
                "title": f"New Notice: {title}",
                "message": notice.get("summary") or "A new campus notice was published.",
            }
        )
    else:
        triggers.append(
            {
                "triggerType": "notice_revised",
                "severity": "urgent" if urgency == "high" else "normal",
                "title": f"Revised Notice (v{version}): {title}",
                "message": notice.get("changeSummary")
                or f"Notice updated to version {version}.",
            }
        )

        if _has_important_change(notice):
            triggers.append(
                {
                    "triggerType": "important_change",
                    "severity": "urgent",
                    "title": f"Important Change Detected (v{version}): {title}",
                    "message": notice.get("changeSummary")
                    or "Deadline or schedule changes were detected in this revision.",
                }
            )

    if notice.get("lowConfidenceWarning"):
        conf = notice.get("ocrConfidence")
        conf_label = f"{conf}%" if conf is not None else "low"
        triggers.append(
            {
                "triggerType": "ocr_low_confidence",
                "severity": "warning",
                "title": f"OCR Review Needed: {title}",
                "message": (
                    f"Scanned PDF OCR confidence ({conf_label}) is below 60%. "
                    "Please verify extracted dates and instructions manually."
                ),
            }
        )

    return triggers


def create_notifications_for_notice(
    notice: dict,
    student_id: str = "default-student",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict]:
    """Generate and persist deduplicated notifications for a notice safely.

    Errors are logged with diagnostic context and never propagate to corrupt
    or abort notice ingestion.
    """
    notice_id = notice.get("id", "<unknown>")
    version = int(notice.get("version") or 1)
    created: list[dict] = []

    try:
        prefs = get_student_preferences(student_id=student_id, db_path=db_path)
        candidates = determine_triggers(notice)
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        for item in candidates:
            trigger_type = item["triggerType"]
            if not matches_preferences(notice, prefs, trigger_type):
                continue

            notif = {
                "id": f"NOTIF-{uuid.uuid4().hex[:10].upper()}",
                "studentId": student_id,
                "noticeId": notice_id,
                "noticeVersion": version,
                "triggerType": trigger_type,
                "severity": item["severity"],
                "title": item["title"][:200],
                "message": item["message"][:500],
                "dedupeKey": build_dedupe_key(notice_id, version, trigger_type),
                "isRead": False,
                "readAt": None,
                "createdAt": now_iso,
            }

            inserted = insert_notification(notif, db_path=db_path)
            if inserted:
                created.append(notif)
    except Exception:
        logger.exception(
            "Failed to generate notifications for notice_id=%s version=%s student_id=%s",
            notice_id,
            version,
            student_id,
        )
        return []

    return created


def create_notifications_for_all_active_students(
    notice: dict,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict]:
    """Fan out deduplicated notifications to all active registered students."""
    all_created: list[dict] = []
    try:
        student_ids = list_active_student_ids(db_path=db_path)
    except Exception:
        logger.exception(
            "Failed to list active students for notice_id=%s",
            notice.get("id"),
        )
        return []

    for sid in student_ids:
        created = create_notifications_for_notice(
            notice,
            student_id=sid,
            db_path=db_path,
        )
        all_created.extend(created)
    return all_created
