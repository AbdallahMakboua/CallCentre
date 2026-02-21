"""Unit tests for embedding functionality."""
from __future__ import annotations

import pickle
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest

from app.modules.ai.chunking import TextChunk
from app.modules.ai.embeddings import (
    CachedEmbeddingService,
    EmbeddingCache,
    EmbeddingConfig,
    EmbeddingResult,
    EmbeddingService,
    get_embedding_cache,
    get_embedding_service,
)


class TestEmbeddingConfig:
    """Test EmbeddingConfig model."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = EmbeddingConfig()
        assert config.model_name == "all-MiniLM-L6-v2"
        assert config.dimensions == 384
        assert config.normalize_embeddings is True
        assert config.batch_size == 32
        assert config.max_seq_length == 512
        assert config.device is None
        assert config.cache_size == 1000
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = EmbeddingConfig(
            model_name="custom-model",
            dimensions=512,
            batch_size=16,
            device="cuda"
        )
        assert config.model_name == "custom-model"
        assert config.dimensions == 512
        assert config.batch_size == 16
        assert config.device == "cuda"


class TestEmbeddingResult:
    """Test EmbeddingResult model."""
    
    def test_result_creation(self):
        """Test creating an EmbeddingResult."""
        embedding = [0.1, 0.2, 0.3, 0.4]
        result = EmbeddingResult(
            embedding=embedding,
            text="Test text",
            model="test-model",
            dimensions=4
        )
        
        assert result.embedding == embedding
        assert result.text == "Test text"
        assert result.model == "test-model"
        assert result.dimensions == 4
    
    def test_to_bytes(self):
        """Test converting embedding to bytes."""
        embedding = [0.1, 0.2, 0.3, 0.4]
        result = EmbeddingResult(
            embedding=embedding,
            text="Test text",
            model="test-model", 
            dimensions=4
        )
        
        bytes_data = result.to_bytes()
        assert isinstance(bytes_data, bytes)
        
        # Should be able to deserialize
        deserialized = pickle.loads(bytes_data)
        np.testing.assert_array_almost_equal(deserialized, np.array(embedding, dtype=np.float32))
    
    def test_from_bytes(self):
        """Test creating EmbeddingResult from bytes."""
        original_embedding = np.array([0.1, 0.2, 0.3, 0.4], dtype=np.float32)
        bytes_data = pickle.dumps(original_embedding)
        
        result = EmbeddingResult.from_bytes(
            bytes_data, 
            "Test text", 
            "test-model"
        )
        
        assert result.text == "Test text"
        assert result.model == "test-model"
        assert result.dimensions == 4
        np.testing.assert_array_almost_equal(result.embedding, original_embedding.tolist())


class TestEmbeddingService:
    """Test EmbeddingService functionality."""
    
    @pytest.fixture
    def service(self):
        """Create EmbeddingService instance for testing."""
        config = EmbeddingConfig(batch_size=2, cache_size=5)
        return EmbeddingService(config)
    
    @pytest.fixture
    def mock_model(self):
        """Create mock SentenceTransformer model."""
        model = MagicMock()
        # Mock encode method to return dummy embeddings
        model.encode.return_value = np.array([
            [0.1, 0.2, 0.3, 0.4],
            [0.5, 0.6, 0.7, 0.8]
        ], dtype=np.float32)
        return model
    
    async def test_service_initialization(self, service):
        """Test service initialization."""
        assert service.config.batch_size == 2
        assert service.config.cache_size == 5
        assert service._model is None
        assert service._model_loading_lock is not None
    
    @patch('app.modules.ai.embeddings.SentenceTransformer')
    async def test_model_loading(self, mock_sentence_transformer, service, mock_model):
        """Test model loading."""
        mock_sentence_transformer.return_value = mock_model
        
        loaded_model = await service.get_model()
        
        assert loaded_model is mock_model
        assert service._model is mock_model
        mock_sentence_transformer.assert_called_once_with(
            service.config.model_name,
            device=service.config.device
        )
    
    @patch('app.modules.ai.embeddings.SentenceTransformer')
    async def test_generate_embedding_single(self, mock_sentence_transformer, service, mock_model):
        """Test generating embedding for single text."""
        mock_sentence_transformer.return_value = mock_model
        mock_model.encode.return_value = np.array([[0.1, 0.2, 0.3, 0.4]], dtype=np.float32)
        
        result = await service.generate_embedding("Test text")
        
        assert isinstance(result, EmbeddingResult)
        assert result.text == "Test text"
        assert result.model == service.config.model_name
        assert result.dimensions == 4
        assert result.embedding == [0.1, 0.2, 0.3, 0.4]
    
    async def test_generate_embedding_empty_text(self, service):
        """Test error handling for empty text."""
        with pytest.raises(ValueError, match="Text cannot be empty"):
            await service.generate_embedding("")
        
        with pytest.raises(ValueError, match="Text cannot be empty"):
            await service.generate_embedding("   ")
    
    @patch('app.modules.ai.embeddings.SentenceTransformer')
    async def test_generate_embeddings_multiple(self, mock_sentence_transformer, service, mock_model):
        """Test generating embeddings for multiple texts."""
        mock_sentence_transformer.return_value = mock_model
        mock_model.encode.return_value = np.array([
            [0.1, 0.2, 0.3, 0.4],
            [0.5, 0.6, 0.7, 0.8]
        ], dtype=np.float32)
        
        texts = ["First text", "Second text"]
        results = await service.generate_embeddings(texts)
        
        assert len(results) == 2
        assert results[0].text == "First text"
        assert results[1].text == "Second text"
        assert results[0].embedding == [0.1, 0.2, 0.3, 0.4]
        assert results[1].embedding == [0.5, 0.6, 0.7, 0.8]
    
    async def test_generate_embeddings_empty_list(self, service):
        """Test handling empty text list."""
        results = await service.generate_embeddings([])
        assert results == []
    
    async def test_generate_embeddings_all_empty_texts(self, service):
        """Test error handling when all texts are empty."""
        with pytest.raises(ValueError, match="All texts are empty"):
            await service.generate_embeddings(["", "   ", ""])
    
    @patch('app.modules.ai.embeddings.SentenceTransformer')
    async def test_generate_embeddings_with_empty_texts(self, mock_sentence_transformer, service, mock_model):
        """Test handling mix of empty and non-empty texts."""
        mock_sentence_transformer.return_value = mock_model
        mock_model.encode.return_value = np.array([[0.1, 0.2, 0.3, 0.4]], dtype=np.float32)
        
        texts = ["", "Valid text", "   "]
        results = await service.generate_embeddings(texts)
        
        assert len(results) == 3
        # Empty texts should get zero embeddings
        assert all(x == 0.0 for x in results[0].embedding)
        assert results[1].text == "Valid text"
        assert results[1].embedding == [0.1, 0.2, 0.3, 0.4]
        assert all(x == 0.0 for x in results[2].embedding)
    
    @patch('app.modules.ai.embeddings.SentenceTransformer') 
    async def test_generate_chunk_embeddings(self, mock_sentence_transformer, service, mock_model):
        """Test generating embeddings for text chunks."""
        mock_sentence_transformer.return_value = mock_model
        mock_model.encode.return_value = np.array([
            [0.1, 0.2, 0.3, 0.4],
            [0.5, 0.6, 0.7, 0.8]
        ], dtype=np.float32)
        
        chunks = [
            TextChunk(text="First chunk", start_position=0, end_position=11, chunk_index=0, word_count=2),
            TextChunk(text="Second chunk", start_position=12, end_position=24, chunk_index=1, word_count=2)
        ]
        
        results = await service.generate_chunk_embeddings(chunks)
        
        assert len(results) == 2
        chunk1, embedding1 = results[0]
        chunk2, embedding2 = results[1]
        
        assert chunk1.text == "First chunk"
        assert chunk2.text == "Second chunk"
        assert embedding1.text == "First chunk"
        assert embedding2.text == "Second chunk"
    
    async def test_compute_similarity(self, service):
        """Test cosine similarity computation."""
        vec1 = [1.0, 0.0, 0.0]
        vec2 = [1.0, 0.0, 0.0]
        vec3 = [0.0, 1.0, 0.0]
        
        # Identical vectors
        similarity = await service.compute_similarity(vec1, vec2)
        assert abs(similarity - 1.0) < 1e-6
        
        # Orthogonal vectors
        similarity = await service.compute_similarity(vec1, vec3)
        assert abs(similarity - 0.0) < 1e-6
        
        # With numpy arrays
        similarity = await service.compute_similarity(
            np.array(vec1), 
            np.array(vec2)
        )
        assert abs(similarity - 1.0) < 1e-6
    
    async def test_compute_similarity_zero_vectors(self, service):
        """Test similarity with zero vectors."""
        zero_vec = [0.0, 0.0, 0.0]
        normal_vec = [1.0, 0.0, 0.0]
        
        similarity = await service.compute_similarity(zero_vec, normal_vec)
        assert similarity == 0.0
        
        similarity = await service.compute_similarity(zero_vec, zero_vec)
        assert similarity == 0.0
    
    async def test_find_most_similar(self, service):
        """Test finding most similar embeddings."""
        query = [1.0, 0.0, 0.0]
        candidates = [
            [1.0, 0.0, 0.0],  # Perfect match
            [0.8, 0.6, 0.0],  # Partial match
            [0.0, 1.0, 0.0],  # Orthogonal
            [0.0, 0.0, 1.0]   # Orthogonal
        ]
        
        results = await service.find_most_similar(query, candidates, top_k=3)
        
        assert len(results) == 3
        # Results should be sorted by similarity descending
        assert results[0][0] == 0  # Index of perfect match
        assert results[0][1] == pytest.approx(1.0, abs=1e-6)
        assert results[1][0] == 1  # Index of partial match
        assert results[1][1] > 0.0
        assert results[2][1] <= results[1][1]  # Similarity decreases
    
    async def test_find_most_similar_empty_candidates(self, service):
        """Test finding similar embeddings with empty candidate list."""
        query = [1.0, 0.0, 0.0]
        results = await service.find_most_similar(query, [], top_k=5)
        assert results == []


class TestEmbeddingCache:
    """Test EmbeddingCache functionality."""
    
    @pytest.fixture
    def cache(self):
        """Create EmbeddingCache instance for testing."""
        return EmbeddingCache(cache_size=3)
    
    @pytest.fixture
    def sample_result(self):
        """Create sample EmbeddingResult for testing."""
        return EmbeddingResult(
            embedding=[0.1, 0.2, 0.3, 0.4],
            text="Test text",
            model="test-model",
            dimensions=4
        )
    
    def test_cache_initialization(self, cache):
        """Test cache initialization."""
        assert len(cache._cache) == 0
        assert len(cache._access_order) == 0
        assert cache.cache_size == 3
    
    def test_cache_put_and_get(self, cache, sample_result):
        """Test putting and getting cache entries."""
        # Cache miss
        result = cache.get("Test text", "test-model")
        assert result is None
        
        # Put in cache
        cache.put(sample_result)
        
        # Cache hit
        result = cache.get("Test text", "test-model")
        assert result is not None
        assert result.text == "Test text"
        assert result.embedding == [0.1, 0.2, 0.3, 0.4]
    
    def test_cache_lru_eviction(self, cache):
        """Test LRU eviction when cache is full."""
        # Fill cache to capacity
        for i in range(3):
            result = EmbeddingResult(
                embedding=[float(i)] * 4,
                text=f"Text {i}",
                model="test-model",
                dimensions=4
            )
            cache.put(result)
        
        # All should be cached
        assert cache.get("Text 0", "test-model") is not None
        assert cache.get("Text 1", "test-model") is not None
        assert cache.get("Text 2", "test-model") is not None
        
        # Add one more to trigger eviction
        new_result = EmbeddingResult(
            embedding=[3.0] * 4,
            text="Text 3",
            model="test-model",
            dimensions=4
        )
        cache.put(new_result)
        
        # Oldest (Text 0) should be evicted
        assert cache.get("Text 0", "test-model") is None
        assert cache.get("Text 1", "test-model") is not None
        assert cache.get("Text 2", "test-model") is not None
        assert cache.get("Text 3", "test-model") is not None
    
    def test_cache_access_order_update(self, cache):
        """Test that access updates LRU order."""
        # Add two items
        result1 = EmbeddingResult(
            embedding=[1.0] * 4,
            text="Text 1",
            model="test-model",
            dimensions=4
        )
        result2 = EmbeddingResult(
            embedding=[2.0] * 4,
            text="Text 2",
            model="test-model",
            dimensions=4
        )
        cache.put(result1)
        cache.put(result2)
        
        # Access first item to update its position
        cache.get("Text 1", "test-model")
        
        # Add third item
        result3 = EmbeddingResult(
            embedding=[3.0] * 4,
            text="Text 3",
            model="test-model",
            dimensions=4
        )
        cache.put(result3)
        
        # Add fourth item to trigger eviction
        result4 = EmbeddingResult(
            embedding=[4.0] * 4,
            text="Text 4", 
            model="test-model",
            dimensions=4
        )
        cache.put(result4)
        
        # Text 2 should be evicted (it was accessed least recently)
        # Text 1 should still be there (accessed recently)
        assert cache.get("Text 1", "test-model") is not None
        assert cache.get("Text 2", "test-model") is None
        assert cache.get("Text 3", "test-model") is not None
        assert cache.get("Text 4", "test-model") is not None
    
    def test_cache_key_generation(self, cache):
        """Test cache key generation."""
        key1 = cache._make_key("Same text", "model1")
        key2 = cache._make_key("Same text", "model2")
        key3 = cache._make_key("Different text", "model1")
        
        # Different models should generate different keys
        assert key1 != key2
        # Different texts should generate different keys
        assert key1 != key3
        
        # Same text and model should generate same key
        key1_repeat = cache._make_key("Same text", "model1")
        assert key1 == key1_repeat
    
    def test_cache_clear(self, cache, sample_result):
        """Test clearing the cache."""
        cache.put(sample_result)
        assert cache.get("Test text", "test-model") is not None
        
        cache.clear()
        assert cache.get("Test text", "test-model") is None
        assert len(cache._cache) == 0
        assert len(cache._access_order) == 0


class TestCachedEmbeddingService:
    """Test CachedEmbeddingService functionality."""
    
    @pytest.fixture
    def mock_service(self):
        """Create mock EmbeddingService."""
        service = MagicMock()
        service.config = EmbeddingConfig()
        
        async def mock_generate_embedding(text):
            return EmbeddingResult(
                embedding=[0.1, 0.2, 0.3, 0.4],
                text=text,
                model="test-model",
                dimensions=4
            )
        
        async def mock_generate_embeddings(texts):
            return [await mock_generate_embedding(text) for text in texts]
        
        service.generate_embedding = mock_generate_embedding
        service.generate_embeddings = mock_generate_embeddings
        return service
    
    @pytest.fixture
    def cached_service(self, mock_service):
        """Create CachedEmbeddingService with mock service."""
        cache = EmbeddingCache(cache_size=5)
        return CachedEmbeddingService(service=mock_service, cache=cache)
    
    async def test_cache_miss_and_hit(self, cached_service, mock_service):
        """Test cache miss followed by cache hit."""
        # First call - cache miss
        result1 = await cached_service.generate_embedding("Test text")
        assert result1.text == "Test text"
        
        # Service should have been called
        mock_service.generate_embedding.assert_called_once_with("Test text")
        
        # Reset mock
        mock_service.generate_embedding.reset_mock()
        
        # Second call - cache hit
        result2 = await cached_service.generate_embedding("Test text")
        assert result2.text == "Test text"
        assert result2.embedding == result1.embedding
        
        # Service should not have been called again
        mock_service.generate_embedding.assert_not_called()
    
    async def test_generate_embeddings_with_cache(self, cached_service, mock_service):
        """Test generate_embeddings with partial cache hits."""
        # Pre-populate cache with one text
        await cached_service.generate_embedding("Cached text")
        mock_service.generate_embedding.reset_mock()
        
        # Request embeddings for mix of cached and new texts
        texts = ["Cached text", "New text 1", "New text 2"]
        results = await cached_service.generate_embeddings(texts)
        
        assert len(results) == 3
        assert all(r.text == text for r, text in zip(results, texts))
        
        # Should have only called service for new texts
        mock_service.generate_embeddings.assert_called_once_with(["New text 1", "New text 2"])


class TestModuleFunctions:
    """Test module-level functions."""
    
    def test_get_embedding_service_singleton(self):
        """Test that get_embedding_service returns singleton."""
        service1 = get_embedding_service()
        service2 = get_embedding_service()
        
        assert service1 is service2
        assert isinstance(service1, EmbeddingService)
    
    @patch('app.modules.ai.embeddings.get_settings')
    def test_get_embedding_cache_singleton(self, mock_get_settings):
        """Test that get_embedding_cache returns singleton."""
        mock_settings = MagicMock()
        mock_settings.embedding_cache_size = 500
        mock_get_settings.return_value = mock_settings
        
        cache1 = get_embedding_cache()
        cache2 = get_embedding_cache()
        
        assert cache1 is cache2
        assert isinstance(cache1, EmbeddingCache)