from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import secrets
from typing import Optional
import uuid

from app.db.database import (
    DEFAULT_DB_PATH,
    get_session_with_student_by_hash,
    insert_student_session,
    revoke_all_student_sessions,
    revoke_session_by_id,
)

SESSION_LIFETIME_DAYS = 7
SESSION_TOKEN_BYTES = 32  # 256-bit entropy


def generate_session_token() -> str:
    """Generate a cryptographically secure 256-bit URL-safe session token."""
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw session token for storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _parse_utc_iso(iso_str: str) -> datetime:
    normalized = iso_str.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_session(
    student_id: str,
    lifetime_days: int = SESSION_LIFETIME_DAYS,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    """Create a new student session, storing only the SHA-256 hash in SQLite."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=lifetime_days)
    now_iso = now.isoformat().replace("+00:00", "Z")
    expires_iso = expires.isoformat().replace("+00:00", "Z")

    raw_token = generate_session_token()
    token_hash = hash_session_token(raw_token)
    session_id = f"SESS-{uuid.uuid4().hex[:12].upper()}"

    insert_student_session(
        session_id=session_id,
        student_id=student_id,
        token_hash=token_hash,
        expires_at=expires_iso,
        created_at=now_iso,
        db_path=db_path,
    )

    return {
        "sessionId": session_id,
        "studentId": student_id,
        "rawToken": raw_token,
        "expiresAt": expires_iso,
        "createdAt": now_iso,
    }


def validate_session(
    raw_token: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Optional[dict]:
    """Validate a raw session token against expiry, revocation, and active student status."""
    if not raw_token or not isinstance(raw_token, str):
        return None

    token_hash = hash_session_token(raw_token)
    record = get_session_with_student_by_hash(token_hash, db_path=db_path)
    if not record:
        return None

    session = record["session"]
    student = record["student"]

    if session.get("revokedAt") is not None:
        return None

    if not student.get("isActive"):
        return None

    try:
        expires_dt = _parse_utc_iso(session["expiresAt"])
    except (ValueError, KeyError):
        return None

    if expires_dt <= datetime.now(timezone.utc):
        return None

    return record


def revoke_session(
    session_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Revoke an individual session by ID."""
    return revoke_session_by_id(session_id, db_path=db_path)


def revoke_all_sessions(
    student_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Revoke all active sessions belonging to a student."""
    return revoke_all_student_sessions(student_id, db_path=db_path)
