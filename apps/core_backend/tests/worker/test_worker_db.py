"""Worker tasks against real PostgreSQL and TimescaleDB (migrated)."""

import os
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from app.models.device import Device
from app.models.metric import DeviceMetric
from app.models.PingResult import PingResult
from app.worker.db import postgres_session, timescale_session
from app.worker.tasks.monitoring_tasks import device_icmp, get_all_devices
from app.worker.tasks.snmp_collector import get_active_devices, save_metrics
from sqlalchemy import delete, select

# CI has no database service yet; remove this together with the skip in
# test_auth.py when #107 adds one.
pytestmark = pytest.mark.skipif(
    os.environ.get("CI", "false").lower() == "true",
    reason="Needs live databases, skipping in CI environments",
)

DEVICE_ID = 987654
PREFIX = "worker-test-"


@pytest.fixture(autouse=True)
def clean_db():
    def _clean():
        with postgres_session() as session:
            session.execute(delete(Device).where(Device.name.startswith(PREFIX)))
        with timescale_session() as session:
            for model in (PingResult, DeviceMetric):
                session.execute(delete(model).where(model.device_id == DEVICE_ID))

    _clean()
    yield
    _clean()


def _add_device(name: str, ip_address: str, **kwargs) -> None:
    with postgres_session() as session:
        session.add(
            Device(
                name=PREFIX + name,
                ip_address=ip_address,
                device_type="router",
                vendor="Cisco",
                model="ISR",
                os_version="17",
                **kwargs,
            )
        )


def _names(devices: list[Device]) -> set[str]:
    return {d.name for d in devices if d.name.startswith(PREFIX)}


@patch("app.worker.tasks.monitoring_tasks.ping")
def test_two_consecutive_tasks_write_to_the_db(mock_ping):
    mock_ping.return_value = SimpleNamespace(
        is_alive=True, avg_rtt=1.5, packet_loss=0.0
    )
    for _ in range(2):
        kwargs = {"device_id": DEVICE_ID, "ip_address": "127.0.0.1"}
        assert device_icmp.apply(kwargs=kwargs).state == "SUCCESS"

    with timescale_session() as session:
        rows = session.scalars(
            select(PingResult).where(PingResult.device_id == DEVICE_ID)
        ).all()
    assert len(rows) == 2


def test_save_metrics_skips_non_numeric_values():
    save_metrics(DEVICE_ID, {"cpu_load": "45.5", "uptime": "No Such Object"})

    with timescale_session() as session:
        rows = session.scalars(
            select(DeviceMetric).where(DeviceMetric.device_id == DEVICE_ID)
        ).all()
    assert [(r.metric_name, r.value) for r in rows] == [("cpu_load", 45.5)]


def test_device_queries_filter_inactive_and_deleted():
    _add_device("active", "198.51.100.1")
    _add_device("inactive", "198.51.100.2", is_active=False)
    _add_device("deleted", "198.51.100.3", deleted_at=datetime(2026, 1, 1))

    assert _names(get_active_devices()) == {PREFIX + "active"}
    assert _names(get_all_devices()) == {PREFIX + "active", PREFIX + "inactive"}
