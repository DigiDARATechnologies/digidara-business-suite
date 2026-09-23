import os
import sys

import tempfile

# Tests must never inherit deployment credentials or upload locations.
_TEST_STORAGE = tempfile.TemporaryDirectory(prefix="people-phase-a-")
os.environ.update(APP_ENV="testing", RATELIMIT_STORAGE_URI="memory://", TRUSTED_PROXY_CIDRS="", SECRET_KEY="test-only-flask-secret-00000000000000",
                  JWT_SECRET="test-only-jwt-secret-0000000000000000", DB_HOST="database.invalid",
                  DB_NAME="people_test_only", DB_USER="test_only", DB_PASSWORD="test_only",
                  PROFILE_PICTURE_ROOT=os.path.join(_TEST_STORAGE.name, "photos"),
                  PRIVATE_DOCUMENT_ROOT=os.path.join(_TEST_STORAGE.name, "documents"))
os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("Grok_API_Key", None)

import pytest
from flask import Flask, g

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def context_app():
    app = Flask(__name__)
    app.config.update(TESTING=True)
    return app


@pytest.fixture(autouse=True)
def isolated_rate_limits():
    """Stop one test's counters from consuming the next test's budget.

    ``import app`` (used by several security phases) initializes the
    process-wide limiter, and flask-limiter's storage keeps its counters on that
    singleton. Without a reset, the login / reset-password budgets leak across
    modules and later tests fail with spurious 429s whenever module order
    changes.
    """
    from rate_limits import limiter
    if limiter.initialized:
        limiter.reset()
    yield
    if limiter.initialized:
        limiter.reset()


@pytest.fixture(autouse=True)
def no_external_io(monkeypatch):
    import mysql.connector
    import pymysql
    import psycopg2
    import smtplib
    import requests
    import urllib.request
    def forbidden(*args, **kwargs):
        raise AssertionError("External I/O is forbidden in backend tests")
    for module, name in ((mysql.connector, "connect"), (pymysql, "connect"),
                         (psycopg2, "connect"), (smtplib, "SMTP"),
                         (requests, "post"), (urllib.request, "urlopen")):
        monkeypatch.setattr(module, name, forbidden)
