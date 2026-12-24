import os
import subprocess
import sys
from pathlib import Path

import pytest
from app.core.config import Config
from app.core.security import verify_password
from app.models.device import Device
from app.models.user import User, UserRole
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

# CI has no database service yet; remove this together with the skip in
# test_auth.py when #107 adds one.
pytestmark = pytest.mark.skipif(
    os.environ.get("CI", "false").lower() == "true",
    reason="Local test only, skipping in CI environments",
)

BACKEND_DIR = Path(__file__).resolve().parents[2]
SCRIPT = BACKEND_DIR.parents[1] / "scripts" / "seed-demo-data.py"


def _seed(password: str) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "PYTHONPATH": str(BACKEND_DIR),
        "SEED_ADMIN_PASSWORD": password,
    }
    return subprocess.run(
        [sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True
    )


def test_seed_is_idempotent():
    engine = create_engine(Config.POSTGRES_URL.replace("+asyncpg", "+psycopg2"))

    def _state():
        with Session(engine) as session:
            admin = session.scalar(select(User).where(User.email == "admin@sotp.local"))
            return admin, session.scalar(select(func.count()).select_from(Device))

    first = _seed("first-demo-password")
    assert first.returncode == 0, first.stderr
    admin, devices = _state()
    assert admin.role is UserRole.ADMIN
    assert devices >= 10

    second = _seed("another-demo-password")
    assert second.returncode == 0, second.stderr
    admin_again, devices_again = _state()
    assert (admin_again.id, devices_again) == (admin.id, devices)
    assert admin_again.password_hash == admin.password_hash
    assert not verify_password("another-demo-password", admin.password_hash)
    engine.dispose()
