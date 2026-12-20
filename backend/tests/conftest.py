"""Shared test setup.

Tests run against a real PostgreSQL + pgvector database (maintainiq_test),
because the vector search and COPY ingest are part of what we test. The
schema is rebuilt once per test session; each test gets a clean session.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://maintainiq:maintainiq@localhost:5432/maintainiq_test")
os.environ["EMBEDDER"] = "hashing"
os.environ["LLM_PROVIDERS"] = "offline"
os.environ["JWT_SECRET"] = "test-secret-not-for-production-use-0123456789"

import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import models  # noqa: E402,F401  (registers tables)
from app.db import Base, SessionLocal, ensure_extensions, get_engine  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    eng = get_engine()
    ensure_extensions(eng)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def db(engine):
    s = SessionLocal()
    yield s
    s.rollback()
    s.close()


def truncate_all(engine):
    names = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
