"""Unit tests for FAISS vector store functionality."""
from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import faiss
import numpy as np
import pytest

from app.modules.ai.embeddings import EmbeddingResult
from app.modules.ai.vector_store import (
    SearchResult,
    TenantIndex,
    VectorStore,
    VectorStoreConfig,
    get_vector_store,
)


class TestVectorStoreConfig:
    """Test VectorStoreConfig model."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = VectorStoreConfig()
        assert config.index_factory == "Flat"
        assert config.cache_size == 10
        assert config.s3_bucket is None
        assert config.s3_prefix == "faiss-indexes"
        assert config.local_cache_dir == "/tmp/faiss-cache"
        assert config.similarity_threshold == 0.7
        assert config.max_results == 50
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = VectorStoreConfig(
            index_factory="IVF100,Flat",
            cache_size=20,
            s3_bucket="test-bucket",
            similarity_threshold=0.8,
            max_results=100
        )
        assert config.index_factory == "IVF100,Flat"
        assert config.cache_size == 20
        assert config.s3_bucket == "test-bucket"
        assert config.similarity_threshold == 0.8
        assert config.max_results == 100


class TestSearchResult:
    """Test SearchResult model."""
    
    def test_result_creation(self):
        """Test creating a SearchResult."""
        article_id = uuid.uuid4()
        result = SearchResult(
            article_id=article_id,
            chunk_index=0,
            chunk_text="Test chunk text",
            similarity_score=0.85,
            article_title="Test Article",
            article_slug="test-article"
        )
        
        assert result.article_id == article_id
        assert result.chunk_index == 0
        assert result.chunk_text == "Test chunk text"
        assert result.similarity_score == 0.85
        assert result.article_title == "Test Article"
        assert result.article_slug == "test-article"
    
    def test_result_optional_fields(self):
        """Test creating SearchResult with optional fields None."""
        article_id = uuid.uuid4()
        result = SearchResult(
            article_id=article_id,
            chunk_index=1,
            chunk_text="Another chunk",
            similarity_score=0.75
        )
        
        assert result.article_title is None
        assert result.article_slug is None


class TestTenantIndex:
    """Test TenantIndex model."""
    
    @pytest.fixture
    def mock_faiss_index(self):
        """Create mock FAISS index."""
        index = MagicMock()
        index.ntotal = 0
        return index
    
    def test_tenant_index_creation(self, mock_faiss_index):
        """Test creating a TenantIndex."""
        tenant_id = uuid.uuid4()
        article_ids = [uuid.uuid4(), uuid.uuid4()]
        now = datetime.utcnow()
        
        tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=mock_faiss_index,
            article_ids=article_ids,
            chunk_indices=[0, 1],
            last_updated=now,
            embedding_count=2
        )
        
        assert tenant_index.tenant_id == tenant_id
        assert tenant_index.index is mock_faiss_index
        assert tenant_index.article_ids == article_ids
        assert tenant_index.chunk_indices == [0, 1]
        assert tenant_index.last_updated == now
        assert tenant_index.embedding_count == 2


class TestVectorStore:
    """Test VectorStore functionality."""
    
    @pytest.fixture
    def config(self):
        """Create test configuration."""
        return VectorStoreConfig(
            cache_size=2,
            s3_bucket="test-bucket",
            similarity_threshold=0.5,
            max_results=10
        )
    
    @pytest.fixture
    def vector_store(self, config):
        """Create VectorStore instance for testing."""
        return VectorStore(config)
    
    @pytest.fixture
    def tenant_id(self):
        """Create test tenant ID."""
        return uuid.uuid4()
    
    @pytest.fixture
    def article_id(self):
        """Create test article ID."""
        return uuid.uuid4()
    
    @pytest.fixture 
    def mock_faiss_index(self):
        """Create mock FAISS index."""
        index = MagicMock()
        index.ntotal = 0
        index.d = 384  # dimensions
        return index
    
    def test_vector_store_initialization(self, vector_store, config):
        """Test vector store initialization."""
        assert vector_store.config == config
        assert len(vector_store._index_cache) == 0
        assert len(vector_store._cache_access_order) == 0
        assert vector_store._s3_client is None
    
    @patch('app.modules.ai.vector_store.Path.mkdir')
    def test_ensure_local_cache_dir(self, mock_mkdir, vector_store):
        """Test creation of local cache directory."""
        vector_store._ensure_local_cache_dir()
        mock_mkdir.assert_called_once_with(parents=True, exist_ok=True)
    
    @patch('app.modules.ai.vector_store.boto3.client')
    @patch('app.modules.ai.vector_store.get_settings')
    def test_s3_client_lazy_init(self, mock_get_settings, mock_boto_client, vector_store):
        """Test lazy initialization of S3 client."""
        mock_settings = MagicMock()
        mock_settings.aws_access_key_id = "test-key"
        mock_settings.aws_secret_access_key = "test-secret"
        mock_settings.aws_region = "us-east-1"
        mock_get_settings.return_value = mock_settings
        
        mock_client = MagicMock()
        mock_boto_client.return_value = mock_client
        
        # First access should create client
        client1 = vector_store.s3_client
        assert client1 is mock_client
        mock_boto_client.assert_called_once()
        
        # Second access should return same client
        client2 = vector_store.s3_client
        assert client2 is mock_client
        # boto3.client should still have been called only once
        assert mock_boto_client.call_count == 1
    
    @patch('app.modules.ai.vector_store.faiss.IndexFlatIP')
    @patch('app.modules.ai.vector_store.get_embedding_service')
    async def test_create_new_index(self, mock_get_service, mock_index_flat, vector_store, tenant_id):
        """Test creating a new FAISS index."""
        mock_service = MagicMock()
        mock_service.config.dimensions = 384
        mock_get_service.return_value = mock_service
        
        mock_index = MagicMock()
        mock_index_flat.return_value = mock_index
        
        tenant_index = await vector_store._create_new_index(tenant_id)
        
        assert tenant_index.tenant_id == tenant_id
        assert tenant_index.index is mock_index
        assert tenant_index.article_ids == []
        assert tenant_index.chunk_indices == []
        assert tenant_index.embedding_count == 0
        assert isinstance(tenant_index.last_updated, datetime)
        
        mock_index_flat.assert_called_once_with(384)
    
    @patch('app.modules.ai.vector_store.faiss.index_factory')
    @patch('app.modules.ai.vector_store.get_embedding_service')
    async def test_create_new_index_custom_factory(self, mock_get_service, mock_index_factory, tenant_id):
        """Test creating index with custom factory string."""
        config = VectorStoreConfig(index_factory="IVF100,Flat")
        vector_store = VectorStore(config)
        
        mock_service = MagicMock()
        mock_service.config.dimensions = 384
        mock_get_service.return_value = mock_service
        
        mock_index = MagicMock()
        mock_index_factory.return_value = mock_index
        
        tenant_index = await vector_store._create_new_index(tenant_id)
        
        assert tenant_index.index is mock_index
        mock_index_factory.assert_called_once_with(384, "IVF100,Flat")
    
    async def test_cache_index_operations(self, vector_store, tenant_id):
        """Test index caching operations."""
        # Create mock tenant indexes
        tenant_id2 = uuid.uuid4()
        tenant_id3 = uuid.uuid4()
        
        mock_index1 = MagicMock()
        mock_index2 = MagicMock()
        mock_index3 = MagicMock()
        
        tenant_index1 = TenantIndex(
            tenant_id=tenant_id,
            index=mock_index1,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
        
        tenant_index2 = TenantIndex(
            tenant_id=tenant_id2,
            index=mock_index2,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
        
        tenant_index3 = TenantIndex(
            tenant_id=tenant_id3,
            index=mock_index3,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
        
        # Cache first two indexes
        await vector_store._cache_index(tenant_id, tenant_index1)
        await vector_store._cache_index(tenant_id2, tenant_index2)
        
        assert len(vector_store._index_cache) == 2
        assert tenant_id in vector_store._index_cache
        assert tenant_id2 in vector_store._index_cache
        
        # Add third index - should trigger eviction of first (LRU)
        await vector_store._cache_index(tenant_id3, tenant_index3)
        
        assert len(vector_store._index_cache) == 2
        assert tenant_id not in vector_store._index_cache  # Evicted
        assert tenant_id2 in vector_store._index_cache
        assert tenant_id3 in vector_store._index_cache
    
    def test_update_cache_access(self, vector_store, tenant_id):
        """Test updating cache access order."""
        tenant_id2 = uuid.uuid4()
        
        # Add to access order
        vector_store._cache_access_order = [tenant_id, tenant_id2]
        
        # Update access for first tenant
        vector_store._update_cache_access(tenant_id)
        
        # Should move to end
        assert vector_store._cache_access_order == [tenant_id2, tenant_id]
    
    @patch('app.modules.ai.vector_store.get_async_session')
    async def test_add_embeddings(self, mock_get_session, vector_store, tenant_id, article_id):
        """Test adding embeddings to FAISS index."""
        # Mock database session
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Create mock tenant index
        mock_index = MagicMock()
        tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=mock_index,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
        
        # Mock get_or_create_index
        vector_store.get_or_create_index = AsyncMock(return_value=tenant_index)
        vector_store._save_index_to_storage = AsyncMock()
        
        # Create test embeddings
        embeddings = [
            (0, EmbeddingResult(
                embedding=[0.1, 0.2, 0.3, 0.4],
                text="Test chunk 1",
                model="test-model",
                dimensions=4
            )),
            (1, EmbeddingResult(
                embedding=[0.5, 0.6, 0.7, 0.8],
                text="Test chunk 2", 
                model="test-model",
                dimensions=4
            ))
        ]
        
        with patch('app.modules.ai.vector_store.faiss.normalize_L2') as mock_normalize:
            await vector_store.add_embeddings(tenant_id, article_id, embeddings)
        
        # Verify index operations
        assert len(tenant_index.article_ids) == 2
        assert len(tenant_index.chunk_indices) == 2
        assert tenant_index.article_ids == [article_id, article_id]
        assert tenant_index.chunk_indices == [0, 1]
        assert tenant_index.embedding_count == 2
        
        # Verify FAISS operations
        mock_normalize.assert_called_once()
        mock_index.add.assert_called_once()
        vector_store._save_index_to_storage.assert_called_once()
    
    async def test_add_embeddings_empty_list(self, vector_store, tenant_id, article_id):
        """Test adding empty embeddings list."""
        await vector_store.add_embeddings(tenant_id, article_id, [])
        
        # Should do nothing - no operations should be called
        # This test mainly ensures no exceptions are raised
    
    @patch('app.modules.ai.vector_store.get_async_session')
    async def test_search_empty_index(self, mock_get_session, vector_store, tenant_id):
        """Test searching empty index."""
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Create empty tenant index
        mock_index = MagicMock()
        tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=mock_index,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
        
        vector_store.get_or_create_index = AsyncMock(return_value=tenant_index)
        
        query_embedding = [0.1, 0.2, 0.3, 0.4]
        results = await vector_store.search(tenant_id, query_embedding)
        
        assert results == []
    
    @patch('app.modules.ai.vector_store.get_async_session')
    async def test_search_with_results(self, mock_get_session, vector_store, tenant_id, article_id):
        """Test searching with results."""
        # Mock database session and queries
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Mock embedding query result
        mock_embedding = MagicMock()
        mock_embedding.chunk_text = "Test chunk text"
        mock_embedding_result = MagicMock()
        mock_embedding_result.scalar_one_or_none.return_value = mock_embedding
        mock_session.execute.return_value = mock_embedding_result
        
        # Mock article query result  
        mock_article = MagicMock()
        mock_article.title = "Test Article"
        mock_article.slug = "test-article"
        mock_article_result = MagicMock()
        mock_article_result.scalar_one_or_none.return_value = mock_article
        
        # Configure session to return different results for different queries
        def mock_execute(query):
            if "KBEmbedding" in str(query):
                return mock_embedding_result
            elif "KBArticle" in str(query):
                return mock_article_result
            return MagicMock()
        
        mock_session.execute.side_effect = mock_execute
        
        # Create tenant index with search results
        mock_index = MagicMock()
        mock_index.search.return_value = (
            np.array([[0.8, 0.7]]),  # scores
            np.array([[0, 1]])       # indices
        )
        
        tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=mock_index,
            article_ids=[article_id, article_id],
            chunk_indices=[0, 1],
            last_updated=datetime.utcnow(),
            embedding_count=2
        )
        
        vector_store.get_or_create_index = AsyncMock(return_value=tenant_index)
        
        with patch('app.modules.ai.vector_store.faiss.normalize_L2'):
            query_embedding = [0.1, 0.2, 0.3, 0.4]
            results = await vector_store.search(tenant_id, query_embedding, k=2, threshold=0.6)
        
        assert len(results) == 2
        assert results[0].similarity_score == 0.8
        assert results[1].similarity_score == 0.7
        assert all(r.article_id == article_id for r in results)
        assert results[0].chunk_index == 0
        assert results[1].chunk_index == 1
        assert all(r.chunk_text == "Test chunk text" for r in results)
        assert all(r.article_title == "Test Article" for r in results)
    
    async def test_get_index_stats(self, vector_store, tenant_id):
        """Test getting index statistics."""
        mock_index = MagicMock()
        last_updated = datetime.utcnow()
        tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=mock_index,
            article_ids=[uuid.uuid4()],
            chunk_indices=[0],
            last_updated=last_updated,
            embedding_count=5
        )
        
        vector_store.get_or_create_index = AsyncMock(return_value=tenant_index)
        
        stats = await vector_store.get_index_stats(tenant_id)
        
        assert stats["tenant_id"] == str(tenant_id)
        assert stats["embedding_count"] == 5
        assert stats["last_updated"] == last_updated.isoformat()
        assert stats["is_cached"] is False  # Not in cache yet
        assert "index_type" in stats
    
    async def test_clear_tenant_cache(self, vector_store, tenant_id):
        """Test clearing specific tenant from cache."""
        # Add tenant to cache
        mock_index = MagicMock()
        tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=mock_index,
            article_ids=[],
            chunk_indices=[],
            last_updated=datetime.utcnow(),
            embedding_count=0
        )
        
        await vector_store._cache_index(tenant_id, tenant_index)
        assert tenant_id in vector_store._index_cache
        
        # Clear from cache
        await vector_store.clear_tenant_cache(tenant_id)
        assert tenant_id not in vector_store._index_cache
        assert tenant_id not in vector_store._cache_access_order
    
    async def test_clear_all_cache(self, vector_store):
        """Test clearing all cached indexes."""
        # Add multiple tenants to cache
        for i in range(3):
            tenant_id = uuid.uuid4()
            mock_index = MagicMock()
            tenant_index = TenantIndex(
                tenant_id=tenant_id,
                index=mock_index,
                article_ids=[],
                chunk_indices=[],
                last_updated=datetime.utcnow(),
                embedding_count=0
            )
            await vector_store._cache_index(tenant_id, tenant_index)
        
        assert len(vector_store._index_cache) == 3
        assert len(vector_store._cache_access_order) == 3
        
        # Clear all
        await vector_store.clear_all_cache()
        assert len(vector_store._index_cache) == 0
        assert len(vector_store._cache_access_order) == 0


class TestModuleFunctions:
    """Test module-level functions."""
    
    @patch('app.modules.ai.vector_store.get_settings')
    def test_get_vector_store_singleton(self, mock_get_settings):
        """Test that get_vector_store returns singleton."""
        mock_settings = MagicMock()
        mock_settings.s3_bucket = "test-bucket"
        mock_settings.faiss_cache_size = 15
        mock_settings.faiss_similarity_threshold = 0.8
        mock_settings.faiss_max_results = 100
        mock_get_settings.return_value = mock_settings
        
        # Clear any existing global instance for clean test
        import app.modules.ai.vector_store
        app.modules.ai.vector_store._vector_store = None
        
        store1 = get_vector_store()
        store2 = get_vector_store()
        
        assert store1 is store2
        assert isinstance(store1, VectorStore)
        assert store1.config.s3_bucket == "test-bucket"
        assert store1.config.cache_size == 15