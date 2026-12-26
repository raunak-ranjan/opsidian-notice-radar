from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.db.database import get_connection, init_db
from app.main import create_app

DEV_ORIGIN = {"Origin": "http://localhost:5173"}


def test_origin_validation_on_login_and_registration(tmp_path):
    db_file = tmp_path / "stage2a1_origin.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # 1. Untrusted Origin rejected on registration (403)
        r_reg_bad = client.post(
            "/api/auth/register",
            headers={"Origin": "https://evil.example.com"},
            json={
                "full_name": "Bad Origin",
                "email": "bad1@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_reg_bad.status_code == 403

        # 2. Missing Origin and Referer rejected on registration (403)
        r_reg_none = client.post(
            "/api/auth/register",
            json={
                "full_name": "No Origin",
                "email": "bad2@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_reg_none.status_code == 403

        # 3. Trusted Referer fallback accepted when Origin is absent (201)
        r_reg_ref = client.post(
            "/api/auth/register",
            headers={"Referer": "http://localhost:5173/register"},
            json={
                "full_name": "Referer User",
                "email": "ref@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_reg_ref.status_code == 201

        # 4. Untrusted Origin rejected on login (403)
        r_login_bad = client.post(
            "/api/auth/login",
            headers={"Origin": "https://evil.example.com"},
            json={"email": "ref@kiit.ac.in", "password": "ValidPassword123"},
        )
        assert r_login_bad.status_code == 403

        # 5. Missing Origin and Referer rejected on login (403)
        r_login_none = client.post(
            "/api/auth/login",
            json={"email": "ref@kiit.ac.in", "password": "ValidPassword123"},
        )
        assert r_login_none.status_code == 403

        # 6. Trusted Origin accepted on login (200)
        r_login_ok = client.post(
            "/api/auth/login",
            headers=DEV_ORIGIN,
            json={"email": "ref@kiit.ac.in", "password": "ValidPassword123"},
        )
        assert r_login_ok.status_code == 200


def test_aggregate_per_ip_rate_limiter_and_forwarded_header_resistance(tmp_path):
    db_file = tmp_path / "stage2a1_ratelimit.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # Register one real user (consumes 1 aggregate IP attempt -> 1/20)
        r_reg = client.post(
            "/api/auth/register",
            headers=DEV_ORIGIN,
            json={
                "full_name": "Aggregate User",
                "email": "agg@kiit.ac.in",
                "password": "ValidPassword123",
            },
        )
        assert r_reg.status_code == 201

        # Successful login (2/20) does NOT reset aggregate IP limiter
        r_ok = client.post(
            "/api/auth/login",
            headers=DEV_ORIGIN,
            json={"email": "agg@kiit.ac.in", "password": "ValidPassword123"},
        )
        assert r_ok.status_code == 200

        # Spray 18 distinct emails from same direct IP (even with changing X-Forwarded-For!)
        with patch("app.main.verify_dummy_password"):
            for i in range(18):
                resp = client.post(
                    "/api/auth/login",
                    headers={**DEV_ORIGIN, "X-Forwarded-For": f"203.0.113.{i + 1}"},
                    json={"email": f"spray{i}@kiit.ac.in", "password": "WrongPassword123"},
                )
                assert resp.status_code == 401

            # 21st attempt from same direct IP -> 429 regardless of X-Forwarded-For
            r_blocked = client.post(
                "/api/auth/login",
                headers={**DEV_ORIGIN, "X-Forwarded-For": "198.51.100.99"},
                json={"email": "fresh_email@kiit.ac.in", "password": "ValidPassword123"},
            )
            assert r_blocked.status_code == 429

            # Registration from same blocked IP also hits aggregate 429
            r_reg_blocked = client.post(
                "/api/auth/register",
                headers=DEV_ORIGIN,
                json={
                    "full_name": "Blocked Reg",
                    "email": "blocked_reg@kiit.ac.in",
                    "password": "ValidPassword123",
                },
            )
            assert r_reg_blocked.status_code == 429


def test_independent_direct_ips_for_aggregate_limiter(tmp_path):
    db_file = tmp_path / "stage2a1_multi_ip.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    # Exhaust IP A directly on aggregate limiter
    for _ in range(20):
        assert app.state.auth_ip_rate_limiter.record_attempt("192.0.2.10", "__all__") is True
    assert app.state.auth_ip_rate_limiter.record_attempt("192.0.2.10", "__all__") is False

    # IP B remains unaffected
    assert app.state.auth_ip_rate_limiter.record_attempt("192.0.2.20", "__all__") is True


def test_concurrent_duplicate_registration_race(tmp_path):
    db_file = tmp_path / "stage2a1_race.db"
    init_db(db_file)
    app = create_app(db_path=db_file)

    def _register_once():
        with TestClient(app) as c:
            return c.post(
                "/api/auth/register",
                headers=DEV_ORIGIN,
                json={
                    "full_name": "Race User",
                    "email": "race@kiit.ac.in",
                    "password": "ValidPassword123",
                },
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_register_once)
        f2 = pool.submit(_register_once)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [201, 409]

    with get_connection(db_file) as conn:
        cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM students WHERE email = 'race@kiit.ac.in'"
        ).fetchone()["c"]
    assert cnt == 1
