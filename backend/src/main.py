"""Assembling the application: middleware, routers, health/meta endpoints The routes for
auth, student and teacher are in their respective routers at src/auth, src/student and
src/teacher.
"""

import subprocess
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.api_schemas import HealthResponse, MetaResponse
from src.auth.config import app_env, validate_auth_env
from src.auth.limiter import limiter
from src.auth.router import router as auth_router
from src.grading import GRADERS
from src.student.router import router as student_router
from src.teacher.router import router as teacher_router

# Imported for side effect of registering the tables with the SQLModel metadata.
import src.models  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    """On startup verify required authentication settings are available and perform any
    necessary database migrations.
    """
    validate_auth_env()
    subprocess.run(
        ["alembic", "upgrade", "head"],
        check=True,
    )
    yield


app = FastAPI(title="Automata Grading Engine", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(student_router)
app.include_router(teacher_router)


@app.get("/health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/meta")
def meta() -> MetaResponse:
    """Public app metadata (i.e. which exercise types the frontend can offer)."""
    return MetaResponse(
        app_env=app_env(),
        supported_exercise_types=sorted(GRADERS.keys()),
    )
