from __future__ import annotations

import getpass
from pathlib import Path
import re
import sqlite3
import uuid

from app.db.database import (
    DEFAULT_DB_PATH,
    count_admins,
    create_student,
    get_student_by_email,
    init_db,
)
from app.services.password_service import hash_password

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AdminBootstrapError(Exception):
    """Raised when admin bootstrap validation fails or an admin already exists."""


def create_bootstrap_admin(
    email: str,
    full_name: str,
    password: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict:
    """Create the initial local admin account once. Refuses if an admin already exists."""
    init_db(db_path)

    if count_admins(db_path) > 0:
        raise AdminBootstrapError(
            "An admin account already exists. Bootstrap can only create the first admin."
        )

    clean_email = (email or "").strip().lower()
    if not EMAIL_RE.match(clean_email):
        raise AdminBootstrapError("Invalid email address format.")

    clean_name = (full_name or "").strip()
    if len(clean_name) < 2:
        raise AdminBootstrapError("Full name must be at least 2 characters.")

    if get_student_by_email(clean_email, db_path=db_path):
        raise AdminBootstrapError(f"An account with email '{clean_email}' already exists.")

    password_hash = hash_password(password)
    admin_id = f"ADM-{uuid.uuid4().hex[:10].upper()}"

    try:
        return create_student(
            student_id=admin_id,
            email=clean_email,
            full_name=clean_name,
            password_hash=password_hash,
            role="admin",
            is_active=True,
            db_path=db_path,
        )
    except sqlite3.IntegrityError as exc:
        raise AdminBootstrapError(
            "An admin account already exists or email is already registered."
        ) from exc


def main() -> None:
    print("OPSIDIAN Notice Radar — One-Time Local Admin Bootstrap")
    email = input("Admin email: ").strip()
    full_name = input("Admin full name: ").strip()
    password = getpass.getpass("Admin password (hidden): ")
    confirm = getpass.getpass("Confirm password (hidden): ")

    if password != confirm:
        print("Error: Passwords do not match.")
        raise SystemExit(1)

    try:
        admin = create_bootstrap_admin(
            email=email,
            full_name=full_name,
            password=password,
        )
    except (AdminBootstrapError, ValueError) as exc:
        print(f"Bootstrap refused: {exc}")
        raise SystemExit(1) from exc

    print(f"Admin account created: {admin['id']} ({admin['email']})")


if __name__ == "__main__":
    main()
