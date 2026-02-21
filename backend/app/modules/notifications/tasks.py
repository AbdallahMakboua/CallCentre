from app.celery_app import celery_app


@celery_app.task(name="notifications.send_email")
def send_email(to: str, subject: str, body: str) -> dict:
    """Send email via SES or Mailhog in dev."""
    # TODO: implement in TASK 2.3
    return {"status": "queued", "to": to}
