"""Database engine and session dependency used by all routes."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlmodel import Session, create_engine

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set")

engine = create_engine(DATABASE_URL, echo=False)


def get_session():
    """Yields a SQLModel session, as a FastAPI dependency."""
    with Session(engine) as session:
        yield session
