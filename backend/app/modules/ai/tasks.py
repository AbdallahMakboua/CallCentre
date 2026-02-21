"""Celery tasks for AI operations."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.celery_app import celery_app
from app.database import get_async_session
from app.modules.ai.chunking import chunk_article_content, default_chunker
from app.modules.ai.embeddings import CachedEmbeddingService, get_embedding_service
from app.modules.ai.vector_store import get_vector_store
from app.modules.kb.models import KBArticle, KBEmbedding


def run_async(coro):
    """Helper to run async function in Celery task."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="ai.embed_article", bind=True)
def embed_article(self, article_id: str, tenant_id: str) -> dict:
    """Generate and store embeddings for a KB article.
    
    Args:
        article_id: UUID string of the KB article
        tenant_id: UUID string of the tenant
        
    Returns:
        Dict with task result
    """
    return run_async(_embed_article_async(
        self, uuid.UUID(article_id), uuid.UUID(tenant_id)
    ))


async def _embed_article_async(task, article_id: uuid.UUID, tenant_id: uuid.UUID) -> dict:
    """Async implementation of embed_article task."""
    try:
        async with get_async_session() as session:
            # Get the article
            article_query = select(KBArticle).where(
                and_(
                    KBArticle.id == article_id,
                    KBArticle.tenant_id == tenant_id,
                    KBArticle.deleted_at.is_(None)
                )
            )
            result = await session.execute(article_query)
            article = result.scalar_one_or_none()
            
            if not article:
                return {
                    "article_id": str(article_id),
                    "status": "error",
                    "error": "Article not found or deleted"
                }
            
            # Skip if article is not published
            if article.status != "published":
                return {
                    "article_id": str(article_id),
                    "status": "skipped",
                    "reason": f"Article status is {article.status}, not published"
                }
            
            # Remove existing embeddings for this article
            await _remove_existing_embeddings(session, article_id, tenant_id)
            
            # Generate text chunks
            chunks = await chunk_article_content(
                article.title,
                article.content,
                default_chunker
            )
            
            if not chunks:
                return {
                    "article_id": str(article_id),
                    "status": "completed",
                    "chunks_processed": 0,
                    "embeddings_created": 0
                }
            
            # Generate embeddings
            embedding_service = CachedEmbeddingService(get_embedding_service())
            chunk_texts = [chunk.text for chunk in chunks]
            embeddings = await embedding_service.generate_embeddings(chunk_texts)
            
            # Store embeddings in database
            embedding_records = []
            for i, (chunk, embedding_result) in enumerate(zip(chunks, embeddings)):
                embedding_record = KBEmbedding(
                    tenant_id=tenant_id,
                    article_id=article_id,
                    chunk_index=chunk.chunk_index,
                    chunk_text=chunk.text,
                    embedding=embedding_result.to_bytes(),
                    model=embedding_result.model,
                    dimensions=embedding_result.dimensions,
                )
                embedding_records.append(embedding_record)
            
            session.add_all(embedding_records)
            await session.commit()
            
            # Add embeddings to FAISS index
            vector_store = get_vector_store()
            embeddings_for_faiss = [
                (chunk.chunk_index, embedding_result)
                for chunk, embedding_result in zip(chunks, embeddings)
            ]
            await vector_store.add_embeddings(tenant_id, article_id, embeddings_for_faiss)
            
            return {
                "article_id": str(article_id),
                "status": "completed",
                "chunks_processed": len(chunks),
                "embeddings_created": len(embedding_records),
                "model_used": embeddings[0].model if embeddings else None
            }
            
    except Exception as e:
        # Update task state for tracking
        task.update_state(
            state="FAILURE",
            meta={
                "article_id": str(article_id),
                "error": str(e),
                "traceback": str(e.__traceback__) if hasattr(e, '__traceback__') else None
            }
        )
        return {
            "article_id": str(article_id),
            "status": "error",
            "error": str(e)
        }


@celery_app.task(name="ai.remove_article_embeddings", bind=True)
def remove_article_embeddings(self, article_id: str, tenant_id: str) -> dict:
    """Remove embeddings for a KB article from database and FAISS index.
    
    Args:
        article_id: UUID string of the KB article
        tenant_id: UUID string of the tenant
        
    Returns:
        Dict with task result
    """
    return run_async(_remove_article_embeddings_async(
        self, uuid.UUID(article_id), uuid.UUID(tenant_id)
    ))


async def _remove_article_embeddings_async(
    task, article_id: uuid.UUID, tenant_id: uuid.UUID
) -> dict:
    """Async implementation of remove_article_embeddings task."""
    try:
        async with get_async_session() as session:
            # Count existing embeddings
            existing_count = await _count_article_embeddings(session, article_id)
            
            # Remove from database
            removed_count = await _remove_existing_embeddings(session, article_id, tenant_id)
            
            # Remove from FAISS index
            vector_store = get_vector_store()
            await vector_store.remove_article_embeddings(tenant_id, article_id)
            
            return {
                "article_id": str(article_id),
                "status": "completed",
                "embeddings_removed": removed_count
            }
            
    except Exception as e:
        task.update_state(
            state="FAILURE",
            meta={
                "article_id": str(article_id),
                "error": str(e)
            }
        )
        return {
            "article_id": str(article_id),
            "status": "error",
            "error": str(e)
        }


@celery_app.task(name="ai.rebuild_tenant_index", bind=True)
def rebuild_tenant_index(self, tenant_id: str) -> dict:
    """Rebuild FAISS index for all published articles in a tenant.
    
    Args:
        tenant_id: UUID string of the tenant
        
    Returns:
        Dict with task result
    """
    return run_async(_rebuild_tenant_index_async(self, uuid.UUID(tenant_id)))


