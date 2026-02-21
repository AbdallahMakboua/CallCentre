from celery import Celery
from app.config import settings

celery_app = Celery(
    "servicedesk",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.modules.notifications.tasks",
        "app.modules.sla.tasks",
        "app.modules.ai.tasks",
        "app.modules.dashboard.tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "check-sla-breaches": {
            "task": "sla.check_breaches",
            "schedule": 60.0,  # Every minute
        },
        "cleanup-old-notifications": {
            "task": "notifications.cleanup_old_notifications",
            "schedule": 86400.0,  # Daily at midnight
        },
        "send-digest-emails": {
            "task": "notifications.send_digest_emails",
            "schedule": 86400.0,  # Daily digest emails
        },
    },
)
