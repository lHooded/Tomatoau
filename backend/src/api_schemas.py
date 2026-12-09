"""This file contains response models for the HTTP API. These models are the "single source
of truth" for response structures, since they are used for both serialization in FastAPI
and generation of the API schema. This schema is used to generate types for the frontend
via `npm run gen:api` in `frontend/`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.models import Exercise, Mark, Submission, User


class HealthResponse(BaseModel):
    status: str


class MetaResponse(BaseModel):
    app_env: str
    supported_exercise_types: list[str]


class PublicUser(BaseModel):
    id: UUID
    email: str
    role: str

    @classmethod
    def from_user(cls, user: User) -> PublicUser:
        return cls(id=user.id, email=user.email, role=user.role)


class OkResponse(BaseModel):
    ok: bool = True


class RequestCodeResponse(BaseModel):
    ok: bool = True
    is_new: bool
    # Omitted/null in production; present in development when code is returned in the
    # body.
    dev_code: str | None = None


class VerifyResponse(BaseModel):
    ok: bool = True
    user: PublicUser


class PublicExercise(BaseModel):
    id: str
    title: str
    prompt: str
    exercise_type: str

    @classmethod
    def from_exercise(cls, ex: Exercise) -> PublicExercise:
        return cls(
            id=ex.id,
            title=ex.title,
            prompt=ex.prompt,
            exercise_type=ex.exercise_type,
        )


class GradeResponse(BaseModel):
    """The outcome of grading a submission from the student's perspective."""

    model_config = ConfigDict(extra="ignore")

    grade: float | None
    equivalent: bool | None
    counterexample: str | None
    feedback: str | None
    status: str


class MySubmissionResponse(BaseModel):
    id: UUID
    exercise_id: str
    created_at: datetime
    submission: dict[str, Any]
    result: GradeResponse

    @classmethod
    def from_row(cls, row: Submission) -> MySubmissionResponse:
        return cls(
            id=row.id,
            exercise_id=row.exercise_id,
            created_at=row.created_at,
            submission=row.submission,
            result=GradeResponse.model_validate(row.result),
        )


class TeacherExerciseListItem(BaseModel):
    id: str
    title: str
    exercise_type: str
    is_owner: bool
    visible_to_students: bool
    max_score: float | None
    solution_revision: int

    @classmethod
    def from_exercise(cls, ex: Exercise, teacher: User) -> TeacherExerciseListItem:
        return cls(
            id=ex.id,
            title=ex.title,
            exercise_type=ex.exercise_type,
            is_owner=ex.created_by == teacher.id,
            visible_to_students=ex.visible_to_students,
            max_score=ex.max_score,
            solution_revision=ex.solution_revision,
        )


class TeacherExerciseDetail(TeacherExerciseListItem):
    prompt: str
    solution: dict[str, Any]

    @classmethod
    def from_exercise(cls, ex: Exercise, teacher: User) -> TeacherExerciseDetail:
        base = TeacherExerciseListItem.from_exercise(ex, teacher)
        return cls(
            **base.model_dump(),
            prompt=ex.prompt,
            solution=ex.solution,
        )


class TeacherSubmissionRow(BaseModel):
    """One user's latest attempt on an exercise"""

    id: UUID
    user_id: UUID
    email: str
    role: str
    created_at: datetime
    result: dict[str, Any]
    submission: dict[str, Any]
    solution_revision: int
    # True when this exercise solution has changed since this attempt was graded, which
    # means this result may be out of date.
    result_stale: bool

    @classmethod
    def from_row(
        cls, sub: Submission, user: User, *, exercise_revision: int
    ) -> TeacherSubmissionRow:
        return cls(
            id=sub.id,
            user_id=sub.user_id,
            email=user.email,
            role=user.role,
            created_at=sub.created_at,
            result=sub.result,
            submission=sub.submission,
            solution_revision=sub.solution_revision,
            result_stale=sub.solution_revision < exercise_revision,
        )


class TeacherMarkResponse(BaseModel):
    id: UUID
    user_id: UUID
    exercise_id: str
    score: float
    comment: str | None
    based_on_submission_id: UUID
    set_by: UUID
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_mark(cls, mark: Mark) -> TeacherMarkResponse:
        return cls(
            id=mark.id,
            user_id=mark.user_id,
            exercise_id=mark.exercise_id,
            score=mark.score,
            comment=mark.comment,
            based_on_submission_id=mark.based_on_submission_id,
            set_by=mark.set_by,
            created_at=mark.created_at,
            updated_at=mark.updated_at,
        )


class GradeRequest(BaseModel):
    exercise_id: str
    submission: dict[str, Any]
