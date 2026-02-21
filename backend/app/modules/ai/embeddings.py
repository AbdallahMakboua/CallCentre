"""Embedding generation utilities for Knowledge Base articles."""
from __future__ import annotations

import asyncio
import pickle
from functools import lru_cache
from typing import Any

import numpy as np
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

from app.config import get_settings
from app.modules.ai.chunking import TextChunk


class EmbeddingConfig(BaseModel):
    """Configuration for embedding generation."""
    
    model_name: str = "all-MiniLM-L6-v2"
    dimensions: int = 384
    normalize_embeddings: bool = True
    batch_size: int = 32
    max_seq_length: int = 512
    device: str | None = None  # None = auto-detect
    cache_size: int = 1000


class EmbeddingResult(BaseModel):
    """Result of embedding generation."""
    
    embedding: list[float] = Field(..., description="The embedding vector")
    text: str = Field(..., description="The original text")
    model: str = Field(..., description="Model used for embedding")
    dimensions: int = Field(..., description="Embedding dimensions")
    
    def to_bytes(self) -> bytes:
        """Convert embedding to bytes for database storage."""
        return pickle.dumps(np.array(self.embedding, dtype=np.float32))
    
    @classmethod
    def from_bytes(cls, data: bytes, text: str, model: str) -> EmbeddingResult:
        """Create EmbeddingResult from bytes stored in database.
        
        Args:
            data: Pickled embedding bytes
            text: Original text
            model: Model name used
            
        Returns:
            EmbeddingResult instance
        """
        embedding_array = pickle.loads(data)
        return cls(
            embedding=embedding_array.tolist(),
            text=text,
            model=model,
            dimensions=len(embedding_array)
        )


