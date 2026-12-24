from app.core.config import Config
from celery import Celery
from celery.schedules import crontab

celery_app = Celery(
    "sotp_tasks",
    broker=Config.REDIS_URL,
    backend=Config.REDIS_URL,
    include=[
        "app.worker.tasks.monitoring_tasks",
        "app.worker.tasks.snmp_collector",
    ],
)

celery_app.conf.update(
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "every-10-min-active": {
            "task": "schedule_all_pings",
            "schedule": crontab(minute="*/10"),
            "args": (True,),
        },
        "every-hour-all-devices": {
            "task": "schedule_all_pings",
            "schedule": crontab(minute=0),
            "args": (False,),
        },
        "snmp-every-minute": {
            "task": "snmp.schedule_all_scans",
            "schedule": 60.0,
        },
    },
)
