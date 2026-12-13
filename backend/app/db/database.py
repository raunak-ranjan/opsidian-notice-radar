from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from typing import Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "notice_radar.db"


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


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
        conn.commit()


def _row_to_dict(row: sqlite3.Row) -> dict:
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
        "provenance": json.loads(row["provenance_json"]),
        "isDemo": bool(row["is_demo"]),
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
                source_file, page_count, provenance_json, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                json.dumps(notice["provenance"]),
                1 if notice.get("isDemo") else 0,
            ),
        )
        conn.commit()
    return notice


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
