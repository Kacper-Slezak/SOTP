"""
conftest.py — shared pytest configuration for core_backend tests.

Place this file at:  apps/core_backend/tests/conftest.py
"""

import os

# The app refuses to start without a key. Set before any test imports `app`.
os.environ.setdefault("SECRET_KEY", "test-only-secret-key")


# ---------------------------------------------------------------------------
# Make pytest-asyncio work in "auto" mode for the entire test suite so that
# you don't have to mark every async test manually.
# ---------------------------------------------------------------------------
def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: mark a test as an integration test (needs a live DB).",
    )
