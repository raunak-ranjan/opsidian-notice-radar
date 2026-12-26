from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "notice_radar.db"


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _ensure_column(
    conn: sqlite3.Connection,
    table: str,
    column: str,
    col_def: str,
) -> None:
    cols = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notices (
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
            CREATE TABLE IF NOT EXISTS notice_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notice_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                department TEXT NOT NULL,
                published_at TEXT NOT NULL,
                deadline TEXT,
                deadline_status TEXT NOT NULL,
                days_until_deadline INTEGER,
                urgency TEXT NOT NULL,
                summary TEXT NOT NULL,
                key_points_json TEXT NOT NULL DEFAULT '[]',
                important_dates_json TEXT NOT NULL DEFAULT '[]',
                extracted_text TEXT NOT NULL,
                source_file TEXT NOT NULL,
                page_count INTEGER NOT NULL,
                provenance_json TEXT NOT NULL,
                UNIQUE(notice_id, version),
                FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notice_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notice_id TEXT NOT NULL,
                from_version INTEGER NOT NULL,
                to_version INTEGER NOT NULL,
                change_type TEXT NOT NULL,
                field TEXT NOT NULL,
                previous TEXT NOT NULL,
                updated TEXT NOT NULL,
                confidence TEXT NOT NULL DEFAULT 'high',
                created_at TEXT NOT NULL,
                FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_uploads (
                pending_id TEXT PRIMARY KEY,
                notice_json TEXT NOT NULL,
                candidates_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_preferences (
                student_id TEXT PRIMARY KEY,
                categories_json TEXT NOT NULL DEFAULT '["Academics","Examinations","Placements","Events","Scholarships","Administration"]',
                departments_json TEXT NOT NULL DEFAULT '[]',
                course_keywords_json TEXT NOT NULL DEFAULT '[]',
                semester_keywords_json TEXT NOT NULL DEFAULT '[]',
                important_only INTEGER NOT NULL DEFAULT 0,
                in_app_enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL DEFAULT 'default-student',
                notice_id TEXT NOT NULL,
                notice_version INTEGER NOT NULL DEFAULT 1,
                trigger_type TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'normal',
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                dedupe_key TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                read_at TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(student_id, dedupe_key),
                FOREIGN KEY (notice_id) REFERENCES notices(id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_notifications_student_read_created
            ON notifications (student_id, is_read, created_at DESC)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_notifications_notice_id
            ON notifications (notice_id)
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_sessions (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_token_hash
            ON student_sessions (token_hash)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_student_id
            ON student_sessions (student_id)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_expires_at
            ON student_sessions (expires_at)
            """
        )

        admin_count_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM students WHERE role = 'admin'"
        ).fetchone()
        if admin_count_row and int(admin_count_row["cnt"]) > 1:
            raise RuntimeError(
                "Multiple admin accounts exist in 'students'. Resolve conflicting admins manually before enforcing single-admin uniqueness."
            )

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_single_admin
            ON students(role)
            WHERE role = 'admin'
            """
        )

        # Safe migration for Milestone 4 OCR metadata columns
        for tbl in ("notices", "notice_versions"):
            _ensure_column(tbl_conn := conn, tbl, "extraction_method", "TEXT NOT NULL DEFAULT 'pdf_text'")
            _ensure_column(tbl_conn, tbl, "ocr_confidence", "REAL")
            _ensure_column(tbl_conn, tbl, "low_confidence_warning", "INTEGER NOT NULL DEFAULT 0")

        # Safe migration: backfill existing notices that lack a notice_versions row
        conn.execute(
            """
            INSERT OR IGNORE INTO notice_versions (
                notice_id, version, title, category, department, published_at,
                deadline, deadline_status, days_until_deadline, urgency, summary,
                key_points_json, important_dates_json, extracted_text,
                source_file, page_count, extraction_method, ocr_confidence,
                low_confidence_warning, provenance_json
            )
            SELECT
                id, version, title, category, department, published_at,
                deadline, deadline_status, days_until_deadline, urgency, summary,
                key_points_json, important_dates_json, extracted_text,
                source_file, page_count, extraction_method, ocr_confidence,
                low_confidence_warning, provenance_json
            FROM notices
            """
        )
        conn.commit()


def _row_to_dict(row: sqlite3.Row) -> dict:
    keys = row.keys()
    return {
        "id": row["id"],
        "title": row["title"],
        "category": row["category"],
        "department": row["department"],
        "publishedAt": row["published_at"],
        "deadline": row["deadline"],
        "deadlineStatus": row["deadline_status"],
        "daysUntilDeadline": row["days_until_deadline"],
        "urgency": row["urgency"],
        "version": row["version"],
        "changeDetected": bool(row["change_detected"]),
        "changeSummary": row["change_summary"],
        "changes": json.loads(row["changes_json"]),
        "summary": row["summary"],
        "keyPoints": json.loads(row["key_points_json"]),
        "importantDates": json.loads(row["important_dates_json"]),
        "extractedText": row["extracted_text"],
        "sourceFile": row["source_file"],
        "pageCount": row["page_count"],
        "extractionMethod": row["extraction_method"] if "extraction_method" in keys else "pdf_text",
        "ocrConfidence": row["ocr_confidence"] if "ocr_confidence" in keys else None,
        "lowConfidenceWarning": bool(row["low_confidence_warning"]) if "low_confidence_warning" in keys else False,
        "provenance": json.loads(row["provenance_json"]),
        "isDemo": bool(row["is_demo"]),
    }


def _version_row_to_dict(row: sqlite3.Row) -> dict:
    keys = row.keys()
    return {
        "noticeId": row["notice_id"],
        "version": row["version"],
        "title": row["title"],
        "category": row["category"],
        "department": row["department"],
        "publishedAt": row["published_at"],
        "deadline": row["deadline"],
        "deadlineStatus": row["deadline_status"],
        "daysUntilDeadline": row["days_until_deadline"],
        "urgency": row["urgency"],
        "summary": row["summary"],
        "keyPoints": json.loads(row["key_points_json"]),
        "importantDates": json.loads(row["important_dates_json"]),
        "extractedText": row["extracted_text"],
        "sourceFile": row["source_file"],
        "pageCount": row["page_count"],
        "extractionMethod": row["extraction_method"] if "extraction_method" in keys else "pdf_text",
        "ocrConfidence": row["ocr_confidence"] if "ocr_confidence" in keys else None,
        "lowConfidenceWarning": bool(row["low_confidence_warning"]) if "low_confidence_warning" in keys else False,
        "provenance": json.loads(row["provenance_json"]),
    }


def _change_row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "changeType": row["change_type"],
        "field": row["field"],
        "previous": row["previous"],
        "updated": row["updated"],
        "confidence": row["confidence"],
        "fromVersion": row["from_version"],
        "toVersion": row["to_version"],
    }


def insert_notice(notice: dict, db_path: Path | str = DEFAULT_DB_PATH) -> dict:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO notices (
                id, title, category, department, published_at, deadline,
                deadline_status, days_until_deadline, urgency, version,
                change_detected, change_summary, changes_json, summary,
                key_points_json, important_dates_json, extracted_text,
                source_file, page_count, extraction_method, ocr_confidence,
                low_confidence_warning, provenance_json, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                notice["id"],
                notice["title"],
                notice["category"],
                notice["department"],
                notice["publishedAt"],
                notice.get("deadline"),
                notice["deadlineStatus"],
                notice.get("daysUntilDeadline"),
                notice["urgency"],
                notice.get("version", 1),
                1 if notice.get("changeDetected") else 0,
                notice.get("changeSummary"),
                json.dumps(notice.get("changes", [])),
                notice["summary"],
                json.dumps(notice.get("keyPoints", [])),
                json.dumps(notice.get("importantDates", [])),
                notice["extractedText"],
                notice["sourceFile"],
                notice["pageCount"],
                notice.get("extractionMethod", "pdf_text"),
                notice.get("ocrConfidence"),
                1 if notice.get("lowConfidenceWarning") else 0,
                json.dumps(notice["provenance"]),
                1 if notice.get("isDemo") else 0,
            ),
        )
        conn.execute(
            """
            INSERT INTO notice_versions (
                notice_id, version, title, category, department, published_at,
                deadline, deadline_status, days_until_deadline, urgency, summary,
                key_points_json, important_dates_json, extracted_text,
                source_file, page_count, extraction_method, ocr_confidence,
                low_confidence_warning, provenance_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                notice["id"],
                notice.get("version", 1),
                notice["title"],
                notice["category"],
                notice["department"],
                notice["publishedAt"],
                notice.get("deadline"),
                notice["deadlineStatus"],
                notice.get("daysUntilDeadline"),
                notice["urgency"],
                notice["summary"],
                json.dumps(notice.get("keyPoints", [])),
                json.dumps(notice.get("importantDates", [])),
                notice["extractedText"],
                notice["sourceFile"],
                notice["pageCount"],
                notice.get("extractionMethod", "pdf_text"),
                notice.get("ocrConfidence"),
                1 if notice.get("lowConfidenceWarning") else 0,
                json.dumps(notice["provenance"]),
            ),
        )
        conn.commit()
    return notice


def append_notice_version(
    notice_id: str,
    new_version_data: dict,
    changes: list[dict],
    change_summary: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    """Append a new version to an existing notice without overwriting prior versions."""
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT version FROM notices WHERE id = ?",
            (notice_id,),
        ).fetchone()
        if not existing:
            raise ValueError(f"Notice '{notice_id}' not found.")

        prev_version = int(existing["version"])
        next_version = prev_version + 1

        conn.execute(
            """
            INSERT INTO notice_versions (
                notice_id, version, title, category, department, published_at,
                deadline, deadline_status, days_until_deadline, urgency, summary,
                key_points_json, important_dates_json, extracted_text,
                source_file, page_count, extraction_method, ocr_confidence,
                low_confidence_warning, provenance_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                notice_id,
                next_version,
                new_version_data["title"],
                new_version_data["category"],
                new_version_data["department"],
                new_version_data["publishedAt"],
                new_version_data.get("deadline"),
                new_version_data["deadlineStatus"],
                new_version_data.get("daysUntilDeadline"),
                new_version_data["urgency"],
                new_version_data["summary"],
                json.dumps(new_version_data.get("keyPoints", [])),
                json.dumps(new_version_data.get("importantDates", [])),
                new_version_data["extractedText"],
                new_version_data["sourceFile"],
                new_version_data["pageCount"],
                new_version_data.get("extractionMethod", "pdf_text"),
                new_version_data.get("ocrConfidence"),
                1 if new_version_data.get("lowConfidenceWarning") else 0,
                json.dumps(new_version_data["provenance"]),
            ),
        )

        enriched_changes: list[dict] = []
        for ch in changes:
            item = {
                "changeType": ch.get("changeType", "detail"),
                "field": ch["field"],
                "previous": ch["previous"],
                "updated": ch["updated"],
                "confidence": ch.get("confidence", "high"),
                "fromVersion": prev_version,
                "toVersion": next_version,
            }
            enriched_changes.append(item)
            conn.execute(
                """
                INSERT INTO notice_changes (
                    notice_id, from_version, to_version, change_type,
                    field, previous, updated, confidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    notice_id,
                    prev_version,
                    next_version,
                    item["changeType"],
                    item["field"],
                    item["previous"],
                    item["updated"],
                    item["confidence"],
                    now_iso,
                ),
            )

        change_detected = len(enriched_changes) > 0
        conn.execute(
            """
            UPDATE notices
            SET title = ?, category = ?, department = ?, published_at = ?,
                deadline = ?, deadline_status = ?, days_until_deadline = ?,
                urgency = ?, version = ?, change_detected = ?,
                change_summary = ?, changes_json = ?, summary = ?,
                key_points_json = ?, important_dates_json = ?,
                extracted_text = ?, source_file = ?, page_count = ?,
                extraction_method = ?, ocr_confidence = ?,
                low_confidence_warning = ?, provenance_json = ?
            WHERE id = ?
            """,
            (
                new_version_data["title"],
                new_version_data["category"],
                new_version_data["department"],
                new_version_data["publishedAt"],
                new_version_data.get("deadline"),
                new_version_data["deadlineStatus"],
                new_version_data.get("daysUntilDeadline"),
                new_version_data["urgency"],
                next_version,
                1 if change_detected else 0,
                change_summary,
                json.dumps(enriched_changes),
                new_version_data["summary"],
                json.dumps(new_version_data.get("keyPoints", [])),
                json.dumps(new_version_data.get("importantDates", [])),
                new_version_data["extractedText"],
                new_version_data["sourceFile"],
                new_version_data["pageCount"],
                new_version_data.get("extractionMethod", "pdf_text"),
                new_version_data.get("ocrConfidence"),
                1 if new_version_data.get("lowConfidenceWarning") else 0,
                json.dumps(new_version_data["provenance"]),
                notice_id,
            ),
        )
        conn.commit()

        updated_row = conn.execute(
            "SELECT * FROM notices WHERE id = ?",
            (notice_id,),
        ).fetchone()
    return _row_to_dict(updated_row)


def list_notices(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM notices ORDER BY published_at DESC"
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_notice_by_id(
    notice_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[dict]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM notices WHERE id = ?",
            (notice_id,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def get_notice_versions(
    notice_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> tuple[list[dict], list[dict]]:
    with get_connection(db_path) as conn:
        v_rows = conn.execute(
            "SELECT * FROM notice_versions WHERE notice_id = ? ORDER BY version DESC",
            (notice_id,),
        ).fetchall()
        c_rows = conn.execute(
            "SELECT * FROM notice_changes WHERE notice_id = ? ORDER BY to_version DESC, id ASC",
            (notice_id,),
        ).fetchall()
    return [_version_row_to_dict(r) for r in v_rows], [_change_row_to_dict(r) for r in c_rows]


def get_notice_version_by_number(
    notice_id: str,
    version: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[dict]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM notice_versions WHERE notice_id = ? AND version = ?",
            (notice_id, version),
        ).fetchone()
    return _version_row_to_dict(row) if row else None


def save_pending_upload(
    pending_id: str,
    notice_data: dict,
    candidates: list[dict],
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO pending_uploads (pending_id, notice_json, candidates_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (pending_id, json.dumps(notice_data), json.dumps(candidates), now_iso),
        )
        conn.commit()


def pop_pending_upload(
    pending_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[tuple[dict, list[dict]]]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT notice_json, candidates_json FROM pending_uploads WHERE pending_id = ?",
            (pending_id,),
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "DELETE FROM pending_uploads WHERE pending_id = ?",
            (pending_id,),
        )
        conn.commit()
    return json.loads(row["notice_json"]), json.loads(row["candidates_json"])


def delete_notice(
    notice_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM notices WHERE id = ?",
            (notice_id,),
        )
        conn.commit()
    return cursor.rowcount > 0


DEFAULT_CATEGORIES = [
    "Academics",
    "Examinations",
    "Placements",
    "Events",
    "Scholarships",
    "Administration",
]


def _prefs_row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "studentId": row["student_id"],
        "categories": json.loads(row["categories_json"]),
        "departments": json.loads(row["departments_json"]),
        "courseKeywords": json.loads(row["course_keywords_json"]),
        "semesterKeywords": json.loads(row["semester_keywords_json"]),
        "importantOnly": bool(row["important_only"]),
        "inAppEnabled": bool(row["in_app_enabled"]),
        "updatedAt": row["updated_at"],
    }


def _notification_row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "studentId": row["student_id"],
        "noticeId": row["notice_id"],
        "noticeVersion": row["notice_version"],
        "triggerType": row["trigger_type"],
        "severity": row["severity"],
        "title": row["title"],
        "message": row["message"],
        "dedupeKey": row["dedupe_key"],
        "isRead": bool(row["is_read"]),
        "readAt": row["read_at"],
        "createdAt": row["created_at"],
    }


def get_student_preferences(
    student_id: str = "default-student",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO student_preferences (
                student_id, categories_json, departments_json,
                course_keywords_json, semester_keywords_json,
                important_only, in_app_enabled, updated_at
            ) VALUES (?, ?, '[]', '[]', '[]', 0, 1, ?)
            """,
            (student_id, json.dumps(DEFAULT_CATEGORIES), now_iso),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM student_preferences WHERE student_id = ?",
            (student_id,),
        ).fetchone()
    return _prefs_row_to_dict(row)


def upsert_student_preferences(
    prefs: dict,
    student_id: str = "default-student",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    categories = prefs.get("categories", DEFAULT_CATEGORIES)
    departments = prefs.get("departments", [])
    course_keywords = prefs.get("courseKeywords", [])
    semester_keywords = prefs.get("semesterKeywords", [])
    important_only = 1 if prefs.get("importantOnly") else 0
    in_app_enabled = 1 if prefs.get("inAppEnabled", True) else 0

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO student_preferences (
                student_id, categories_json, departments_json,
                course_keywords_json, semester_keywords_json,
                important_only, in_app_enabled, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                categories_json = excluded.categories_json,
                departments_json = excluded.departments_json,
                course_keywords_json = excluded.course_keywords_json,
                semester_keywords_json = excluded.semester_keywords_json,
                important_only = excluded.important_only,
                in_app_enabled = excluded.in_app_enabled,
                updated_at = excluded.updated_at
            """,
            (
                student_id,
                json.dumps(categories),
                json.dumps(departments),
                json.dumps(course_keywords),
                json.dumps(semester_keywords),
                important_only,
                in_app_enabled,
                now_iso,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM student_preferences WHERE student_id = ?",
            (student_id,),
        ).fetchone()
    return _prefs_row_to_dict(row)


def insert_notification(
    notification: dict,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Insert a notification idempotently using (student_id, dedupe_key).

    Returns True if a new row was inserted, False if deduplicated.
    """
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO notifications (
                id, student_id, notice_id, notice_version, trigger_type,
                severity, title, message, dedupe_key, is_read, read_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                notification["id"],
                notification.get("studentId", "default-student"),
                notification["noticeId"],
                notification.get("noticeVersion", 1),
                notification["triggerType"],
                notification.get("severity", "normal"),
                notification["title"],
                notification["message"],
                notification["dedupeKey"],
                1 if notification.get("isRead") else 0,
                notification.get("readAt"),
                notification["createdAt"],
            ),
        )
        conn.commit()
    return cursor.rowcount > 0


def list_notifications(
    student_id: str = "default-student",
    unread_only: bool = False,
    limit: int = 50,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict]:
    query = "SELECT * FROM notifications WHERE student_id = ?"
    params: list = [student_id]
    if unread_only:
        query += " AND is_read = 0"
    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_notification_row_to_dict(r) for r in rows]


def count_unread_notifications(
    student_id: str = "default-student",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM notifications WHERE student_id = ? AND is_read = 0",
            (student_id,),
        ).fetchone()
    return int(row["cnt"]) if row else 0


def mark_notification_read(
    notification_id: str,
    student_id: str = "default-student",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE notifications
            SET is_read = 1, read_at = COALESCE(read_at, ?)
            WHERE id = ? AND student_id = ?
            """,
            (now_iso, notification_id, student_id),
        )
        conn.commit()
    return cursor.rowcount > 0


def mark_all_notifications_read(
    student_id: str = "default-student",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE notifications
            SET is_read = 1, read_at = COALESCE(read_at, ?)
            WHERE student_id = ? AND is_read = 0
            """,
            (now_iso, student_id),
        )
        conn.commit()
    return cursor.rowcount


def _student_row_to_dict(row: sqlite3.Row, include_hash: bool = False) -> dict:
    data = {
        "id": row["id"],
        "email": row["email"],
        "fullName": row["full_name"],
        "role": row["role"],
        "isActive": bool(row["is_active"]),
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }
    if include_hash:
        data["passwordHash"] = row["password_hash"]
    return data


def create_student(
    student_id: str,
    email: str,
    full_name: str,
    password_hash: str,
    role: str = "student",
    is_active: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    normalized_email = email.strip().lower()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO students (
                id, email, full_name, password_hash, role, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                normalized_email,
                full_name.strip(),
                password_hash,
                role,
                1 if is_active else 0,
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
    return _student_row_to_dict(row, include_hash=False)


def get_student_by_email(
    email: str,
    include_hash: bool = False,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[dict]:
    normalized = email.strip().lower()
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE email = ?",
            (normalized,),
        ).fetchone()
    return _student_row_to_dict(row, include_hash=include_hash) if row else None


def get_student_by_id(
    student_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[dict]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
    return _student_row_to_dict(row, include_hash=False) if row else None


def list_active_student_ids(db_path: Path | str = DEFAULT_DB_PATH) -> list[str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id FROM students WHERE role = 'student' AND is_active = 1",
        ).fetchall()
    return [row["id"] for row in rows]


def count_admins(db_path: Path | str = DEFAULT_DB_PATH) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM students WHERE role = 'admin'",
        ).fetchone()
    return int(row["cnt"]) if row else 0


def set_student_active(
    student_id: str,
    is_active: bool,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE students SET is_active = ?, updated_at = ? WHERE id = ?",
            (1 if is_active else 0, now_iso, student_id),
        )
        conn.commit()
    return cursor.rowcount > 0


def insert_student_session(
    session_id: str,
    student_id: str,
    token_hash: str,
    expires_at: str,
    created_at: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO student_sessions (
                id, student_id, token_hash, expires_at, revoked_at, created_at
            ) VALUES (?, ?, ?, ?, NULL, ?)
            """,
            (session_id, student_id, token_hash, expires_at, created_at),
        )
        conn.commit()
    return {
        "id": session_id,
        "studentId": student_id,
        "expiresAt": expires_at,
        "revokedAt": None,
        "createdAt": created_at,
    }


def get_session_with_student_by_hash(
    token_hash: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[dict]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                s.id AS session_id,
                s.student_id AS session_student_id,
                s.expires_at AS session_expires_at,
                s.revoked_at AS session_revoked_at,
                s.created_at AS session_created_at,
                st.id AS st_id,
                st.email AS st_email,
                st.full_name AS st_full_name,
                st.role AS st_role,
                st.is_active AS st_is_active,
                st.created_at AS st_created_at,
                st.updated_at AS st_updated_at
            FROM student_sessions s
            JOIN students st ON st.id = s.student_id
            WHERE s.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()

    if not row:
        return None

    return {
        "session": {
            "id": row["session_id"],
            "studentId": row["session_student_id"],
            "expiresAt": row["session_expires_at"],
            "revokedAt": row["session_revoked_at"],
            "createdAt": row["session_created_at"],
        },
        "student": {
            "id": row["st_id"],
            "email": row["st_email"],
            "fullName": row["st_full_name"],
            "role": row["st_role"],
            "isActive": bool(row["st_is_active"]),
            "createdAt": row["st_created_at"],
            "updatedAt": row["st_updated_at"],
        },
    }


def revoke_session_by_id(
    session_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE student_sessions
            SET revoked_at = COALESCE(revoked_at, ?)
            WHERE id = ?
            """,
            (now_iso, session_id),
        )
        conn.commit()
    return cursor.rowcount > 0


def revoke_all_student_sessions(
    student_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE student_sessions
            SET revoked_at = COALESCE(revoked_at, ?)
            WHERE student_id = ? AND revoked_at IS NULL
            """,
            (now_iso, student_id),
        )
        conn.commit()
    return cursor.rowcount
