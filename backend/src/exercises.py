"""Exercise queries used by both the student and teacher routers."""

from sqlmodel import Session, col, select

from src.models import Exercise


def list_exercises(session: Session) -> list[Exercise]:
    """Return all exercises (ordered by ID)."""
    statement = select(Exercise).order_by(Exercise.id)
    return list(session.exec(statement).all())


def list_visible_exercises(session: Session) -> list[Exercise]:
    """Return exercises for display on student home list"""
    statement = (
        select(Exercise)
        .where(col(Exercise.visible_to_students).is_(True))
        .order_by(Exercise.id)
    )
    return list(session.exec(statement).all())


def get_exercise(session: Session, exercise_id: str) -> Exercise | None:
    """Return an exercise by ID, or None if it doesn't exist."""
    return session.get(Exercise, exercise_id)
