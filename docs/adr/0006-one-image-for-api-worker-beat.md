# ADR-006: One image for API, worker and beat

- **Status:** Accepted
- **Date:** 2026-12-24
- **Deciders:** Kacper Ślęzak

## Context

[ADR-001](0001-monorepo.md) gave the collectors their own project,
`apps/network_worker`, with a separate `Dockerfile`, `requirements.txt` and
`config.py`. The tasks need the same models and database settings as the API,
but those exist only in `apps/core_backend`. As a result the worker imported
modules that were not in its project, never started, and its tests failed at
collection.

Alternatives considered:

- **Shared package (`libs/sotp_common`):** clean boundaries, but a third Python
  project to version, install and copy into two images, for one developer and a
  handful of models.
- **Copy the models into the worker:** no packaging, but two definitions of the
  same tables that drift apart.

## Decision

The worker is part of `core_backend`, in `app/worker/`. There is one Python
project and one image with three start commands:

| Process | Command |
|---|---|
| API | `uvicorn app.main:app` |
| Worker | `celery -A app.worker.celery_app worker` |
| Beat | `celery -A app.worker.celery_app beat` |

They still run as separate containers, and later as separate Kubernetes
Deployments. Celery tasks use synchronous SQLAlchemy engines (`app/worker/db.py`),
because an async engine cannot be reused across `asyncio.run()` calls.

This replaces the `apps/network_worker` part of ADR-001 and the location given
in [ADR-003](0003-celery-for-collectors.md). The rest of both decisions stands.

## Consequences

- **+** Imports work by construction, and models and settings exist once.
- **+** One dependency set and one image to build, scan and sign.
- **+** API and workers still scale independently, because only the command differs.
- **−** The API image carries collector libraries (`pysnmp`, `icmplib`,
  `netmiko`) and the worker image carries FastAPI.
- **−** A change to either part rebuilds and redeploys all three processes.
