"""Device create/update/delete against a real, migrated PostgreSQL.

test_device_api.py mocks the service, which hid a 500 on every create.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from app.core.config import Config
from app.core.security import create_access_token
from app.main import app
from app.models.device import Device
from app.models.user import User, UserRole
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

# CI has no database service yet; remove this together with the skip in
# test_auth.py when #107 adds one.
pytestmark = pytest.mark.skipif(
    os.environ.get("CI", "false").lower() == "true",
    reason="Local test only, skipping in CI environments",
)

PREFIX = "db-test-"
URL = "/api/v1/devices"


def _payload(name: str = "router", ip: str = "198.51.100.10", **extra) -> dict:
    return {
        "name": PREFIX + name,
        "ip_address": ip,
        "device_type": "router",
        "vendor": "Cisco",
        "model": "ISR 4331",
        "os_version": "17.6",
        "location": "Lab",
        "is_active": True,
        **extra,
    }


@pytest.fixture
def db():
    engine = create_engine(Config.POSTGRES_URL.replace("+asyncpg", "+psycopg2"))

    def _clean(session):
        session.execute(delete(Device).where(Device.name.startswith(PREFIX)))
        session.execute(delete(User).where(User.email.startswith(PREFIX)))
        session.commit()

    with Session(engine) as session:
        _clean(session)
        yield session
        session.rollback()
        _clean(session)
    engine.dispose()


@pytest.fixture
def client():
    with TestClient(app, follow_redirects=False) as c:
        yield c


@pytest.fixture
def auth(db):
    def _headers(role: UserRole) -> dict:
        user = User(
            email=f"{PREFIX}{role.value}@test.local",
            name=role.value,
            password_hash="x",
            role=role,
        )
        db.add(user)
        db.commit()
        token = create_access_token({"sub": str(user.id)})
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.OPERATOR])
def test_create_returns_201(client, auth, role):
    r = client.post(URL, json=_payload(), headers=auth(role))
    assert r.status_code == 201, r.text
    assert r.json()["name"] == PREFIX + "router"


def test_ip_of_a_deleted_device_can_be_reused(client, auth):
    admin = auth(UserRole.ADMIN)
    first = client.post(URL, json=_payload(), headers=admin).json()
    assert client.delete(f"{URL}/{first['id']}", headers=admin).status_code == 200
    r = client.post(URL, json=_payload(), headers=admin)
    assert r.status_code == 201, r.text


def test_duplicate_ip_and_name_return_409(client, auth):
    admin = auth(UserRole.ADMIN)
    client.post(URL, json=_payload(), headers=admin)
    same_ip = client.post(URL, json=_payload(name="other"), headers=admin)
    same_name = client.post(URL, json=_payload(ip="198.51.100.11"), headers=admin)
    assert (same_ip.status_code, same_name.status_code) == (409, 409)


def test_update_keeps_hidden_config(client, auth, db):
    admin = auth(UserRole.ADMIN)
    created = client.post(
        URL, json=_payload(snmp_config={"version": 3}), headers=admin
    ).json()
    r = client.put(
        f"{URL}/{created['id']}", json=_payload(location="Rack 2"), headers=admin
    )
    assert r.status_code == 200, r.text
    assert r.json()["location"] == "Rack 2"
    assert db.get(Device, created["id"]).snmp_config == {"version": 3}


def test_update_to_a_taken_name_returns_409(client, auth):
    admin = auth(UserRole.ADMIN)
    client.post(URL, json=_payload(), headers=admin)
    other = client.post(
        URL, json=_payload(name="other", ip="198.51.100.11"), headers=admin
    ).json()
    r = client.put(
        f"{URL}/{other['id']}", json=_payload(ip="198.51.100.11"), headers=admin
    )
    assert r.status_code == 409


def test_alembic_does_not_print_the_password():
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-x", "db=postgres", "current"],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "postgresql+" not in result.stdout + result.stderr
