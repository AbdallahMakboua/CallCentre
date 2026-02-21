"""Integration tests for the complete FAISS vector search flow."""
from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.modules.ai.chunking import chunk_article_content, default_chunker
from app.modules.ai.embeddings import CachedEmbeddingService, get_embedding_service
from app.modules.ai.tasks import embed_article, run_async
from app.modules.ai.vector_store import get_vector_store
from app.modules.kb.models import KBArticle, KBEmbedding
from app.modules.tenants.models import Tenant


@pytest.fixture
async def test_tenant():
    """Create a test tenant."""
    async with get_async_session() as session:
        tenant = Tenant(
            name="Test Tenant",
            slug="test-tenant",
            email="test@example.com"
        )
        session.add(tenant)
        await session.commit()
        await session.refresh(tenant)
        return tenant


@pytest.fixture
async def test_articles(test_tenant):
    """Create test KB articles."""
    articles_data = [
        {
            "title": "How to Reset Password",
            "content": """This article explains how to reset your password in the system. 
            
            First, go to the login page and click on 'Forgot Password'. Then enter your email address 
            and click submit. You will receive an email with a reset link. Click on the link and 
            enter your new password. Make sure your password is at least 8 characters long and 
            contains both letters and numbers for security.""",
            "slug": "how-to-reset-password"
        },
        {
            "title": "Troubleshooting Network Issues", 
            "content": """This guide helps you troubleshoot common network connectivity problems.
            
            Start by checking your network cable connections. Make sure all cables are securely 
            connected. Next, try restarting your router by unplugging it for 30 seconds and 
            plugging it back in. If the problem persists, check your IP address configuration 
            and DNS settings. You can also try using a different network adapter or updating 
            your network drivers.""",
            "slug": "troubleshooting-network-issues"
        },
        {
            "title": "Installing Software Updates",
            "content": """Keep your system secure by regularly installing software updates.
            
            To check for updates, go to Settings and click on 'System Updates'. Click 'Check for Updates'
            to scan for available updates. If updates are found, click 'Download and Install' to begin 
            the installation process. The system may require a restart to complete the installation. 
            It's recommended to enable automatic updates to keep your system up to date.""",
            "slug": "installing-software-updates"
        }
    ]
    
    async with get_async_session() as session:
        articles = []
        for data in articles_data:
            article = KBArticle(
                tenant_id=test_tenant.id,
                title=data["title"],
                slug=data["slug"],
                content=data["content"],
                status="published",
                author_id=uuid.uuid4()  # Mock author ID
            )
            session.add(article)
            articles.append(article)
        
        await session.commit()
        
        for article in articles:
            await session.refresh(article)
        
        return articles


