import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.api.v1.auth import refresh
from app.core.config import Config
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
)
from app.main import app
from app.schemas.auth import RefreshRequest, RegisterRequest
from fastapi import HTTPException
from pydantic import ValidationError

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_app_refuses_to_start_without_secret_key():
    # Without the patch, a developer's local .env would provide the key
    code = "import dotenv; dotenv.load_dotenv = lambda *a, **k: False; import app.main"
    env = {k: v for k, v in os.environ.items() if k != "SECRET_KEY"}
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "SECRET_KEY is not set" in result.stderr


def test_debug_and_registration_are_off_by_default():
    assert app.debug is False
    assert Config.ALLOW_REGISTRATION is False


def test_refresh_token_expiry_is_in_utc():
    exp = decode_access_token(create_refresh_token({"sub": "1"}))["exp"]
    expected = datetime.now(UTC) + timedelta(days=Config.REFRESH_TOKEN_EXPIRE_DAYS)
    assert abs(exp - expected.timestamp()) < 60


async def test_refresh_rejects_access_token_before_db_lookup():
    payload = RefreshRequest(refresh_token=create_access_token({"sub": "1"}))
    with pytest.raises(HTTPException) as exc:
        await refresh(payload, session=None)  # a DB lookup would raise TypeError
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token type"


@pytest.mark.parametrize("password", ["short", "a" * 11, "ą" * 37])
def test_password_policy_rejects(password):
    with pytest.raises(ValidationError):
        RegisterRequest(name="n", email="e@example.com", password=password)


def test_password_policy_accepts_limits():
    for password in ("a" * 12, "a" * 72):
        RegisterRequest(name="n", email="e@example.com", password=password)