async def _rebuild_tenant_index_async(task, tenant_id: uuid.UUID) -> dict:
    """Async implementation of rebuild_tenant_index task."""
    try:
        vector_store = get_vector_store()
        
        # Rebuild the index from database
        tenant_index = await vector_store.rebuild_index(tenant_id)
        
        return {
            "tenant_id": str(tenant_id),
            "status": "completed",
            "embeddings_indexed": tenant_index.embedding_count,
            "last_updated": tenant_index.last_updated.isoformat()
        }
        
    except Exception as e:
        task.update_state(
            state="FAILURE",
            meta={
                "tenant_id": str(tenant_id),
                "error": str(e)
            }
        )
        return {
            "tenant_id": str(tenant_id),
            "status": "error",
            "error": str(e)
        }


@celery_app.task(name="ai.batch_embed_articles", bind=True)
def batch_embed_articles(self, article_ids: list[str], tenant_id: str) -> dict:
    """Process multiple articles for embedding in batch.
    
    Args:
        article_ids: List of article UUID strings
        tenant_id: UUID string of the tenant
        
    Returns:
        Dict with batch processing results
    """
    return run_async(_batch_embed_articles_async(
        self, [uuid.UUID(aid) for aid in article_ids], uuid.UUID(tenant_id)
    ))


async def _batch_embed_articles_async(
    task, article_ids: list[uuid.UUID], tenant_id: uuid.UUID
) -> dict:
    """Async implementation of batch_embed_articles task."""
    results = {
        "tenant_id": str(tenant_id),
        "total_articles": len(article_ids),
        "processed": 0,
        "successful": 0,
        "failed": 0,
        "skipped": 0,
        "errors": []
    }
    
    for i, article_id in enumerate(article_ids):
        try:
            # Update progress
            task.update_state(
                state="PROGRESS",
                meta={
                    "current": i + 1,
                    "total": len(article_ids),
                    "article_id": str(article_id)
                }
            )
            
            # Process single article
            result = await _embed_article_async(task, article_id, tenant_id)
            results["processed"] += 1
            
            if result["status"] == "completed":
                results["successful"] += 1
            elif result["status"] == "skipped":
                results["skipped"] += 1
            elif result["status"] == "error":
                results["failed"] += 1
                results["errors"].append({
                    "article_id": str(article_id),
                    "error": result.get("error", "Unknown error")
                })
                
        except Exception as e:
            results["processed"] += 1
            results["failed"] += 1
            results["errors"].append({
                "article_id": str(article_id),
                "error": str(e)
            })
    
    return results


@celery_app.task(name="ai.cleanup_orphaned_embeddings", bind=True)
def cleanup_orphaned_embeddings(self, tenant_id: str) -> dict:
    """Clean up embeddings for deleted or unpublished articles.
    
    Args:
        tenant_id: UUID string of the tenant
        
    Returns:
        Dict with cleanup results
    """
    return run_async(_cleanup_orphaned_embeddings_async(self, uuid.UUID(tenant_id)))


async def _cleanup_orphaned_embeddings_async(task, tenant_id: uuid.UUID) -> dict:
    """Async implementation of cleanup_orphaned_embeddings task."""
    try:
        async with get_async_session() as session:
            # Find embeddings for deleted or unpublished articles
            orphaned_query = select(KBEmbedding).where(
                and_(
                    KBEmbedding.tenant_id == tenant_id,
                    ~KBEmbedding.article.has(
                        and_(
                            KBArticle.deleted_at.is_(None),
                            KBArticle.status == "published"
                        )
                    )
                )
            )
            result = await session.execute(orphaned_query)
            orphaned_embeddings = result.scalars().all()
            
            if not orphaned_embeddings:
                return {
                    "tenant_id": str(tenant_id),
                    "status": "completed",
                    "cleaned_up": 0
                }
            
            # Group by article_id
            articles_to_clean = set(emb.article_id for emb in orphaned_embeddings)
            
            # Remove from database
            for embedding in orphaned_embeddings:
                await session.delete(embedding)
            
            await session.commit()
            
            # Rebuild FAISS index to remove orphaned entries
            vector_store = get_vector_store()
            await vector_store.rebuild_index(tenant_id)
            
            return {
                "tenant_id": str(tenant_id),
                "status": "completed",
                "cleaned_up": len(orphaned_embeddings),
                "articles_affected": len(articles_to_clean)
            }
            
    except Exception as e:
        task.update_state(
            state="FAILURE",
            meta={
                "tenant_id": str(tenant_id),
                "error": str(e)
            }
        )
        return {
            "tenant_id": str(tenant_id),
            "status": "error",
            "error": str(e)
        }


# Helper functions

async def _remove_existing_embeddings(
    session: AsyncSession,
    article_id: uuid.UUID,
    tenant_id: uuid.UUID
) -> int:
    """Remove existing embeddings for an article.
    
    Args:
        session: Database session
        article_id: Article UUID
        tenant_id: Tenant UUID
        
    Returns:
        Number of embeddings removed
    """
    # Get existing embeddings
    existing_query = select(KBEmbedding).where(
        and_(
            KBEmbedding.article_id == article_id,
            KBEmbedding.tenant_id == tenant_id
        )
    )
    result = await session.execute(existing_query)
    existing_embeddings = result.scalars().all()
    
    # Delete them
    for embedding in existing_embeddings:
        await session.delete(embedding)
    
    await session.commit()
    return len(existing_embeddings)


async def _count_article_embeddings(session: AsyncSession, article_id: uuid.UUID) -> int:
    """Count embeddings for an article.
    
    Args:
        session: Database session
        article_id: Article UUID
        
    Returns:
        Number of embeddings
    """
    count_query = select(KBEmbedding).where(KBEmbedding.article_id == article_id)
    result = await session.execute(count_query)
    return len(result.scalars().all())
