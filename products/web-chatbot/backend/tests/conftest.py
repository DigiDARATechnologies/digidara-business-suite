"""Shared test bootstrap.

Several test modules drive the real FastAPI app through its module-level
``SessionLocal``. An in-memory SQLite URL gives every thread its own empty
database, and TestClient serves requests on a different thread, so those tests
saw no tables. Point the app at a throwaway file database and create the
schema once, before any test module imports ``database``.

Never falls back to the DATABASE_URL in ``.env`` -- these tests write rows and
must not touch a real database.
"""
import os
import sys
import tempfile
from pathlib import Path

_db_dir = tempfile.mkdtemp(prefix="digidara-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_db_dir, 'test.db').as_posix()}"
# Never let a test reach the real AI provider, whatever a developer's .env contains.
os.environ["OPENAI_API_KEY"] = ""
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
# Every module signs tokens; set it here rather than relying on one test file importing first.
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-0123456789abcdef")
# Hermetic tuning values: a developer's local backend/.env (loaded later by database.py,
# which never overrides variables that are already set) must not change test results.
for _name, _value in {
    "MAX_HISTORY_MESSAGES": "16",
    "TOP_K_CHUNKS": "6",
    "MIN_RELEVANCE_SCORE": "0.22",
    "KB_FULL_CONTEXT_MAX_TOKENS": "6000",
    "MAX_RESPONSE_TOKENS": "700",
    "REPLY_DEBOUNCE_SECONDS": "0",
}.items():
    os.environ[_name] = _value
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import Base, engine  # noqa: E402
import models  # noqa: E402,F401  (registers every table on Base.metadata)
import media_store  # noqa: E402,F401  (customers' pictures: its table is created by migration 0044 in production)

Base.metadata.create_all(engine)
