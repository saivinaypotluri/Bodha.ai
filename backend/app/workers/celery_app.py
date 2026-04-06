from celery import Celery

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery(
    "bodha",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)
celery_app.conf.task_acks_late = True
celery_app.conf.task_time_limit = 180
celery_app.conf.task_soft_time_limit = 120
