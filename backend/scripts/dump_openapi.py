"""Dump the OpenAPI schema without requiring a database instance."""

from __future__ import annotations

import json
import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://x:x@localhost/x")
os.environ.setdefault("SESSION_SECRET", "openapi-dump-secret")
os.environ.setdefault("APP_ENV", "development")

from src.main import app  # noqa: E402

print(json.dumps(app.openapi(), indent=2))
