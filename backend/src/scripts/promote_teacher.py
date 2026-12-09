"""Promote an existing user to teacher.

Usage (from backend/):
    uv run python -m src.scripts.promote_teacher student@example.com

Loads DATABASE_URL from the root .env if not already set. The user must already have
signed in once.
"""

from __future__ import annotations

import sys
from pathlib import Path

from dotenv import load_dotenv

# backend/src/scripts/this_file.py -> repo root
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

from sqlmodel import Session, select  # noqa: E402 (needs .env loaded first)

from src.database import engine  # noqa: E402
from src.models import User  # noqa: E402


def promote(email: str) -> None:
    normalized = email.strip().lower()
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == normalized)).first()
        if user is None:
            raise SystemExit(
                f"No user with email '{normalized}'. Ask them to sign in once first."
            )
        if user.role == "teacher":
            print(f"{normalized} is already a teacher.")
            return
        user.role = "teacher"
        session.add(user)
        session.commit()
        print(f"Promoted {normalized} to teacher.")


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        raise SystemExit("Usage: python -m src.scripts.promote_teacher <email>")
    promote(args[0])


if __name__ == "__main__":
    main()
