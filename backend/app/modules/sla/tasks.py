from app.celery_app import celery_app


@celery_app.task(name="sla.check_breaches")
def check_sla_breaches() -> dict:
    """Periodic task: scan for SLA breaches."""
    # TODO: implement in TASK 2.2
    return {"checked": 0, "breached": 0}
