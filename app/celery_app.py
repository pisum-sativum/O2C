from celery import Celery

from app.settings import settings


celery_app = Celery("o2c_tasks", broker=settings.redis_url)
celery_app.conf.task_ignore_result = True
