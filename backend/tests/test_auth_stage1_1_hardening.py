import sqlite3
import pytest

from app.db.database import create_student, get_connection, init_db
from app.services.password_service import hash_password
from app.services.security_config import (
    CSRF_COOKIE_NAME,
    LoginRateLimiter,
    SESSION_COOKIE_MAX_AGE_SECONDS,
    get_csrf_cookie_settings,
    get_security_settings,
    get_session_cookie_settings,
    validate_request_origin,
)


def test_rate_limiter_adversarial_flood_cannot_evict_blocked_victim():
    limiter = LoginRateLimiter(max_attempts=5, window_seconds=60, max_entries=10)

    # 1. Block victim (1.2.3.4, victim@kiit.ac.in)
    for idx in range(5):
        assert limiter.record_attempt("1.2.3.4", "victim@kiit.ac.in", now=100.0 + idx) is True
    assert limiter.is_allowed("1.2.3.4", "victim@kiit.ac.in", now=105.0) is False

    # 2. Flood limiter with 50 synthetic emails from same IP
    for i in range(50):
        limiter.record_attempt("1.2.3.4", f"flood{i}@x.com", now=106.0)

    # 3. Victim MUST remain blocked and memory MUST remain bounded
    assert limiter.is_allowed("1.2.3.4", "victim@kiit.ac.in", now=107.0) is False
    assert limiter.entry_count() <= 10

    # 4. Expired entries are cleaned when window passes
    assert limiter.record_attempt("1.2.3.4", "fresh@x.com", now=170.0) is True
    assert limiter.entry_count() == 1


def test_rate_limiter_never_evicts_unexpired_partial_attempts():
    limiter = LoginRateLimiter(max_attempts=5, window_seconds=60, max_entries=5)

    # Record 4 attempts for victim (not yet blocked)
    for idx in range(4):
        assert limiter.record_attempt("1.2.3.4", "victim@kiit.ac.in", now=100.0 + idx) is True
    assert limiter.is_allowed("1.2.3.4", "victim@kiit.ac.in", now=104.0) is True

    # Flood with unique synthetic emails beyond max_entries
    for i in range(20):
        limiter.record_attempt("1.2.3.4", f"flood{i}@x.com", now=105.0)

    # Memory never exceeds max_entries
    assert limiter.entry_count() <= 5

    # Victim's 4 attempts remain recorded: 5th succeeds, 6th is blocked
    assert limiter.record_attempt("1.2.3.4", "victim@kiit.ac.in", now=106.0) is True
    assert limiter.record_attempt("1.2.3.4", "victim@kiit.ac.in", now=107.0) is False
    assert limiter.is_allowed("1.2.3.4", "victim@kiit.ac.in", now=107.0) is False

    # After window expires, expired entries purge and capacity becomes available
    assert limiter.record_attempt("1.2.3.4", "new@kiit.ac.in", now=170.0) is True
    assert limiter.entry_count() == 1


def test_rate_limiter_fails_closed_when_full_of_blocked_keys():
    limiter = LoginRateLimiter(max_attempts=2, window_seconds=60, max_entries=2)
    for email in ("a@x.com", "b@x.com"):
        assert limiter.record_attempt("1.2.3.4", email, now=100.0) is True
        assert limiter.record_attempt("1.2.3.4", email, now=101.0) is True

    # Both slots are actively blocked -> new key fails closed
    assert limiter.record_attempt("1.2.3.4", "c@x.com", now=102.0) is False
    assert limiter.is_allowed("1.2.3.4", "a@x.com", now=102.0) is False
    assert limiter.is_allowed("1.2.3.4", "b@x.com", now=102.0) is False


def test_csrf_and_session_cookie_settings():
    dev_csrf = get_csrf_cookie_settings(is_production=False)
    prod_csrf = get_csrf_cookie_settings(is_production=True)
    prod_sess = get_session_cookie_settings(is_production=True)

    assert dev_csrf["key"] == CSRF_COOKIE_NAME
    assert dev_csrf["httponly"] is False
    assert dev_csrf["samesite"] == "lax"
    assert dev_csrf["path"] == "/"
    assert dev_csrf["secure"] is False
    assert dev_csrf["max_age"] == SESSION_COOKIE_MAX_AGE_SECONDS

    assert prod_csrf["secure"] is True
    assert prod_csrf["httponly"] is False
    assert prod_sess["httponly"] is True
    assert prod_sess["secure"] is True


