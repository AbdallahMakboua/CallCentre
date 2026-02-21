"""Unit tests for KB service."""
import pytest
import uuid
from datetime import datetime, UTC
from unittest.mock import AsyncMock, MagicMock

from app.modules.auth.models import UserRole
from app.modules.kb.exceptions import (
    ArticleNotFound,
    ArticleSlugExists,
    CategoryNotFound,
    CategorySlugExists,
    CategoryCircularReference,
)
from app.modules.kb.models import KBArticle, KBArticleStatus, KBCategory
from app.modules.kb.schemas import (
    ArticleCreate,
    ArticleUpdate,
    CategoryCreate,
    CategoryUpdate,
    SearchRequest,
)
from app.modules.kb.service import KBService


class TestKBService:
    """Test suite for KB service."""

    @pytest.fixture
    def service(self):
        """KB service instance."""
        return KBService()

    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        return AsyncMock()

    @pytest.fixture
    def tenant_id(self):
        """Test tenant ID."""
        return uuid.uuid4()

    @pytest.fixture
    def user_id(self):
        """Test user ID."""
        return uuid.uuid4()

    @pytest.fixture
    def category_data(self):
        """Test category data."""
        return CategoryCreate(
            name="Test Category",
            slug="test-category",
            description="A test category",
            sort_order=1,
        )

    @pytest.fixture
    def article_data(self):
        """Test article data."""
        return ArticleCreate(
            title="Test Article",
            slug="test-article",
            content="# Test Article\n\nThis is a test article.",
            status=KBArticleStatus.published,
            tags=["test", "example"],
        )

    # ── Category Tests ────────────────────────────────────────────────────────

    async def test_create_category_success(self, service, mock_db, tenant_id, user_id, category_data):
        """Test successful category creation."""
        # Mock no existing category with same slug
        mock_db.execute.return_value.scalar_one_or_none.return_value = None
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        result = await service.create_category(mock_db, tenant_id, category_data, user_id)

        assert isinstance(result, KBCategory)
        assert result.name == category_data.name
        assert result.slug == category_data.slug
        assert result.tenant_id == tenant_id
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

    async def test_create_category_duplicate_slug(self, service, mock_db, tenant_id, user_id, category_data):
        """Test category creation with duplicate slug."""
        # Mock existing category with same slug
        existing_category = MagicMock()
        mock_db.execute.return_value.scalar_one_or_none.return_value = existing_category

        with pytest.raises(CategorySlugExists):
            await service.create_category(mock_db, tenant_id, category_data, user_id)

    async def test_get_category_success(self, service, mock_db, tenant_id):
        """Test successful category retrieval."""
        category_id = uuid.uuid4()
        mock_category = MagicMock(spec=KBCategory)
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_category

        result = await service.get_category(mock_db, tenant_id, category_id)

        assert result == mock_category

    async def test_get_category_not_found(self, service, mock_db, tenant_id):
        """Test category not found."""
        category_id = uuid.uuid4()
        mock_db.execute.return_value.scalar_one_or_none.return_value = None

        with pytest.raises(CategoryNotFound):
            await service.get_category(mock_db, tenant_id, category_id)

    async def test_update_category_success(self, service, mock_db, tenant_id, user_id):
        """Test successful category update."""
        category_id = uuid.uuid4()
        mock_category = MagicMock(spec=KBCategory)
        mock_category.name = "Old Name"
        mock_category.description = "Old description"
        
        # Mock get_category
        service.get_category = AsyncMock(return_value=mock_category)
        
        # Mock no duplicate slug
        mock_db.execute.return_value.scalar_one_or_none.return_value = None
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        update_data = CategoryUpdate(
            name="New Name",
            description="New description",
        )

        result = await service.update_category(mock_db, tenant_id, category_id, update_data, user_id)

        assert result == mock_category
        assert mock_category.name == "New Name"
        assert mock_category.description == "New description"

    # ── Article Tests ─────────────────────────────────────────────────────────

    async def test_create_article_success(self, service, mock_db, tenant_id, user_id, article_data):
        """Test successful article creation."""
        # Mock no existing article with same slug
        mock_db.execute.return_value.scalar_one_or_none.return_value = None
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()
        mock_db.flush = AsyncMock()

        result = await service.create_article(mock_db, tenant_id, article_data, user_id)

        assert isinstance(result, KBArticle)
        assert result.title == article_data.title
        assert result.slug == article_data.slug
        assert result.content == article_data.content
        assert result.author_id == user_id
        assert result.content_html is not None  # Markdown should be converted
        mock_db.add.assert_called()  # Called for both article and version
        mock_db.commit.assert_called_once()

    async def test_create_article_duplicate_slug(self, service, mock_db, tenant_id, user_id, article_data):
        """Test article creation with duplicate slug."""
        # Mock existing article with same slug
        existing_article = MagicMock()
        mock_db.execute.return_value.scalar_one_or_none.return_value = existing_article

        with pytest.raises(ArticleSlugExists):
            await service.create_article(mock_db, tenant_id, article_data, user_id)

    async def test_get_article_success(self, service, mock_db, tenant_id):
        """Test successful article retrieval."""
        article_id = uuid.uuid4()
        mock_article = MagicMock(spec=KBArticle)
        mock_article.status = KBArticleStatus.published
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_article

        result = await service.get_article(mock_db, tenant_id, article_id, UserRole.customer)

        assert result == mock_article

    async def test_get_article_not_found(self, service, mock_db, tenant_id):
        """Test article not found."""
        article_id = uuid.uuid4()
        mock_db.execute.return_value.scalar_one_or_none.return_value = None

        with pytest.raises(ArticleNotFound):
            await service.get_article(mock_db, tenant_id, article_id)

    async def test_get_article_access_control(self, service, mock_db, tenant_id):
        """Test article access control for customers."""
        article_id = uuid.uuid4()
        mock_article = MagicMock(spec=KBArticle)
        mock_article.status = KBArticleStatus.draft
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_article

        # Customer should not access draft articles
        from app.modules.kb.exceptions import ArticleNotPublished
        with pytest.raises(ArticleNotPublished):
            await service.get_article(mock_db, tenant_id, article_id, UserRole.customer)

    async def test_update_article_success(self, service, mock_db, tenant_id, user_id):
        """Test successful article update."""
        article_id = uuid.uuid4()
        mock_article = MagicMock(spec=KBArticle)
        mock_article.id = article_id
        mock_article.title = "Old Title"
        mock_article.content = "Old content"
        mock_article.version = 1
        
        # Mock get_article
        service.get_article = AsyncMock(return_value=mock_article)
        
        # Mock no duplicate slug
        mock_db.execute.return_value.scalar_one_or_none.return_value = None
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        update_data = ArticleUpdate(
            title="New Title",
            content="New content",
            change_summary="Updated title and content",
        )

        result = await service.update_article(mock_db, tenant_id, article_id, update_data, user_id)

        assert result == mock_article
        assert mock_article.title == "New Title"
        assert mock_article.content == "New content"
        assert mock_article.version == 2  # Version should increment
        mock_db.add.assert_called()  # Called for version

    async def test_submit_article_feedback(self, service, mock_db, tenant_id, user_id):
        """Test submitting article feedback."""
        article_id = uuid.uuid4()
        mock_article = MagicMock(spec=KBArticle)
        mock_article.helpful_count = 5
        mock_article.not_helpful_count = 2
        
        service.get_article = AsyncMock(return_value=mock_article)
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        from app.modules.kb.schemas import ArticleFeedback
        feedback = ArticleFeedback(helpful=True)

        result = await service.submit_article_feedback(
            mock_db, tenant_id, article_id, feedback, user_id
        )

        assert result == mock_article
        assert mock_article.helpful_count == 6
        assert mock_article.not_helpful_count == 2

    # ── Search Tests ──────────────────────────────────────────────────────────

    async def test_search_articles_fulltext(self, service, mock_db, tenant_id):
        """Test full-text search."""
        # Mock vector search failure to trigger fallback
        service._vector_search = AsyncMock(
            side_effect=Exception("FAISS unavailable")
        )
        
        # Mock full-text search results
        mock_articles = [MagicMock(spec=KBArticle) for _ in range(3)]
        mock_db.execute.return_value.unique.return_value.scalars.return_value = mock_articles
        
        service._fulltext_search = AsyncMock(return_value=[
            MagicMock(article=article, relevance_score=0.8) for article in mock_articles
        ])

        search_request = SearchRequest(
            query="test query",
            use_vector_search=True,
        )

        result = await service.search_articles(mock_db, tenant_id, search_request, UserRole.customer)

        assert result.query == "test query"
        assert len(result.results) == 3
        assert not result.used_vector_search  # Should fallback to full-text
        assert result.search_time_ms > 0

    async def test_search_articles_empty_query(self, service, mock_db, tenant_id):
        """Test search with empty query."""
        from app.modules.kb.exceptions import InvalidSearchQuery
        
        search_request = SearchRequest(query="   ")

        with pytest.raises(InvalidSearchQuery):
            await service.search_articles(mock_db, tenant_id, search_request)

    # ── Helper Method Tests ───────────────────────────────────────────────────

    async def test_would_create_circular_reference(self, service, mock_db):
        """Test circular reference detection."""
        category_id = uuid.uuid4()
        proposed_parent_id = uuid.uuid4()
        grandparent_id = uuid.uuid4()

        # Mock parent chain: proposed_parent -> grandparent -> category (circular)
        mock_db.execute.return_value.scalar_one_or_none.side_effect = [
            grandparent_id,  # proposed_parent's parent
            category_id,     # grandparent's parent (creates cycle)
        ]

        result = await service._would_create_circular_reference(
            mock_db, proposed_parent_id, category_id
        )

        assert result is True

    async def test_would_not_create_circular_reference(self, service, mock_db):
        """Test valid parent assignment."""
        category_id = uuid.uuid4()
        proposed_parent_id = uuid.uuid4()

        # Mock valid parent chain
        mock_db.execute.return_value.scalar_one_or_none.side_effect = [
            None,  # proposed_parent has no parent
        ]

        result = await service._would_create_circular_reference(
            mock_db, proposed_parent_id, category_id
        )

        assert result is False

    # ── Document Processing Tests ─────────────────────────────────────────────

    async def test_upload_document(self, service, mock_db, tenant_id, user_id):
        """Test document upload and processing."""
        file_content = b"Mock file content"
        filename = "test.pdf"
        
        # Mock create_article
        service.create_article = AsyncMock(return_value=MagicMock(spec=KBArticle))

        result = await service.upload_document(
            mock_db, tenant_id, file_content, filename, user_id
        )

        assert result.message == f"Document '{filename}' processed successfully"
        assert result.articles_created == 1
        assert result.processing_time_ms > 0
        service.create_article.assert_called_once()

    # ── Category Tree Tests ───────────────────────────────────────────────────

    def test_find_category_node(self, service):
        """Test finding category node in tree."""
        from app.modules.kb.schemas import CategoryTree
        
        target_id = uuid.uuid4()
        other_id = uuid.uuid4()
        
        # Create mock tree structure
        target_node = CategoryTree(
            id=target_id,
            name="Target",
            slug="target",
            description=None,
            sort_order=1,
            children=[],
        )
        
        tree = [
            CategoryTree(
                id=other_id,
                name="Other",
                slug="other", 
                description=None,
                sort_order=0,
                children=[target_node],
            )
        ]

        result = service._find_category_node(tree, target_id)
        assert result == target_node

        # Test not found
        result = service._find_category_node(tree, uuid.uuid4())
        assert result is None