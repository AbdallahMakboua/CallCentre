from app.celery_app import celery_app


@celery_app.task(name="ai.embed_article")
def embed_article(article_id: str, tenant_id: str) -> dict:
    """Generate and store embeddings for a KB article."""
    # TODO: implement in TASK 3.2
    return {"article_id": article_id, "status": "queued"}
