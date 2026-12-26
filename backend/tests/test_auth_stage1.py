from datetime import datetime, timedelta, timezone
import sqlite3
import pytest

from app.bootstrap_admin import AdminBootstrapError, create_bootstrap_admin
from app.db.database import (
    create_student,
    get_connection,
    get_notice_by_id,
    get_student_by_email,
    get_student_preferences,
    init_db,
    insert_notice,
    insert_student_session,
    list_notifications,
    set_student_active,
)
from app.services.notification_service import create_notifications_for_notice
from app.services.password_service import (
    PasswordPolicyError,
    hash_password,
    verify_password,
)
from app.services.security_config import (
    ALLOWED_CORS_ORIGINS,
    LoginRateLimiter,
    SESSION_COOKIE_MAX_AGE_SECONDS,
    generate_csrf_token,
    get_session_cookie_settings,
    validate_request_origin,
    verify_csrf_token,
)
from app.services.session_service import (
    SESSION_LIFETIME_DAYS,
    create_session,
    generate_session_token,
    hash_session_token,
    revoke_all_sessions,
    revoke_session,
    validate_session,
)


def test_01_idempotent_database_initialization(tmp_path):
    db_file = tmp_path / "auth_init.db"
    init_db(db_file)
    init_db(db_file)

    with get_connection(db_file) as conn:
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        indexes = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
        }
        fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]

    assert "students" in tables
    assert "student_sessions" in tables
    assert "idx_sessions_token_hash" in indexes
    assert "idx_sessions_student_id" in indexes
    assert "idx_sessions_expires_at" in indexes
    assert fk == 1


def test_02_student_creation_and_unique_email_constraint(tmp_path):
    db_file = tmp_path / "students_unique.db"
    init_db(db_file)

    pw_hash = hash_password("CampusPass123")
    st = create_student(
        student_id="STU-001",
        email="Student.One@Kiit.ac.in",
        full_name="Student One",
        password_hash=pw_hash,
        db_path=db_file,
    )
    assert st["email"] == "student.one@kiit.ac.in"
    assert "passwordHash" not in st

    with pytest.raises(sqlite3.IntegrityError):
        create_student(
            student_id="STU-002",
            email="student.one@kiit.ac.in",
            full_name="Duplicate",
            password_hash=pw_hash,
            db_path=db_file,
        )


def test_03_argon2id_password_hashing():
    hashed = hash_password("SecureNotice99")
    assert hashed.startswith("$argon2id$")
    assert "SecureNotice99" not in hashed

    with pytest.raises(PasswordPolicyError):
        hash_password("short1")


def test_04_correct_password_verification():
    hashed = hash_password("ValidPass2026")
    assert verify_password("ValidPass2026", hashed) is True


def test_05_incorrect_password_rejection():
    hashed = hash_password("ValidPass2026")
    assert verify_password("WrongPass2026", hashed) is False


def test_06_invalid_password_hash_handling():
    assert verify_password("ValidPass2026", "not-a-valid-argon2-hash") is False
    assert verify_password("ValidPass2026", "") is False
    assert verify_password("", "$argon2id$invalid") is False


def test_07_session_token_randomness():
    tokens = {generate_session_token() for _ in range(50)}
    assert len(tokens) == 50
    assert all(len(t) >= 40 for t in tokens)


def test_08_raw_token_not_stored_in_database(tmp_path):
    db_file = tmp_path / "sess_hash.db"
    init_db(db_file)
    create_student("STU-1", "a@b.com", "A B", hash_password("PassWord123"), db_path=db_file)

    sess = create_session("STU-1", db_path=db_file)
    raw = sess["rawToken"]
    expected_hash = hash_session_token(raw)

    with get_connection(db_file) as conn:
        row = conn.execute(
            "SELECT token_hash FROM student_sessions WHERE id = ?",
            (sess["sessionId"],),
        ).fetchone()
    assert row["token_hash"] == expected_hash
    assert row["token_hash"] != raw


def test_09_session_validation(tmp_path):
    db_file = tmp_path / "sess_valid.db"
    init_db(db_file)
    create_student("STU-1", "valid@kiit.ac.in", "Valid User", hash_password("PassWord123"), db_path=db_file)

    sess = create_session("STU-1", db_path=db_file)
    validated = validate_session(sess["rawToken"], db_path=db_file)
    assert validated is not None
    assert validated["student"]["id"] == "STU-1"
    assert "tokenHash" not in validated["session"]
    assert "passwordHash" not in validated["student"]


