"""FAISS vector store for Knowledge Base article search."""
from __future__ import annotations

import asyncio
import pickle
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncGenerator

import boto3
import faiss
import numpy as np
from botocore.exceptions import ClientError
from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_async_session
from app.modules.ai.embeddings import EmbeddingResult, get_embedding_service
from app.modules.kb.models import KBArticle, KBEmbedding


class VectorStoreConfig(BaseModel):
    """Configuration for FAISS vector store."""
    
    index_factory: str = "Flat"  # FAISS index factory string
    cache_size: int = 10  # Number of tenant indexes to keep in memory
    s3_bucket: str | None = None  # S3 bucket for index storage
    s3_prefix: str = "faiss-indexes"  # S3 key prefix
    local_cache_dir: str = "/tmp/faiss-cache"  # Local directory for index files
    similarity_threshold: float = 0.7  # Minimum similarity for search results
    max_results: int = 50  # Maximum search results to return


class SearchResult(BaseModel):
    """Result from vector similarity search."""
    
    article_id: uuid.UUID = Field(..., description="KB article ID")
    chunk_index: int = Field(..., description="Text chunk index")
    chunk_text: str = Field(..., description="Matching text chunk")
    similarity_score: float = Field(..., description="Cosine similarity score")
    article_title: str | None = Field(None, description="Article title")
    article_slug: str | None = Field(None, description="Article slug")


class TenantIndex(BaseModel):
    """Represents a tenant's FAISS index."""
    
    tenant_id: uuid.UUID
    index: Any  # faiss.Index object - can't serialize directly
    article_ids: list[uuid.UUID]  # Maps FAISS index positions to article IDs
    chunk_indices: list[int]  # Maps FAISS index positions to chunk indices
    last_updated: datetime
    embedding_count: int
    
    class Config:
        arbitrary_types_allowed = True


