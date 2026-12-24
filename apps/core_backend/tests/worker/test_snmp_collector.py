from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.worker.tasks.snmp_collector import schedule_all_snmp, snmp_get_all
from sqlalchemy.exc import SQLAlchemyError

TASKS = "app.worker.tasks.snmp_collector"


class TestSNMPLogic:
    @patch("app.worker.tasks.snmp_collector.snmp")
    @patch("app.worker.tasks.snmp_collector.Config")
    def test_snmp_get_all_success(self, mock_config, mock_snmp):
        mock_config.SNMP_USER = "test_user"
        mock_config.SNMP_AUTH = "test_auth"
        mock_config.SNMP_PRIV = "test_priv"

        mock_var_binds = [
            (MagicMock(), MagicMock(__str__=lambda x: "123456")),
            (MagicMock(), MagicMock(__str__=lambda x: "20")),
            (MagicMock(), MagicMock(__str__=lambda x: "8192")),
            (MagicMock(), MagicMock(__str__=lambda x: "4096")),
            (MagicMock(), MagicMock(__str__=lambda x: "5")),
        ]

        async def fake_get_cmd(*args, **kwargs):
            return (None, None, 0, mock_var_binds)

        mock_snmp.get_cmd = fake_get_cmd

        async def fake_create(*args, **kwargs):
            return MagicMock()

        mock_snmp.UdpTransportTarget.create = fake_create

        result = snmp_get_all("127.0.0.1")

        assert len(result) == 5
        assert result["uptime"] == "123456"
        assert result["cpu_load"] == "20"


class TestSNMPDispatcher:
    @patch(f"{TASKS}.has_snmp_credentials", return_value=False)
    @patch(f"{TASKS}.get_active_devices")
    def test_does_nothing_without_credentials(self, mock_get_devices, _):
        assert "skipping" in schedule_all_snmp()
        mock_get_devices.assert_not_called()

    @patch(f"{TASKS}.has_snmp_credentials", return_value=True)
    @patch(f"{TASKS}.collect_device_snmp.delay")
    @patch(f"{TASKS}.get_active_devices")
    def test_schedules_each_active_device(self, mock_get_devices, mock_delay, _):
        mock_get_devices.return_value = [SimpleNamespace(id=1, ip_address="1.1.1.1")]
        schedule_all_snmp()
        mock_delay.assert_called_once_with(1, "1.1.1.1")

    @patch(f"{TASKS}.has_snmp_credentials", return_value=True)
    @patch(f"{TASKS}.get_active_devices", side_effect=SQLAlchemyError("db down"))
    def test_db_error_marks_task_as_failure(self, *_):
        assert schedule_all_snmp.apply().state == "FAILURE"
