"""Shared pytest fixtures. Tests use a dedicated PostgreSQL database (automata_test by
default, which is automatically created) so we can drop/recreate tables without
affecting the development database.
"""

import os

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("SESSION_SECRET", "test-session-secret")
# Tests use @example.com; the production default allowlist covers USYD and UNSW domains.
os.environ["ALLOWED_EMAIL_DOMAINS"] = "*"

from contextlib import asynccontextmanager
from urllib.parse import urlparse, urlunparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from src.database import get_session
from src.main import app
from src.auth.limiter import limiter

# The tables in each model module are imported so that they are registered in SQLModel's
# metadata by the time create_all() and drop_all() are called.
from src.models import AuthSession, Exercise, LoginCode, Mark, Submission, User  # noqa: F401


def _default_test_database_url() -> str:
    """Derive "automata_test" from "DATABASE_URL" or use a local default.

    The main application database name should never be used — tests drop all tables.
    """
    base = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://automata:changeme@localhost:5432/automata",
    )
    parsed = urlparse(base)
    return urlunparse(parsed._replace(path="/automata_test"))


TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", _default_test_database_url())


def _ensure_test_database_exists() -> None:
    """Creates the test database if it doesn't already exist."""
    parsed = urlparse(TEST_DATABASE_URL)
    db_name = parsed.path.lstrip("/") or "automata_test"
    admin_url = urlunparse(parsed._replace(path="/postgres"))
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": db_name},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    admin_engine.dispose()


_ensure_test_database_exists()
engine = create_engine(TEST_DATABASE_URL)


@pytest.fixture(name="session")
def session_fixture():
    """Create tables, yield a session, drop tables."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        _seed_test_exercises(session)
        yield session
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="client")
def client_fixture(session: Session):
    """A FastAPI TestClient, with the session dependency overridden and lifespan disabled.
    """

    def get_session_override():
        yield session

    @asynccontextmanager
    async def test_lifespan(app):
        yield

    original_router_lifespan = app.router.lifespan_context
    original_limiter_enabled = limiter.enabled
    app.router.lifespan_context = test_lifespan
    app.dependency_overrides[get_session] = get_session_override
    limiter.enabled = False

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client

    limiter.enabled = original_limiter_enabled
    app.dependency_overrides.clear()
    app.router.lifespan_context = original_router_lifespan


def _seed_test_exercises(session: Session):
    """Insert the same exercises that are inserted by the Alembic migrations."""
    from src.seed_data import NFA_STARTER_EXERCISES, STARTER_EXERCISES

    for data in STARTER_EXERCISES + NFA_STARTER_EXERCISES:
        session.merge(Exercise(**data))
    session.commit()