class VectorStore:
    """FAISS-based vector store for KB article embeddings."""
    
    def __init__(self, config: VectorStoreConfig | None = None) -> None:
        """Initialize the vector store.
        
        Args:
            config: Vector store configuration
        """
        self.config = config or VectorStoreConfig()
        self._index_cache: dict[uuid.UUID, TenantIndex] = {}
        self._cache_access_order: list[uuid.UUID] = []
        self._cache_lock = asyncio.Lock()
        self._s3_client = None
        self._ensure_local_cache_dir()
    
    def _ensure_local_cache_dir(self) -> None:
        """Create local cache directory if it doesn't exist."""
        cache_path = Path(self.config.local_cache_dir)
        cache_path.mkdir(parents=True, exist_ok=True)
    
    @property
    def s3_client(self):
        """Lazy initialization of S3 client."""
        if self._s3_client is None:
            settings = get_settings()
            self._s3_client = boto3.client(
                's3',
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                region_name=settings.aws_region
            )
        return self._s3_client
    
    async def get_or_create_index(self, tenant_id: uuid.UUID) -> TenantIndex:
        """Get tenant's FAISS index, creating if necessary.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            TenantIndex for the tenant
        """
        async with self._cache_lock:
            # Check memory cache first
            if tenant_id in self._index_cache:
                self._update_cache_access(tenant_id)
                return self._index_cache[tenant_id]
            
            # Try to load from storage
            tenant_index = await self._load_index_from_storage(tenant_id)
            if tenant_index:
                await self._cache_index(tenant_id, tenant_index)
                return tenant_index
            
            # Create new index
            tenant_index = await self._create_new_index(tenant_id)
            await self._cache_index(tenant_id, tenant_index)
            return tenant_index
    
    async def _create_new_index(self, tenant_id: uuid.UUID) -> TenantIndex:
        """Create a new FAISS index for a tenant.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            New TenantIndex
        """
        embedding_service = get_embedding_service()
        dimensions = embedding_service.config.dimensions
        
        # Create FAISS index
        if self.config.index_factory == "Flat":
            index = faiss.IndexFlatIP(dimensions)  # Inner product for cosine similarity
        else:
            index = faiss.index_factory(dimensions, self.config.index_factory)
        
        return TenantIndex(
            tenant_id=tenant_id,
            index=index,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
    
    async def rebuild_index(self, tenant_id: uuid.UUID) -> TenantIndex:
        """Rebuild FAISS index from database embeddings.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            Rebuilt TenantIndex
        """
        async with get_async_session() as session:
            # Get all embeddings for tenant
            embeddings_query = select(KBEmbedding).where(
                and_(
                    KBEmbedding.tenant_id == tenant_id,
                    KBEmbedding.article.has(
                        and_(
                            KBArticle.deleted_at.is_(None),
                            KBArticle.status == "published"
                        )
                    )
                )
            ).order_by(KBEmbedding.article_id, KBEmbedding.chunk_index)
            
            result = await session.execute(embeddings_query)
            embeddings = result.scalars().all()
            
            if not embeddings:
                return await self._create_new_index(tenant_id)
            
            # Create new index
            tenant_index = await self._create_new_index(tenant_id)
            
            # Prepare vectors and metadata
            vectors = []
            article_ids = []
            chunk_indices = []
            
            for embedding in embeddings:
                # Deserialize embedding vector
                vector = pickle.loads(embedding.embedding)
                vectors.append(vector)
                article_ids.append(embedding.article_id)
                chunk_indices.append(embedding.chunk_index)
            
            # Add vectors to FAISS index
            if vectors:
                vectors_array = np.array(vectors, dtype=np.float32)
                # Normalize vectors for cosine similarity
                faiss.normalize_L2(vectors_array)
                tenant_index.index.add(vectors_array)
                
                tenant_index.article_ids = article_ids
                tenant_index.chunk_indices = chunk_indices
                tenant_index.embedding_count = len(vectors)
                tenant_index.last_updated = datetime.utcnow()
            
            # Cache and save
            async with self._cache_lock:
                await self._cache_index(tenant_id, tenant_index)
            
            await self._save_index_to_storage(tenant_id, tenant_index)
            
            return tenant_index
    
    async def add_embeddings(
        self, 
        tenant_id: uuid.UUID,
        article_id: uuid.UUID,
        embeddings: list[tuple[int, EmbeddingResult]]
    ) -> None:
        """Add embeddings to tenant's FAISS index.
        
        Args:
            tenant_id: Tenant UUID
            article_id: Article UUID
            embeddings: List of (chunk_index, embedding_result) tuples
        """
        if not embeddings:
            return
        
        tenant_index = await self.get_or_create_index(tenant_id)
        
        # Prepare vectors and metadata
        vectors = []
        for chunk_index, embedding_result in embeddings:
            vector = np.array(embedding_result.embedding, dtype=np.float32)
            vectors.append(vector)
            tenant_index.article_ids.append(article_id)
            tenant_index.chunk_indices.append(chunk_index)
        
        # Add to FAISS index
        if vectors:
            vectors_array = np.array(vectors, dtype=np.float32)
            # Normalize for cosine similarity
            faiss.normalize_L2(vectors_array)
            tenant_index.index.add(vectors_array)
            tenant_index.embedding_count += len(vectors)
            tenant_index.last_updated = datetime.utcnow()
        
        # Save updated index
        await self._save_index_to_storage(tenant_id, tenant_index)
    
    async def remove_article_embeddings(
        self, 
        tenant_id: uuid.UUID,
        article_id: uuid.UUID
    ) -> None:
        """Remove all embeddings for an article from the FAISS index.
        
        Args:
            tenant_id: Tenant UUID
            article_id: Article UUID to remove
        """
        # FAISS doesn't support efficient removal, so we rebuild the index
        # without the specified article
        tenant_index = await self.get_or_create_index(tenant_id)
        
        # Find indices to keep (not from the removed article)
        keep_indices = []
        for i, aid in enumerate(tenant_index.article_ids):
            if aid != article_id:
                keep_indices.append(i)
        
        if len(keep_indices) == len(tenant_index.article_ids):
            # No embeddings to remove
            return
        
        if not keep_indices:
            # All embeddings are from this article, create empty index
            tenant_index = await self._create_new_index(tenant_id)
        else:
            # Rebuild index with remaining embeddings
            old_index = tenant_index.index
            
            # Extract vectors to keep
            vectors_to_keep = []
            new_article_ids = []
            new_chunk_indices = []
            
            for i in keep_indices:
                # Reconstruct vector from FAISS index
                vector = old_index.reconstruct(i)
                vectors_to_keep.append(vector)
                new_article_ids.append(tenant_index.article_ids[i])
                new_chunk_indices.append(tenant_index.chunk_indices[i])
            
            # Create new index with remaining vectors
            new_tenant_index = await self._create_new_index(tenant_id)
            if vectors_to_keep:
                vectors_array = np.array(vectors_to_keep, dtype=np.float32)
                faiss.normalize_L2(vectors_array)
                new_tenant_index.index.add(vectors_array)
                new_tenant_index.article_ids = new_article_ids
                new_tenant_index.chunk_indices = new_chunk_indices
                new_tenant_index.embedding_count = len(vectors_to_keep)
            
            tenant_index = new_tenant_index
        
        # Update cache and storage
        async with self._cache_lock:
            self._index_cache[tenant_id] = tenant_index
        
        await self._save_index_to_storage(tenant_id, tenant_index)
    
    async def search(
        self,
        tenant_id: uuid.UUID,
        query_embedding: list[float] | np.ndarray,
        k: int | None = None,
        threshold: float | None = None
    ) -> list[SearchResult]:
        """Search for similar embeddings in tenant's index.
        
        Args:
            tenant_id: Tenant UUID
            query_embedding: Query embedding vector
            k: Number of results to return (default: config.max_results)
            threshold: Similarity threshold (default: config.similarity_threshold)
            
        Returns:
            List of SearchResult objects sorted by similarity
        """
        if k is None:
            k = self.config.max_results
        if threshold is None:
            threshold = self.config.similarity_threshold
        
        tenant_index = await self.get_or_create_index(tenant_id)
        
        if tenant_index.embedding_count == 0:
            return []
        
        # Prepare query vector
        query_vector = np.array(query_embedding, dtype=np.float32).reshape(1, -1)
        faiss.normalize_L2(query_vector)
        
        # Search FAISS index
        scores, indices = tenant_index.index.search(query_vector, min(k, tenant_index.embedding_count))
        
        # Convert to SearchResult objects
        results = []
        async with get_async_session() as session:
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if score < threshold:
                    continue
                
                if idx < 0 or idx >= len(tenant_index.article_ids):
                    continue
                
                article_id = tenant_index.article_ids[idx]
                chunk_index = tenant_index.chunk_indices[idx]
                
                # Get chunk text from database
                embedding_query = select(KBEmbedding).where(
                    and_(
                        KBEmbedding.article_id == article_id,
                        KBEmbedding.chunk_index == chunk_index
                    )
                )
                embedding_result = await session.execute(embedding_query)
                embedding = embedding_result.scalar_one_or_none()
                
                if not embedding:
                    continue
                
                # Get article info
                article_query = select(KBArticle).where(KBArticle.id == article_id)
                article_result = await session.execute(article_query)
                article = article_result.scalar_one_or_none()
                
                results.append(SearchResult(
                    article_id=article_id,
                    chunk_index=chunk_index,
                    chunk_text=embedding.chunk_text,
                    similarity_score=float(score),
                    article_title=article.title if article else None,
                    article_slug=article.slug if article else None
                ))
        
        return results
    
    async def _cache_index(self, tenant_id: uuid.UUID, tenant_index: TenantIndex) -> None:
        """Cache a tenant index in memory with LRU eviction.
        
        Args:
            tenant_id: Tenant UUID
            tenant_index: TenantIndex to cache
        """
        # Remove from cache if already exists
        if tenant_id in self._index_cache:
            self._cache_access_order.remove(tenant_id)
        
        # Add to cache
        self._index_cache[tenant_id] = tenant_index
        self._cache_access_order.append(tenant_id)
        
        # Evict oldest if cache is full
        while len(self._index_cache) > self.config.cache_size:
            oldest_tenant = self._cache_access_order.pop(0)
            del self._index_cache[oldest_tenant]
    
    def _update_cache_access(self, tenant_id: uuid.UUID) -> None:
        """Update access order for cached index.
        
        Args:
            tenant_id: Tenant UUID that was accessed
        """
        if tenant_id in self._cache_access_order:
            self._cache_access_order.remove(tenant_id)
            self._cache_access_order.append(tenant_id)
    
    async def _save_index_to_storage(self, tenant_id: uuid.UUID, tenant_index: TenantIndex) -> None:
        """Save FAISS index to S3 storage.
        
        Args:
            tenant_id: Tenant UUID
            tenant_index: TenantIndex to save
        """
        if not self.config.s3_bucket:
            return
        
        try:
            # Save to local file first
            local_path = Path(self.config.local_cache_dir) / f"{tenant_id}.faiss"
            
            # Create index data
            index_data = {
                'tenant_id': str(tenant_id),
                'article_ids': [str(aid) for aid in tenant_index.article_ids],
                'chunk_indices': tenant_index.chunk_indices,
                'last_updated': tenant_index.last_updated.isoformat(),
                'embedding_count': tenant_index.embedding_count
            }
            
            # Save FAISS index
            faiss.write_index(tenant_index.index, str(local_path))
            
            # Save metadata
            metadata_path = local_path.with_suffix('.metadata')
            with open(metadata_path, 'wb') as f:
                pickle.dump(index_data, f)
            
            # Upload to S3
            s3_key_index = f"{self.config.s3_prefix}/{tenant_id}.faiss"
            s3_key_metadata = f"{self.config.s3_prefix}/{tenant_id}.metadata"
            
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.s3_client.upload_file(str(local_path), self.config.s3_bucket, s3_key_index)
            )
            
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.s3_client.upload_file(str(metadata_path), self.config.s3_bucket, s3_key_metadata)
            )
            
            # Clean up local files
            local_path.unlink(missing_ok=True)
            metadata_path.unlink(missing_ok=True)
            
        except Exception as e:
            # Log error but don't fail the operation
            print(f"Failed to save index to storage for tenant {tenant_id}: {e}")
    
    async def _load_index_from_storage(self, tenant_id: uuid.UUID) -> TenantIndex | None:
        """Load FAISS index from S3 storage.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            TenantIndex if found, None otherwise
        """
        if not self.config.s3_bucket:
            return None
        
        try:
            local_path = Path(self.config.local_cache_dir) / f"{tenant_id}.faiss"
            metadata_path = local_path.with_suffix('.metadata')
            
            s3_key_index = f"{self.config.s3_prefix}/{tenant_id}.faiss"
            s3_key_metadata = f"{self.config.s3_prefix}/{tenant_id}.metadata"
            
            # Download from S3
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.s3_client.download_file(self.config.s3_bucket, s3_key_index, str(local_path))
            )
            
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.s3_client.download_file(self.config.s3_bucket, s3_key_metadata, str(metadata_path))
            )
            
            # Load FAISS index
            index = faiss.read_index(str(local_path))
            
            # Load metadata
            with open(metadata_path, 'rb') as f:
                index_data = pickle.load(f)
            
            # Create TenantIndex
            tenant_index = TenantIndex(
                tenant_id=tenant_id,
                index=index,
                article_ids=[uuid.UUID(aid) for aid in index_data['article_ids']],
                chunk_indices=index_data['chunk_indices'],
                last_updated=datetime.fromisoformat(index_data['last_updated']),
                embedding_count=index_data['embedding_count']
            )
            
            # Clean up local files
            local_path.unlink(missing_ok=True)
            metadata_path.unlink(missing_ok=True)
            
            return tenant_index
            
        except (ClientError, FileNotFoundError, Exception):
            # Index doesn't exist or failed to load
            return None
    
    async def get_index_stats(self, tenant_id: uuid.UUID) -> dict[str, Any]:
        """Get statistics about tenant's FAISS index.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            Dictionary with index statistics
        """
        tenant_index = await self.get_or_create_index(tenant_id)
        
        return {
            'tenant_id': str(tenant_id),
            'embedding_count': tenant_index.embedding_count,
            'last_updated': tenant_index.last_updated.isoformat(),
            'is_cached': tenant_id in self._index_cache,
            'index_type': type(tenant_index.index).__name__,
        }
    
    async def clear_tenant_cache(self, tenant_id: uuid.UUID) -> None:
        """Remove tenant's index from memory cache.
        
        Args:
            tenant_id: Tenant UUID
        """
        async with self._cache_lock:
            if tenant_id in self._index_cache:
                del self._index_cache[tenant_id]
                self._cache_access_order.remove(tenant_id)
    
    async def clear_all_cache(self) -> None:
        """Clear all cached indexes from memory."""
        async with self._cache_lock:
            self._index_cache.clear()
            self._cache_access_order.clear()


# Global instance
_vector_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    """Get singleton vector store instance."""
    global _vector_store
    if _vector_store is None:
        settings = get_settings()
        config = VectorStoreConfig(
            s3_bucket=getattr(settings, 's3_bucket', None),
            cache_size=getattr(settings, 'faiss_cache_size', 10),
            similarity_threshold=getattr(settings, 'faiss_similarity_threshold', 0.7),
            max_results=getattr(settings, 'faiss_max_results', 50)
        )
        _vector_store = VectorStore(config)
    return _vector_store


@asynccontextmanager
async def get_vector_store_context() -> AsyncGenerator[VectorStore, None]:
    """Context manager for vector store operations."""
    vector_store = get_vector_store()
    try:
        yield vector_store
    finally:
        # Cleanup if needed
        pass