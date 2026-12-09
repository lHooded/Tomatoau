"""Common queries used by the student and teacher submission routers."""

from uuid import UUID

from sqlmodel import Session, col, select

from src.models import Submission, User


def latest_submission(
    session: Session, *, user_id: UUID, exercise_id: str
) -> Submission | None:
    """Return the newest submission for this user on this exercise (or None)."""
    return session.exec(
        select(Submission)
        .where(Submission.user_id == user_id)
        .where(Submission.exercise_id == exercise_id)
        .order_by(col(Submission.created_at).desc())
        .limit(1)
    ).first()


def latest_submissions_for_exercise(
    session: Session, exercise_id: str
) -> list[tuple[Submission, User]]:
    """Return the newest submission per user for an exercise (Postgres DISTINCT ON)"""
    rows = session.exec(
        select(Submission, User)
        .join(User, col(Submission.user_id) == col(User.id))
        .where(Submission.exercise_id == exercise_id)
        .distinct(col(Submission.user_id))
        .order_by(col(Submission.user_id), col(Submission.created_at).desc())
    ).all()
    return list(rows)
