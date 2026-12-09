"""FastAPI dependencies that get the user from the session cookie. Route handlers can use
the level of strictness they want: - get_optional_user (allows guests) -
get_current_user (must be signed in) - require_teacher (must be a teacher)
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Cookie, Depends, HTTPException
from sqlmodel import Session

from src.auth.config import SESSION_COOKIE_NAME
from src.database import get_session
from src.models import AuthSession, User
from src.api_schemas import PublicUser


def get_optional_user(
    session: Session = Depends(get_session),
    session_id: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> User | None:
    if not session_id:
        return None

    auth_session = session.get(AuthSession, session_id)
    if auth_session is None:
        return None

    now = datetime.now(timezone.utc)
    expires = auth_session.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        session.delete(auth_session)
        session.commit()
        return None

    return session.get(User, auth_session.user_id)


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def require_teacher(user: User = Depends(get_current_user)) -> User:
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="Teacher access required.")
    return user


def public_user(user: User) -> PublicUser:
    return PublicUser.from_user(user)
