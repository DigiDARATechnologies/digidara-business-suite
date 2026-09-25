"""Install the test database boundary before pytest imports application code."""

import os


# Assign rather than setdefault: a developer may have a production DATABASE_URL
# in their shell or .env, and tests must never inherit it.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "pytest-session-secret-that-is-long-enough"
os.environ["JWT_SECRET_KEY"] = "pytest-jwt-secret-that-is-different-and-long"
