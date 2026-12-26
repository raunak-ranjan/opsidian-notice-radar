from fastapi.testclient import TestClient

from app.bootstrap_admin import create_bootstrap_admin
from app.services.security_config import CSRF_COOKIE_NAME, CSRF_HEADER_NAME

DEV_ORIGIN = "http://localhost:5173"


def login_as_admin(app, db_path, email="admin@opsidian.dev", password="AdminPassword123") -> tuple[TestClient, dict]:
    create_bootstrap_admin(
        email=email,
        full_name="OPSIDIAN Admin",
        password=password,
        db_path=db_path,
    )
    client = TestClient(app)
    resp = client.post(
        "/api/auth/login",
        headers={"Origin": DEV_ORIGIN},
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200
    csrf_token = client.cookies.get(CSRF_COOKIE_NAME)
    headers = {"Origin": DEV_ORIGIN, CSRF_HEADER_NAME: csrf_token}
    return client, headers


def register_and_login_student(
    app,
    email="student@kiit.ac.in",
    full_name="Test Student",
    password="StudentPassword123",
) -> tuple[TestClient, dict, dict]:
    client = TestClient(app)
    resp = client.post(
        "/api/auth/register",
        headers={"Origin": DEV_ORIGIN},
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert resp.status_code == 201
    csrf_token = client.cookies.get(CSRF_COOKIE_NAME)
    headers = {"Origin": DEV_ORIGIN, CSRF_HEADER_NAME: csrf_token}
    return client, headers, resp.json()
