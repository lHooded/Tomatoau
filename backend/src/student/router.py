"""Student routes - viewing exercises and grading or restoring work"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlmodel import Session

from src.api_schemas import (
    GradeRequest,
    GradeResponse,
    MySubmissionResponse,
    PublicExercise,
)
from src.auth.deps import get_current_user, get_optional_user
from src.database import get_session
from src.exercises import get_exercise, list_visible_exercises
from src.grading import GRADERS
from src.models import Exercise, Submission, User
from src.submissions import latest_submission

logger = logging.getLogger(__name__)

router = APIRouter(tags=["student"])


def _student_can_access(ex: Exercise, user: User | None) -> bool:
    """Teachers can still see hidden exercises (so they can preview them)"""
    if ex.visible_to_students:
        return True
    return user is not None and user.role == "teacher"


def _grader_or_400(exercise_type: str):
    grader = GRADERS.get(exercise_type)
    if grader is None:
        raise HTTPException(
            status_code=400,
            detail=f"Exercise type '{exercise_type}' is not supported for grading yet.",
        )
    return grader


@router.get("/exercises")
def get_exercises(session: Session = Depends(get_session)) -> list[PublicExercise]:
    """Return exercises that are visible to the student (no solution content)."""
    return [PublicExercise.from_exercise(ex) for ex in list_visible_exercises(session)]


@router.get("/exercises/{exercise_id}")
def get_exercise_by_id(
    exercise_id: str,
    session: Session = Depends(get_session),
    user: User | None = Depends(get_optional_user),
) -> PublicExercise:
    """Return one exercise (not including its solution). Hidden exercises will 404 for
    students.
    """
    ex = get_exercise(session, exercise_id)
    if ex is None or not _student_can_access(ex, user):
        raise HTTPException(
            status_code=404, detail=f"Exercise '{exercise_id}' not found."
        )
    return PublicExercise.from_exercise(ex)


@router.get("/submissions/me/latest")
def get_my_latest_submission(
    exercise_id: str = Query(..., min_length=1),
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MySubmissionResponse:
    """Return the signed-in user's latest submission for an exercise."""
    row = latest_submission(session, user_id=user.id, exercise_id=exercise_id)
    if row is None:
        raise HTTPException(status_code=404, detail="No submission found.")
    return MySubmissionResponse.from_row(row)


@router.post("/grade")
def grade(
    request: GradeRequest,
    session: Session = Depends(get_session),
    user: User | None = Depends(get_optional_user),
) -> GradeResponse:
    """Grade a submission with the solution for the exercise. All successful grade
    submissions are stored as new submissions for users who are signed in. Previous
    attempts are never overwritten. Guests are able to grade submissions, but nothing is
    stored. Submissions that fail validation will be rejected with a 4xx response and
    not stored.
    """
    ex = get_exercise(session, request.exercise_id)
    if ex is None or not _student_can_access(ex, user):
        raise HTTPException(
            status_code=404,
            detail=f"Exercise '{request.exercise_id}' not found.",
        )

    grader = _grader_or_400(ex.exercise_type)

    try:
        grader.validate(request.submission)
        result = grader.grade(request.submission, ex.solution)
        response = GradeResponse(
            grade=result.grade,
            equivalent=result.equivalent,
            counterexample=result.counterexample,
            feedback=result.feedback,
            status="graded",
        )
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception:
        logger.exception(
            "Unexpected grading failure for exercise %s", request.exercise_id
        )
        raise HTTPException(
            status_code=500,
            detail="Internal grading error. Please try again.",
        ) from None

    if user is not None:
        # The response is stored as-is, so that the view of the attempt from the
        # student's perspective is retained. Which revision of the solution the attempt
        # was graded against is also recorded.
        session.add(
            Submission(
                user_id=user.id,
                exercise_id=request.exercise_id,
                submission=request.submission,
                result=response.model_dump(),
                solution_revision=ex.solution_revision,
            )
        )
        session.commit()

    return response
