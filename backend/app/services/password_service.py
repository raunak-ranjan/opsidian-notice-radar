from __future__ import annotations

import re
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

_PASSWORD_HASHER = PasswordHasher(type=Type.ID)
_DUMMY_ARGON2_HASH = _PASSWORD_HASHER.hash("NoticeRadarDummyTimingGuard2026")


class PasswordPolicyError(ValueError):
    """Raised when a candidate password does not satisfy policy requirements."""


def validate_password_policy(password: str) -> None:
    """Validate password length and character diversity without logging secrets."""
    if not isinstance(password, str):
        raise PasswordPolicyError("Password must be a string.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"Password must not exceed {MAX_PASSWORD_LENGTH} characters."
        )
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise PasswordPolicyError(
            "Password must contain at least one letter and one number."
        )


def hash_password(password: str) -> str:
    """Validate policy and hash a password using Argon2id."""
    validate_password_policy(password)
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash safely."""
    if not password or not password_hash or not isinstance(password_hash, str):
        return False
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, password))
    except (VerifyMismatchError, InvalidHashError, VerificationError, ValueError):
        return False


def verify_dummy_password(password: str) -> None:
    """Run a constant-parameter Argon2id verify for unknown emails to mitigate timing enumeration."""
    verify_password(password or "dummy", _DUMMY_ARGON2_HASH)
