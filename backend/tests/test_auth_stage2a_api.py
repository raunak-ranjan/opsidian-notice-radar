from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from fastapi.testclient import TestClient
import pytest

from app.db.database import (
    init_db,
    insert_student_session,
    set_student_active,
)
from app.main import create_app
from app.services.security_config import CSRF_COOKIE_NAME, CSRF_HEADER_NAME, SESSION_COOKIE_NAME
from app.services.session_service import generate_session_token, hash_session_token, revoke_all_sessions

DEV_ORIGIN = {"Origin": "http://localhost:5173"}


def test_register_success_duplicate_role_forbid_and_invalid_password(tmp_path):
    db_file = tmp_path / "auth_reg.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # 1. Client cannot choose admin role
        r_admin = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Sneaky Admin",
                "email": "sneaky@kiit.ac.in",
                "password": "ValidPassword123",
                "role": "admin",
            },
        )
        assert r_admin.status_code == 422

        # 2. Invalid password rejection
        r_bad_pw = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Weak User",
                "email": "weak@kiit.ac.in",
                "password": "onlyletters",
            },
        )
        assert r_bad_pw.status_code == 422

        # 3. Successful student registration
        r_ok = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Raunak Ranjan",
                "email": "Raunak@Kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_ok.status_code == 201
        user = r_ok.json()
        assert set(user.keys()) == {"id", "email", "full_name", "role"}
        assert user["email"] == "raunak@kiit.ac.in"
        assert user["full_name"] == "Raunak Ranjan"
        assert user["role"] == "student"

        # Verify no raw session token or password hash in response body
        assert "rawToken" not in r_ok.text
        assert "password" not in r_ok.text.lower()
        assert SESSION_COOKIE_NAME in r_ok.cookies
        assert CSRF_COOKIE_NAME in r_ok.cookies

        # 4. Duplicate email rejection (case-insensitive)
        r_dup = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Duplicate",
                "email": "raunak@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_dup.status_code == 409


def test_login_errors_dummy_hash_rate_limit_and_inactive_user(tmp_path):
    db_file = tmp_path / "auth_login.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Aditya Pathak",
                "email": "aditya@kiit.ac.in",
                "password": "StrongPassword123",
            },
        )
        assert reg.status_code == 201
        user_id = reg.json()["id"]

        # Unknown email calls dummy Argon2id verification and returns generic 401
        with patch("app.main.verify_dummy_password") as mock_dummy:
            r_unknown = client.post(
                "/api/auth/login",
                headers=DEV_ORIGIN,
                json={"email": "nobody@kiit.ac.in", "password": "StrongPassword123"},
            )
            assert r_unknown.status_code == 401
            assert r_unknown.json()["detail"] == "Invalid email or password."
            mock_dummy.assert_called_once()

        # Wrong password returns identical generic 401
        r_wrong = client.post(
            "/api/auth/login",
            headers=DEV_ORIGIN,
            json={"email": "aditya@kiit.ac.in", "password": "WrongPassword999"},
        )
        assert r_wrong.status_code == 401
        assert r_wrong.json()["detail"] == "Invalid email or password."

        # Rate limiting: 4 more wrong attempts -> total 5 -> 6th blocked with 429
        for _ in range(4):
            client.post(
                "/api/auth/login",
                headers=DEV_ORIGIN,
                json={"email": "aditya@kiit.ac.in", "password": "WrongPassword999"},
            )
        r_limited = client.post(
            "/api/auth/login",
            headers=DEV_ORIGIN,
            json={"email": "aditya@kiit.ac.in", "password": "StrongPassword123"},
        )
        assert r_limited.status_code == 429

        # Inactive account rejection
        app.state.login_rate_limiter.reset("testclient", "aditya@kiit.ac.in")
        set_student_active(user_id, False, db_path=db_file)
        r_inactive = client.post(
            "/api/auth/login",
            headers=DEV_ORIGIN,
            json={"email": "aditya@kiit.ac.in", "password": "StrongPassword123"},
        )
        assert r_inactive.status_code == 403


