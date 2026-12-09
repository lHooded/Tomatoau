"""This router contains the routes for teachers - creating and editing exercises, reviewing
submitted work and marking it.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError, model_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from src.api_schemas import (
    TeacherExerciseDetail,
    TeacherExerciseListItem,
    TeacherMarkResponse,
    TeacherSubmissionRow,
)
from src.auth.deps import require_teacher
from src.database import get_session
from src.exercises import get_exercise, list_exercises
from src.grading import GRADERS
from src.models import Exercise, Mark, Submission, User, utc_now
from src.submissions import latest_submission, latest_submissions_for_exercise

router = APIRouter(prefix="/teacher", tags=["teacher"])


def _require_positive_max_score(max_score: float | None) -> None:
    """None is allowed (not markable). Otherwise must be positive. (Infinity and NaN are
    rejected by allow_inf_nan=False on the request models, so we just need a > 0 check.)
    """
    if max_score is not None and not (max_score > 0):
        raise ValueError("max_score must be a positive finite number.")


class CreateExerciseRequest(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1)
    solution: dict[str, Any]
    exercise_type: str = "dfa"
    visible_to_students: bool = False
    # None = not markable.
    max_score: float | None = Field(default=None, allow_inf_nan=False)

    @model_validator(mode="after")
    def _check_max_score(self) -> "CreateExerciseRequest":
        _require_positive_max_score(self.max_score)
        return self


class PatchExerciseRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    prompt: str | None = Field(default=None, min_length=1)
    solution: dict[str, Any] | None = None
    visible_to_students: bool | None = None
    # Omitted = unchanged; null = not markable.
    max_score: float | None = Field(default=None, allow_inf_nan=False)

    @model_validator(mode="after")
    def _check_max_score(self) -> "PatchExerciseRequest":
        if "max_score" in self.model_fields_set:
            _require_positive_max_score(self.max_score)
        return self


class UpsertMarkRequest(BaseModel):
    score: float = Field(allow_inf_nan=False)
    comment: str | None = None
    based_on_submission_id: UUID


def _validate_solution(exercise_type: str, solution: dict[str, Any]) -> None:
    grader = GRADERS.get(exercise_type)
    if grader is None:
        raise HTTPException(
            status_code=400,
            detail=f"Exercise type '{exercise_type}' is not supported.",
        )
    try:
        grader.validate(solution)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


def _require_owned(ex: Exercise | None, exercise_id: str, teacher: User) -> Exercise:
    if ex is None:
        raise HTTPException(
            status_code=404, detail=f"Exercise '{exercise_id}' not found."
        )
    if ex.created_by != teacher.id:
        raise HTTPException(
            status_code=403, detail="Only the owner can edit this exercise."
        )
    return ex


def _require_max_score_compatible_with_marks(
    session: Session, exercise_id: str, max_score: float | None
) -> None:
    """Prevents changing the max_score in a way which would invalidate marks already given.
    """
    marks = session.exec(select(Mark).where(Mark.exercise_id == exercise_id)).all()
    if not marks:
        return
    if max_score is None:
        raise HTTPException(
            status_code=400,
            detail="Cannot clear max_score while marks exist for this exercise.",
        )
    highest = max(m.score for m in marks)
    if highest > max_score:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot lower max_score below existing marks (highest is {highest}).",
        )


def _apply_mark_fields(
    mark: Mark,
    *,
    score: float,
    comment: str | None,
    based_on_submission_id: UUID,
    set_by: UUID,
    updated_at: datetime,
) -> None:
    """Copy the fields of an upsert request to a Mark row."""
    mark.score = score
    mark.comment = comment
    mark.based_on_submission_id = based_on_submission_id
    mark.set_by = set_by
    mark.updated_at = updated_at


@router.get("/exercises")
def teacher_list_exercises(
    session: Session = Depends(get_session),
    teacher: User = Depends(require_teacher),
) -> list[TeacherExerciseListItem]:
    return [
        TeacherExerciseListItem.from_exercise(ex, teacher)
        for ex in list_exercises(session)
    ]


@router.get("/exercises/{exercise_id}")
def teacher_get_exercise(
    exercise_id: str,
    session: Session = Depends(get_session),
    teacher: User = Depends(require_teacher),
) -> TeacherExerciseDetail:
    ex = get_exercise(session, exercise_id)
    if ex is None:
        raise HTTPException(
            status_code=404, detail=f"Exercise '{exercise_id}' not found."
        )
    return TeacherExerciseDetail.from_exercise(ex, teacher)


@router.post("/exercises", status_code=201)
def teacher_create_exercise(
    body: CreateExerciseRequest,
    session: Session = Depends(get_session),
    teacher: User = Depends(require_teacher),
) -> TeacherExerciseDetail:
    if get_exercise(session, body.id) is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Exercise id '{body.id}' already exists.",
        )

    _validate_solution(body.exercise_type, body.solution)

    ex = Exercise(
        id=body.id,
        title=body.title,
        prompt=body.prompt,
        exercise_type=body.exercise_type,
        solution=body.solution,
        solution_revision=1,
        created_by=teacher.id,
        visible_to_students=body.visible_to_students,
        max_score=body.max_score,
    )
    session.add(ex)
    session.commit()
    session.refresh(ex)
    return TeacherExerciseDetail.from_exercise(ex, teacher)


@router.patch("/exercises/{exercise_id}")
def teacher_patch_exercise(
    exercise_id: str,
    body: PatchExerciseRequest,
    session: Session = Depends(get_session),
    teacher: User = Depends(require_teacher),
) -> TeacherExerciseDetail:
    ex = _require_owned(get_exercise(session, exercise_id), exercise_id, teacher)

    if body.title is not None:
        ex.title = body.title
    if body.prompt is not None:
        ex.prompt = body.prompt
    if body.solution is not None:
        _validate_solution(ex.exercise_type, body.solution)
        ex.solution = body.solution
        ex.solution_revision += 1
    if body.visible_to_students is not None:
        ex.visible_to_students = body.visible_to_students
    if "max_score" in body.model_fields_set:
        _require_max_score_compatible_with_marks(session, exercise_id, body.max_score)
        ex.max_score = body.max_score

    session.add(ex)
    session.commit()
    session.refresh(ex)
    return TeacherExerciseDetail.from_exercise(ex, teacher)


@router.get("/exercises/{exercise_id}/submissions")
def teacher_list_submissions(
    exercise_id: str,
    session: Session = Depends(get_session),
    _teacher: User = Depends(require_teacher),
) -> list[TeacherSubmissionRow]:
    ex = get_exercise(session, exercise_id)
    if ex is None:
        raise HTTPException(
            status_code=404, detail=f"Exercise '{exercise_id}' not found."
        )

    rows = latest_submissions_for_exercise(session, exercise_id)
    return [
        TeacherSubmissionRow.from_row(sub, user, exercise_revision=ex.solution_revision)
        for sub, user in rows
    ]


@router.get("/exercises/{exercise_id}/marks")
def teacher_list_marks(
    exercise_id: str,
    session: Session = Depends(get_session),
    _teacher: User = Depends(require_teacher),
) -> list[TeacherMarkResponse]:
    if get_exercise(session, exercise_id) is None:
        raise HTTPException(
            status_code=404, detail=f"Exercise '{exercise_id}' not found."
        )

    marks = session.exec(select(Mark).where(Mark.exercise_id == exercise_id)).all()
    return [TeacherMarkResponse.from_mark(m) for m in marks]


@router.put("/exercises/{exercise_id}/marks/{student_user_id}")
def teacher_upsert_mark(
    exercise_id: str,
    student_user_id: UUID,
    body: UpsertMarkRequest,
    session: Session = Depends(get_session),
    teacher: User = Depends(require_teacher),
) -> TeacherMarkResponse:
    """Sets or replaces the single official mark for this student on this exercise.

    The mark must refer to the submission which it is based on and this submission must
    be for this student on this exercise.
    """
    ex = get_exercise(session, exercise_id)
    if ex is None:
        raise HTTPException(
            status_code=404, detail=f"Exercise '{exercise_id}' not found."
        )

    if ex.max_score is None:
        raise HTTPException(status_code=400, detail="This exercise is not markable.")

    target = session.get(User, student_user_id)
    if target is None or target.role != "student":
        raise HTTPException(
            status_code=400, detail="Marks can only be set for student accounts."
        )

    if not (0 <= body.score <= ex.max_score):
        raise HTTPException(
            status_code=400,
            detail=f"Score must be between 0 and {ex.max_score}.",
        )

    if (
        latest_submission(session, user_id=student_user_id, exercise_id=exercise_id)
        is None
    ):
        raise HTTPException(
            status_code=400,
            detail="Student has no submissions for this exercise.",
        )

    based_on = session.get(Submission, body.based_on_submission_id)
    if (
        based_on is None
        or based_on.user_id != student_user_id
        or based_on.exercise_id != exercise_id
    ):
        raise HTTPException(
            status_code=400,
            detail="based_on_submission_id must belong to this student and exercise.",
        )

    now = utc_now()
    existing = session.exec(
        select(Mark)
        .where(Mark.exercise_id == exercise_id)
        .where(Mark.user_id == student_user_id)
    ).first()

    if existing is None:
        mark = Mark(
            user_id=student_user_id,
            exercise_id=exercise_id,
            score=body.score,
            comment=body.comment,
            based_on_submission_id=body.based_on_submission_id,
            set_by=teacher.id,
            created_at=now,
            updated_at=now,
        )
        session.add(mark)
        try:
            session.commit()
        except IntegrityError:
            # Another teacher inserted a mark for the same user between our check and
            # our insert. The unique constraint on (user, exercise) prevented it, so we
            # recover by updating the existing row.
            session.rollback()
            existing = session.exec(
                select(Mark)
                .where(Mark.exercise_id == exercise_id)
                .where(Mark.user_id == student_user_id)
            ).first()
            if existing is None:
                raise
            _apply_mark_fields(
                existing,
                score=body.score,
                comment=body.comment,
                based_on_submission_id=body.based_on_submission_id,
                set_by=teacher.id,
                updated_at=now,
            )
            session.add(existing)
            session.commit()
            mark = existing
    else:
        _apply_mark_fields(
            existing,
            score=body.score,
            comment=body.comment,
            based_on_submission_id=body.based_on_submission_id,
            set_by=teacher.id,
            updated_at=now,
        )
        session.add(existing)
        session.commit()
        mark = existing

    session.refresh(mark)
    return TeacherMarkResponse.from_mark(mark)