def test_10_session_expiry(tmp_path):
    db_file = tmp_path / "sess_exp.db"
    init_db(db_file)
    create_student("STU-1", "exp@kiit.ac.in", "Exp User", hash_password("PassWord123"), db_path=db_file)

    raw = generate_session_token()
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    insert_student_session(
        session_id="SESS-EXPIRED",
        student_id="STU-1",
        token_hash=hash_session_token(raw),
        expires_at=past,
        created_at=now,
        db_path=db_file,
    )

    assert validate_session(raw, db_path=db_file) is None


def test_11_revoked_session_rejection(tmp_path):
    db_file = tmp_path / "sess_revoked.db"
    init_db(db_file)
    create_student("STU-1", "rev@kiit.ac.in", "Rev User", hash_password("PassWord123"), db_path=db_file)

    sess = create_session("STU-1", db_path=db_file)
    assert revoke_session(sess["sessionId"], db_path=db_file) is True
    assert validate_session(sess["rawToken"], db_path=db_file) is None


def test_12_inactive_student_rejection(tmp_path):
    db_file = tmp_path / "sess_inactive.db"
    init_db(db_file)
    create_student("STU-1", "inact@kiit.ac.in", "Inactive User", hash_password("PassWord123"), db_path=db_file)

    sess = create_session("STU-1", db_path=db_file)
    assert validate_session(sess["rawToken"], db_path=db_file) is not None

    assert set_student_active("STU-1", False, db_path=db_file) is True
    assert validate_session(sess["rawToken"], db_path=db_file) is None


def test_13_individual_session_revocation(tmp_path):
    db_file = tmp_path / "sess_single_rev.db"
    init_db(db_file)
    create_student("STU-1", "multi@kiit.ac.in", "Multi User", hash_password("PassWord123"), db_path=db_file)

    s1 = create_session("STU-1", db_path=db_file)
    s2 = create_session("STU-1", db_path=db_file)

    assert revoke_session(s1["sessionId"], db_path=db_file) is True
    assert validate_session(s1["rawToken"], db_path=db_file) is None
    assert validate_session(s2["rawToken"], db_path=db_file) is not None


def test_14_all_session_revocation(tmp_path):
    db_file = tmp_path / "sess_all_rev.db"
    init_db(db_file)
    create_student("STU-1", "all@kiit.ac.in", "All User", hash_password("PassWord123"), db_path=db_file)

    s1 = create_session("STU-1", db_path=db_file)
    s2 = create_session("STU-1", db_path=db_file)

    revoked_count = revoke_all_sessions("STU-1", db_path=db_file)
    assert revoked_count == 2
    assert validate_session(s1["rawToken"], db_path=db_file) is None
    assert validate_session(s2["rawToken"], db_path=db_file) is None


def test_15_seven_day_expiry(tmp_path):
    db_file = tmp_path / "sess_7d.db"
    init_db(db_file)
    create_student("STU-1", "7d@kiit.ac.in", "7D User", hash_password("PassWord123"), db_path=db_file)

    sess = create_session("STU-1", db_path=db_file)
    created = datetime.fromisoformat(sess["createdAt"].replace("Z", "+00:00"))
    expires = datetime.fromisoformat(sess["expiresAt"].replace("Z", "+00:00"))
    assert abs((expires - created).total_seconds() - SESSION_LIFETIME_DAYS * 86400) < 2


def test_16_cookie_security_configuration_and_csrf_foundation():
    dev_cfg = get_session_cookie_settings(is_production=False)
    prod_cfg = get_session_cookie_settings(is_production=True)

    assert dev_cfg["httponly"] is True
    assert dev_cfg["samesite"] == "lax"
    assert dev_cfg["secure"] is False
    assert dev_cfg["path"] == "/api"
    assert dev_cfg["max_age"] == SESSION_COOKIE_MAX_AGE_SECONDS

    assert prod_cfg["secure"] is True
    assert validate_request_origin("http://localhost:5173", ALLOWED_CORS_ORIGINS) is True
    assert validate_request_origin("https://evil.example.com", ALLOWED_CORS_ORIGINS) is False

    csrf = generate_csrf_token()
    assert verify_csrf_token(csrf, csrf) is True
    assert verify_csrf_token(csrf, "wrong") is False