class EmbeddingService:
    """Service for generating embeddings using sentence-transformers."""
    
    def __init__(self, config: EmbeddingConfig | None = None) -> None:
        """Initialize the embedding service.
        
        Args:
            config: Embedding configuration, defaults to EmbeddingConfig()
        """
        self.config = config or EmbeddingConfig()
        self._model: SentenceTransformer | None = None
        self._model_loading_lock = asyncio.Lock()
    
    async def get_model(self) -> SentenceTransformer:
        """Get the sentence transformer model, loading it if necessary.
        
        Returns:
            Loaded SentenceTransformer model
        """
        if self._model is None:
            async with self._model_loading_lock:
                if self._model is None:  # Double-check after acquiring lock
                    await self._load_model()
        return self._model
    
    async def _load_model(self) -> None:
        """Load the sentence transformer model asynchronously."""
        # Run model loading in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        self._model = await loop.run_in_executor(
            None, 
            self._create_model
        )
    
    def _create_model(self) -> SentenceTransformer:
        """Create and configure the sentence transformer model.
        
        Returns:
            Configured SentenceTransformer model
        """
        model = SentenceTransformer(
            self.config.model_name,
            device=self.config.device
        )
        
        # Set max sequence length if specified
        if hasattr(model, 'max_seq_length'):
            model.max_seq_length = self.config.max_seq_length
        
        return model
    
    async def generate_embedding(self, text: str) -> EmbeddingResult:
        """Generate embedding for a single text.
        
        Args:
            text: Text to embed
            
        Returns:
            EmbeddingResult with the generated embedding
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")
        
        embeddings = await self.generate_embeddings([text])
        return embeddings[0]
    
    async def generate_embeddings(self, texts: list[str]) -> list[EmbeddingResult]:
        """Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of EmbeddingResult objects
        """
        if not texts:
            return []
        
        # Filter out empty texts and track original indices
        non_empty_texts = []
        original_indices = []
        for i, text in enumerate(texts):
            if text and text.strip():
                non_empty_texts.append(text.strip())
                original_indices.append(i)
        
        if not non_empty_texts:
            raise ValueError("All texts are empty")
        
        model = await self.get_model()
        
        # Generate embeddings in batches
        all_embeddings = []
        for i in range(0, len(non_empty_texts), self.config.batch_size):
            batch_texts = non_empty_texts[i:i + self.config.batch_size]
            batch_embeddings = await self._generate_batch_embeddings(
                model, batch_texts
            )
            all_embeddings.extend(batch_embeddings)
        
        # Create results maintaining original order
        results = []
        embedding_idx = 0
        for original_idx in range(len(texts)):
            if original_idx in original_indices:
                embedding = all_embeddings[embedding_idx]
                results.append(EmbeddingResult(
                    embedding=embedding.tolist(),
                    text=texts[original_idx],
                    model=self.config.model_name,
                    dimensions=len(embedding)
                ))
                embedding_idx += 1
            else:
                # Handle empty text case - create zero embedding
                zero_embedding = np.zeros(self.config.dimensions, dtype=np.float32)
                results.append(EmbeddingResult(
                    embedding=zero_embedding.tolist(),
                    text=texts[original_idx],
                    model=self.config.model_name,
                    dimensions=self.config.dimensions
                ))
        
        return results
    
    async def _generate_batch_embeddings(
        self, 
        model: SentenceTransformer, 
        texts: list[str]
    ) -> list[np.ndarray]:
        """Generate embeddings for a batch of texts.
        
        Args:
            model: The SentenceTransformer model
            texts: Batch of texts to embed
            
        Returns:
            List of embedding arrays
        """
        loop = asyncio.get_event_loop()
        
        # Run embedding generation in thread pool
        embeddings = await loop.run_in_executor(
            None,
            lambda: model.encode(
                texts,
                normalize_embeddings=self.config.normalize_embeddings,
                convert_to_numpy=True,
                show_progress_bar=False
            )
        )
        
        return embeddings
    
    async def generate_chunk_embeddings(
        self, 
        chunks: list[TextChunk]
    ) -> list[tuple[TextChunk, EmbeddingResult]]:
        """Generate embeddings for text chunks.
        
        Args:
            chunks: List of TextChunk objects
            
        Returns:
            List of (chunk, embedding_result) tuples
        """
        if not chunks:
            return []
        
        texts = [chunk.text for chunk in chunks]
        embeddings = await self.generate_embeddings(texts)
        
        return list(zip(chunks, embeddings))
    
    async def compute_similarity(
        self, 
        embedding1: list[float] | np.ndarray, 
        embedding2: list[float] | np.ndarray
    ) -> float:
        """Compute cosine similarity between two embeddings.
        
        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector
            
        Returns:
            Cosine similarity score between -1 and 1
        """
        # Convert to numpy arrays
        vec1 = np.array(embedding1, dtype=np.float32)
        vec2 = np.array(embedding2, dtype=np.float32)
        
        # Compute cosine similarity
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        # Handle zero vectors
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        
        # Ensure result is within expected range due to floating point precision
        return float(np.clip(similarity, -1.0, 1.0))
    
    async def find_most_similar(
        self,
        query_embedding: list[float] | np.ndarray,
        candidate_embeddings: list[list[float] | np.ndarray],
        top_k: int = 5
    ) -> list[tuple[int, float]]:
        """Find the most similar embeddings to a query embedding.
        
        Args:
            query_embedding: The query embedding vector
            candidate_embeddings: List of candidate embedding vectors
            top_k: Number of top similar embeddings to return
            
        Returns:
            List of (index, similarity_score) tuples sorted by similarity desc
        """
        if not candidate_embeddings:
            return []
        
        # Compute similarities
        similarities = []
        for i, candidate in enumerate(candidate_embeddings):
            similarity = await self.compute_similarity(query_embedding, candidate)
            similarities.append((i, similarity))
        
        # Sort by similarity descending and return top_k
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:top_k]


class EmbeddingCache:
    """LRU cache for embedding results to avoid recomputation."""
    
    def __init__(self, cache_size: int = 1000) -> None:
        """Initialize the embedding cache.
        
        Args:
            cache_size: Maximum number of cached embeddings
        """
        self.cache_size = cache_size
        self._cache: dict[str, EmbeddingResult] = {}
        self._access_order: list[str] = []
    
    def get(self, text: str, model: str) -> EmbeddingResult | None:
        """Get cached embedding result.
        
        Args:
            text: Text that was embedded
            model: Model used for embedding
            
        Returns:
            Cached EmbeddingResult or None if not found
        """
        cache_key = self._make_key(text, model)
        
        if cache_key in self._cache:
            # Update access order (move to end)
            self._access_order.remove(cache_key)
            self._access_order.append(cache_key)
            return self._cache[cache_key]
        
        return None
    
    def put(self, result: EmbeddingResult) -> None:
        """Cache an embedding result.
        
        Args:
            result: EmbeddingResult to cache
        """
        cache_key = self._make_key(result.text, result.model)
        
        # Remove if already exists
        if cache_key in self._cache:
            self._access_order.remove(cache_key)
        
        # Add to cache
        self._cache[cache_key] = result
        self._access_order.append(cache_key)
        
        # Evict oldest if cache is full
        while len(self._cache) > self.cache_size:
            oldest_key = self._access_order.pop(0)
            del self._cache[oldest_key]
    
    def _make_key(self, text: str, model: str) -> str:
        """Create cache key from text and model.
        
        Args:
            text: Text content
            model: Model name
            
        Returns:
            Cache key string
        """
        return f"{model}:{hash(text.strip())}"
    
    def clear(self) -> None:
        """Clear all cached embeddings."""
        self._cache.clear()
        self._access_order.clear()


# Global instances
@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Get singleton embedding service instance."""
    return EmbeddingService()


