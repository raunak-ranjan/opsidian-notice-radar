from __future__ import annotations

from collections import OrderedDict
import os
import secrets
import threading
import time
from typing import Optional
from urllib.parse import urlsplit

from app.services.session_service import SESSION_LIFETIME_DAYS

SESSION_COOKIE_NAME = "nr_session"
SESSION_COOKIE_MAX_AGE_SECONDS = SESSION_LIFETIME_DAYS * 24 * 60 * 60
SESSION_COOKIE_PATH = "/api"

CSRF_COOKIE_NAME = "nr_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"
CSRF_COOKIE_PATH = "/"

ALLOWED_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

DEFAULT_PORTS = {"http": 80, "https": 443}


def get_session_cookie_settings(is_production: bool = False) -> dict:
    """Return explicit session cookie settings; never derived from untrusted headers."""
    return {
        "key": SESSION_COOKIE_NAME,
        "httponly": True,
        "samesite": "lax",
        "secure": bool(is_production),
        "path": SESSION_COOKIE_PATH,
        "max_age": SESSION_COOKIE_MAX_AGE_SECONDS,
    }


def get_csrf_cookie_settings(is_production: bool = False) -> dict:
    """Return explicit double-submit CSRF cookie settings readable by the SPA."""
    return {
        "key": CSRF_COOKIE_NAME,
        "httponly": False,
        "samesite": "lax",
        "secure": bool(is_production),
        "path": CSRF_COOKIE_PATH,
        "max_age": SESSION_COOKIE_MAX_AGE_SECONDS,
    }


def _parse_normalized_origin(
    raw_url: Optional[str],
    allow_path: bool = False,
) -> Optional[tuple[str, str, int]]:
    """Parse and normalize (scheme, hostname, effective_port) or return None if malformed."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    candidate = raw_url.strip()
    if not candidate or candidate == "null":
        return None

    try:
        parsed = urlsplit(candidate)
        port = parsed.port
    except ValueError:
        return None

    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").lower()
    if scheme not in DEFAULT_PORTS or not hostname:
        return None
    if parsed.username or parsed.password:
        return None

    if not allow_path:
        if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            return None

    effective_port = port if port is not None else DEFAULT_PORTS[scheme]
    return (scheme, hostname, effective_port)


def validate_request_origin(
    origin: Optional[str],
    referer: Optional[str] = None,
    allowed_origins: list[str] | None = None,
) -> bool:
    """Validate Origin (or Referer fallback when Origin is absent) against allowlist.

    - Normalizes scheme, hostname, and effective port.
    - If Origin is present, it is authoritative (no Referer fallback if Origin is invalid).
    - If Origin is absent, falls back to Referer origin.
    - Missing both Origin and Referer is never treated as trusted.
    """
    raw_allowlist = allowed_origins if allowed_origins is not None else ALLOWED_CORS_ORIGINS
    normalized_allowlist = {
        norm
        for item in raw_allowlist
        if (norm := _parse_normalized_origin(item, allow_path=False)) is not None
    }
    if not normalized_allowlist:
        return False

    if origin is not None and origin.strip() != "":
        norm_origin = _parse_normalized_origin(origin, allow_path=False)
        return norm_origin in normalized_allowlist

    if referer is not None and referer.strip() != "":
        norm_referer = _parse_normalized_origin(referer, allow_path=True)
        return norm_referer in normalized_allowlist

    return False


def get_security_settings() -> dict:
    """Load explicit security configuration from OPSIDIAN_ENV and OPSIDIAN_CORS_ORIGINS."""
    env = (os.getenv("OPSIDIAN_ENV") or "development").strip().lower()
    is_production = env == "production"
    raw_origins = (os.getenv("OPSIDIAN_CORS_ORIGINS") or "").strip()

    if is_production:
        if not raw_origins:
            raise ValueError(
                "OPSIDIAN_CORS_ORIGINS must be explicitly configured with HTTPS origins in production."
            )
        origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
        if not origins:
            raise ValueError("OPSIDIAN_CORS_ORIGINS cannot be empty in production.")
        for origin in origins:
            if "*" in origin:
                raise ValueError("Wildcard CORS origins are forbidden in production.")
            norm = _parse_normalized_origin(origin, allow_path=False)
            if not norm or norm[0] != "https":
                raise ValueError(
                    f"Invalid production CORS origin '{origin}': must be a valid https:// origin."
                )
    else:
        if raw_origins:
            origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
            for origin in origins:
                if "*" in origin or _parse_normalized_origin(origin, allow_path=False) is None:
                    raise ValueError(f"Invalid development CORS origin '{origin}'.")
        else:
            origins = list(ALLOWED_CORS_ORIGINS)

    return {
        "env": env,
        "isProduction": is_production,
        "corsOrigins": origins,
        "sessionCookie": get_session_cookie_settings(is_production=is_production),
        "csrfCookie": get_csrf_cookie_settings(is_production=is_production),
    }


def generate_csrf_token() -> str:
    """Generate a random double-submit CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(cookie_token: Optional[str], header_token: Optional[str]) -> bool:
    """Constant-time comparison for double-submit CSRF validation."""
    if not cookie_token or not header_token:
        return False
    return secrets.compare_digest(cookie_token, header_token)


