from app.celery_app import celery_app


@celery_app.task(name="dashboard.refresh_views")
def refresh_materialized_views() -> dict:
    """Refresh dashboard materialized views."""
    # TODO: implement in TASK 2.4
    return {"refreshed": 0}