@lru_cache(maxsize=1) 
def get_embedding_cache() -> EmbeddingCache:
    """Get singleton embedding cache instance."""
    settings = get_settings()
    cache_size = getattr(settings, 'embedding_cache_size', 1000)
    return EmbeddingCache(cache_size=cache_size)


class CachedEmbeddingService:
    """Embedding service with caching support."""
    
    def __init__(
        self, 
        service: EmbeddingService | None = None,
        cache: EmbeddingCache | None = None
    ) -> None:
        """Initialize cached embedding service.
        
        Args:
            service: Embedding service, uses default if None
            cache: Embedding cache, uses default if None
        """
        self.service = service or get_embedding_service()
        self.cache = cache or get_embedding_cache()
    
    async def generate_embedding(self, text: str) -> EmbeddingResult:
        """Generate embedding with caching.
        
        Args:
            text: Text to embed
            
        Returns:
            EmbeddingResult (from cache or newly generated)
        """
        # Check cache first
        cached_result = self.cache.get(text, self.service.config.model_name)
        if cached_result:
            return cached_result
        
        # Generate new embedding
        result = await self.service.generate_embedding(text)
        
        # Cache the result
        self.cache.put(result)
        
        return result
    
    async def generate_embeddings(self, texts: list[str]) -> list[EmbeddingResult]:
        """Generate embeddings with caching support.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of EmbeddingResult objects
        """
        results = []
        texts_to_generate = []
        indices_to_generate = []
        
        # Check cache for each text
        for i, text in enumerate(texts):
            cached_result = self.cache.get(text, self.service.config.model_name)
            if cached_result:
                results.append(cached_result)
            else:
                results.append(None)  # Placeholder
                texts_to_generate.append(text)
                indices_to_generate.append(i)
        
        # Generate embeddings for uncached texts
        if texts_to_generate:
            new_embeddings = await self.service.generate_embeddings(texts_to_generate)
            
            # Fill in results and cache new embeddings
            for idx, new_embedding in zip(indices_to_generate, new_embeddings):
                results[idx] = new_embedding
                self.cache.put(new_embedding)
        
        return results