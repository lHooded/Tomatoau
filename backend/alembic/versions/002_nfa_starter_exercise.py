"""Seed a starter NFA exercise.

Revision ID: 002
Revises: 001
Create Date: 2026-11-24
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

from src.seed_data import NFA_STARTER_EXERCISES

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

exercises = sa.table(
    "exercises",
    sa.column("id", sa.String),
    sa.column("title", sa.String),
    sa.column("prompt", sa.Text),
    sa.column("exercise_type", sa.String),
    sa.column("solution", JSONB),
    sa.column("visible_to_students", sa.Boolean),
    sa.column("max_score", sa.Float),
)


def upgrade() -> None:
    # Skip any starter IDs that already exist in the database.
    existing = {
        row[0]
        for row in op.get_bind().execute(
            sa.select(exercises.c.id).where(
                exercises.c.id.in_([ex["id"] for ex in NFA_STARTER_EXERCISES])
            )
        )
    }
    rows = [ex for ex in NFA_STARTER_EXERCISES if ex["id"] not in existing]
    if rows:
        op.bulk_insert(exercises, rows)


def downgrade() -> None:
    # Leave exercises that students may have submitted to, since there's nothing we can
    # undo safely.
    pass
