from celery import Celery
from app.config import settings

celery_app = Celery(
    "image_tasks",
    broker=f"redis://:{settings.redis_password}@{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
    backend=f"redis://:{settings.redis_password}@{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
    broker_connection_retry_on_startup=True
)

celery_app.conf.result_expires = 3600

from .tasks import process_image_task
