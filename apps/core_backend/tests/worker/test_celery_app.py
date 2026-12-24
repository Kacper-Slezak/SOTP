from app.worker.celery_app import celery_app


def test_every_beat_entry_points_to_a_registered_task():
    celery_app.loader.import_default_modules()
    scheduled = {entry["task"] for entry in celery_app.conf.beat_schedule.values()}
    assert scheduled
    assert scheduled <= set(celery_app.tasks)