class TestVectorSearchFlow:
    """Test the complete vector search flow integration."""
    
    async def test_complete_embedding_flow(self, test_tenant, test_articles):
        """Test the complete flow from articles to embeddings to vector search."""
        # Step 1: Generate text chunks for articles
        all_chunks = []
        for article in test_articles:
            chunks = await chunk_article_content(article.title, article.content, default_chunker)
            all_chunks.extend([(article, chunk) for chunk in chunks])
        
        assert len(all_chunks) > 0, "Should have generated text chunks"
        
        # Step 2: Generate embeddings for chunks
        embedding_service = CachedEmbeddingService(get_embedding_service())
        
        with patch('sentence_transformers.SentenceTransformer') as mock_transformer_class:
            # Mock the sentence transformer to return predictable embeddings
            mock_model = mock_transformer_class.return_value
            
            def mock_encode(texts, **kwargs):
                import numpy as np
                # Create deterministic but different embeddings for each text
                embeddings = []
                for i, text in enumerate(texts):
                    # Create embedding based on text hash for consistency
                    base_val = hash(text) % 1000 / 1000.0  # Normalize to 0-1
                    embedding = [base_val + j * 0.01 for j in range(384)]  # 384 dimensions
                    embeddings.append(embedding)
                return np.array(embeddings, dtype=np.float32)
            
            mock_model.encode = mock_encode
            mock_model.max_seq_length = 512
            
            # Generate embeddings for all chunks
            chunk_texts = [chunk.text for _, chunk in all_chunks]
            embedding_results = await embedding_service.generate_embeddings(chunk_texts)
        
        assert len(embedding_results) == len(all_chunks), "Should have embeddings for all chunks"
        
        # Step 3: Store embeddings in database
        async with get_async_session() as session:
            for (article, chunk), embedding_result in zip(all_chunks, embedding_results):
                embedding_record = KBEmbedding(
                    tenant_id=test_tenant.id,
                    article_id=article.id,
                    chunk_index=chunk.chunk_index,
                    chunk_text=chunk.text,
                    embedding=embedding_result.to_bytes(),
                    model=embedding_result.model,
                    dimensions=embedding_result.dimensions
                )
                session.add(embedding_record)
            
            await session.commit()
        
        # Step 4: Build FAISS index
        vector_store = get_vector_store()
        tenant_index = await vector_store.rebuild_index(test_tenant.id)
        
        assert tenant_index.embedding_count > 0, "FAISS index should contain embeddings"
        assert len(tenant_index.article_ids) == tenant_index.embedding_count
        assert len(tenant_index.chunk_indices) == tenant_index.embedding_count
        
        # Step 5: Perform vector search
        with patch('sentence_transformers.SentenceTransformer') as mock_transformer_class:
            mock_model = mock_transformer_class.return_value
            mock_model.encode = mock_encode
            mock_model.max_seq_length = 512
            
            # Search for password-related content
            query_embedding_result = await embedding_service.generate_embedding("reset password login")
            search_results = await vector_store.search(
                test_tenant.id,
                query_embedding_result.embedding,
                k=5,
                threshold=0.1  # Lower threshold for test
            )
        
        assert len(search_results) > 0, "Should find relevant search results"
        
        # Verify search results contain expected content
        result_texts = [result.chunk_text.lower() for result in search_results]
        assert any("password" in text for text in result_texts), "Should find password-related content"
        
        # Step 6: Test that results are ranked by similarity
        similarities = [result.similarity_score for result in search_results]
        assert similarities == sorted(similarities, reverse=True), "Results should be sorted by similarity"
    
    async def test_celery_task_integration(self, test_tenant, test_articles):
        """Test the Celery task integration for embedding articles."""
        article = test_articles[0]  # Use first test article
        
        with patch('sentence_transformers.SentenceTransformer') as mock_transformer_class:
            # Mock the sentence transformer
            mock_model = mock_transformer_class.return_value
            
            def mock_encode(texts, **kwargs):
                import numpy as np
                embeddings = []
                for i, text in enumerate(texts):
                    base_val = hash(text) % 1000 / 1000.0
                    embedding = [base_val + j * 0.01 for j in range(384)]
                    embeddings.append(embedding)
                return np.array(embeddings, dtype=np.float32)
            
            mock_model.encode = mock_encode
            mock_model.max_seq_length = 512
            
            # Mock S3 operations to avoid AWS calls
            with patch('app.modules.ai.vector_store.boto3.client'):
                # Run the embedding task
                result = run_async(
                    embed_article.s(str(article.id), str(test_tenant.id)).apply_async().get()
                )
        
        assert result["status"] == "completed", f"Task should complete successfully: {result}"
        assert result["article_id"] == str(article.id)
        assert result["chunks_processed"] > 0
        assert result["embeddings_created"] > 0
        
        # Verify embeddings were stored in database
        async with get_async_session() as session:
            embeddings_query = select(KBEmbedding).where(
                and_(
                    KBEmbedding.tenant_id == test_tenant.id,
                    KBEmbedding.article_id == article.id
                )
            )
            result = await session.execute(embeddings_query)
            embeddings = result.scalars().all()
            
            assert len(embeddings) > 0, "Should have created embeddings in database"
            
            for embedding in embeddings:
                assert embedding.tenant_id == test_tenant.id
                assert embedding.article_id == article.id
                assert embedding.chunk_text is not None
                assert embedding.embedding is not None
                assert embedding.dimensions == 384
    
    async def test_tenant_isolation(self, test_articles):
        """Test that vector search properly isolates tenants."""
        # Create a second tenant
        async with get_async_session() as session:
            tenant2 = Tenant(
                name="Test Tenant 2",
                slug="test-tenant-2", 
                email="test2@example.com"
            )
            session.add(tenant2)
            await session.commit()
            await session.refresh(tenant2)
            
            # Create article for second tenant
            article2 = KBArticle(
                tenant_id=tenant2.id,
                title="Tenant 2 Article",
                slug="tenant-2-article",
                content="This is content for tenant 2 only.",
                status="published",
                author_id=uuid.uuid4()
            )
            session.add(article2)
            await session.commit()
            await session.refresh(article2)
        
        # Get the first tenant from test_articles fixture
        test_tenant_id = test_articles[0].tenant_id
        
        with patch('sentence_transformers.SentenceTransformer') as mock_transformer_class:
            mock_model = mock_transformer_class.return_value
            
            def mock_encode(texts, **kwargs):
                import numpy as np
                embeddings = []
                for text in texts:
                    base_val = hash(text) % 1000 / 1000.0
                    embedding = [base_val + j * 0.01 for j in range(384)]
                    embeddings.append(embedding)
                return np.array(embeddings, dtype=np.float32)
            
            mock_model.encode = mock_encode
            mock_model.max_seq_length = 512
            
            # Mock S3 operations
            with patch('app.modules.ai.vector_store.boto3.client'):
                # Embed articles for both tenants
                run_async(embed_article.s(str(test_articles[0].id), str(test_tenant_id)).apply_async().get())
                run_async(embed_article.s(str(article2.id), str(tenant2.id)).apply_async().get())
                
                # Search in tenant 1 should not return tenant 2 results
                vector_store = get_vector_store()
                embedding_service = CachedEmbeddingService(get_embedding_service())
                
                query_embedding = await embedding_service.generate_embedding("tenant 2 content")
                
                # Search tenant 1
                results_tenant1 = await vector_store.search(
                    test_tenant_id,
                    query_embedding.embedding,
                    k=10,
                    threshold=0.0  # Very low threshold to catch any results
                )
                
                # Search tenant 2  
                results_tenant2 = await vector_store.search(
                    tenant2.id,
                    query_embedding.embedding,
                    k=10,
                    threshold=0.0
                )
        
        # Tenant 1 should not have results mentioning "tenant 2"
        tenant1_texts = [r.chunk_text.lower() for r in results_tenant1]
        assert not any("tenant 2" in text for text in tenant1_texts), "Tenant 1 should not see tenant 2 content"
        
        # Tenant 2 should have results mentioning "tenant 2"
        tenant2_texts = [r.chunk_text.lower() for r in results_tenant2]
        assert any("tenant 2" in text for text in tenant2_texts), "Tenant 2 should see its own content"
    
    async def test_article_update_flow(self, test_tenant, test_articles):
        """Test updating an article and re-embedding."""
        article = test_articles[0]
        
        with patch('sentence_transformers.SentenceTransformer') as mock_transformer_class:
            mock_model = mock_transformer_class.return_value
            
            def mock_encode(texts, **kwargs):
                import numpy as np
                embeddings = []
                for text in texts:
                    base_val = hash(text) % 1000 / 1000.0
                    embedding = [base_val + j * 0.01 for j in range(384)]
                    embeddings.append(embedding)
                return np.array(embeddings, dtype=np.float32)
            
            mock_model.encode = mock_encode
            mock_model.max_seq_length = 512
            
            with patch('app.modules.ai.vector_store.boto3.client'):
                # Initial embedding
                result1 = run_async(
                    embed_article.s(str(article.id), str(test_tenant.id)).apply_async().get()
                )
                assert result1["status"] == "completed"
                initial_count = result1["embeddings_created"]
                
                # Update article content
                async with get_async_session() as session:
                    result = await session.execute(select(KBArticle).where(KBArticle.id == article.id))
                    db_article = result.scalar_one()
                    db_article.content = db_article.content + " This is additional updated content with more details."
                    await session.commit()
                
                # Re-embed the updated article
                result2 = run_async(
                    embed_article.s(str(article.id), str(test_tenant.id)).apply_async().get()
                )
                assert result2["status"] == "completed"
                updated_count = result2["embeddings_created"]
                
                # Should have more embeddings due to additional content
                assert updated_count >= initial_count, "Updated article should have at least as many embeddings"
        
        # Verify old embeddings were replaced, not duplicated
        async with get_async_session() as session:
            embeddings_query = select(KBEmbedding).where(
                and_(
                    KBEmbedding.tenant_id == test_tenant.id,
                    KBEmbedding.article_id == article.id
                )
            )
            result = await session.execute(embeddings_query)
            final_embeddings = result.scalars().all()
            
            assert len(final_embeddings) == updated_count, "Should have exact number of embeddings, no duplicates"
    
    async def test_search_quality(self, test_tenant, test_articles):
        """Test the quality of search results."""
        with patch('sentence_transformers.SentenceTransformer') as mock_transformer_class:
            mock_model = mock_transformer_class.return_value
            
            def mock_encode(texts, **kwargs):
                import numpy as np
                embeddings = []
                for text in texts:
                    # Create more realistic embeddings based on content
                    words = text.lower().split()
                    # Simple word-based vector (in real scenario, this would be much more sophisticated)
                    embedding = [0.0] * 384
                    
                    # Give different weights based on important words
                    word_weights = {
                        'password': 0.8, 'reset': 0.7, 'login': 0.6,
                        'network': 0.8, 'router': 0.7, 'connection': 0.6,
                        'software': 0.8, 'update': 0.7, 'install': 0.6
                    }
                    
                    for word in words:
                        if word in word_weights:
                            weight = word_weights[word]
                            # Add weight to multiple dimensions to create clusters
                            for i in range(10):  # Use first 10 dimensions for this word type
                                embedding[hash(word) % 10] += weight
                    
                    # Normalize
                    norm = sum(x*x for x in embedding) ** 0.5
                    if norm > 0:
                        embedding = [x/norm for x in embedding]
                    
                    embeddings.append(embedding)
                
                return np.array(embeddings, dtype=np.float32)
            
            mock_model.encode = mock_encode
            mock_model.max_seq_length = 512
            
            with patch('app.modules.ai.vector_store.boto3.client'):
                # Embed all articles
                for article in test_articles:
                    result = run_async(
                        embed_article.s(str(article.id), str(test_tenant.id)).apply_async().get()
                    )
                    assert result["status"] == "completed"
                
                # Test specific queries and expected results
                vector_store = get_vector_store()
                embedding_service = CachedEmbeddingService(get_embedding_service())
                
                test_queries = [
                    {
                        "query": "how to reset password",
                        "expected_article": "How to Reset Password"
                    },
                    {
                        "query": "network connectivity problem", 
                        "expected_article": "Troubleshooting Network Issues"
                    },
                    {
                        "query": "install system updates",
                        "expected_article": "Installing Software Updates"
                    }
                ]
                
                for test_query in test_queries:
                    query_embedding = await embedding_service.generate_embedding(test_query["query"])
                    results = await vector_store.search(
                        test_tenant.id,
                        query_embedding.embedding,
                        k=3,
                        threshold=0.1
                    )
                    
                    assert len(results) > 0, f"Should find results for query: {test_query['query']}"
                    
                    # Check if the expected article is in the top results
                    top_article_titles = [r.article_title for r in results[:2] if r.article_title]
                    assert any(
                        test_query["expected_article"] in title 
                        for title in top_article_titles
                    ), f"Expected article '{test_query['expected_article']}' not found in top results for query '{test_query['query']}'. Got: {top_article_titles}"


