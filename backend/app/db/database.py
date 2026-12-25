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