def test_atomic_single_admin_constraint_and_conflict_detection(tmp_path):
    db_file = tmp_path / "atomic_admin.db"
    init_db(db_file)
    pw_hash = hash_password("AdminPass2026")

    create_student("ADM-1", "a1@opsidian.dev", "Admin 1", pw_hash, role="admin", db_path=db_file)
    with pytest.raises(sqlite3.IntegrityError):
        create_student("ADM-2", "a2@opsidian.dev", "Admin 2", pw_hash, role="admin", db_path=db_file)

    # Multiple regular students remain allowed
    create_student("STU-1", "s1@kiit.ac.in", "Stu 1", pw_hash, role="student", db_path=db_file)
    create_student("STU-2", "s2@kiit.ac.in", "Stu 2", pw_hash, role="student", db_path=db_file)

    # Simulate legacy DB with 2 admins before idx_single_admin existed: init_db refuses without deleting
    legacy_db = tmp_path / "conflict_admin.db"
    init_db(legacy_db)
    with get_connection(legacy_db) as conn:
        conn.execute("DROP INDEX idx_single_admin")
        conn.execute(
            "INSERT INTO students VALUES ('A1','a1@x.com','A1',?,'admin',1,'2026-01-01','2026-01-01')",
            (pw_hash,),
        )
        conn.execute(
            "INSERT INTO students VALUES ('A2','a2@x.com','A2',?,'admin',1,'2026-01-01','2026-01-01')",
            (pw_hash,),
        )
        conn.commit()

    with pytest.raises(RuntimeError, match="Multiple admin accounts exist"):
        init_db(legacy_db)


def test_origin_and_referer_validation():
    allowed = ["http://localhost:5173", "https://radar.opsidian.dev"]

    # Case-insensitive scheme/hostname
    assert validate_request_origin("HTTP://LOCALHOST:5173", allowed_origins=allowed) is True
    assert validate_request_origin("HTTPS://RADAR.OPSIDIAN.DEV", allowed_origins=allowed) is True

    # Default vs explicit port normalization
    assert validate_request_origin("https://radar.opsidian.dev:443", allowed_origins=allowed) is True
    assert validate_request_origin("http://localhost:80", allowed_origins=["http://localhost"]) is True
    assert validate_request_origin("http://localhost:9999", allowed_origins=allowed) is False

    # Untrusted & malformed origins
    assert validate_request_origin("https://evil.com", allowed_origins=allowed) is False
    assert validate_request_origin("null", allowed_origins=allowed) is False
    assert validate_request_origin("ftp://localhost:5173", allowed_origins=allowed) is False
    assert validate_request_origin("https://radar.opsidian.dev/path", allowed_origins=allowed) is False
    assert validate_request_origin("https://user@radar.opsidian.dev", allowed_origins=allowed) is False

    # Missing Origin with trusted Referer
    assert validate_request_origin(None, referer="http://localhost:5173/dashboard", allowed_origins=allowed) is True
    # Missing both Origin and Referer
    assert validate_request_origin(None, referer=None, allowed_origins=allowed) is False
    # Invalid Referer
    assert validate_request_origin(None, referer="https://evil.com/phish", allowed_origins=allowed) is False
    # Explicit invalid Origin cannot be bypassed by trusted Referer
    assert validate_request_origin("https://evil.com", referer="http://localhost:5173/dashboard", allowed_origins=allowed) is False


def test_explicit_security_configuration_dev_and_prod(monkeypatch):
    # Development defaults cleanly to localhost
    monkeypatch.delenv("OPSIDIAN_ENV", raising=False)
    monkeypatch.delenv("OPSIDIAN_CORS_ORIGINS", raising=False)
    dev_cfg = get_security_settings()
    assert dev_cfg["isProduction"] is False
    assert dev_cfg["sessionCookie"]["secure"] is False
    assert dev_cfg["csrfCookie"]["secure"] is False
    assert "http://localhost:5173" in dev_cfg["corsOrigins"]

    # Production without OPSIDIAN_CORS_ORIGINS fails clearly
    monkeypatch.setenv("OPSIDIAN_ENV", "production")
    with pytest.raises(ValueError, match="OPSIDIAN_CORS_ORIGINS"):
        get_security_settings()

    # Production with http:// or wildcard fails clearly
    monkeypatch.setenv("OPSIDIAN_CORS_ORIGINS", "http://localhost:5173")
    with pytest.raises(ValueError, match="https://"):
        get_security_settings()

    monkeypatch.setenv("OPSIDIAN_CORS_ORIGINS", "https://*")
    with pytest.raises(ValueError, match="Wildcard"):
        get_security_settings()

    # Valid production config enforces Secure=True
    monkeypatch.setenv("OPSIDIAN_CORS_ORIGINS", "https://radar.opsidian.dev")
    prod_cfg = get_security_settings()
    assert prod_cfg["isProduction"] is True
    assert prod_cfg["sessionCookie"]["secure"] is True
    assert prod_cfg["csrfCookie"]["secure"] is True
    assert prod_cfg["corsOrigins"] == ["https://radar.opsidian.dev"]
