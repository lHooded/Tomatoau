"""The tables of the database, using SQLModel. The changes to the schema are handled by
Alembic.
"""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Column, DateTime, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Exercise(SQLModel, table=True):
    """Model construction exercise with a stored reference solution."""

    __tablename__ = "exercises"

    id: str = Field(primary_key=True, max_length=100, description="URL-friendly slug")
    title: str = Field(max_length=200)
    prompt: str = Field(sa_column=Column(Text, nullable=False))
    exercise_type: str = Field(default="dfa", max_length=20)
    solution: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    solution_revision: int = Field(default=1)
    created_by: UUID | None = Field(
        default=None,
        foreign_key="users.id",
        index=True,
    )
    visible_to_students: bool = Field(default=False)
    max_score: float | None = Field(default=None)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(max_length=320, unique=True, index=True)
    role: str = Field(default="student", max_length=20)
    consent_given_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class LoginCode(SQLModel, table=True):
    """A sign-in code emailed to the user which can only be used once. Only the hash is
    stored.
    """

    __tablename__ = "login_codes"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(max_length=320, index=True)
    code_hash: str = Field(max_length=64)
    expires_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    used_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    attempt_count: int = Field(default=0)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class AuthSession(SQLModel, table=True):
    """A secure browser session token."""

    __tablename__ = "sessions"

    id: str = Field(primary_key=True, max_length=64)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    expires_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Submission(SQLModel, table=True):
    """A single graded attempt by a signed in user.

    Only ever added, never updated or deleted, so the full history of a student's
    attempts is available.
    """

    __tablename__ = "submissions"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    exercise_id: str = Field(foreign_key="exercises.id", max_length=100, index=True)
    submission: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    result: dict[str, Any] = Field(
        sa_column=Column(JSONB, nullable=False),
        description="The grading result exactly as the student saw it.",
    )
    solution_revision: int = Field(default=1)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Mark(SQLModel, table=True):
    """One official mark per student per exercise (see uq_marks_user_exercise)"""

    __tablename__ = "marks"
    __table_args__ = (
        UniqueConstraint("user_id", "exercise_id", name="uq_marks_user_exercise"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    exercise_id: str = Field(foreign_key="exercises.id", max_length=100, index=True)
    score: float
    comment: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    based_on_submission_id: UUID = Field(foreign_key="submissions.id")
    set_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