class TestErrorHandling:
    """Test error handling in the vector search flow."""
    
    async def test_unpublished_article_handling(self, test_tenant):
        """Test that unpublished articles are not embedded."""
        async with get_async_session() as session:
            # Create an unpublished article
            draft_article = KBArticle(
                tenant_id=test_tenant.id,
                title="Draft Article",
                slug="draft-article",
                content="This is draft content that should not be embedded.",
                status="draft",  # Not published
                author_id=uuid.uuid4()
            )
            session.add(draft_article)
            await session.commit()
            await session.refresh(draft_article)
        
        # Try to embed the draft article
        with patch('sentence_transformers.SentenceTransformer'):
            result = run_async(
                embed_article.s(str(draft_article.id), str(test_tenant.id)).apply_async().get()
            )
        
        assert result["status"] == "skipped"
        assert "draft" in result["reason"]
        
        # Verify no embeddings were created
        async with get_async_session() as session:
            embeddings_query = select(KBEmbedding).where(
                KBEmbedding.article_id == draft_article.id
            )
            result = await session.execute(embeddings_query)
            embeddings = result.scalars().all()
            
            assert len(embeddings) == 0, "No embeddings should be created for draft articles"
    
    async def test_deleted_article_handling(self, test_tenant):
        """Test handling of deleted articles."""
        # This test would check cleanup of embeddings when articles are soft-deleted
        # Implementation depends on soft delete mechanism in KB models
        pass
    
    async def test_empty_content_handling(self, test_tenant):
        """Test handling of articles with minimal content."""
        async with get_async_session() as session:
            # Create article with very short content
            short_article = KBArticle(
                tenant_id=test_tenant.id,
                title="Short",
                slug="short-article",
                content="Hi.",  # Very short content
                status="published",
                author_id=uuid.uuid4()
            )
            session.add(short_article)
            await session.commit()
            await session.refresh(short_article)
        
        with patch('sentence_transformers.SentenceTransformer'):
            result = run_async(
                embed_article.s(str(short_article.id), str(test_tenant.id)).apply_async().get()
            )
        
        # Should complete but may have few or no chunks
        assert result["status"] == "completed"
        assert result["chunks_processed"] >= 0  # May be 0 for very short content