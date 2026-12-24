import ipaddress
from datetime import UTC, datetime

from app.models.device import Device
from app.models.PingResult import PingResult
from app.worker.db import postgres_session, timescale_session
from celery import shared_task
from icmplib import ping
from sqlalchemy import select

PING_COUNT = 2
PING_TIMEOUT = 2.0


def insert_ping_result(
    device_id: int,
    ip_address: str,
    is_alive: bool,
    rtt_avg_ms: float | None,
    packet_loss_percent: float,
) -> None:
    with timescale_session() as session:
        session.add(
            PingResult(
                # The column is TIMESTAMP WITHOUT TIME ZONE and holds UTC
                timestamp=datetime.now(UTC).replace(tzinfo=None),
                device_id=device_id,
                ip_address=ip_address,
                is_alive=is_alive,
                rtt_avg_ms=rtt_avg_ms,
                packet_loss_percent=packet_loss_percent,
            )
        )


def get_all_devices() -> list[Device]:
    with postgres_session() as session:
        return list(session.scalars(select(Device).where(Device.deleted_at.is_(None))))


@shared_task(name="device_icmp")
def device_icmp(device_id: int, ip_address: str) -> dict:
    """Ping one device and store the result.

    An unreachable host is a valid result (DOWN). Anything else that goes wrong
    raises, so Celery marks the task as FAILURE.
    """
    ipaddress.ip_address(ip_address)  # raises ValueError on hostnames and typos

    host = ping(ip_address, count=PING_COUNT, timeout=PING_TIMEOUT, privileged=False)
    # icmplib reports 0 ms for a dead host and packet loss as a 0-1 fraction
    rtt_avg_ms = host.avg_rtt if host.is_alive else None
    packet_loss_percent = host.packet_loss * 100

    insert_ping_result(
        device_id=device_id,
        ip_address=ip_address,
        is_alive=host.is_alive,
        rtt_avg_ms=rtt_avg_ms,
        packet_loss_percent=packet_loss_percent,
    )

    return {
        "status": "UP" if host.is_alive else "DOWN",
        "device_id": device_id,
        "ip_address": ip_address,
        "rtt_avg_ms": rtt_avg_ms,
        "packet_loss_percent": packet_loss_percent,
    }


@shared_task(name="schedule_all_pings")
def schedule_all_pings(only_active: bool = True) -> str:
    devices = get_all_devices()
    if only_active:
        devices = [d for d in devices if d.is_active]

    for device in devices:
        device_icmp.delay(device_id=device.id, ip_address=device.ip_address)

    return f"Scheduled {len(devices)} ICMP polls."
