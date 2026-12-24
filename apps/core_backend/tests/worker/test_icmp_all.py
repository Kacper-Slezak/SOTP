from types import SimpleNamespace
from unittest.mock import patch

import pytest
from app.worker.tasks.monitoring_tasks import (
    PING_COUNT,
    PING_TIMEOUT,
    device_icmp,
    schedule_all_pings,
)
from sqlalchemy.exc import SQLAlchemyError

TASKS = "app.worker.tasks.monitoring_tasks"


def _host(is_alive: bool, avg_rtt: float, packet_loss: float) -> SimpleNamespace:
    return SimpleNamespace(is_alive=is_alive, avg_rtt=avg_rtt, packet_loss=packet_loss)


# =================================================================
# device_icmp
# =================================================================


@patch(f"{TASKS}.insert_ping_result")
@patch(f"{TASKS}.ping")
def test_device_icmp_up(mock_ping, mock_insert):
    mock_ping.return_value = _host(True, avg_rtt=12.5, packet_loss=0.5)

    result = device_icmp(device_id=7, ip_address="8.8.8.8")

    mock_ping.assert_called_once_with(
        "8.8.8.8", count=PING_COUNT, timeout=PING_TIMEOUT, privileged=False
    )
    mock_insert.assert_called_once_with(
        device_id=7,
        ip_address="8.8.8.8",
        is_alive=True,
        rtt_avg_ms=12.5,
        packet_loss_percent=50.0,
    )
    assert result["status"] == "UP"


@patch(f"{TASKS}.insert_ping_result")
@patch(f"{TASKS}.ping")
def test_device_icmp_down_is_a_result_not_an_error(mock_ping, mock_insert):
    mock_ping.return_value = _host(False, avg_rtt=0.0, packet_loss=1.0)

    result = device_icmp(device_id=7, ip_address="192.0.2.1")

    assert result["status"] == "DOWN"
    assert mock_insert.call_args.kwargs["rtt_avg_ms"] is None
    assert mock_insert.call_args.kwargs["packet_loss_percent"] == 100.0


@pytest.mark.parametrize("address", ["", "google.com", "999.1.1.1"])
@patch(f"{TASKS}.ping")
def test_device_icmp_rejects_invalid_address(mock_ping, address):
    with pytest.raises(ValueError):
        device_icmp(device_id=7, ip_address=address)
    mock_ping.assert_not_called()


@patch(f"{TASKS}.ping", side_effect=OSError("no route"))
def test_failing_ping_marks_task_as_failure(mock_ping):
    result = device_icmp.apply(kwargs={"device_id": 7, "ip_address": "8.8.8.8"})
    assert result.state == "FAILURE"


@patch(f"{TASKS}.insert_ping_result", side_effect=SQLAlchemyError("db down"))
@patch(f"{TASKS}.ping")
def test_failing_db_write_marks_task_as_failure(mock_ping, mock_insert):
    mock_ping.return_value = _host(True, avg_rtt=1.0, packet_loss=0.0)
    result = device_icmp.apply(kwargs={"device_id": 7, "ip_address": "8.8.8.8"})
    assert result.state == "FAILURE"


# =================================================================
# schedule_all_pings
# =================================================================

DEVICES = [
    SimpleNamespace(id=1, ip_address="1.1.1.1", is_active=True),
    SimpleNamespace(id=2, ip_address="8.8.8.8", is_active=True),
    SimpleNamespace(id=3, ip_address="192.168.1.50", is_active=False),
]


@patch(f"{TASKS}.device_icmp.delay")
@patch(f"{TASKS}.get_all_devices", return_value=DEVICES)
def test_schedule_pings_active_only_by_default(mock_get_all_devices, mock_delay):
    result = schedule_all_pings()

    assert [c.kwargs for c in mock_delay.call_args_list] == [
        {"device_id": 1, "ip_address": "1.1.1.1"},
        {"device_id": 2, "ip_address": "8.8.8.8"},
    ]
    assert "Scheduled 2 ICMP polls" in result


@patch(f"{TASKS}.device_icmp.delay")
@patch(f"{TASKS}.get_all_devices", return_value=DEVICES)
def test_schedule_pings_all_devices(mock_get_all_devices, mock_delay):
    schedule_all_pings(only_active=False)
    assert mock_delay.call_count == 3


@patch(f"{TASKS}.device_icmp.delay")
@patch(f"{TASKS}.get_all_devices", return_value=[])
def test_schedule_pings_no_devices(mock_get_all_devices, mock_delay):
    assert "Scheduled 0" in schedule_all_pings()
    mock_delay.assert_not_called()


@patch(f"{TASKS}.get_all_devices", side_effect=SQLAlchemyError("db down"))
def test_schedule_pings_db_error_marks_task_as_failure(mock_get_all_devices):
    assert schedule_all_pings.apply().state == "FAILURE"
