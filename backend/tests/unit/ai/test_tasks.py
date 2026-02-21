"""Unit tests for AI Celery tasks."""
from __future__ import annotations

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.ai.chunking import TextChunk
from app.modules.ai.embeddings import EmbeddingResult
from app.modules.ai.tasks import (
    _batch_embed_articles_async,
    _cleanup_orphaned_embeddings_async,
    _count_article_embeddings,
    _embed_article_async,
    _rebuild_tenant_index_async,
    _remove_article_embeddings_async,
    _remove_existing_embeddings,
    batch_embed_articles,
    cleanup_orphaned_embeddings,
    embed_article,
    rebuild_tenant_index,
    remove_article_embeddings,
    run_async,
)


class TestRunAsync:
    """Test run_async helper function."""
    
    def test_run_async_simple(self):
        """Test running simple async function."""
        async def simple_async():
            return "success"
        
        result = run_async(simple_async())
        assert result == "success"
    
    def test_run_async_with_exception(self):
        """Test handling exceptions in async function."""
        async def failing_async():
            raise ValueError("Test error")
        
        with pytest.raises(ValueError, match="Test error"):
            run_async(failing_async())


class TestEmbedArticleTask:
    """Test embed_article task functionality."""
    
    @pytest.fixture
    def article_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def tenant_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_article(self, article_id, tenant_id):
        """Mock KB article."""
        article = MagicMock()
        article.id = article_id
        article.tenant_id = tenant_id
        article.title = "Test Article"
        article.content = "This is test content for the article."
        article.status = "published"
        return article
    
    @pytest.fixture
    def mock_session(self):
        """Mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def mock_task(self):
        """Mock Celery task instance."""
        task = MagicMock()
        task.update_state = MagicMock()
        return task
    
    @patch('app.modules.ai.tasks.get_async_session')
    @patch('app.modules.ai.tasks.chunk_article_content')
    @patch('app.modules.ai.tasks.CachedEmbeddingService')
    @patch('app.modules.ai.tasks.get_vector_store')
    @patch('app.modules.ai.tasks._remove_existing_embeddings')
    async def test_embed_article_success(
        self,
        mock_remove_embeddings,
        mock_get_vector_store,
        mock_cached_service_class,
        mock_chunk_content,
        mock_get_session,
        mock_task,
        mock_article,
        mock_session,
        article_id,
        tenant_id
    ):
        """Test successful article embedding."""
        # Mock database session
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Mock article query
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_article
        mock_session.execute.return_value = mock_result
        
        # Mock remove existing embeddings
        mock_remove_embeddings.return_value = 0
        
        # Mock text chunking
        mock_chunks = [
            TextChunk(
                text="Test chunk 1",
                start_position=0,
                end_position=12,
                chunk_index=0,
                word_count=3
            ),
            TextChunk(
                text="Test chunk 2", 
                start_position=13,
                end_position=25,
                chunk_index=1,
                word_count=3
            )
        ]
        mock_chunk_content.return_value = mock_chunks
        
        # Mock embedding service
        mock_embeddings = [
            EmbeddingResult(
                embedding=[0.1, 0.2, 0.3, 0.4],
                text="Test chunk 1",
                model="test-model",
                dimensions=4
            ),
            EmbeddingResult(
                embedding=[0.5, 0.6, 0.7, 0.8],
                text="Test chunk 2",
                model="test-model", 
                dimensions=4
            )
        ]
        
        mock_service = MagicMock()
        mock_service.generate_embeddings.return_value = mock_embeddings
        mock_cached_service_class.return_value = mock_service
        
        # Mock vector store
        mock_vector_store = AsyncMock()
        mock_get_vector_store.return_value = mock_vector_store
        
        # Execute task
        result = await _embed_article_async(mock_task, article_id, tenant_id)
        
        # Verify result
        assert result["article_id"] == str(article_id)
        assert result["status"] == "completed"
        assert result["chunks_processed"] == 2
        assert result["embeddings_created"] == 2
        assert result["model_used"] == "test-model"
        
        # Verify database operations
        mock_session.add_all.assert_called_once()
        mock_session.commit.assert_called_once()
        
        # Verify vector store operations
        mock_vector_store.add_embeddings.assert_called_once()
    
    @patch('app.modules.ai.tasks.get_async_session')
    async def test_embed_article_not_found(
        self,
        mock_get_session,
        mock_task,
        mock_session,
        article_id,
        tenant_id
    ):
        """Test handling article not found."""
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Mock article query returning None
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result
        
        result = await _embed_article_async(mock_task, article_id, tenant_id)
        
        assert result["article_id"] == str(article_id)
        assert result["status"] == "error"
        assert "not found" in result["error"]
    
    @patch('app.modules.ai.tasks.get_async_session')
    async def test_embed_article_not_published(
        self,
        mock_get_session,
        mock_task,
        mock_article,
        mock_session,
        article_id,
        tenant_id
    ):
        """Test skipping unpublished article."""
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Set article as draft
        mock_article.status = "draft"
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_article
        mock_session.execute.return_value = mock_result
        
        result = await _embed_article_async(mock_task, article_id, tenant_id)
        
        assert result["article_id"] == str(article_id)
        assert result["status"] == "skipped"
        assert "draft" in result["reason"]
    
    @patch('app.modules.ai.tasks.get_async_session')
    @patch('app.modules.ai.tasks.chunk_article_content')
    async def test_embed_article_no_chunks(
        self,
        mock_chunk_content,
        mock_get_session,
        mock_task,
        mock_article,
        mock_session,
        article_id,
        tenant_id
    ):
        """Test handling article with no chunks."""
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_article
        mock_session.execute.return_value = mock_result
        
        # Mock no chunks returned
        mock_chunk_content.return_value = []
        
        with patch('app.modules.ai.tasks._remove_existing_embeddings'):
            result = await _embed_article_async(mock_task, article_id, tenant_id)
        
        assert result["article_id"] == str(article_id)
        assert result["status"] == "completed"
        assert result["chunks_processed"] == 0
        assert result["embeddings_created"] == 0
    
    @patch('app.modules.ai.tasks.get_async_session')
    async def test_embed_article_exception_handling(
        self,
        mock_get_session,
        mock_task,
        mock_session,
        article_id,
        tenant_id
    ):
        """Test exception handling in embed_article."""
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Mock session to raise exception
        mock_session.execute.side_effect = Exception("Database error")
        
        result = await _embed_article_async(mock_task, article_id, tenant_id)
        
        assert result["article_id"] == str(article_id)
        assert result["status"] == "error"
        assert "Database error" in result["error"]
        
        # Verify task state was updated
        mock_task.update_state.assert_called_once_with(
            state="FAILURE",
            meta={
                "article_id": str(article_id),
                "error": "Database error",
                "traceback": None  # __traceback__ handling is simplified in test
            }
        )
    
    @patch('app.modules.ai.tasks.run_async')
    def test_embed_article_celery_task(self, mock_run_async, article_id, tenant_id):
        """Test the Celery task wrapper."""
        mock_run_async.return_value = {"status": "completed"}
        
        result = embed_article(str(article_id), str(tenant_id))
        
        assert result == {"status": "completed"}
        mock_run_async.assert_called_once()


class TestRemoveArticleEmbeddingsTask:
    """Test remove_article_embeddings task functionality."""
    
    @pytest.fixture
    def article_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def tenant_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_task(self):
        return MagicMock()
    
    @patch('app.modules.ai.tasks.get_async_session')
    @patch('app.modules.ai.tasks._count_article_embeddings')
    @patch('app.modules.ai.tasks._remove_existing_embeddings')
    @patch('app.modules.ai.tasks.get_vector_store')
    async def test_remove_article_embeddings_success(
        self,
        mock_get_vector_store,
        mock_remove_embeddings,
        mock_count_embeddings,
        mock_get_session,
        mock_task,
        article_id,
        tenant_id
    ):
        """Test successful removal of article embeddings."""
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        mock_count_embeddings.return_value = 3
        mock_remove_embeddings.return_value = 3
        
        mock_vector_store = AsyncMock()
        mock_get_vector_store.return_value = mock_vector_store
        
        result = await _remove_article_embeddings_async(mock_task, article_id, tenant_id)
        
        assert result["article_id"] == str(article_id)
        assert result["status"] == "completed"
        assert result["embeddings_removed"] == 3
        
        mock_vector_store.remove_article_embeddings.assert_called_once_with(tenant_id, article_id)


class TestRebuildTenantIndexTask:
    """Test rebuild_tenant_index task functionality."""
    
    @pytest.fixture
    def tenant_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_task(self):
        return MagicMock()
    
    @patch('app.modules.ai.tasks.get_vector_store')
    async def test_rebuild_tenant_index_success(
        self,
        mock_get_vector_store,
        mock_task,
        tenant_id
    ):
        """Test successful tenant index rebuild."""
        from app.modules.ai.vector_store import TenantIndex
        
        mock_vector_store = AsyncMock()
        mock_get_vector_store.return_value = mock_vector_store
        
        # Create mock tenant index
        last_updated = datetime.utcnow()
        mock_tenant_index = TenantIndex(
            tenant_id=tenant_id,
            index=MagicMock(),
            article_ids=[],
            chunk_indices=[],
            last_updated=last_updated,
            embedding_count=5
        )
        
        mock_vector_store.rebuild_index.return_value = mock_tenant_index
        
        result = await _rebuild_tenant_index_async(mock_task, tenant_id)
        
        assert result["tenant_id"] == str(tenant_id)
        assert result["status"] == "completed"
        assert result["embeddings_indexed"] == 5
        assert result["last_updated"] == last_updated.isoformat()


class TestBatchEmbedArticlesTask:
    """Test batch_embed_articles task functionality."""
    
    @pytest.fixture
    def article_ids(self):
        return [uuid.uuid4() for _ in range(3)]
    
    @pytest.fixture
    def tenant_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_task(self):
        task = MagicMock()
        task.update_state = MagicMock()
        return task
    
    async def test_batch_embed_articles_success(self, mock_task, article_ids, tenant_id):
        """Test successful batch embedding."""
        # Mock _embed_article_async to return success for all articles
        async def mock_embed_article(task, aid, tid):
            return {
                "article_id": str(aid),
                "status": "completed",
                "chunks_processed": 2,
                "embeddings_created": 2
            }
        
        with patch('app.modules.ai.tasks._embed_article_async', side_effect=mock_embed_article):
            result = await _batch_embed_articles_async(mock_task, article_ids, tenant_id)
        
        assert result["tenant_id"] == str(tenant_id)
        assert result["total_articles"] == 3
        assert result["processed"] == 3
        assert result["successful"] == 3
        assert result["failed"] == 0
        assert result["skipped"] == 0
        assert result["errors"] == []
        
        # Verify progress updates
        assert mock_task.update_state.call_count == 3
    
    async def test_batch_embed_articles_mixed_results(self, mock_task, article_ids, tenant_id):
        """Test batch embedding with mixed success/failure/skip."""
        async def mock_embed_article(task, aid, tid):
            aid_str = str(aid)
            if aid_str.endswith('0'):  # First article succeeds
                return {"article_id": aid_str, "status": "completed"}
            elif aid_str.endswith('1'):  # Second article is skipped
                return {"article_id": aid_str, "status": "skipped", "reason": "not published"}
            else:  # Third article fails
                return {"article_id": aid_str, "status": "error", "error": "Test error"}
        
        with patch('app.modules.ai.tasks._embed_article_async', side_effect=mock_embed_article):
            result = await _batch_embed_articles_async(mock_task, article_ids, tenant_id)
        
        assert result["processed"] == 3
        assert result["successful"] == 1
        assert result["failed"] == 1
        assert result["skipped"] == 1
        assert len(result["errors"]) == 1
        assert result["errors"][0]["error"] == "Test error"
    
    async def test_batch_embed_articles_exception(self, mock_task, article_ids, tenant_id):
        """Test batch embedding with exceptions."""
        async def mock_embed_article(task, aid, tid):
            if str(aid).endswith('0'):
                return {"article_id": str(aid), "status": "completed"}
            else:
                raise Exception("Unexpected error")
        
        with patch('app.modules.ai.tasks._embed_article_async', side_effect=mock_embed_article):
            result = await _batch_embed_articles_async(mock_task, article_ids, tenant_id)
        
        assert result["processed"] == 3
        assert result["successful"] == 1
        assert result["failed"] == 2
        assert len(result["errors"]) == 2


class TestCleanupOrphanedEmbeddingsTask:
    """Test cleanup_orphaned_embeddings task functionality."""
    
    @pytest.fixture
    def tenant_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_task(self):
        return MagicMock()
    
    @patch('app.modules.ai.tasks.get_async_session')
    @patch('app.modules.ai.tasks.get_vector_store')
    async def test_cleanup_orphaned_embeddings_success(
        self,
        mock_get_vector_store,
        mock_get_session,
        mock_task,
        tenant_id
    ):
        """Test successful cleanup of orphaned embeddings."""
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Mock orphaned embeddings
        mock_embeddings = [MagicMock() for _ in range(3)]
        for i, emb in enumerate(mock_embeddings):
            emb.article_id = uuid.uuid4()
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_embeddings
        mock_session.execute.return_value = mock_result
        
        mock_vector_store = AsyncMock()
        mock_get_vector_store.return_value = mock_vector_store
        
        result = await _cleanup_orphaned_embeddings_async(mock_task, tenant_id)
        
        assert result["tenant_id"] == str(tenant_id)
        assert result["status"] == "completed"
        assert result["cleaned_up"] == 3
        assert result["articles_affected"] == 3  # All different article_ids
        
        # Verify database operations
        assert mock_session.delete.call_count == 3
        mock_session.commit.assert_called_once()
        
        # Verify vector store rebuild
        mock_vector_store.rebuild_index.assert_called_once_with(tenant_id)
    
    @patch('app.modules.ai.tasks.get_async_session')
    async def test_cleanup_orphaned_embeddings_none_found(
        self,
        mock_get_session,
        mock_task,
        tenant_id
    ):
        """Test cleanup when no orphaned embeddings are found."""
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        
        # Mock no orphaned embeddings
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result
        
        result = await _cleanup_orphaned_embeddings_async(mock_task, tenant_id)
        
        assert result["tenant_id"] == str(tenant_id)
        assert result["status"] == "completed"
        assert result["cleaned_up"] == 0


class TestHelperFunctions:
    """Test helper functions."""
    
    @pytest.fixture
    def article_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def tenant_id(self):
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_session(self):
        return AsyncMock()
    
    async def test_remove_existing_embeddings(
        self,
        mock_session,
        article_id,
        tenant_id
    ):
        """Test _remove_existing_embeddings helper."""
        # Mock existing embeddings
        mock_embeddings = [MagicMock() for _ in range(3)]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_embeddings
        mock_session.execute.return_value = mock_result
        
        count = await _remove_existing_embeddings(mock_session, article_id, tenant_id)
        
        assert count == 3
        assert mock_session.delete.call_count == 3
        mock_session.commit.assert_called_once()
    
    async def test_count_article_embeddings(self, mock_session, article_id):
        """Test _count_article_embeddings helper."""
        # Mock embeddings count
        mock_embeddings = [MagicMock() for _ in range(5)]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_embeddings
        mock_session.execute.return_value = mock_result
        
        count = await _count_article_embeddings(mock_session, article_id)
        
        assert count == 5


class TestCeleryTaskWrappers:
    """Test Celery task wrapper functions."""
    
    @patch('app.modules.ai.tasks.run_async')
    def test_remove_article_embeddings_wrapper(self, mock_run_async):
        """Test remove_article_embeddings Celery wrapper."""
        article_id = str(uuid.uuid4())
        tenant_id = str(uuid.uuid4())
        
        mock_run_async.return_value = {"status": "completed"}
        
        result = remove_article_embeddings(article_id, tenant_id)
        
        assert result == {"status": "completed"}
        mock_run_async.assert_called_once()
    
    @patch('app.modules.ai.tasks.run_async')
    def test_rebuild_tenant_index_wrapper(self, mock_run_async):
        """Test rebuild_tenant_index Celery wrapper."""
        tenant_id = str(uuid.uuid4())
        
        mock_run_async.return_value = {"status": "completed"}
        
        result = rebuild_tenant_index(tenant_id)
        
        assert result == {"status": "completed"}
        mock_run_async.assert_called_once()
    
    @patch('app.modules.ai.tasks.run_async')
    def test_batch_embed_articles_wrapper(self, mock_run_async):
        """Test batch_embed_articles Celery wrapper."""
        article_ids = [str(uuid.uuid4()) for _ in range(3)]
        tenant_id = str(uuid.uuid4())
        
        mock_run_async.return_value = {"status": "completed"}
        
        result = batch_embed_articles(article_ids, tenant_id)
        
        assert result == {"status": "completed"}
        mock_run_async.assert_called_once()
    
    @patch('app.modules.ai.tasks.run_async')
    def test_cleanup_orphaned_embeddings_wrapper(self, mock_run_async):
        """Test cleanup_orphaned_embeddings Celery wrapper."""
        tenant_id = str(uuid.uuid4())
        
        mock_run_async.return_value = {"status": "completed"}
        
        result = cleanup_orphaned_embeddings(tenant_id)
        
        assert result == {"status": "completed"}
        mock_run_async.assert_called_once()