def test_cookie_attributes_csrf_origin_logout_and_me(tmp_path):
    db_file = tmp_path / "auth_csrf.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        r_reg = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Srijan Shrivastava",
                "email": "srijan@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_reg.status_code == 201
        set_cookies = r_reg.headers.get_list("set-cookie")
        sess_cookie_hdr = next(c for c in set_cookies if c.startswith(f"{SESSION_COOKIE_NAME}="))
        csrf_cookie_hdr = next(c for c in set_cookies if c.startswith(f"{CSRF_COOKIE_NAME}="))

        # Session cookie attributes
        assert "HttpOnly" in sess_cookie_hdr
        assert "SameSite=lax" in sess_cookie_hdr
        assert "Path=/api" in sess_cookie_hdr
        assert "Max-Age=604800" in sess_cookie_hdr

        # CSRF cookie attributes (must be readable by JS -> no HttpOnly)
        assert "HttpOnly" not in csrf_cookie_hdr
        assert "SameSite=lax" in csrf_cookie_hdr
        assert "Path=/" in csrf_cookie_hdr
        assert "Max-Age=604800" in csrf_cookie_hdr

        csrf_val = client.cookies.get(CSRF_COOKIE_NAME)

        # /api/auth/me returns safe profile fields only
        r_me = client.get("/api/auth/me")
        assert r_me.status_code == 200
        assert set(r_me.json().keys()) == {"id", "email", "full_name", "role"}
        assert r_me.json()["email"] == "srijan@kiit.ac.in"

        # Logout without Origin/Referer -> 403
        r_no_origin = client.post("/api/auth/logout", headers={CSRF_HEADER_NAME: csrf_val})
        assert r_no_origin.status_code == 403

        # Logout with untrusted Origin -> 403
        r_bad_origin = client.post(
            "/api/auth/logout",
            headers={"Origin": "https://evil.example.com", CSRF_HEADER_NAME: csrf_val},
        )
        assert r_bad_origin.status_code == 403

        # Logout with missing/invalid CSRF token -> 403
        r_bad_csrf = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://localhost:5173", CSRF_HEADER_NAME: "wrong-token"},
        )
        assert r_bad_csrf.status_code == 403

        # Valid Origin + CSRF -> 200 and revokes session
        r_logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://localhost:5173", CSRF_HEADER_NAME: csrf_val},
        )
        assert r_logout.status_code == 200
        assert r_logout.json() == {"logged_out": True}

        # Subsequent /api/auth/me fails with 401
        assert client.get("/api/auth/me").status_code == 401


def test_expired_and_revoked_sessions_rejected_by_me(tmp_path):
    db_file = tmp_path / "auth_exp_rev.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        r_reg = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Session Test",
                "email": "sess@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        user_id = r_reg.json()["id"]
        assert client.get("/api/auth/me").status_code == 200

        # Revoke all sessions -> /api/auth/me returns 401
        revoke_all_sessions(user_id, db_path=db_file)
        assert client.get("/api/auth/me").status_code == 401

        # Insert an expired session cookie manually -> /api/auth/me returns 401
        raw_exp = generate_session_token()
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        insert_student_session(
            session_id="SESS-EXP-API",
            student_id=user_id,
            token_hash=hash_session_token(raw_exp),
            expires_at=past,
            created_at=now,
            db_path=db_file,
        )
        client.cookies.set(SESSION_COOKIE_NAME, raw_exp)
        assert client.get("/api/auth/me").status_code == 401


def test_production_cors_and_secure_cookie_configuration(tmp_path, monkeypatch):
    db_file = tmp_path / "auth_prod.db"
    init_db(db_file)

    monkeypatch.setenv("OPSIDIAN_ENV", "production")
    monkeypatch.delenv("OPSIDIAN_CORS_ORIGINS", raising=False)
    with pytest.raises(ValueError, match="OPSIDIAN_CORS_ORIGINS"):
        create_app(db_path=db_file)

    monkeypatch.setenv("OPSIDIAN_CORS_ORIGINS", "https://radar.opsidian.dev")
    prod_app = create_app(db_path=db_file)
    assert prod_app.state.security_settings["corsOrigins"] == ["https://radar.opsidian.dev"]

    with TestClient(prod_app) as client:
        r_reg = client.post(
            "/api/auth/register",
            headers={"Origin": "https://radar.opsidian.dev"},
            json={
                "full_name": "Prod Student",
                "email": "prod@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_reg.status_code == 201
        set_cookies = r_reg.headers.get_list("set-cookie")
        sess_hdr = next(c for c in set_cookies if c.startswith(f"{SESSION_COOKIE_NAME}="))
        csrf_hdr = next(c for c in set_cookies if c.startswith(f"{CSRF_COOKIE_NAME}="))
        assert "Secure" in sess_hdr
        assert "Secure" in csrf_hdr
