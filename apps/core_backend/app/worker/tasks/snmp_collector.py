import asyncio
from datetime import UTC, datetime

import pysnmp.hlapi.v3arch.asyncio as snmp
from app.core.config import Config
from app.models.device import Device
from app.models.metric import DeviceMetric
from app.worker.db import postgres_session, timescale_session
from celery import shared_task
from sqlalchemy import select

OIDS = {
    "uptime": "1.3.6.1.2.1.1.3.0",
    "cpu_load": "1.3.6.1.4.1.2021.11.11.0",
    "mem_total": "1.3.6.1.4.1.2021.4.5.0",
    "mem_avail": "1.3.6.1.4.1.2021.4.6.0",
    "if_count": "1.3.6.1.2.1.2.1.0",
}


def has_snmp_credentials() -> bool:
    return all([Config.SNMP_USER, Config.SNMP_AUTH, Config.SNMP_PRIV])


async def _snmp_get_all_async(target):
    results = {}
    if not has_snmp_credentials():
        return results

    auth_data = snmp.UsmUserData(
        Config.SNMP_USER,
        authKey=Config.SNMP_AUTH,
        privKey=Config.SNMP_PRIV,
        authProtocol=snmp.usmHMACSHAAuthProtocol,
        privProtocol=snmp.usmAesCfb128Protocol,
    )

    var_objs = [snmp.ObjectType(snmp.ObjectIdentity(oid)) for oid in OIDS.values()]

    engine = snmp.SnmpEngine()
    error_indication, error_status, _, var_binds = await snmp.get_cmd(
        engine,
        auth_data,
        await snmp.UdpTransportTarget.create((target, 161), timeout=1, retries=1),
        snmp.ContextData(),
        *var_objs,
    )

    if not error_indication and not error_status:
        for i, var_bind in enumerate(var_binds):
            key = list(OIDS.keys())[i]
            results[key] = str(var_bind[1])

    return results


def snmp_get_all(target):
    return asyncio.run(_snmp_get_all_async(target))


def get_active_devices() -> list[Device]:
    with postgres_session() as session:
        return list(
            session.scalars(
                select(Device).where(
                    Device.is_active.is_(True), Device.deleted_at.is_(None)
                )
            )
        )


def save_metrics(device_id: int, data: dict) -> None:
    now = datetime.now(UTC)
    with timescale_session() as session:
        for metric_name, raw_value in data.items():
            try:
                value = float(raw_value)
            except ValueError:
                continue  # e.g. "No Such Object" for an OID the device lacks
            session.add(
                DeviceMetric(
                    time=now,
                    device_id=device_id,
                    metric_name=metric_name,
                    value=value,
                )
            )


# --- CELERY TASKS ---


@shared_task(name="snmp.collect_single_device")
def collect_device_snmp(device_id: int, ip_address: str) -> None:
    data = snmp_get_all(ip_address)
    if data:
        save_metrics(device_id, data)


@shared_task(name="snmp.schedule_all_scans")
def schedule_all_snmp() -> str:
    if not has_snmp_credentials():
        return "SNMP credentials not configured, skipping."

    devices = get_active_devices()
    for device in devices:
        collect_device_snmp.delay(device.id, device.ip_address)
    return f"Scheduled {len(devices)} SNMP polls."
