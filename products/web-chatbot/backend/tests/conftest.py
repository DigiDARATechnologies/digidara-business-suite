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
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import Base, engine  # noqa: E402
import models  # noqa: E402,F401  (registers every table on Base.metadata)

Base.metadata.create_all(engine)
