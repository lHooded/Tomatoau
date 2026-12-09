"""Shared rate limiter (slowapi), based on client IP address. No global rate limit is set
here, but individual routes (e.g. sign-in endpoints) can use it to slow down
code-guessing.
"""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=[])
