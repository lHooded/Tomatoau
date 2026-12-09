"""This module contains code for generating and hashing sign-in codes. Codes are hashed
before being stored.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from src.auth.config import session_secret


def generate_code() -> str:
    """A 6 digit numeric code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(code: str) -> str:
    digest = hmac.new(
        session_secret().encode("utf-8"),
        code.strip().encode("utf-8"),
        hashlib.sha256,
    )
    return digest.hexdigest()


def codes_equal(code: str, code_hash: str) -> bool:
    return hmac.compare_digest(hash_code(code), code_hash)