class LoginRateLimiter:
    """Thread-safe, bounded, process-local sliding-window rate limiter.

    Keyed by (direct_client_ip, normalized_email).
    - Purges expired entries before capacity checks.
    - Never evicts any unexpired (IP, email) key, regardless of attempt count.
    - Fails closed (returns False) for new keys if max_entries is reached.
    - Does NOT trust forwarded IP headers and is process-local (not distributed
      across multiple Uvicorn workers).
    """

    def __init__(
        self,
        max_attempts: int = 5,
        window_seconds: int = 60,
        max_entries: int = 10_000,
    ):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.max_entries = max_entries
        self._lock = threading.Lock()
        self._attempts: OrderedDict[tuple[str, str], list[float]] = OrderedDict()

    @staticmethod
    def _make_key(client_ip: str, email: str) -> tuple[str, str]:
        return ((client_ip or "unknown").strip(), (email or "").strip().lower())

    def _prune_window(self, timestamps: list[float], now: float) -> list[float]:
        cutoff = now - self.window_seconds
        return [t for t in timestamps if t > cutoff]

    def _purge_expired_entries(self, now: float) -> None:
        expired_keys = [
            k
            for k, ts in self._attempts.items()
            if not self._prune_window(ts, now)
        ]
        for k in expired_keys:
            self._attempts.pop(k, None)

    def is_allowed(self, client_ip: str, email: str, now: Optional[float] = None) -> bool:
        """Return True if the (ip, email) pair has remaining attempts in the window."""
        current = now if now is not None else time.monotonic()
        key = self._make_key(client_ip, email)

        with self._lock:
            timestamps = self._attempts.get(key, [])
            active = self._prune_window(timestamps, current)
            if active:
                self._attempts[key] = active
                self._attempts.move_to_end(key)
            else:
                self._attempts.pop(key, None)
            return len(active) < self.max_attempts

    def record_attempt(self, client_ip: str, email: str, now: Optional[float] = None) -> bool:
        """Record an attempt and return True if allowed, False if blocked or capacity exhausted."""
        current = now if now is not None else time.monotonic()
        key = self._make_key(client_ip, email)

        with self._lock:
            self._purge_expired_entries(current)

            if key in self._attempts:
                active = self._prune_window(self._attempts[key], current)
                if len(active) >= self.max_attempts:
                    self._attempts[key] = active
                    self._attempts.move_to_end(key)
                    return False
                active.append(current)
                self._attempts[key] = active
                self._attempts.move_to_end(key)
                return True

            if len(self._attempts) >= self.max_entries:
                # Never evict unexpired entries; fail closed for new keys until capacity frees
                return False

            self._attempts[key] = [current]
            return True

    def reset(self, client_ip: str, email: str) -> None:
        """Clear recorded attempts for (ip, email), e.g., after a successful login."""
        key = self._make_key(client_ip, email)
        with self._lock:
            self._attempts.pop(key, None)

    def entry_count(self) -> int:
        with self._lock:
            return len(self._attempts)
