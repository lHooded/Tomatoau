"""Configuration options for authentication, read from the environment; plus a startup
sanity check.
"""

from __future__ import annotations

import os
import secrets

SESSION_COOKIE_NAME = "session"
SESSION_DAYS = 90
CODE_TTL_MINUTES = 10
MAX_CODE_ATTEMPTS = 5
MAX_CODES_PER_EMAIL_PER_WINDOW = 3
EMAIL_CODE_WINDOW_MINUTES = 15


def app_env() -> str:
    return os.environ.get("APP_ENV", "development").strip().lower()


def is_development() -> bool:
    return app_env() == "development"


def is_production() -> bool:
    return app_env() == "production"


def resend_api_key() -> str | None:
    key = os.environ.get("RESEND_API_KEY", "").strip()
    return key or None


def email_from() -> str:
    return os.environ.get(
        "EMAIL_FROM",
        "Automata Tool <onboarding@resend.dev>",
    ).strip()


def allowed_email_domains() -> list[str]:
    """Which domains can sign in."""
    raw = os.environ.get(
        "ALLOWED_EMAIL_DOMAINS",
        "sydney.edu.au,uni.sydney.edu.au,ad.unsw.edu.au,unsw.edu.au",
    ).strip()
    if raw == "*":
        return []
    return [part.strip().lower().lstrip("@") for part in raw.split(",") if part.strip()]


def email_domain_allowed(email: str) -> bool:
    domains = allowed_email_domains()
    if not domains:
        return True
    email = email.strip().lower()
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1]
    return domain in domains


def session_secret() -> str:
    secret = os.environ.get("SESSION_SECRET", "").strip()
    if secret:
        return secret
    if is_development():
        return "dev-only-session-secret-change-me"
    raise RuntimeError("SESSION_SECRET must be set in production")


def validate_auth_env() -> None:
    """Raise an error if running in production without an email delivery service and a
    session secret.
    """
    if not is_production():
        return
    if not resend_api_key():
        raise RuntimeError(
            "APP_ENV=production requires RESEND_API_KEY. "
            "Refusing to start without email delivery configured."
        )
    if not os.environ.get("SESSION_SECRET", "").strip():
        raise RuntimeError("APP_ENV=production requires SESSION_SECRET.")


def new_session_token() -> str:
    return secrets.token_urlsafe(32)