def test_17_rate_limiter_threshold_and_reset():
    limiter = LoginRateLimiter(max_attempts=5, window_seconds=60)
    for idx in range(5):
        assert limiter.record_attempt("127.0.0.1", "User@Kiit.ac.in", now=100.0 + idx) is True

    # 6th attempt within 60s blocked
    assert limiter.record_attempt("127.0.0.1", "user@kiit.ac.in", now=110.0) is False
    assert limiter.is_allowed("127.0.0.1", "user@kiit.ac.in", now=110.0) is False

    # Reset clears block immediately
    limiter.reset("127.0.0.1", "user@kiit.ac.in")
    assert limiter.is_allowed("127.0.0.1", "user@kiit.ac.in", now=111.0) is True

    # Window expiry also restores allowance
    for idx in range(5):
        limiter.record_attempt("127.0.0.1", "win@kiit.ac.in", now=200.0 + idx)
    assert limiter.is_allowed("127.0.0.1", "win@kiit.ac.in", now=265.0) is True


def test_18_rate_limiter_memory_bounds():
    limiter = LoginRateLimiter(max_attempts=5, window_seconds=60, max_entries=10)
    for i in range(25):
        limiter.record_attempt(f"10.0.0.{i}", f"u{i}@kiit.ac.in", now=100.0)
    assert limiter.entry_count() == 10


def test_19_bootstrap_creates_admin_securely(tmp_path):
    db_file = tmp_path / "boot_admin.db"
    admin = create_bootstrap_admin(
        email="Admin@Opsidian.dev",
        full_name="OPSIDIAN Admin",
        password="AdminPassword2026",
        db_path=db_file,
    )
    assert admin["role"] == "admin"
    assert admin["email"] == "admin@opsidian.dev"
    assert "passwordHash" not in admin

    stored = get_student_by_email("admin@opsidian.dev", include_hash=True, db_path=db_file)
    assert stored["passwordHash"].startswith("$argon2id$")
    assert verify_password("AdminPassword2026", stored["passwordHash"]) is True


def test_20_bootstrap_cannot_create_duplicate_admins(tmp_path):
    db_file = tmp_path / "boot_dup.db"
    create_bootstrap_admin(
        email="admin1@opsidian.dev",
        full_name="Admin One",
        password="AdminPassword2026",
        db_path=db_file,
    )
    with pytest.raises(AdminBootstrapError):
        create_bootstrap_admin(
            email="admin2@opsidian.dev",
            full_name="Admin Two",
            password="AdminPassword2026",
            db_path=db_file,
        )


def test_21_legacy_m1_m5_data_preservation(tmp_path):
    db_file = tmp_path / "legacy_preserve.db"
    init_db(db_file)

    # Seed M1-M5 notice + default-student prefs + notification
    notice = {
        "id": "NR-LEGACY-M5",
        "title": "Legacy Campus Notice",
        "category": "Academics",
        "department": "Dean of Academic Affairs",
        "publishedAt": "2026-12-20T10:00:00Z",
        "deadline": None,
        "deadlineStatus": "missing_or_uncertain",
        "daysUntilDeadline": None,
        "urgency": "medium",
        "version": 1,
        "changeDetected": False,
        "changeSummary": None,
        "changes": [],
        "summary": "Legacy notice",
        "keyPoints": [],
        "importantDates": [],
        "extractedText": "Legacy extracted text",
        "sourceFile": "legacy.pdf",
        "pageCount": 1,
        "extractionMethod": "pdf_text",
        "ocrConfidence": None,
        "lowConfidenceWarning": False,
        "provenance": {"title": "extracted", "department": "extracted", "category": "inferred", "deadline": "not_found"},
        "isDemo": False,
    }
    insert_notice(notice, db_file)
    create_notifications_for_notice(notice, student_id="default-student", db_path=db_file)

    # Bootstrap an admin and register a student; legacy default-student data stays untouched
    create_bootstrap_admin("admin@opsidian.dev", "Admin", "AdminPass2026", db_path=db_file)
    create_student("STU-NEW", "stu@kiit.ac.in", "Student", hash_password("StudentPass2026"), db_path=db_file)
    init_db(db_file)

    assert get_notice_by_id("NR-LEGACY-M5", db_path=db_file) is not None
    assert get_student_preferences("default-student", db_path=db_file)["studentId"] == "default-student"
    assert len(list_notifications("default-student", db_path=db_file)) == 1
    assert get_student_by_email("default-student", db_path=db_file) is None
