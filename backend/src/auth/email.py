"""Sign-in codes. With a Resend API key configured, the code is emailed. Without one (local
development), the code is returned to the caller so it can be displayed directly on the
sign-in page.
"""

from __future__ import annotations

import logging

import httpx

from src.auth.config import CODE_TTL_MINUTES, email_from, is_development, resend_api_key

logger = logging.getLogger(__name__)


def deliver_login_code(email: str, code: str) -> str | None:
    """Send a sign-in code to the given user. Return the code if it should be displayed to
    the user (in development, when email is not configured). Return None if the code was
    sent via email.
    """
    key = resend_api_key()
    if key:
        _send_resend(email, code, key)
        return None

    if is_development():
        logger.warning("RESEND_API_KEY unset: revealing sign-in code for %s", email)
        logger.info("dev_code for %s: %s", email, code)
        return code

    raise RuntimeError("Email delivery is not configured")


def _send_resend(email: str, code: str, api_key: str) -> None:
    response = httpx.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "from": email_from(),
            "to": [email],
            "subject": "Your Automata Tool sign-in code",
            "text": (
                f"Your sign-in code is: {code}\n\n"
                f"It expires in {CODE_TTL_MINUTES} minutes. If you did not request this, "
                "you can ignore this email."
            ),
        },
        timeout=15.0,
    )
    if response.status_code >= 400:
        logger.error("Resend API error %s: %s", response.status_code, response.text)
        raise RuntimeError("Failed to send login email. Please try again later.")
