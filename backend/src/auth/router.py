"""Request a passwordless sign-in code by email, verify it, and get a session cookie. There
are no passwords. New accounts are also required to check a consent checkbox, since
submissions may be used in research evaluations.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlmodel import Session, col, select

from src.auth.config import (
    CODE_TTL_MINUTES,
    EMAIL_CODE_WINDOW_MINUTES,
    MAX_CODE_ATTEMPTS,
    MAX_CODES_PER_EMAIL_PER_WINDOW,
    SESSION_COOKIE_NAME,
    SESSION_DAYS,
    email_domain_allowed,
    is_production,
    new_session_token,
)
from src.auth.deps import get_optional_user, public_user
from src.auth.email import deliver_login_code
from src.auth.limiter import limiter
from src.auth.otp import codes_equal, generate_code, hash_code
from src.api_schemas import OkResponse, PublicUser, RequestCodeResponse, VerifyResponse
from src.database import get_session
from src.models import AuthSession, LoginCode, User

router = APIRouter(prefix="/auth", tags=["auth"])


class RequestCodeBody(BaseModel):
    email: EmailStr


class VerifyBody(BaseModel):
    email: EmailStr
    code: str = Field(min_length=4, max_length=12)
    consent: bool = False


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _require_allowed_email(email: str) -> str:
    """Normalise and reject email addresses not belonging to the allowed university
    domains.
    """
    email = _normalize_email(email)
    if not email_domain_allowed(email):
        raise HTTPException(
            status_code=400,
            detail="Sign-in is limited to University of Sydney and UNSW email addresses.",
        )
    return email


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_production(),
        max_age=SESSION_DAYS * 24 * 60 * 60,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=is_production(),
    )


@router.post("/request-code", response_model_exclude_none=True)
@limiter.limit("10/15minutes")
def request_code(
    request: Request,
    body: RequestCodeBody,
    session: Session = Depends(get_session),
) -> RequestCodeResponse:
    """Creates a sign-in code for this email address and sends it. This endpoint is rate
    limited on both the client IP address and the email address being sent to, to
    prevent abuse (e.g. spamming someone's inbox).
    """
    email = _require_allowed_email(str(body.email))
    now = datetime.now(timezone.utc)

    window_start = now - timedelta(minutes=EMAIL_CODE_WINDOW_MINUTES)
    recent_count = (
        session.scalar(
            select(func.count())
            .select_from(LoginCode)
            .where(
                LoginCode.email == email,
                LoginCode.created_at >= window_start,
            )
        )
        or 0
    )
    if recent_count >= MAX_CODES_PER_EMAIL_PER_WINDOW:
        raise HTTPException(
            status_code=429,
            detail="Too many login codes requested for this email. Try again later.",
        )

    # Requesting a new code antiquates all codes still outstanding for this email
    # address, meaning only the most recent code can ever be used.
    existing = session.exec(
        select(LoginCode).where(
            LoginCode.email == email,
            col(LoginCode.used_at).is_(None),
        )
    ).all()
    for row in existing:
        row.used_at = now
        session.add(row)

    code = generate_code()
    session.add(
        LoginCode(
            email=email,
            code_hash=hash_code(code),
            expires_at=now + timedelta(minutes=CODE_TTL_MINUTES),
            created_at=now,
        )
    )
    session.commit()

    try:
        revealed = deliver_login_code(email, code)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    is_new = session.exec(select(User).where(User.email == email)).first() is None
    return RequestCodeResponse(ok=True, is_new=is_new, dev_code=revealed)


@router.post("/verify")
@limiter.limit("10/15minutes")
def verify_code(
    request: Request,
    response: Response,
    body: VerifyBody,
    session: Session = Depends(get_session),
) -> VerifyResponse:
    """Checks a sign-in code, and if successful creates the account (if necessary) and sets
    the session cookie.
    """
    email = _require_allowed_email(str(body.email))
    now = datetime.now(timezone.utc)

    login_code = session.exec(
        select(LoginCode)
        .where(
            LoginCode.email == email,
            col(LoginCode.used_at).is_(None),
        )
        .order_by(col(LoginCode.created_at).desc())
    ).first()

    if login_code is None:
        raise HTTPException(status_code=400, detail="Invalid or expired login code.")

    expires = login_code.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now or login_code.attempt_count >= MAX_CODE_ATTEMPTS:
        login_code.used_at = now
        session.add(login_code)
        session.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired login code.")

    if not codes_equal(body.code, login_code.code_hash):
        # Track the number of failed guesses, after some amount of guesses we forget the
        # code.
        login_code.attempt_count += 1
        if login_code.attempt_count >= MAX_CODE_ATTEMPTS:
            login_code.used_at = now
        session.add(login_code)
        session.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired login code.")

    login_code.used_at = now
    session.add(login_code)

    user = session.exec(select(User).where(User.email == email)).first()
    if user is None:
        if not body.consent:
            raise HTTPException(
                status_code=400,
                detail="Consent is required to create an account.",
            )
        user = User(
            email=email,
            role="student",
            consent_given_at=now,
            created_at=now,
        )
        session.add(user)
        session.flush()

    token = new_session_token()
    session.add(
        AuthSession(
            id=token,
            user_id=user.id,
            expires_at=now + timedelta(days=SESSION_DAYS),
            created_at=now,
        )
    )
    session.commit()
    session.refresh(user)

    _set_session_cookie(response, token)
    return VerifyResponse(ok=True, user=public_user(user))


@router.post("/logout")
def logout(
    response: Response,
    session: Session = Depends(get_session),
    session_id: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> OkResponse:
    if session_id:
        auth_session = session.get(AuthSession, session_id)
        if auth_session is not None:
            session.delete(auth_session)
            session.commit()
    _clear_session_cookie(response)
    return OkResponse(ok=True)


@router.get("/me")
def me(user: User | None = Depends(get_optional_user)) -> PublicUser:
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return public_user(user)
