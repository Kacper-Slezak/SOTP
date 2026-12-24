"""Seed the demo users, devices and metrics. Safe to run more than once.

Run it with `make seed`, or by hand from a shell in the backend container:

    PYTHONPATH=/workspace/apps/core_backend python /workspace/scripts/seed-demo-data.py

SEED_ADMIN_PASSWORD is required. SEED_OPERATOR_PASSWORD is optional and adds an
operator account. An existing account keeps its password.
"""

import asyncio
import os
import sys
from datetime import UTC, datetime, timedelta

from app.core.security import hash_password
from app.models.device import Device
from app.models.metric import DeviceMetric
from app.models.user import User, UserRole
from app.utils.databases import create_postgres, create_timescaledb
from sqlalchemy import insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

ADMIN_EMAIL = "admin@sotp.local"
OPERATOR_EMAIL = "operator@sotp.local"
METRICS_DEVICE = "Core-Router-01"

# (name, ip_address, device_type, vendor, model, os_version, location, is_active)
# Public resolvers answer ping, so they show as UP. 192.0.2.0/24 (TEST-NET-1) is
# reserved for documentation and never answers, so those devices show as DOWN.
DEVICES = [
    (METRICS_DEVICE, "1.1.1.1", "router", "Cisco", "ISR 4331", "IOS-XE 17.6", "Server Room A", True),
    ("Core-Router-02", "1.0.0.1", "router", "Cisco", "ISR 4331", "IOS-XE 17.6", "Server Room B", True),
    ("Edge-Switch-01", "8.8.8.8", "switch", "Juniper", "EX4300", "Junos 20.4", "Floor 1, IDF", True),
    ("Edge-Switch-02", "8.8.4.4", "switch", "Juniper", "EX4300", "Junos 20.4", "Floor 2, IDF", True),
    ("Firewall-01", "9.9.9.9", "firewall", "Fortinet", "FortiGate 100F", "FortiOS 7.4", "Server Room A", True),
    ("Firewall-02", "149.112.112.112", "firewall", "Fortinet", "FortiGate 100F", "FortiOS 7.4", "Server Room B", True),
    ("Worker-Loopback", "127.0.0.1", "server", "Generic", "Container", "Debian 12", "Docker", True),
    ("Linux-Server-Web", "192.0.2.10", "server", "Dell", "PowerEdge R650", "Ubuntu 22.04", "Data Center", True),
    ("Linux-Server-DB", "192.0.2.11", "server", "Dell", "PowerEdge R650", "Ubuntu 22.04", "Data Center", True),
    ("Old-Switch-99", "192.0.2.99", "switch", "Cisco", "Catalyst 2960", "IOS 15.2", "Storage", False),
]  # fmt: skip


async def seed_user(
    session: AsyncSession, email: str, name: str, role: UserRole, password: str
) -> User:
    user = await session.scalar(select(User).where(User.email == email))
    if user:
        print(f"User {email} already exists, password left unchanged")
        return user

    user = User(
        email=email,
        name=name,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    print(f"Created user {email} ({role.value})")
    return user


async def seed_devices(session: AsyncSession, created_by_id: int) -> None:
    created = 0
    for (
        name,
        ip_address,
        device_type,
        vendor,
        model,
        os_version,
        location,
        is_active,
    ) in DEVICES:
        # Deleted rows count as existing: do not bring back what a user removed
        existing = await session.scalar(
            select(Device.id)
            .where(or_(Device.name == name, Device.ip_address == ip_address))
            .limit(1)
        )
        if existing:
            continue
        session.add(
            Device(
                name=name,
                ip_address=ip_address,
                device_type=device_type,
                vendor=vendor,
                model=model,
                os_version=os_version,
                location=location,
                is_active=is_active,
                created_by_id=created_by_id,
            )
        )
        created += 1
    await session.flush()
    print(f"Devices: {created} created, {len(DEVICES) - created} already there")


async def seed_metrics(session: AsyncSession, device_id: int) -> None:
    """Two hours of fake CPU and memory usage, one sample every 5 minutes."""
    if await session.scalar(
        select(DeviceMetric.device_id)
        .where(DeviceMetric.device_id == device_id)
        .limit(1)
    ):
        print(f"Metrics for {METRICS_DEVICE} already there")
        return

    now = datetime.now(UTC)
    rows = []
    for i in range(24):
        time = now - timedelta(minutes=i * 5)
        for metric_name, value in (
            ("cpu_utilization", 50 + (i % 5) * 5 + i % 2),
            ("memory_usage", 30 + (i % 3) * 3),
        ):
            rows.append(
                {
                    "time": time,
                    "device_id": device_id,
                    "metric_name": metric_name,
                    "value": value,
                }
            )
    await session.execute(insert(DeviceMetric), rows)
    print(f"Inserted {len(rows)} metrics for {METRICS_DEVICE}")


async def main() -> None:
    admin_password = os.getenv("SEED_ADMIN_PASSWORD")
    if not admin_password:
        sys.exit("SEED_ADMIN_PASSWORD is not set. Add it to .env and run again.")
    operator_password = os.getenv("SEED_OPERATOR_PASSWORD")

    postgres = create_postgres()
    timescale = create_timescaledb()
    try:
        async with async_sessionmaker(postgres).begin() as session:
            admin = await seed_user(
                session,
                ADMIN_EMAIL,
                "System Administrator",
                UserRole.ADMIN,
                admin_password,
            )
            if operator_password:
                await seed_user(
                    session,
                    OPERATOR_EMAIL,
                    "Network Operator",
                    UserRole.OPERATOR,
                    operator_password,
                )
            await seed_devices(session, admin.id)
            metrics_device_id = await session.scalar(
                select(Device.id).where(
                    Device.name == METRICS_DEVICE, Device.deleted_at.is_(None)
                )
            )

        if metrics_device_id:
            async with async_sessionmaker(timescale).begin() as session:
                await seed_metrics(session, metrics_device_id)
    finally:
        await postgres.dispose()
        await timescale.dispose()

    print(f"Done. Log in as {ADMIN_EMAIL} with SEED_ADMIN_PASSWORD from .env.")


if __name__ == "__main__":
    asyncio.run(main())
