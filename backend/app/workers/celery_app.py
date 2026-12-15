from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "querylens",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.monitoring_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "schedule-postgresql-monitoring": {
            "task": "app.workers.monitoring_tasks.dispatch_monitoring_sweep",
            "schedule": float(settings.monitoring_poll_interval_seconds),
        }
    },
)
